import requests
import os

# 使用一张小图片测试（改成你的实际路径）
image_path = r"C:\Users\dell\Desktop\ai_pet\ai_pet\test.jpg"

if not os.path.exists(image_path):
    print(f"❌ 图片不存在，请修改路径")
    # 列出当前目录的文件帮助你找图片
    print("\n当前目录的文件：")
    for f in os.listdir('.'):
        if f.endswith(('.jpg', '.png', '.jpeg')):
            print(f"  📷 {f}")
    exit()

print(f"📸 正在测试本地上传: {os.path.basename(image_path)}")
print(f"📏 文件大小: {os.path.getsize(image_path) / 1024:.1f} KB")

try:
    with open(image_path, 'rb') as f:
        print("⏳ 发送请求中...")
        response = requests.post(
            'http://localhost:8000/analyze',
            files={'file': ('test.jpg', f, 'image/jpeg')},
            data={'mode': 'general'},
            timeout=120  # 120秒超时
        )
    
    print(f"✅ 状态码: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        if result.get('success'):
            print(f"\n🎉 分析成功！")
            print(f"📝 结果: {result['data'][:200]}...")  # 只显示前200字符
        else:
            print(f"❌ 分析失败: {result.get('error')}")
    else:
        print(f"❌ HTTP错误: {response.text}")
    
except requests.exceptions.Timeout:
    print("⏱️ 请求超时（超过120秒）")
except requests.exceptions.ConnectionError:
    print("❌ 连接失败，请确认 server_7b.py 正在运行")
except Exception as e:
    print(f"❌ 错误: {e}")