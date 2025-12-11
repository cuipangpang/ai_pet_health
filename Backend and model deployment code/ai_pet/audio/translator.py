#生成翻译文案
import requests

def generate_pet_talk(pet_type, emotion_cn):
    prompt = f"""
    你是一只{pet_type}。
    你现在的情绪是：{emotion_cn}。
    请用第一人称，写一句你想对主人说的话。
    要求：可爱、简短（20字以内）、符合情绪。
    """
    
    try:
        # 调用本地 Ollama (假设你已经跑了 ollama run qwen2.5)
        response = requests.post('http://localhost:11434/api/generate', json={
            "model": "qwen2.5", 
            "prompt": prompt,
            "stream": False
        })
        return response.json()['response']
    except:
        return f"汪汪！({emotion_cn})"