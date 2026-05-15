import ollama
import jmcomic
import json
import sys

# --- 1. 配置 ---
MODEL_NAME = "llama3.1"  # 你刚才下载的模型名字
jm_option = jmcomic.JmOption.default() # 默认配置

print(f"正在连接本地大脑 ({MODEL_NAME})...")
print("提示：请输入指令，例如 '帮我搜一下火影忍者，然后下载第一个'")
print("输入 'q' 退出")
print("-" * 50)

# --- 2. 定义工具函数 ---
def search_and_download(keyword, index=0):
    """
    这是给 AI 用的工具：搜索并下载
    """
    print(f"\n[AI 正在执行] 搜索关键词: {keyword}")
    client = jm_option.new_jm_client()
    results = client.search_site(keyword)
    
    if not results:
        return "搜索结果为空，请换个词试试。"
    
    # 简单的逻辑：AI 让我下第几个，我就下第几个
    if index >= len(results):
        index = 0 # 越界就默认第一个
        
    target_book = results[index]
    book_info = f"ID: {target_book.album_id}, 标题: {target_book.title}"
    print(f"[AI 正在执行] 找到目标: {book_info}")
    print(f"[AI 正在执行] 开始下载...")
    
    try:
        jmcomic.download_album(target_book.album_id, jm_option)
        return f"下载成功！已保存: {target_book.title}"
    except Exception as e:
        return f"下载出错: {str(e)}"

# --- 3. 聊天主循环 ---
messages = [
    {
        'role': 'system',
        'content': '''
        你是 JMComic 的本地下载助手。
        当用户让你搜索或下载时，你必须输出一个 JSON 格式的指令，不要输出其他废话。
        格式如下：
        {
            "action": "search",
            "keyword": "用户说的书名",
            "index": 0 (用户想下第几个，默认是0)
        }
        如果用户只是闲聊，就正常回复文本。
        '''
    }
]

while True:
    user_input = input("\n👤 你: ")
    if user_input.lower() in ['q', 'exit']:
        break
        
    # 把用户的话加进对话历史
    messages.append({'role': 'user', 'content': user_input})
    
    try:
        # 呼叫本地 Ollama
        response = ollama.chat(model=MODEL_NAME, messages=messages)
        ai_reply = response['message']['content']
        
        # 尝试解析 AI 是否想干活 (判断是不是 JSON)
        try:
            # 这里的清洗是为了防止 AI 在 JSON 前后加 ``` 符号
            clean_json = ai_reply.replace("```json", "").replace("```", "").strip()
            command = json.loads(clean_json)
            
            if command.get("action") == "search":
                # AI 决定要下载了，我们帮它执行
                result_msg = search_and_download(command["keyword"], command.get("index", 0))
                print(f"🤖 AI: {result_msg}")
                # 把执行结果告诉 AI，让它记住
                messages.append({'role': 'assistant', 'content': result_msg})
                
        except json.JSONDecodeError:
            # 如果不是 JSON，说明 AI 在跟你闲聊
            print(f"🤖 AI: {ai_reply}")
            messages.append({'role': 'assistant', 'content': ai_reply})
            
    except Exception as e:
        print(f"❌ 发生错误: {e}")
        print("可能是 Ollama 没开，或者模型名字不对。")
