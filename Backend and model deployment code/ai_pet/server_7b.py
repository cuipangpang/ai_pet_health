# server_7b.py
from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
import uvicorn
import base64
import requests   # 用于 /health 健康检查
from PIL import Image
import io
import time
import json
import httpx      # ✅ 用异步 http 客户端调用 Ollama

# 导入提示词库
try:
    from prompts import PROMPTS
except ImportError:
    print("⚠️ 警告: 找不到 prompts.py，将使用默认提示词")
    PROMPTS = {}

app = FastAPI()

# 添加 CORS 中间件（允许跨域访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有来源（生产环境建议限制）
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ollama 配置
OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_PROMPT = "你是一名AI宠物助手，请识别图片中的宠物并给出健康建议。"

# 是否开启流式输出（默认 False，不改变你原有 JSON 返回格式）
ENABLE_STREAM = False  # 如需体验更快的“边生成边返回”，改成 True，同时前端也要适配

# 请求日志中间件
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    
    # 记录请求信息
    print(f"\n{'='*60}")
    print(f"📥 收到请求: {request.method} {request.url.path}")
    print(f"🌐 客户端: {request.client.host if request.client else 'unknown'}")
    
    content_length = request.headers.get('content-length', 'unknown')
    if content_length != 'unknown':
        try:
            size_mb = int(content_length) / 1024 / 1024
            print(f"📊 请求体大小: {size_mb:.2f} MB")
        except ValueError:
            print(f"📊 请求体大小: {content_length} (无法解析为数字)")
    
    # 处理请求
    response = await call_next(request)
    
    # 记录响应信息
    process_time = time.time() - start_time
    print(f"⏱️  处理耗时: {process_time:.2f} 秒")
    print(f"📤 响应状态: {response.status_code}")
    print(f"{'='*60}\n")
    
    return response

# 根路径 - 健康检查
@app.get("/")
def read_root():
    return {
        "status": "ok",
        "message": "🐾 宠物AI服务运行正常",
        "version": "2.0",
        "model": "qwen2.5vl:7b"
    }

# 健康检查接口
@app.get("/health")
def health_check():
    try:
        # 测试 Ollama 连接
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        ollama_status = "online" if response.status_code == 200 else "offline"
    except Exception:
        ollama_status = "offline"
    
    return {
        "server": "ok",
        "ollama": ollama_status,
        "timestamp": time.time()
    }

# 核心分析接口
@app.post("/analyze")
async def analyze(file: UploadFile = File(...), mode: str = Form("general")):
    request_start = time.time()
    
    print(f"🎯 分析模式: {mode}")
    print(f"📁 文件名: {file.filename}")
    print(f"📝 文件类型: {file.content_type}")
    
    try:
        # ============= 步骤 1: 读取并压缩图片 =============
        step_start = time.time()
        print("📥 正在读取图片...")
        
        image_content = await file.read()
        original_size = len(image_content) / 1024  # KB
        print(f"📏 原始大小: {original_size:.1f} KB")
        
        # 打开图片
        image = Image.open(io.BytesIO(image_content))
        original_dimensions = image.size
        print(f"📐 原始尺寸: {original_dimensions[0]} x {original_dimensions[1]}")
        
        # 压缩图片：稍微保守一点，减轻视觉编码压力
        max_size = 448
        image.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
        compressed_dimensions = image.size
        print(f"📐 压缩尺寸: {compressed_dimensions[0]} x {compressed_dimensions[1]}")
        
        # 转换为 JPEG 格式的 base64
        buffer = io.BytesIO()
        # 确保是 RGB 模式（处理 PNG 透明背景等）
        if image.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', image.size, (255, 255, 255))
            if image.mode == 'P':
                image = image.convert('RGBA')
            background.paste(image, mask=image.split()[-1] if image.mode == 'RGBA' else None)
            image = background
        
        # 稍微再压一点质量，进一步减小体积
        image.save(buffer, format="JPEG", quality=80, optimize=True)
        image_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
        
        compressed_size = len(buffer.getvalue()) / 1024  # KB
        compression_ratio = (1 - compressed_size / original_size) * 100 if original_size > 0 else 0.0
        
        print(f"✅ 压缩完成: {compressed_size:.1f} KB (减少 {compression_ratio:.1f}%)")
        print(f"⏱️  图片处理耗时: {time.time() - step_start:.2f} 秒")
        
        # ============= 步骤 2: 准备提示词 =============
        system_instruction = PROMPTS.get(mode, DEFAULT_PROMPT)
        # 防止 system prompt 过长影响速度
        system_instruction = system_instruction[:800]
        print(f"📚 使用提示词模板: {mode}")
        
        # ============= 步骤 3: 调用 Ollama =============
        step_start = time.time()
        print("🚀 正在发送到 Ollama...")
        
        payload = {
            "model": "qwen2.5vl:7b",
            "messages": [
                {
                    "role": "system",
                    "content": system_instruction
                },
                {
                    "role": "user",
                    "content": "请简洁分析这张宠物图片，重点给出健康相关建议，控制在50~150字。",
                    "images": [image_b64]
                }
            ],
            "stream": ENABLE_STREAM,  # 是否流式
            "options": {
                # ✅ 限制输出长度，减少计算量
                "num_predict": 256,
                "temperature": 0.6,
                "top_p": 0.9,
                # ✅ 减小上下文窗口，节省显存与计算
                "num_ctx": 1024,
                "num_thread": 8
                # ⚠️ GPU 用量（GPU 层数）不在这里配置，要通过显存 + 模型量化 + Ollama 配置来决定
            }
        }
        
        client_timeout = 120.0

        # ============= 流式模式（可选） =============
        if ENABLE_STREAM:
            async def event_stream():
                async with httpx.AsyncClient(timeout=client_timeout) as client:
                    async with client.stream("POST", OLLAMA_URL, json=payload) as r:
                        if r.status_code != 200:
                            text = await r.aread()
                            print(f"❌ Ollama 服务错误 ({r.status_code}) {text}")
                            # 这里简单返回错误文本，前端需自行处理
                            yield f"[Ollama Error {r.status_code}] {text.decode('utf-8', errors='ignore')}"
                            return
                        
                        print("📡 正在流式接收 Ollama 响应...")
                        async for line in r.aiter_lines():
                            if not line:
                                continue
                            try:
                                data = json.loads(line)
                            except json.JSONDecodeError:
                                # 某些行可能不是 JSON，忽略
                                continue
                            
                            if "message" in data and "content" in data["message"]:
                                content = data["message"]["content"]
                                # 按内容逐段写给客户端
                                yield content

                        ollama_time = time.time() - step_start
                        print(f"⏱️  Ollama 流式推理耗时: {ollama_time:.2f} 秒")
                        print(f"⏱️  总耗时: {time.time() - request_start:.2f} 秒")

            # 流式直接返回纯文本流（前端需要按需处理）
            return StreamingResponse(event_stream(), media_type="text/plain; charset=utf-8")

        # ============= 非流式模式（保持你原有 JSON 行为） =============
        async with httpx.AsyncClient(timeout=client_timeout) as client:
            r = await client.post(OLLAMA_URL, json=payload)

        ollama_time = time.time() - step_start
        print(f"⏱️  Ollama 推理耗时: {ollama_time:.2f} 秒")
        
        if r.status_code != 200:
            error_msg = f"Ollama 服务错误 ({r.status_code})"
            print(f"❌ {error_msg}")
            return JSONResponse(
                status_code=500,
                content={
                    "success": False, 
                    "error": error_msg,
                    "details": r.text
                }
            )
        
        result = r.json()
        
        if 'message' in result and 'content' in result['message']:
            ai_reply = result['message']['content']
            reply_length = len(ai_reply)
            
            print(f"✅ 分析完成！")
            print(f"📝 回复长度: {reply_length} 字符")
            total_time = time.time() - request_start
            print(f"⏱️  总耗时: {total_time:.2f} 秒")
            
            return {
                "success": True,
                "data": ai_reply,
                "metadata": {
                    "mode": mode,
                    "original_size_kb": round(original_size, 1),
                    "compressed_size_kb": round(compressed_size, 1),
                    "compression_ratio": round(compression_ratio, 1),
                    "processing_time_seconds": round(total_time, 2),
                    "model": "qwen2.5vl:7b"
                }
            }
        else:
            print(f"⚠️ Ollama 返回格式异常")
            print(f"返回内容: {result}")
            return {
                "success": False,
                "error": "模型返回格式异常",
                "raw_response": result
            }
    
    except httpx.ReadTimeout:
        error_msg = "请求超时（超过120秒），可能是模型推理太慢或网络问题"
        print(f"⏱️ {error_msg}")
        return {
            "success": False,
            "error": error_msg,
            "suggestion": "请尝试上传更小的图片或稍后重试"
        }
    
    except httpx.ConnectError:
        error_msg = "无法连接到 Ollama 服务"
        print(f"❌ {error_msg}")
        return {
            "success": False,
            "error": error_msg,
            "suggestion": "请确保 Ollama 正在运行 (ollama serve)"
        }
    
    except Exception as e:
        error_type = type(e).__name__
        error_msg = str(e)
        print(f"❌ 发生错误: {error_type}: {error_msg}")
        
        import traceback
        traceback.print_exc()
        
        return {
            "success": False,
            "error": f"{error_type}: {error_msg}",
            "suggestion": "请检查服务端日志获取详细信息"
        }

# 主函数
if __name__ == "__main__":
    print("\n" + "="*70)
    print("🐾 宠物AI分析服务 v2.0")
    print("="*70)
    print("📍 本地地址:    http://localhost:8000")
    print("🌐 ngrok地址:   https://your-ngrok-url.ngrok-free.app")
    print("📖 API文档:     http://localhost:8000/docs")
    print("💡 健康检查:    http://localhost:8000/health")
    print("="*70)
    print("✅ Ollama 状态: 请通过 /health 查看")
    print("🤖 使用模型:    qwen2.5vl:7b")
    print("="*70)
    print("\n⏳ 服务启动中...\n")
    
    # 启动服务（优化配置）
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        timeout_keep_alive=120,      # 保持连接120秒
        limit_concurrency=10,        # 限制并发请求数
        limit_max_requests=1000,     # 最大请求数
        access_log=True              # 启用访问日志
    )
