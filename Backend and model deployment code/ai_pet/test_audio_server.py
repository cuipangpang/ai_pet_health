# test_audio_server.py - 测试版音频服务器(不需要 PyTorch)
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse
import uvicorn
import os
import time

app = FastAPI()

@app.get("/")
def read_root():
    return {
        "status": "ok",
        "service": "宠物音频翻译服务(测试版)",
        "port": 8001,
        "endpoints": {
            "/translate_audio": "POST - 音频翻译"
        }
    }

@app.post("/translate_audio")
async def translate_audio(
    file: UploadFile = File(...),
    pet_type: str = Form("猫"),
    mode: str = Form("translation")
):
    print(f"\n🎤 收到音频翻译请求 | 宠物: {pet_type} | 模式: {mode}")
    
    # 保存音频文件
    timestamp = int(time.time())
    file_path = f"test_audio_{timestamp}.mp3"
    
    try:
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        file_size = len(content) / 1024  # KB
        print(f"✅ 音频已保存: {file_path} ({file_size:.2f} KB)")
        
        # 模拟处理延迟
        import asyncio
        await asyncio.sleep(2)  # 模拟 AI 分析
        
        # 模拟翻译结果
        mock_results = {
            "translation": {
                "猫": {
                    "translation": "喵~主人,我饿了,快给我开罐罐!",
                    "emotion": "期待",
                    "urgency": 7,
                    "health_concern": "无明显健康问题",
                    "suggestion": "你的猫咪可能真的饿了,建议检查食盆和水盆,确保有足够的食物和水。"
                },
                "狗": {
                    "translation": "汪汪!主人回来了,太开心了!我想出去玩!",
                    "emotion": "兴奋",
                    "urgency": 5,
                    "health_concern": "声音洪亮,精神状态良好",
                    "suggestion": "狗狗非常兴奋,建议带它出去散步或玩耍,消耗精力。"
                },
                "兔子": {
                    "translation": "我想吃胡萝卜和青菜~",
                    "emotion": "平静",
                    "urgency": 4,
                    "health_concern": "呼吸平稳,无异常",
                    "suggestion": "兔子处于正常状态,可以提供新鲜蔬菜作为零食。"
                },
                "鸟": {
                    "translation": "叽叽喳喳~天气真好,想出去飞!",
                    "emotion": "愉悦",
                    "urgency": 3,
                    "health_concern": "鸣叫清脆,健康状况良好",
                    "suggestion": "鸟儿心情很好,可以让它在安全的环境中飞行锻炼。"
                },
                "仓鼠": {
                    "translation": "吱吱~我的小窝需要更多木屑!",
                    "emotion": "好奇",
                    "urgency": 4,
                    "health_concern": "活动正常,声音健康",
                    "suggestion": "仓鼠在探索环境,建议检查笼子清洁度,添加新鲜垫料。"
                }
            },
            "health": {
                "猫": "呼吸正常,声音健康,情绪稳定。未发现明显的健康问题。建议定期观察饮食和排泄情况。",
                "狗": "声音洪亮有力,呼吸节奏正常,无咳嗽或喘息。整体健康状况良好,建议保持当前的照顾方式。",
                "兔子": "呼吸平稳,无喘息或异常声音。叫声清晰,表明呼吸道健康。建议保持环境清洁,预防呼吸道疾病。",
                "鸟": "鸣叫清脆响亮,无嘶哑或虚弱迹象。呼吸顺畅,无异常喘息。健康状况优秀。",
                "仓鼠": "叫声正常,无呼吸急促或异常。活动力良好,建议继续观察饮食和活动情况。"
            },
            "behavior": {
                "猫": "这是一只开心的猫咪在向你撒娇,可能是饿了或者想要你的陪伴。猫咪用柔和的叫声表达需求,这是健康社交行为的表现。建议检查食盆和水盆,多花时间陪伴它,可以通过玩耍或抚摸来满足它的社交需求。",
                "狗": "狗狗非常兴奋和开心,可能是见到主人或者想要出去玩耍。这种热情的叫声表示狗狗精神状态很好,充满活力。建议带它出去散步或进行互动游戏,这样可以满足它的运动需求,同时增进你们之间的感情。",
                "兔子": "兔子处于放松和舒适的状态,这种轻柔的声音通常表示它感到安全。兔子不常发声,所以当它发出声音时,通常是在表达满足或轻微的好奇。建议继续保持安静舒适的环境,可以提供一些新鲜蔬菜作为奖励。",
                "鸟": "鸟儿心情愉悦,在用歌声表达快乐。这是健康鸟类的正常行为,表明它对环境感到满意。鸟类通过鸣叫来沟通和表达情绪,频繁的鸣叫说明它精神状态良好。可以回应它的叫声,或者播放一些悦耳的音乐来增加互动。",
                "仓鼠": "仓鼠在探索环境或寻找食物,这是正常的觅食和探索行为。仓鼠是夜行性动物,活跃时会发出各种声音。这种行为表明仓鼠好奇心旺盛,健康状况良好。建议在笼子里放置一些藏食玩具,满足它的探索本能。"
            }
        }
        
        # 根据模式返回不同结果
        if mode == "translation":
            pet_result = mock_results["translation"].get(pet_type, mock_results["translation"]["猫"])
            response_data = {
                "success": True,
                "data": f"翻译: {pet_result['translation']}",
                "parsed_data": pet_result,
                "audio_duration": round(file_size / 16, 1),
                "device": "测试模式(模拟AI)"
            }
        elif mode == "health":
            result_text = mock_results["health"].get(pet_type, mock_results["health"]["猫"])
            response_data = {
                "success": True,
                "data": result_text,
                "parsed_data": {
                    "raw_text": result_text
                },
                "audio_duration": round(file_size / 16, 1),
                "device": "测试模式(模拟AI)"
            }
        else:  # behavior
            result_text = mock_results["behavior"].get(pet_type, mock_results["behavior"]["猫"])
            response_data = {
                "success": True,
                "data": result_text,
                "parsed_data": {
                    "raw_text": result_text
                },
                "audio_duration": round(file_size / 16, 1),
                "device": "测试模式(模拟AI)"
            }
        
        print(f"✅ 模拟分析完成: {pet_type} - {mode}")
        print(f"🗑️ 测试文件已保存: {file_path}\n")
        
        return JSONResponse(response_data)
        
    except Exception as e:
        print(f"❌ 处理失败: {e}")
        return JSONResponse({
            "success": False,
            "error": f"处理音频失败: {str(e)}"
        })

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "mode": "test_simulation"
    }

if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║   🎤 宠物音频翻译服务 (测试版)                          ║
    ║   模式: 模拟AI分析                                       ║
    ║   端口: 8001                                            ║
    ║   ⚠️  使用模拟数据,用于功能测试                         ║
    ╚══════════════════════════════════════════════════════════╝
    
    ✅ 可以完整测试:
       - 录音功能
       - 音频上传
       - 结果显示
       - 界面交互
    
    ⚠️  等解决 DLL 问题后再切换到真实 AI 版本
    """)
    
    uvicorn.run(app, host="0.0.0.0", port=8001)