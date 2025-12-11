# server.py
from fastapi import FastAPI, UploadFile, File, Form
import uvicorn
import base64
import requests
import json
# 导入我们刚才建好的提示词库
from prompts import PROMPTS 

app = FastAPI()

# Ollama 地址
OLLAMA_URL = "http://localhost:11434/api/chat"

# 默认提示词 (兜底用)
DEFAULT_PROMPT = "你是一名AI宠物助手，请识别图片中的宠物并给出健康建议。"

@app.post("/analyze")
async def analyze(file: UploadFile = File(...), mode: str = Form("general")):
    print(f"收到请求 | 模式: {mode}")
    
    try:
        # 1. 读取图片
        image_content = await file.read()
        image_b64 = base64.b64encode(image_content).decode("utf-8")
        
        # 2. 从库中获取对应的专业提示词
        # 如果找不到对应的 mode，就用 oral (口腔) 作为默认，或者用 default
        system_instruction = PROMPTS.get(mode, DEFAULT_PROMPT)
        
        print(f"已加载 [{mode}] 模式的专业知识库...")

        # 3. 发送给 Ollama
        payload = {
            "model": "qwen2.5vl:3b",  # 确保这里是你电脑上装的模型名字
            "messages": [
                {
                    "role": "system",
                    "content": system_instruction
                },
                {
                    "role": "user",
                    "content": "请分析这张图片。", # 简单指令即可，核心逻辑在 system prompt 里
                    "images": [image_b64]
                }
            ],
            "stream": False
        }

        response = requests.post(OLLAMA_URL, json=payload)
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
    uvicorn.run(app, host="0.0.0.0", port=8000)