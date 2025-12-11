# server_7b.py
from fastapi import FastAPI, UploadFile, File, Form
import uvicorn
import base64
import requests
import json
# 导入我们刚才建好的提示词库 (确保 prompts.py 文件在同一目录下)
try:
    from prompts import PROMPTS
except ImportError:
    print("⚠️ 警告: 找不到 prompts.py，将使用空字典作为后备。")
    PROMPTS = {}

app = FastAPI()

# Ollama 地址
OLLAMA_URL = "http://localhost:11434/api/chat"

# 默认提示词 (兜底用)
DEFAULT_PROMPT = "你是一名AI宠物助手，请识别图片中的宠物并给出健康建议。"

# === 新增：根路径路由 (解决打开网页 404 的问题) ===
@app.get("/")
def read_root():
    return {"status": "ok", "message": "服务端运行正常！请使用 POST /analyze 接口上传图片。"}

# === 核心分析接口 ===
@app.post("/analyze")
async def analyze(file: UploadFile = File(...), mode: str = Form("general")):
    print(f"收到请求 | 文件名: {file.filename} | 模式: {mode}")
    
    try:
        # 1. 读取图片
        image_content = await file.read()
        image_b64 = base64.b64encode(image_content).decode("utf-8")
        
        # 2. 从库中获取对应的专业提示词
        system_instruction = PROMPTS.get(mode, DEFAULT_PROMPT)
        
        print(f"已加载 [{mode}] 模式的专业知识库...")

        # 3. 发送给 Ollama
        # ⚠️ 务必确认你的 ollama list 里有 'qwen2.5-vl:7b' 这个模型
        # 如果模型名不对，请在这里修改 (例如改成 'llava' 或 'llama3-vision')
        target_model = "qwen2.5-vl:7b" 
        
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
            print("AI 分析完成！")
            return {"success": True, "data": ai_reply}
        else:
            print("模型未返回预期格式:", result)
            return {"success": False, "error": "模型返回异常"}

    except Exception as e:
        print(f"发生严重错误: {e}")
        return {"success": False, "error": str(e)}

if __name__ == "__main__":
    print("正在启动服务...")
    print("请确保 Ollama 已在后台运行 (ollama serve)")
    uvicorn.run(app, host="0.0.0.0", port=8000)

