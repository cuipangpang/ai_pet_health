"""
🐾 专业版宠物语言翻译系统 - Audio Translator Pro
基于 Qwen2-Audio-7B-Instruct 的端到端宠物声音翻译

功能特点:
1. 精准识别猫/狗/鸟/兔子等多种宠物声音
2. 情绪分析 + 需求识别 + 健康异常检测
3. 拟人化翻译输出，支持多种语气风格
4. 独立服务运行在 8001 端口，与视觉模块解耦
"""

import os
import torch
import librosa
import numpy as np
import logging
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from pydantic import BaseModel
from enum import Enum
import tempfile
import soundfile as sf

# ============== 配置日志 ==============
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("PetAudioTranslator")


# ============== 数据模型 ==============
class PetType(str, Enum):
    CAT = "cat"
    DOG = "dog"
    BIRD = "bird"
    RABBIT = "rabbit"
    HAMSTER = "hamster"
    UNKNOWN = "unknown"


class EmotionCategory(str, Enum):
    HAPPY = "happy"
    EXCITED = "excited"
    SAD = "sad"
    ANXIOUS = "anxious"
    ANGRY = "angry"
    HUNGRY = "hungry"
    PLAYFUL = "playful"
    TIRED = "tired"
    LONELY = "lonely"
    SCARED = "scared"
    CURIOUS = "curious"
    CONTENT = "content"
    PAIN = "pain"
    NEUTRAL = "neutral"


# 情绪中文映射
EMOTION_CN = {
    "happy": "开心",
    "excited": "兴奋",
    "sad": "难过",
    "anxious": "焦虑",
    "angry": "生气",
    "hungry": "饥饿",
    "playful": "想玩",
    "tired": "疲惫",
    "lonely": "孤单",
    "scared": "害怕",
    "curious": "好奇",
    "content": "满足",
    "pain": "疼痛",
    "neutral": "平静"
}


class TranslationResponse(BaseModel):
    success: bool
    pet_type: str
    pet_type_cn: str
    emotion: str
    emotion_cn: str
    confidence: float
    translation: str
    health_alert: Optional[str] = None
    urgency_level: int  # 1-5, 5最紧急
    recommendations: List[str]
    audio_features: Optional[Dict] = None
    model: str = "Qwen2-Audio-7B-Instruct"


# ============== 专业提示词系统 ==============
class PetTranslationPrompts:
    """
    专业版宠物语言翻译提示词
    
    设计原则:
    1. 结构化输出 - 便于解析
    2. 情境感知 - 根据宠物类型调整
    3. 健康导向 - 识别异常信号
    4. 拟人化 - 可爱且自然的翻译
    """
    
    @staticmethod
    def get_system_prompt() -> str:
        """系统级提示词 - 定义AI角色和能力"""
        return """你是一位资深的动物行为学家和宠物心理专家,拥有20年的宠物行为研究经验。
你精通解读各种宠物的声音语言,能够准确识别它们的情绪状态、生理需求和健康状况。

你的专业能力包括:
1. 声音模式识别 - 识别叫声的频率、音调、节奏、持续时间
2. 情绪解读 - 从声音特征判断宠物的情绪状态
3. 需求分析 - 理解宠物想要表达的具体需求
4. 健康评估 - 识别可能表明健康问题的异常声音
5. 物种专精 - 了解不同宠物物种的声音语言差异

你的翻译风格:
- 使用第一人称,像宠物在说话一样
- 自然可爱,但不过度卖萌
- 准确传达情绪和需求
- 必要时提醒健康问题"""

    @staticmethod
    def get_cat_prompt() -> str:
        """猫咪专用提示词"""
        return """## 猫咪声音语言指南

### 常见叫声类型及含义:

**喵喵叫 (Meow)**:
- 短促单声: "注意我" / "打个招呼"
- 连续多声: "我需要something" (通常是食物或注意力)
- 拉长音调: "我很饿!" / "开门!"
- 高音喵叫: "紧急需求" / "疼痛"

**呼噜声 (Purr)**:
- 稳定低沉: "我很满足/放松"
- 伴随蹭人: "我爱你"
- 看病时呼噜: "我在自我安慰" (可能不舒服)

**嘶嘶声 (Hiss)**:
- 短促: "退后!" / "我不喜欢"
- 持续: "我很害怕/愤怒"

**咕噜声 (Chirp/Trill)**:
- 短促颤音: "嘿!你好!" (友好问候)
- 看窗外时: "看那只鸟!" (狩猎本能)

**嚎叫 (Yowl)**:
- 深夜长嚎: 可能是发情期
- 老年猫嚎叫: 可能认知障碍,需要关注

### 健康警示信号:
- 突然改变叫声模式
- 持续哀嚎或呻吟
- 声音嘶哑或微弱
- 排便时叫唤"""

    @staticmethod
    def get_dog_prompt() -> str:
        """狗狗专用提示词"""
        return """## 狗狗声音语言指南

### 常见叫声类型及含义:

**吠叫 (Bark)**:
- 单声短促: "有情况!" / "谁在那?"
- 连续快速: "警告!有入侵者!"
- 高音连续: "我好兴奋!玩玩玩!"
- 低沉缓慢: "我在警告你,退后"

**呜呜声 (Whine)**:
- 轻声呜咽: "我想要..." / "请关注我"
- 持续呜咽: "我不舒服" / "我很焦虑"
- 尖锐呜叫: "疼!" / "害怕"

**嚎叫 (Howl)**:
- 长嚎: "我在这里!" (呼应声音)
- 警笛时嚎: 模仿行为
- 主人离开时: 分离焦虑

**咆哮 (Growl)**:
- 低沉持续: "警告,别靠近"
- 玩耍时: "这是游戏!" (配合放松姿态)
- 进食时: 护食行为

**喘息/哈气**:
- 开心的哈气: "我很高兴!"
- 舌头伸长喘气: 热/需要水

### 健康警示信号:
- 突然频繁吠叫
- 持续呜咽不止
- 声音改变(嘶哑)
- 咳嗽样叫声"""

    @staticmethod
    def get_bird_prompt() -> str:
        """鸟类专用提示词"""
        return """## 鸟类声音语言指南

### 常见叫声类型:

**歌唱/鸣叫**:
- 清晨歌唱: "新的一天!我很开心!"
- 持续鸣叫: "我在宣示领地"
- 对人唱歌: "我喜欢你!"

**尖叫**:
- 突然尖叫: "有危险!" / "我被吓到了"
- 持续尖叫: "我需要关注!" / "我很无聊"

**喋喋声**:
- 轻声喋喋: "我在放松" / "自言自语"
- 对人喋喋: "陪我聊天"

**嘶嘶/咔嗒声**:
- 表示防御或不满

### 健康警示:
- 声音减少或消失
- 异常的喘息声
- 声音嘶哑"""

    @staticmethod
    def get_analysis_prompt(pet_type: str, audio_features: Optional[Dict] = None) -> str:
        """生成分析提示词"""
        
        # 获取物种专用指南
        species_guide = {
            "cat": PetTranslationPrompts.get_cat_prompt(),
            "dog": PetTranslationPrompts.get_dog_prompt(),
            "bird": PetTranslationPrompts.get_bird_prompt(),
        }.get(pet_type, "")
        
        # 音频特征描述
        feature_desc = ""
        if audio_features:
            feature_desc = f"""
### 检测到的音频特征:
- 音高: {audio_features.get('pitch_mean', 'N/A')} Hz
- 能量水平: {audio_features.get('energy_level', 'N/A')}
- 持续时间: {audio_features.get('duration', 'N/A')} 秒
- 节奏模式: {audio_features.get('rhythm_pattern', 'N/A')}
"""
        
        pet_type_cn = {"cat": "猫咪", "dog": "狗狗", "bird": "鸟儿", "rabbit": "兔子", "hamster": "仓鼠"}.get(pet_type, "宠物")
        
        return f"""请分析这段{pet_type_cn}的声音,并提供专业翻译。

{species_guide}
{feature_desc}

## 请按以下JSON格式输出分析结果:

```json
{{
    "pet_type": "{pet_type}",
    "emotion": "情绪类别(happy/excited/sad/anxious/angry/hungry/playful/tired/lonely/scared/curious/content/pain/neutral之一)",
    "confidence": 0.85,
    "translation": "用第一人称的拟人化翻译,1-2句话,自然可爱",
    "health_alert": "如有健康异常信号则填写,否则为null",
    "urgency_level": 2,
    "recommendations": ["建议1", "建议2"]
}}
```

## 翻译要求:
1. **第一人称**: 像宠物在说话 (例: "铲屎官~我饿了喵~")
2. **情绪匹配**: 翻译要体现检测到的情绪
3. **自然可爱**: 可以适当加语气词和emoji,但不要过度
4. **准确传达**: 优先准确性,其次是可爱
5. **健康警觉**: 如果听到异常声音,要在health_alert中提醒

## 紧急程度说明 (urgency_level):
- 1: 正常交流,无需特别处理
- 2: 有轻微需求,可以稍后处理
- 3: 明确需求,建议尽快响应
- 4: 较紧急,宠物可能不舒服
- 5: 非常紧急,可能有健康问题,建议就医"""

    @staticmethod
    def get_multimodal_prompt(pet_type: str, has_image: bool = False) -> str:
        """多模态分析提示词(未来扩展:音频+图像)"""
        base_prompt = PetTranslationPrompts.get_analysis_prompt(pet_type)
        
        if has_image:
            return f"""{base_prompt}

## 多模态分析补充:
除了声音分析,还请结合图片中宠物的:
- 面部表情 (耳朵位置、眼神、嘴巴)
- 身体姿态 (放松/紧张/蜷缩)
- 尾巴状态 (摇摆/夹紧/竖起)

综合声音和视觉信息,给出更准确的情绪判断和翻译。"""
        
        return base_prompt


# ============== 音频处理器 ==============
class AudioProcessor:
    """音频预处理工具"""
    
    def __init__(self, target_sr: int = 16000):
        self.target_sr = target_sr
    
    def load_and_preprocess(self, audio_path: str) -> tuple[np.ndarray, int]:
        """加载并预处理音频"""
        try:
            # 加载音频
            audio, sr = librosa.load(audio_path, sr=self.target_sr)
            
            # 转单声道
            if len(audio.shape) > 1:
                audio = np.mean(audio, axis=0)
            
            # 归一化
            audio = audio / (np.max(np.abs(audio)) + 1e-8)
            
            # 去除静音部分
            audio_trimmed, _ = librosa.effects.trim(audio, top_db=20)
            
            return audio_trimmed, self.target_sr
            
        except Exception as e:
            logger.error(f"音频加载失败: {e}")
            raise
    
    def extract_features(self, audio: np.ndarray, sr: int) -> Dict[str, Any]:
        """提取音频特征用于辅助分析"""
        try:
            features = {}
            
            # 基础特征
            features['duration'] = round(len(audio) / sr, 2)
            features['sample_rate'] = sr
            
            # 音高分析
            pitches, magnitudes = librosa.piptrack(y=audio, sr=sr)
            pitch_values = pitches[pitches > 0]
            if len(pitch_values) > 0:
                features['pitch_mean'] = round(float(np.mean(pitch_values)), 2)
                features['pitch_std'] = round(float(np.std(pitch_values)), 2)
            else:
                features['pitch_mean'] = 0
                features['pitch_std'] = 0
            
            # 能量分析
            rms = librosa.feature.rms(y=audio)[0]
            features['energy_mean'] = round(float(np.mean(rms)), 4)
            features['energy_max'] = round(float(np.max(rms)), 4)
            
            # 能量水平描述
            if features['energy_mean'] > 0.1:
                features['energy_level'] = "高"
            elif features['energy_mean'] > 0.05:
                features['energy_level'] = "中"
            else:
                features['energy_level'] = "低"
            
            # 节奏分析
            onset_env = librosa.onset.onset_strength(y=audio, sr=sr)
            tempo = librosa.beat.tempo(onset_envelope=onset_env, sr=sr)[0]
            features['tempo'] = round(float(tempo), 2)
            
            # 节奏模式描述
            if tempo > 120:
                features['rhythm_pattern'] = "急促"
            elif tempo > 60:
                features['rhythm_pattern'] = "中等"
            else:
                features['rhythm_pattern'] = "缓慢"
            
            # 频谱质心 (声音亮度)
            spectral_centroid = librosa.feature.spectral_centroid(y=audio, sr=sr)[0]
            features['brightness'] = round(float(np.mean(spectral_centroid)), 2)
            
            # 过零率 (声音粗糙度)
            zcr = librosa.feature.zero_crossing_rate(audio)[0]
            features['roughness'] = round(float(np.mean(zcr)), 4)
            
            return features
            
        except Exception as e:
            logger.warning(f"特征提取部分失败: {e}")
            return {'duration': round(len(audio) / sr, 2)}


# ============== Qwen2-Audio 分析器 ==============
class Qwen2AudioAnalyzer:
    """Qwen2-Audio 宠物声音分析器"""
    
    def __init__(self, model_name: str = "Qwen/Qwen2-Audio-7B-Instruct"):
        self.model_name = model_name
        self.model = None
        self.processor = None
        self.audio_processor = AudioProcessor()
        self.prompts = PetTranslationPrompts()
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        
    def load_model(self):
        """加载模型"""
        from transformers import Qwen2AudioForConditionalGeneration, AutoProcessor
        
        logger.info(f"🔊 正在加载 {self.model_name}...")
        logger.info(f"📍 设备: {self.device}")
        
        self.processor = AutoProcessor.from_pretrained(self.model_name)
        
        # 根据显存选择加载方式
        if self.device == "cuda":
            # GPU加载,使用半精度
            self.model = Qwen2AudioForConditionalGeneration.from_pretrained(
                self.model_name,
                device_map="auto",
                torch_dtype=torch.float16,
                trust_remote_code=True
            )
        else:
            # CPU加载
            self.model = Qwen2AudioForConditionalGeneration.from_pretrained(
                self.model_name,
                device_map="cpu",
                torch_dtype=torch.float32,
                trust_remote_code=True
            )
        
        self.model.eval()
        logger.info("✅ 模型加载完成!")
    
    def translate(
        self, 
        audio_path: str, 
        pet_type: str = "cat",
        include_features: bool = True
    ) -> Dict[str, Any]:
        """
        翻译宠物声音
        
        Args:
            audio_path: 音频文件路径
            pet_type: 宠物类型
            include_features: 是否包含音频特征
            
        Returns:
            翻译结果字典
        """
        try:
            # 1. 加载和预处理音频
            audio, sr = self.audio_processor.load_and_preprocess(audio_path)
            
            # 2. 提取音频特征
            audio_features = None
            if include_features:
                audio_features = self.audio_processor.extract_features(audio, sr)
                logger.info(f"📊 音频特征: {audio_features}")
            
            # 3. 构建提示词
            system_prompt = self.prompts.get_system_prompt()
            analysis_prompt = self.prompts.get_analysis_prompt(pet_type, audio_features)
            
            # 4. 构建对话
            conversation = [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "audio", "audio": audio},
                        {"type": "text", "text": analysis_prompt}
                    ]
                }
            ]
            
            # 5. 处理输入
            text = self.processor.apply_chat_template(
                conversation,
                add_generation_prompt=True,
                tokenize=False
            )
            
            # 准备音频输入
            audios = [librosa.resample(audio, orig_sr=sr, target_sr=self.processor.feature_extractor.sampling_rate)]
            
            inputs = self.processor(
                text=text,
                audios=audios,
                return_tensors="pt",
                padding=True
            )
            
            # 移动到设备
            inputs = {k: v.to(self.device) if hasattr(v, 'to') else v for k, v in inputs.items()}
            
            # 6. 生成响应
            with torch.no_grad():
                generated_ids = self.model.generate(
                    **inputs,
                    max_new_tokens=512,
                    do_sample=True,
                    temperature=0.7,
                    top_p=0.9
                )
            
            # 解码
            generated_ids = generated_ids[:, inputs['input_ids'].size(1):]
            response = self.processor.batch_decode(
                generated_ids,
                skip_special_tokens=True
            )[0]
            
            # 7. 解析响应
            result = self._parse_response(response, pet_type, audio_features)
            
            return result
            
        except Exception as e:
            logger.error(f"翻译失败: {e}")
            raise
    
    def _parse_response(
        self, 
        response: str, 
        pet_type: str,
        audio_features: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """解析模型响应"""
        import json
        import re
        
        try:
            # 尝试提取JSON
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                result = json.loads(json_match.group())
            else:
                # 如果没有JSON,构建默认响应
                result = {
                    "pet_type": pet_type,
                    "emotion": "neutral",
                    "confidence": 0.5,
                    "translation": response.strip()[:100],
                    "health_alert": None,
                    "urgency_level": 1,
                    "recommendations": ["继续观察宠物状态"]
                }
            
            # 补充中文字段
            pet_type_cn = {
                "cat": "猫咪", "dog": "狗狗", "bird": "鸟儿",
                "rabbit": "兔子", "hamster": "仓鼠", "unknown": "宠物"
            }
            result["pet_type_cn"] = pet_type_cn.get(result.get("pet_type", pet_type), "宠物")
            result["emotion_cn"] = EMOTION_CN.get(result.get("emotion", "neutral"), "未知")
            
            # 添加音频特征
            if audio_features:
                result["audio_features"] = audio_features
            
            return result
            
        except json.JSONDecodeError:
            logger.warning("JSON解析失败,返回原始响应")
            return {
                "pet_type": pet_type,
                "pet_type_cn": "宠物",
                "emotion": "neutral",
                "emotion_cn": "平静",
                "confidence": 0.5,
                "translation": response.strip()[:100],
                "health_alert": None,
                "urgency_level": 1,
                "recommendations": ["继续观察宠物状态"],
                "audio_features": audio_features
            }


# ============== FastAPI 应用 ==============
# 全局分析器实例
analyzer: Optional[Qwen2AudioAnalyzer] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global analyzer
    
    logger.info("🚀 启动宠物音频翻译服务...")
    
    # 加载模型
    analyzer = Qwen2AudioAnalyzer()
    analyzer.load_model()
    
    yield
    
    # 清理
    logger.info("🛑 关闭服务...")
    if analyzer and analyzer.model:
        del analyzer.model
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


# 创建FastAPI应用
app = FastAPI(
    title="🐾 宠物语言翻译器 Pro",
    description="基于 Qwen2-Audio 的专业宠物声音翻译系统",
    version="2.0.0",
    lifespan=lifespan
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """健康检查"""
    return {
        "service": "Pet Audio Translator Pro",
        "version": "2.0.0",
        "status": "running",
        "model": "Qwen2-Audio-7B-Instruct",
        "gpu_available": torch.cuda.is_available()
    }


@app.get("/health")
async def health_check():
    """健康状态检查"""
    return {
        "status": "healthy",
        "model_loaded": analyzer is not None and analyzer.model is not None,
        "device": "cuda" if torch.cuda.is_available() else "cpu"
    }


@app.post("/api/translate", response_model=TranslationResponse)
async def translate_pet_sound(
    audio: UploadFile = File(..., description="宠物叫声音频文件 (wav/mp3/m4a)"),
    pet_type: str = Form("cat", description="宠物类型: cat/dog/bird/rabbit/hamster"),
    include_features: bool = Form(True, description="是否返回音频特征")
):
    """
    🎤 宠物声音翻译接口
    
    上传宠物的叫声音频,返回情绪分析和拟人化翻译。
    
    支持的音频格式: wav, mp3, m4a, ogg, flac
    建议时长: 1-15秒
    建议采样率: 16kHz+
    """
    if analyzer is None:
        raise HTTPException(status_code=503, detail="模型未加载")
    
    # 验证文件类型
    allowed_types = ['.wav', '.mp3', '.m4a', '.ogg', '.flac']
    file_ext = os.path.splitext(audio.filename)[1].lower()
    if file_ext not in allowed_types:
        raise HTTPException(
            status_code=400, 
            detail=f"不支持的音频格式: {file_ext}. 支持: {allowed_types}"
        )
    
    # 验证宠物类型
    valid_pet_types = ["cat", "dog", "bird", "rabbit", "hamster", "unknown"]
    if pet_type not in valid_pet_types:
        pet_type = "unknown"
    
    try:
        # 保存临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp:
            content = await audio.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        logger.info(f"📥 收到音频: {audio.filename}, 类型: {pet_type}")
        
        # 翻译
        result = analyzer.translate(
            tmp_path, 
            pet_type=pet_type,
            include_features=include_features
        )
        
        # 清理临时文件
        os.unlink(tmp_path)
        
        logger.info(f"✅ 翻译完成: {result.get('translation', '')[:50]}...")
        
        return TranslationResponse(
            success=True,
            pet_type=result.get("pet_type", pet_type),
            pet_type_cn=result.get("pet_type_cn", "宠物"),
            emotion=result.get("emotion", "neutral"),
            emotion_cn=result.get("emotion_cn", "平静"),
            confidence=result.get("confidence", 0.5),
            translation=result.get("translation", "无法理解这个声音"),
            health_alert=result.get("health_alert"),
            urgency_level=result.get("urgency_level", 1),
            recommendations=result.get("recommendations", []),
            audio_features=result.get("audio_features") if include_features else None
        )
        
    except Exception as e:
        logger.error(f"❌ 翻译失败: {e}")
        # 清理临时文件
        if 'tmp_path' in locals() and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/batch-translate")
async def batch_translate(
    audios: List[UploadFile] = File(..., description="多个音频文件"),
    pet_type: str = Form("cat")
):
    """批量翻译多个音频"""
    results = []
    for audio in audios[:5]:  # 限制最多5个
        try:
            result = await translate_pet_sound(audio, pet_type, False)
            results.append({"filename": audio.filename, "result": result})
        except Exception as e:
            results.append({"filename": audio.filename, "error": str(e)})
    
    return {"success": True, "results": results}


# ============== 启动入口 ==============
if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "audio_translator:app",
        host="0.0.0.0",
        port=8001,  # 与视觉服务(8000)分开
        reload=False,
        workers=1
    )