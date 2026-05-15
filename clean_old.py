import os
import json
import shutil

# 你的漫画根目录
ROOT_DIR = r"D:\我的漫画下载器\download"
HISTORY_FILE = os.path.join(ROOT_DIR, 'reading_history.json')
READ_DIR = os.path.join(ROOT_DIR, "已读")

def clean_old_records():
    print("=" * 50)
    print("      🧹 历史已读本子 自动收纳大扫除开始！")
    print("=" * 50)

    if not os.path.exists(HISTORY_FILE):
        print("❌ 没有找到历史记录文件 (reading_history.json)！")
        return
    
    with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
        history = json.load(f)
        
    done_dict = history.get('done', {})
    if not done_dict:
        print("👀 没有找到已读记录，你的列表很干净！")
        return

    os.makedirs(READ_DIR, exist_ok=True)
    move_count = 0
    
    print("🔍 正在全盘扫描，请稍候...\n")
    # 遍历根目录下的所有子目录
    for root, dirs, files in os.walk(ROOT_DIR):
        # 避开已经移入“已读”的文件夹，防止死循环套娃
        if "已读" in dirs:
            dirs.remove("已读") 
            
        for d in dirs:
            # 如果这个文件夹的名字在已读记录里，且标记为 '1'
            if d in done_dict and done_dict[d] == '1':
                src = os.path.join(root, d)
                dst = os.path.join(READ_DIR, d)
                
                # 确保目标位置没有同名文件夹才移动
                if not os.path.exists(dst):
                    try:
                        shutil.move(src, dst)
                        print(f"✅ 成功收纳 -> [{d}]")
                        move_count += 1
                    except Exception as e:
                        print(f"❌ 移动失败 [{d}]: {e}")
                        
    print("\n" + "=" * 50)
    print(f"🎉 大扫除完美结束！一共帮你把 {move_count} 个老本子塞进了「已读」小黑屋！")
    print("=" * 50)

if __name__ == "__main__":
    clean_old_records()
    input("按回车键退出...")
