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
            # 🚀 核心修改：3090 显卡请使用 7b 模型，效果更好！
            "model": "qwen2.5vl:7b",  
            
            # 🛡️ 核心修改：强制输出 JSON，防止前端解析失败
            "format": "json",
            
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
    # 监听所有网卡，确保 Ngrok 能连上
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### 2. 这个代码是“GPU版本”吗？

**Python 代码本身不分 CPU/GPU 版本。**
真正的“GPU 加速”发生在 **Ollama** 内部。

* **只要你的电脑装了显卡驱动**，Ollama 在启动时会自动检测到 NVIDIA 显卡，并自动调用 GPU 进行计算。
* **你不需要改 Python 代码里的任何逻辑** 来开启 GPU，Ollama 会自动帮你搞定。

### 3. 新电脑部署步骤（极简版）

在新电脑（3090）上，按顺序做这 4 件事：

1.  **安装 Ollama 并下载 7B 模型**：
    打开 CMD，输入：
    ```cmd
    ollama run qwen2.5vl:7b
    ```
    *(这一步会自动下载约 5-6GB 的模型文件)*

2.  **准备文件**：
    在桌面新建文件夹 `ai-server`，放入修改后的 `server.py` 和之前的 `prompts.py`。

3.  **安装 Python 库**：
    ```cmd
    pip install fastapi uvicorn python-multipart requests