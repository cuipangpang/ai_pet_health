# audio_server.py - Enhanced parsing for multiple translation formats
import os
import sys
import json
import torch
import librosa
import numpy as np
import logging
import uvicorn
import re
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

if sys.platform == 'win32':
    dll_paths = [
        r"D:\anaconda3\Library\bin",
        r"D:\anaconda3\DLLs",
        r"D:\anaconda3\lib\site-packages\torch\lib",
    ]
    for dll_path in dll_paths:
        if os.path.exists(dll_path):
            os.environ['PATH'] = dll_path + os.pathsep + os.environ.get('PATH', '')
            try:
                if hasattr(os, 'add_dll_directory'):
                    os.add_dll_directory(dll_path)
            except:
                pass

from transformers import Qwen2AudioForConditionalGeneration, AutoProcessor

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("AudioServer")

class PetAudioAnalyzer:
    def __init__(self, model_name: str = "Qwen/Qwen2-Audio-7B-Instruct"):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"Device: {self.device}")
        
        dtype = torch.float16 if self.device == "cuda" else torch.float32
        
        logger.info(f"Loading model: {model_name}")
        try:
            self.processor = AutoProcessor.from_pretrained(model_name)
            self.model = Qwen2AudioForConditionalGeneration.from_pretrained(
                model_name,
                torch_dtype=dtype,
                device_map="auto"
            )
            self.model.eval()
            logger.info("Model loaded!")
        except Exception as e:
            logger.error(f"Loading failed: {e}")
            raise

    def process_audio(self, audio_path: str):
        y, sr = librosa.load(audio_path, sr=16000, mono=True)
        y_trimmed, _ = librosa.effects.trim(y, top_db=20)
        
        duration = len(y_trimmed) / sr
        if duration < 0.1:
            return None, sr, {"duration": duration, "is_silent": True}
        
        y_norm = librosa.util.normalize(y_trimmed)
        
        rms = librosa.feature.rms(y=y_norm)[0]
        energy_mean = float(np.mean(rms))
        
        spectral_centroid = librosa.feature.spectral_centroid(y=y_norm, sr=sr)[0]
        spectral_rolloff = librosa.feature.spectral_rolloff(y=y_norm, sr=sr, roll_percent=0.85)[0]
        
        centroid_mean = float(np.mean(spectral_centroid))
        rolloff_mean = float(np.mean(spectral_rolloff))
        
        spec = np.abs(librosa.stft(y_norm))
        spec_flux = float(np.mean(np.sqrt(np.sum(np.diff(spec, axis=1)**2, axis=0))))
        
        is_very_low_energy = energy_mean < 0.02
        is_very_flat = spec_flux < 20
        is_very_low_freq = centroid_mean < 500 and rolloff_mean < 1000
        
        is_silent = (is_very_low_energy and is_very_flat) or is_very_low_freq
        
        logger.info(f"Energy: {energy_mean:.4f}, Silent: {is_silent}")
        
        features = {"duration": round(duration, 2), "is_silent": is_silent}
        return y_norm, sr, features

    def translate(self, audio_path: str, pet_type: str = "cat", mode: str = "translation"):
        try:
            audio_data, sr, features = self.process_audio(audio_path)
            
            pet_info = {
                "cat": {"name": "猫", "emoji": "🐱"},
                "dog": {"name": "狗", "emoji": "🐶"},
                "bird": {"name": "鸟", "emoji": "🐦"},
                "rabbit": {"name": "兔子", "emoji": "🐰"},
                "hamster": {"name": "仓鼠", "emoji": "🐹"}
            }
            
            pet = pet_info.get(pet_type, {"name": "宠物", "emoji": "🐾"})
            pet_cn = pet["name"]
            pet_emoji = pet["emoji"]
            
            if audio_data is None or features.get("is_silent", False):
                silent_desc = f"音频质量不佳或为环境音。\n\n请确保：\n• 靠近{pet_cn}录制\n• 环境安静\n• {pet_cn}正在发出声音"
                
                return {
                    "success": True,
                    "is_silent": True,
                    "translation": silent_desc,
                    "data": silent_desc,
                    "audio_duration": features['duration']
                }
            
            user_prompt = f"""严格按照格式回答！

分析这段{pet_cn}的声音：

**第一部分 - 声音描述：**
用2-3句话客观描述声音特点和可能的情绪及原因。

**第二部分 - 第一人称翻译：**
用【翻译：xxx】格式，像{pet_cn}在说话，5-10个字。

示例：
声音急促，音调偏高，节奏快速。可能是看到主人回家很兴奋。
【翻译：快开门，想出去】

现在分析："""
            
            system_prompt = f"你是{pet_cn}行为专家。严格遵循格式。"
            
            conversation = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": [
                    {"type": "audio", "audio_url": "placeholder"}, 
                    {"type": "text", "text": user_prompt}
                ]}
            ]
            
            text = self.processor.apply_chat_template(
                conversation, add_generation_prompt=True, tokenize=False
            )
            
            inputs = self.processor(
                text=[text],
                audios=[audio_data],
                sampling_rate=sr,
                return_tensors="pt",
                padding=True
            )
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            logger.info(f"Analyzing {pet_cn}...")
            with torch.no_grad():
                generated_ids = self.model.generate(
                    **inputs,
                    max_new_tokens=250,
                    temperature=0.7,
                    do_sample=True,
                    top_p=0.9,
                    repetition_penalty=1.1
                )
            
            generate_ids = generated_ids[:, inputs['input_ids'].shape[1]:]
            raw_output = self.processor.batch_decode(
                generate_ids, skip_special_tokens=True
            )[0].strip()
            
            output = raw_output.strip('"\'""''').strip()
            logger.info(f"Raw output:\n{output}")
            
            description = output
            translation = None
            
            # Strategy 1: 【翻译：xxx】or 【翻译:xxx】
            trans_match = re.search(r'【翻译[：:]\s*([^】]+)】', output)
            if trans_match:
                translation = trans_match.group(1).strip()
                description = re.sub(r'【翻译[：:].*?】.*$', '', output, flags=re.DOTALL).strip()
                logger.info(f"✓ Strategy 1 matched: 【翻译：】")
            
            # Strategy 2: 翻译：xxx or 翻译:xxx (without brackets)
            if not translation:
                trans_match = re.search(r'翻译[：:]\s*([^\n]{1,50})', output)
                if trans_match:
                    translation = trans_match.group(1).strip()
                    description = re.sub(r'\*\*第二部分.*$', '', output, flags=re.DOTALL).strip()
                    logger.info(f"✓ Strategy 2 matched: 翻译：")
            
            # Strategy 3: Look for "translation:" pattern
            if not translation:
                trans_match = re.search(r'translation[：:]\s*([^\n]{1,50})', output, re.IGNORECASE)
                if trans_match:
                    translation = trans_match.group(1).strip()
                    description = output.split('translation')[0].strip()
                    logger.info(f"✓ Strategy 3 matched: translation:")
            
            # Clean up
            if translation:
                # Remove markdown formatting from description
                description = re.sub(r'\*\*第一部分.*?[:：]\*\*\s*', '', description)
                description = re.sub(r'第一部分.*?[:：]\s*', '', description)
                description = re.sub(r'\*\*第二部分.*$', '', description, flags=re.DOTALL)
                description = re.sub(r'第二部分.*$', '', description, flags=re.DOTALL)
                description = re.sub(r'\*\*.*?\*\*\s*', '', description)
                description = description.strip()
                
                # Clean translation
                translation = re.sub(r'\s*\(.*?\)\s*', '', translation)
                translation = re.sub(r'意思是.*', '', translation)
                translation = translation.strip()
                
                logger.info(f"Final Translation: {translation}")
                logger.info(f"Final Description: {description[:80]}...")
            else:
                translation = "没听清楚"
                description = output
                logger.warning("❌ All strategies failed, using fallback")
            
            # Combine for mobile display
            combined_output = f"🔊 声音描述：\n{description}\n\n💬 {pet_cn}想说：\n{translation}"
            
            return {
                "success": True,
                "is_silent": False,
                "translation": combined_output,
                "data": combined_output,
                "description": description,
                "translation_only": translation,
                "audio_duration": features['duration'],
                "raw_output": output
            }
            
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
            return {
                "success": False, 
                "translation": f"分析失败：{str(e)}",
                "data": f"分析失败：{str(e)}"
            }

analyzer = None
PET_TYPE_MAP = {"猫": "cat", "狗": "dog", "鸟": "bird", "兔子": "rabbit", "仓鼠": "hamster"}

@asynccontextmanager
async def lifespan(app: FastAPI):
    global analyzer
    print("\nStarting...")
    try:
        analyzer = PetAudioAnalyzer()
    except Exception as e:
        print(f"Failed: {e}")
    yield

app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/")
def root():
    return {"status": "ok", "service": "Pet Audio Translator", "version": "6.2-robust"}

@app.post("/translate_audio")
async def handle_translate(file: UploadFile = File(...), pet_type: str = Form("cat"), mode: str = Form("translation")):
    if not analyzer:
        return JSONResponse(status_code=503, content={
            "success": False,
            "translation": "服务启动中，请稍候",
            "data": "服务启动中，请稍候"
        })

    target_pet_type = PET_TYPE_MAP.get(pet_type, pet_type)
    logger.info(f"Request: {pet_type} -> {target_pet_type}")
    
    tmp_path = f"temp_{file.filename}"
    try:
        with open(tmp_path, "wb") as f:
            f.write(await file.read())
        
        result = analyzer.translate(tmp_path, target_pet_type, mode)
        return JSONResponse(content=result, media_type="application/json; charset=utf-8")
    except Exception as e:
        logger.error(f"Error: {e}")
        return JSONResponse(status_code=500, content={
            "success": False,
            "translation": f"处理失败：{str(e)}",
            "data": f"处理失败：{str(e)}"
        })
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

@app.get("/health")
def health():
    return {
        "status": "healthy" if analyzer else "loading",
        "model_loaded": analyzer is not None,
        "device": "cuda" if torch.cuda.is_available() else "cpu"
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001, log_level="info")