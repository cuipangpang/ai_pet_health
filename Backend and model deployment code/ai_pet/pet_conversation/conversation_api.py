from fastapi import FastAPI, File, UploadFile, Form
from fastapi.responses import JSONResponse, FileResponse
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline
import librosa
import soundfile as sf
import numpy as np
from pathlib import Path
import tempfile
import os
from pet_behavior_knowledge import PetBehaviorKnowledge, PET_TO_HUMAN_CONTEXT

app = FastAPI(title="Pet Conversation API", version="2.0")

# 全局模型加载
DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"
TORCH_DTYPE = torch.float16 if torch.cuda.is_available() else torch.float32

# 1. Whisper模型 (用于人类语音识别)
whisper_model_id = "openai/whisper-large-v3"
whisper_model = AutoModelForSpeechSeq2Seq.from_pretrained(
    whisper_model_id, 
    torch_dtype=TORCH_DTYPE,
    low_cpu_mem_usage=True,
    use_safetensors=True
)
whisper_model.to(DEVICE)

whisper_processor = AutoProcessor.from_pretrained(whisper_model_id)

whisper_pipe = pipeline(
    "automatic-speech-recognition",
    model=whisper_model,
    tokenizer=whisper_processor.tokenizer,
    feature_extractor=whisper_processor.feature_extractor,
    torch_dtype=TORCH_DTYPE,
    device=DEVICE,
)

# 2. Qwen2-Audio模型 (用于语义理解和宠物声音翻译)
from transformers import Qwen2AudioForConditionalGeneration, AutoProcessor as Qwen2Processor

qwen_model_id = "Qwen/Qwen2-Audio-7B-Instruct"
qwen_model = Qwen2AudioForConditionalGeneration.from_pretrained(
    qwen_model_id,
    torch_dtype=TORCH_DTYPE,
    device_map="auto"
)
qwen_processor = Qwen2Processor.from_pretrained(qwen_model_id)

# 3. 行为学知识库
pet_knowledge = PetBehaviorKnowledge()


@app.post("/human_to_pet")
async def human_to_pet_translation(
    audio: UploadFile = File(...),
    pet_species: str = Form(...),  # dog/cat
    pet_name: str = Form(default="宝贝")
):
    """
    人类→宠物翻译流程：
    1. Whisper识别人类语音文字
    2. Qwen2-Audio理解语音情感和语义
    3. 结合行为学知识库转换为宠物行为描述
    4. 返回文字描述（未来可扩展为音频合成）
    """
    try:
        # 保存上传的音频
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_file:
            content = await audio.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        # Step 1: Whisper语音识别
        result = whisper_pipe(tmp_path, generate_kwargs={"language": "chinese"})
        human_text = result["text"]
        
        # Step 2: Qwen2-Audio语义理解
        conversation = [
            {
                "role": "system",
                "content": "你是一个专业的宠物行为分析师，需要理解人类话语的情感和意图。"
            },
            {
                "role": "user",
                "content": [
                    {"type": "audio", "audio_url": tmp_path},
                    {"type": "text", "text": f"分析这段话的情感和对宠物的意图，话语内容是：{human_text}"}
                ]
            }
        ]
        
        text_input = qwen_processor.apply_chat_template(
            conversation, 
            add_generation_prompt=True, 
            tokenize=False
        )
        
        audios = []
        for message in conversation:
            if isinstance(message["content"], list):
                for ele in message["content"]:
                    if ele["type"] == "audio":
                        audios.append(librosa.load(ele['audio_url'], sr=qwen_processor.feature_extractor.sampling_rate)[0])
        
        inputs = qwen_processor(
            text=text_input, 
            audios=audios, 
            return_tensors="pt", 
            padding=True
        )
        inputs = inputs.to(DEVICE)
        
        with torch.no_grad():
            generate_ids = qwen_model.generate(**inputs, max_length=256)
        
        generate_ids = generate_ids[:, inputs.input_ids.size(1):]
        qwen_understanding = qwen_processor.batch_decode(
            generate_ids, 
            skip_special_tokens=True, 
            clean_up_tokenization_spaces=False
        )[0]
        
        # Step 3: 行为学转换
        pet_behavior = pet_knowledge.translate_human_to_pet(
            species=pet_species,
            human_message=human_text,
            qwen_audio_understanding=qwen_understanding
        )
        
        # 清理临时文件
        os.unlink(tmp_path)
        
        return JSONResponse({
            "status": "success",
            "human_speech": human_text,
            "ai_understanding": qwen_understanding,
            "pet_response": {
                "species": pet_species,
                "name": pet_name,
                "behavior": pet_behavior,
                "translation": f"{pet_name}会{pet_behavior['vocalization']}，同时{pet_behavior['body_language']}"
            }
        })
        
    except Exception as e:
        return JSONResponse({"status": "error", "message": str(e)}, status_code=500)


@app.post("/pet_to_human")
async def pet_to_human_translation(
    audio: UploadFile = File(...),
    pet_species: str = Form(...),
    pet_name: str = Form(default="宝贝")
):
    """
    宠物→人类翻译流程：
    1. Qwen2-Audio直接分析宠物声音
    2. 结合上下文知识库给出翻译
    3. 返回人类可理解的文字
    """
    try:
        # 保存上传的音频
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_file:
            content = await audio.read()
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        # Qwen2-Audio分析宠物声音
        species_name = "狗" if pet_species.lower() == "dog" else "猫"
        
        conversation = [
            {
                "role": "system",
                "content": f"你是一个{species_name}语言专家，能够理解{species_name}的叫声并翻译成人类语言。请直接、简洁地说明{species_name}想表达什么。"
            },
            {
                "role": "user",
                "content": [
                    {"type": "audio", "audio_url": tmp_path},
                    {"type": "text", "text": f"这只{species_name}在说什么？它想表达什么意思？请用第一人称简短回答。"}
                ]
            }
        ]
        
        text_input = qwen_processor.apply_chat_template(
            conversation, 
            add_generation_prompt=True, 
            tokenize=False
        )
        
        audios = []
        for message in conversation:
            if isinstance(message["content"], list):
                for ele in message["content"]:
                    if ele["type"] == "audio":
                        audios.append(librosa.load(ele['audio_url'], sr=qwen_processor.feature_extractor.sampling_rate)[0])
        
        inputs = qwen_processor(
            text=text_input, 
            audios=audios, 
            return_tensors="pt", 
            padding=True
        )
        inputs = inputs.to(DEVICE)
        
        with torch.no_grad():
            generate_ids = qwen_model.generate(**inputs, max_length=256)
        
        generate_ids = generate_ids[:, inputs.input_ids.size(1):]
        pet_message = qwen_processor.batch_decode(
            generate_ids, 
            skip_special_tokens=True, 
            clean_up_tokenization_spaces=False
        )[0]
        
        # 清理临时文件
        os.unlink(tmp_path)
        
        return JSONResponse({
            "status": "success",
            "pet_name": pet_name,
            "species": pet_species,
            "translation": pet_message,
            "formatted_message": f"「{pet_name}说」：{pet_message}"
        })
        
    except Exception as e:
        return JSONResponse({"status": "error", "message": str(e)}, status_code=500)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "Pet Conversation API"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)