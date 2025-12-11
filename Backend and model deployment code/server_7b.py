# server.py
# 这是一个简单的 Python 服务器，用于连接微信小程序和本地 Ollama AI

from fastapi import FastAPI, UploadFile, File, Form
import uvicorn
import base64
import requests
import json

app = FastAPI()

# Ollama 的本地 API 地址
OLLAMA_URL = "http://localhost:11434/api/chat"

# 核心提示词：基于周报文档定义的专业兽医逻辑
SYSTEM_PROMPT = """
你是一名专业的宠物健康影像分析专家。
请你基于上传的照片，对宠物进行分析。
任务要求：
1. 观察画面中的可见症状（如牙结石、皮肤红肿、异常排泄物等）。
2. 输出结构化分析，包括：
   - 【发现病症】：列出观察到的具体问题。
   - 【严重程度】：轻度/中度/重度。
   - 【位置与特征】：描述病灶位置和形态。
3. 给出兽医级别的建议（是否建议就医、日常护理建议）。
4. 警告：仅根据可见信息做判断，不进行过度推测。
"""

@app.post("/analyze")
async def analyze(file: UploadFile = File(...), mode: str = Form("general")):
    print(f"收到请求，模式: {mode}...")
    
    # 1. 读取图片并转为 Base64 编码
    image_content = await file.read()
    image_b64 = base64.b64encode(image_content).decode("utf-8")
    
    # 2. 根据用户选择的模式微调指令
    user_instruction = "请分析这张图片中的宠物健康状况。"
    if mode == "oral":
        user_instruction = "请重点检测：牙周炎、牙结石、牙龈红肿、牙齿缺失。请详细描述牙齿状态。"
    elif mode == "skin":
        user_instruction = "请重点检测：红斑、脱毛、结痂、真菌感染特征。"
    elif mode == "poop":
        user_instruction = "请重点检测：粪便形状、颜色、是否有粘液或血液。"

    print("正在发送给 Qwen2.5-VL...")

    # 3. 构造发送给 Ollama 的数据包
    # 注意：这里使用的是你刚刚安装的 'qwen2.5vl:7b'
    payload = {
        "model": "qwen2.5vl:7b",
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": user_instruction,
                "images": [image_b64]
            }
        ],
        "stream": False 
    }

    try:
        # 发送请求给 Ollama
        response = requests.post(OLLAMA_URL, json=payload)
        result = response.json()
        
        # 提取 AI 的回复
        ai_reply = result['message']['content']
        print("分析完成！AI 回复长度:", len(ai_reply))
        return {"success": True, "data": ai_reply}
        
    except Exception as e:
        print(f"发生错误: {e}")
        return {"success": False, "error": str(e)}

if __name__ == "__main__":
    # 启动服务器，运行在 8000 端口
    uvicorn.run(app, host="0.0.0.0", port=8000)