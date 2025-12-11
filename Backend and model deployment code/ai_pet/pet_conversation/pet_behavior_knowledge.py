"""
宠物行为学知识库 - 用于人类语言到宠物行为的转换
"""

class PetBehaviorKnowledge:
    def __init__(self):
        self.dog_behaviors = {
            "打招呼": {
                "vocalization": "短促欢快的汪汪声，频率较高",
                "body_language": "摇尾巴，身体前倾，耳朵竖起",
                "context": "见到主人或熟悉的人"
            },
            "请求食物": {
                "vocalization": "低沉的呜咽声配合短促吠叫",
                "body_language": "坐下盯着主人，偶尔舔嘴唇",
                "context": "饭点或看到食物时"
            },
            "想出去玩": {
                "vocalization": "连续且有节奏的吠叫",
                "body_language": "在门口踱步，叼着牵引绳",
                "context": "精力充沛想要散步"
            },
            "表达爱意": {
                "vocalization": "轻柔的哼唧声或低频呜咽",
                "body_language": "靠近主人，舔脸或手",
                "context": "亲密互动时刻"
            },
            "警戒": {
                "vocalization": "低沉持续的咆哮声",
                "body_language": "身体僵硬，毛发竖起",
                "context": "感知到威胁"
            }
        }
        
        self.cat_behaviors = {
            "打招呼": {
                "vocalization": "短促的喵声，音调上扬",
                "body_language": "尾巴竖直，尾尖微微弯曲",
                "context": "主人回家或走近时"
            },
            "请求食物": {
                "vocalization": "持续拉长的喵～～声",
                "body_language": "在食盆附近徘徊，看向主人",
                "context": "饿了或闻到食物香味"
            },
            "求抚摸": {
                "vocalization": "温柔的咕噜声（purr）",
                "body_language": "蹭腿，头部顶人",
                "context": "寻求亲密接触"
            },
            "表达不满": {
                "vocalization": "低沉的嘶嘶声或短促喵声",
                "body_language": "耳朵向后，尾巴快速甩动",
                "context": "被打扰或不喜欢某事"
            },
            "玩耍邀请": {
                "vocalization": "短促连续的chirp声",
                "body_language": "突然蹦跳，匍匐姿态",
                "context": "精力旺盛想互动"
            }
        }
    
    def translate_human_to_pet(self, species: str, human_message: str, qwen_audio_understanding: str):
        """
        结合人类语义和Qwen2-Audio理解，转换为宠物行为表达
        
        Args:
            species: 宠物种类 (dog/cat)
            human_message: 人类原始话语
            qwen_audio_understanding: Qwen2-Audio对语音的理解
        """
        behavior_db = self.dog_behaviors if species.lower() == 'dog' else self.cat_behaviors
        
        # 关键词匹配逻辑
        keyword_map = {
            "你好|嗨|hi|hello": "打招呼",
            "吃|饭|食物|零食": "请求食物",
            "出去|玩|散步|遛": "想出去玩",
            "爱你|喜欢|乖": "表达爱意",
            "警惕|小心|注意": "警戒"
        }
        
        matched_behavior = None
        for keywords, behavior in keyword_map.items():
            if any(kw in human_message or kw in qwen_audio_understanding for kw in keywords.split('|')):
                matched_behavior = behavior
                break
        
        if matched_behavior and matched_behavior in behavior_db:
            return behavior_db[matched_behavior]
        else:
            # 默认返回打招呼行为
            return behavior_db["打招呼"]


# 宠物行为到人类语言的映射（用于宠物→人翻译）
PET_TO_HUMAN_CONTEXT = {
    "dog": {
        "short_bark": "我在跟你打招呼！",
        "whining": "我需要一些关注，也许是想出去或者饿了",
        "growling": "我感到不安或警惕，请注意周围环境",
        "howling": "我感到孤独或者在呼唤同伴",
        "panting": "我有点热/累了，需要水或休息"
    },
    "cat": {
        "short_meow": "嘿，注意到我了！",
        "long_meow": "我需要食物或想出去",
        "purring": "我很满足，感觉很放松",
        "hissing": "别靠近，我现在不高兴",
        "chattering": "我看到猎物了！（窗外的鸟）"
    }
}