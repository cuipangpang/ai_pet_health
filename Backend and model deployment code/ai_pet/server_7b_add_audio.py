# server_7b.py - 集成音频翻译版本
from fastapi import FastAPI, UploadFile, File, Form
import uvicorn
import base64
import requests
import json
import tempfile
import os

# 导入提示词库
try:
    from prompts import PROMPTS
except ImportError:
    print("⚠️ 警告: 找不到 prompts.py,将使用空字典作为后备。")
    PROMPTS = {}

# 🆕 导入音频翻译模块(延迟导入,避免启动时就加载模型)
audio_translator = None

app = FastAPI()

# Ollama 地址
OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_PROMPT = "你是一名AI宠物助手,请识别图片中的宠物并给出健康建议。"


# ============ 现有的视觉诊断接口(保持不变) ============

@app.get("/")
def read_root():
    return {
        "status": "ok", 
        "message": "宠物健康诊断系统运行中!",
        "features": {
            "vision": "视觉诊断(Ollama + Qwen2.5-VL)",
            "audio": "音频翻译(HuggingFace + Qwen2-Audio)"
        },
        "endpoints": {
            "/analyze": "POST - 图片诊断",
            "/translate_audio": "POST - 音频翻译"
        }
    }


@app.post("/analyze")
async def analyze(file: UploadFile = File(...), mode: str = Form("general")):
    """现有的视觉诊断接口 - 完全不变"""
    print(f"📸 收到图片诊断请求 | 文件名: {file.filename} | 模式: {mode}")
    
    try:
        # 1. 读取图片
        image_content = await file.read()
        image_b64 = base64.b64encode(image_content).decode("utf-8")
        
        # 2. 从库中获取对应的专业提示词
        system_instruction = PROMPTS.get(mode, DEFAULT_PROMPT)
        
        print(f"已加载 [{mode}] 模式的专业知识库...")
        
        # 3. 发送给 Ollama
        target_model = "qwen2.5vl:7b" 
        
        payload = {
            "model": target_model,  
            "messages": [
                {
                    "role": "system",
                    "content": system_instruction
                },
                {
                    "role": "user",
                    "content": "请分析这张图片。",
                    "images": [image_b64]
                }
            ],
            "stream": False
        }
        
        print(f"正在发送给 Ollama ({target_model})...")
        response = requests.post(OLLAMA_URL, json=payload)
        
        # 检查 Ollama 是否连接成功
        if response.status_code != 200:
            print(f"Ollama 报错: {response.text}")
            return {"success": False, "error": f"Ollama 服务错误: {response.text}"}
        
        result = response.json()
        
        if 'message' in result:
            ai_reply = result['message']['content']
            print("✅ AI 视觉分析完成!")
            return {"success": True, "data": ai_reply}
        else:
            print("模型未返回预期格式:", result)
            return {"success": False, "error": "模型返回异常"}
            
    except Exception as e:
        print(f"发生严重错误: {e}")
        return {"success": False, "error": str(e)}


# ============ 🆕 新增的音频翻译接口 ============

def init_audio_translator():
    """延迟初始化音频翻译器"""
    global audio_translator
    if audio_translator is None:
        print("🎤 初始化音频翻译器...")
        print("⏳ 首次加载需要下载模型(约14GB),请耐心等待...")
        try:
            from audio_translator import get_translator
            audio_translator = get_translator()
            print("✅ 音频翻译器加载完成!")
        except Exception as e:
            print(f"❌ 音频翻译器加载失败: {e}")
            raise
    return audio_translator


@app.post("/translate_audio")
async def translate_audio(
    file: UploadFile = File(...),
    pet_type: str = Form("猫"),
    mode: str = Form("translation")  # translation/health/behavior
):
    """
    🆕 音频翻译接口
    
    参数:
        file: 音频文件(wav/mp3/m4a)
        pet_type: 宠物类型(猫/狗/兔子等)
        mode: 分析模式
            - translation: 宠物→人翻译
            - health: 健康异常检测
            - behavior: 行为意图分析
    """
    print(f"🎤 收到音频翻译请求 | 文件名: {file.filename} | 宠物: {pet_type} | 模式: {mode}")
    
    try:
        # 1. 初始化翻译器(首次会下载模型)
        translator = init_audio_translator()
        
        # 2. 保存上传的音频到临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_file:
            content = await file.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        print(f"✅ 音频已保存: {tmp_path}")
        
        # 3. 调用翻译器
        result = translator.translate(tmp_path, pet_type=pet_type, mode=mode)
        
        # 4. 清理临时文件
        os.unlink(tmp_path)
        print("🗑️ 临时文件已清理")
        
        # 5. 尝试解析 JSON 结果
        if result.get("success") and isinstance(result.get("data"), str):
            try:
                # 清理 Markdown 标记
                text = result["data"]
                if "{" in text and "}" in text:
                    json_start = text.find("{")
                    json_end = text.rfind("}") + 1
                    json_str = text[json_start:json_end]
                    parsed = json.loads(json_str)
                    result["parsed_data"] = parsed
                    print("✅ JSON 解析成功")
            except:
                print("⚠️ JSON 解析失败,返回原始文本")
        
        return result
        
    except Exception as e:
        print(f"❌ 音频翻译失败: {e}")
        return {
            "success": False,
            "error": str(e)
        }


# ============ 健康检查接口 ============

@app.get("/health")
def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "vision_service": "running",
        "audio_service": "ready" if audio_translator else "not_initialized"
    }


# ============ 启动服务器 ============

if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║   🐾 宠物健康智能诊断系统 v2.0                          ║
    ║                                                          ║
    ║   📸 视觉诊断: Ollama + Qwen2.5-VL-7B                   ║
    ║   🎤 音频翻译: HuggingFace + Qwen2-Audio-7B             ║
    ║                                                          ║
    ║   接口:                                                  ║
    ║   - POST /analyze          图片诊断                     ║
    ║   - POST /translate_audio  音频翻译(新增)               ║
    ║                                                          ║
    ║   启动完成后请使用 Ngrok 暴露服务                        ║
    ╚══════════════════════════════════════════════════════════╝
    """)
    
    print("✅ 正在启动服务...")
    print("⚠️ 请确保 Ollama 已在后台运行 (ollama serve)")
    print("💡 音频翻译模块将在首次调用时加载")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)