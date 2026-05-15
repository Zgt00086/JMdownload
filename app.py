import os
import streamlit as st
import jmcomic
import json
import re
import time
import shutil
import pandas as pd
import socket
from openai import OpenAI
from datetime import datetime
from collections import Counter

# --- 1. 基础配置 ---
os.environ['NO_PROXY'] = '*'
CONFIG_FILE = "user_config.json"
HISTORY_FILE = "download_history.csv"

if os.path.exists("option.yml"):
    try: os.remove("option.yml")
    except: pass

st.set_page_config(page_title="JM 全网捕鱼", page_icon="🛳️", layout="wide")
st.title("🛳️ JMComic Agent (地毯式搜索版)")

# --- 2. 核心工具函数 ---
def clean_filename(name):
    name = re.sub(r'[\\/:*?"<>|]', '_', str(name))
    return name.strip().rstrip('.')

def record_history(aid, title, status="成功"):
    new_data = {"Time": [datetime.now().strftime("%Y-%m-%d %H:%M")], "ID": [aid], "Title": [title], "Status": [status]}
    df = pd.DataFrame(new_data)
    hdr = not os.path.exists(HISTORY_FILE)
    df.to_csv(HISTORY_FILE, mode='a', header=hdr, index=False, encoding='utf-8-sig')

def crack_hidden_code(text):
    candidates = set()
    direct_ids = re.findall(r'\d{6,}', text)
    for mid in direct_ids: candidates.add(mid)
    cn_map = str.maketrans('一二三四五六七八九零〇壹贰叁肆伍陆柒捌玖', '12345678900123456789')
    trans_text = text.translate(cn_map)
    all_digits = re.sub(r'\D', '', trans_text)
    if 5 <= len(all_digits) <= 8: candidates.add(all_digits)
    return list(candidates)

def safe_get_info(item):
    try:
        if isinstance(item, (tuple, list)) and len(item) >= 2: return str(item[0]), str(item[1]).strip()
        if hasattr(item, 'album_id'): return str(item.album_id), str(item.title).strip()
        if isinstance(item, dict): return str(item.get('id') or item.get('album_id')), str(item.get('title')).strip()
    except: pass
    return None, None

def get_dir_snapshot(path):
    if not os.path.exists(path): return set()
    return set(os.listdir(path))

def smart_clean_title(main_title, ep_title):
    if not ep_title or not main_title: return ep_title
    if main_title in ep_title:
        cleaned = ep_title.replace(main_title, "").strip()
        cleaned = re.sub(r'^[-_—\s]+', '', cleaned)
        if cleaned and len(cleaned) < 10: return cleaned
    if ep_title.isdigit(): return f"第{ep_title}话"
    return ep_title

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except: return "127.0.0.1"

# --- 3. 核心业务逻辑 (搜索策略大改) ---

def scan_books_details(id_list):
    """批量侦察"""
    temp_op = jmcomic.JmOption.default()
    client = temp_op.new_jm_client()
    found_books = {} 
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    for i, input_aid in enumerate(id_list):
        status_text.text(f"侦察中 [{i+1}/{len(id_list)}]: ID {input_aid} ...")
        progress_bar.progress((i + 1) / len(id_list))
        try:
            info = client.get_album_detail(str(input_aid))
            main_title = info.title.strip()
            all_siblings = []
            all_siblings.append((str(input_aid), main_title))
            if hasattr(info, 'episode_list'):
                for ep in info.episode_list:
                    ep_id, ep_title = safe_get_info(ep)
                    if ep_id: all_siblings.append((ep_id, ep_title))
            all_siblings.sort(key=lambda x: int(x[0]) if x[0].isdigit() else 0)
            master_id, master_title = all_siblings[0]
            series_main_id = master_id
            series_clean_name = clean_filename(master_title)
            
            if str(input_aid) not in found_books:
                my_display = main_title
                if str(input_aid) != master_id:
                    my_display = smart_clean_title(master_title, main_title)
                    if not my_display: my_display = main_title
                found_books[str(input_aid)] = {
                    "ID": str(input_aid), "书名": my_display, "类型": "主ID",
                    "系列ID": series_main_id, "系列名": series_clean_name
                }
            if hasattr(info, 'episode_list'):
                for ep in info.episode_list:
                    ep_id, ep_title = safe_get_info(ep)
                    display_title = smart_clean_title(master_title, ep_title)
                    if not display_title: display_title = ep_title
                    if ep_id and ep_id not in found_books:
                        found_books[ep_id] = {
                            "ID": ep_id, "书名": display_title, "类型": "章节",
                            "系列ID": series_main_id, "系列名": series_clean_name
                        }
        except Exception as e:
            if str(input_aid) not in found_books:
                found_books[str(input_aid)] = {
                    "ID": str(input_aid), "书名": f"Err: {e}", "类型": "错误", "系列ID": "0", "系列名": "未知"
                }
    status_text.empty()
    progress_bar.empty()
    return list(found_books.values())

# 🔥 核心升级：Trawl Net Search (地毯式搜索) 🔥
def tool_search_executor_trawl(keywords_list):
    """
    接收关键词列表 (['百合', 'GL', '双女主'])
    全部搜一遍，合并结果，去重。
    """
    op = jmcomic.JmOption.default()
    client = op.new_jm_client()
    
    # 使用字典来去重，Key是ID
    unique_books_pool = {}
    logs = []
    
    # 限制一下最大关键词数量，防止搜太久
    safe_keywords = keywords_list[:4] 
    
    status_container = st.empty()
    
    for idx, keyword in enumerate(safe_keywords):
        status_container.markdown(f"🕸️ 正在撒网: 搜索关键词 **'{keyword}'** ({idx+1}/{len(safe_keywords)})...")
        try:
            # 每个词只搜第一页，效率优先dd
            page = client.search_site(search_query=keyword, page=1)
            count = 0
            for album in page:
                aid = str(album.album_id)
                # 如果这个ID已经在池子里了，跳过（去重）
                if aid not in unique_books_pool:
                    title = album.title
                    author = str(album.author) if hasattr(album, 'author') else "未知"
                    category = "无"
                    if hasattr(album, 'category'): category = str(album.category)
                    elif hasattr(album, 'keywords'): category = str(album.keywords)
                    
                    unique_books_pool[aid] = {
                        "ID": aid, "书名": title, "作者": author, "标签": category,
                        "raw_info": f"ID:{aid}|书名:{title}|标签:{category}|来源词:{keyword}"
                    }
                    count += 1
            logs.append(f"词条[{keyword}] 捕获 {count} 本")
            time.sleep(0.5) # 稍微喘口气
        except Exception as e:
            logs.append(f"词条[{keyword}] 失败: {e}")
            
    status_container.empty()
    
    if not unique_books_pool:
        return None, "", f"😭 撒了这么大网 ({', '.join(safe_keywords)})，竟然一条鱼都没抓到..."
    
    # 转换为 DataFrame 和 AI 上下文
    data_list = list(unique_books_pool.values())
    df = pd.DataFrame(data_list)[["ID", "书名", "作者", "标签"]]
    
    # 构建给 AI 看的去重后的超长清单
    full_ai_context = f"【地毯式搜索汇总 (共{len(data_list)}本)】\n"
    for book in data_list:
        full_ai_context += book["raw_info"] + "\n"
        
    log_str = " | ".join(logs)
    return df, full_ai_context, f"✅ 捕获成功！总计捞到 {len(data_list)} 本书 (已去重)。\n({log_str})\n🧠 AI 正在进行二次语义筛选..."


# --- 下载逻辑 (保持防套娃) ---
def tool_download_executor(target_list, base_folder=None, group_by_series=False):
    root = st.session_state.get('root_dir', os.getcwd())
    if base_folder:
        safe_base = clean_filename(base_folder)
        global_save_path = os.path.join(root, safe_base)
    else:
        global_save_path = root
    if not os.path.exists(global_save_path): os.makedirs(global_save_path, exist_ok=True)
    
    temp_op = jmcomic.JmOption.default()
    client = temp_op.new_jm_client()
    
    series_counter = Counter()
    for item in target_list:
        sid = item.get('系列ID')
        if sid and sid != "0": series_counter[sid] += 1
            
    total = len(target_list)
    success_count = 0
    cleaned_count = 0
    progress_bar = st.progress(0)
    status_text = st.empty()
    cleanup_paths = set() 

    for i, book_info in enumerate(target_list):
        target_aid = book_info['ID']
        display_title = book_info['书名']
        series_id = book_info.get('系列ID', '')
        series_name = book_info.get('系列名', '')
        
        status_text.text(f"下载中 [{i+1}/{total}]: {display_title} ...")
        progress_bar.progress((i + 1) / total)
        
        should_create_series_folder = (
            group_by_series 
            and series_id and series_name and series_name != "未知"
            and series_counter[series_id] > 1 
        )

        if should_create_series_folder:
            series_folder_name = f"({series_id}) {series_name}"
            current_save_path = os.path.join(global_save_path, series_folder_name)
        else:
            current_save_path = global_save_path
            
        if not os.path.exists(current_save_path): os.makedirs(current_save_path, exist_ok=True)
        cleanup_paths.add(current_save_path)
        
        try:
            real_info = client.get_album_detail(str(target_aid))
            real_title = real_info.title.strip()
        except: real_title = display_title
            
        clean_title = clean_filename(real_title)
        final_name = f"({target_aid}) {clean_title}"
        final_path = os.path.join(current_save_path, final_name)
        bad_path_full = os.path.join(current_save_path, clean_title)
        
        if os.path.exists(final_path):
            st.success(f"✅ 已存在: {final_name}")
            success_count += 1
            continue

        before = get_dir_snapshot(current_save_path)
        try:
            current_op = jmcomic.JmOption.default()
            current_op.dir_rule.base_dir = current_save_path
            current_op.dir_rule.rule = "Bd_Title"
            current_op.dir_rule.bd_children = "Bd_Title"
            jmcomic.download_album(str(target_aid), current_op)
        except Exception as e:
            st.error(f"❌ 下载 {target_aid} 失败: {e}")
            continue
            
        time.sleep(0.5)
        after = get_dir_snapshot(current_save_path)
        new_folders = list(after - before)
        renamed = False
        if new_folders:
            old_path = os.path.join(current_save_path, new_folders[0])
            try:
                if not os.path.exists(final_path):
                    os.rename(old_path, final_path)
                    st.success(f"🔨 改名成功: {final_name}")
                    renamed = True
            except: pass
        if not renamed:
            if os.path.exists(bad_path_full) and not os.path.exists(final_path):
                try:
                    os.rename(bad_path_full, final_path)
                    st.success(f"🔨 补救改名: {final_name}")
                    renamed = True
                except: pass
        if renamed:
            success_count += 1
            record_history(target_aid, final_name)

    status_text.text("清理残留...")
    time.sleep(1)
    for folder_path in cleanup_paths:
        try:
            files = os.listdir(folder_path)
            good_files = [f for f in files if f.startswith("(")]
            for good in good_files:
                match = re.match(r'\(\d+\)\s+(.+)', good)
                if match:
                    bad_name = match.group(1)
                    bad_full_path = os.path.join(folder_path, bad_name)
                    if os.path.exists(bad_full_path) and os.path.isdir(bad_full_path):
                        try: shutil.rmtree(bad_full_path)
                        except: pass
        except: pass

    status_text.empty()
    progress_bar.empty()
    return f"🎉 下载 {success_count} 本，清理 {cleaned_count} 个残留。"

# --- 4. 配置与界面 ---
def load_config():
    if os.path.exists(CONFIG_FILE):
        try: return json.load(open(CONFIG_FILE, 'r'))
        except: pass
    return {}
def save_config(key):
    with open(CONFIG_FILE, 'w') as f: json.dump({"deepseek_key": key}, f)
cfg = load_config()

with st.sidebar:
    st.header("🔑 身份验证")
    saved_key = cfg.get("deepseek_key", "")
    api_key = st.text_input("DeepSeek API Key", value=saved_key, type="password")
    if api_key and api_key != saved_key:
        save_config(api_key)
        st.success("Key 已保存")

    st.divider()
    st.header("⚙️ 路径设置")
    def_path = r"D:\我的漫画下载器\download"
    if not os.path.exists("D:/"): def_path = os.path.join(os.getcwd(), "download")
    root_dir = st.text_input("下载根目录", value=def_path, key='root_dir')
    
    st.divider()
    st.header("📜 历史")
    if os.path.exists(HISTORY_FILE):
        try:
            df = pd.read_csv(HISTORY_FILE)
            st.dataframe(df.tail(10).iloc[::-1], hide_index=True, use_container_width=True)
            if st.button("🗑️ 清空历史"):
                os.remove(HISTORY_FILE)
                st.rerun()
        except: pass

tab1, tab2, tab3 = st.tabs(["🤖 智能雷达", "🕵️‍♂️ 可视化批量", "📡 阅读服务器"])

# ==========================================
# TAB 1: AI 智能体 (地毯式搜索版)
# ==========================================
with tab1:
    st.header("🤖 DeepSeek 全网捕鱼")
    st.info("💡 **逻辑说明：** AI 会把所有相关的同义词全部搜一遍，把结果放在一起去重，然后用 AI 大脑帮你慢慢筛选，确保不漏掉任何一本好书。")

    if "messages" not in st.session_state:
        st.session_state.messages = []
    
    # 🔥 核心 Prompt：要求 AI 生成同义词列表，并说明是“地毯式搜索” 🔥
    SYSTEM_PROMPT = """
    你是一个 JMComic 的高级搜索专家。你的目标是“宁可错杀一千，不可放过一个”。
    
    【核心任务：地毯式搜索 + 漏斗筛选】
    1. **发散思维（Step 1）**：用户给出一个模糊主题（如“百合”）。你需要联想出所有相关的同义词、近义词、黑话（如：GL, 磨豆腐, 橘气, 双女主, female）。
    2. **全部抓取（Step 2）**：**不要**去猜测哪个词最好。把这 3-4 个最可能的词全部列出来，让程序去把它们的结果全抓回来。
    3. **收敛筛选（Step 3）**：你会收到几百本书的汇总列表。这时候你再根据用户的修饰词（如：全彩、SM、重口），通过阅读书名和标签，把不符合的剔除，只保留最精准的。

    【输出格式】
    JSON only.
    - 决定去搜网时 (提供 keywords 列表): 
      {"tool": "search", "params": {"keywords": ["百合", "GL", "双女主", "女同"]}} 
    - 决定下载时: 
      {"tool": "download", "params": {"id_list": ["..."]}}
    - 聊天/点评时: 
      {"tool": "chat", "content": "..."}
    """

    chat_container = st.container(height=500)
    
    with chat_container:
        for msg in st.session_state.messages:
            if msg["role"] != "system":
                with st.chat_message(msg["role"]):
                    if isinstance(msg["content"], pd.DataFrame):
                        st.dataframe(msg["content"], use_container_width=True, hide_index=True)
                    else:
                        st.markdown(msg["content"])

    if prompt := st.chat_input("试试：搜全彩的百合本..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with chat_container:
            with st.chat_message("user"): st.markdown(prompt)

        if not api_key:
            st.error("🚫 请先填写 DeepSeek API Key！")
        else:
            with chat_container:
                with st.chat_message("assistant"):
                    status_ph = st.empty()
                    status_ph.markdown("🧠 正在进行同义词联想...")
                    
                    try:
                        api_messages = [{"role": "system", "content": SYSTEM_PROMPT}]
                        for m in st.session_state.messages[-6:]: 
                            if isinstance(m["content"], str): api_messages.append(m)

                        client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
                        
                        response = client.chat.completions.create(
                            model="deepseek-chat", messages=api_messages,
                            temperature=0.4, max_tokens=500,
                            response_format={ 'type': 'json_object' } 
                        )
                        
                        raw_content = response.choices[0].message.content
                        try: action = json.loads(raw_content)
                        except: 
                            match = re.search(r'\{.*\}', raw_content, re.DOTALL)
                            action = json.loads(match.group()) if match else {}

                        tool_type = action.get("tool")
                        
                        if tool_type == "search":
                            # 🔥 获取同义词列表
                            kw_list = action["params"].get("keywords", [])
                            if isinstance(kw_list, str): kw_list = [kw_list]
                            
                            status_ph.markdown(f"🕸️ **地毯式搜索启动**：将同时检索 `{', '.join(kw_list)}` ...")
                            
                            # 🔥 调用地毯式搜索
                            df_result, ai_context_str, ui_msg = tool_search_executor_trawl(kw_list)
                            
                            if df_result is not None:
                                status_ph.markdown(ui_msg)
                                st.dataframe(df_result, use_container_width=True, hide_index=True)
                                st.session_state.messages.append({"role": "assistant", "content": df_result})
                                
                                status_ph.markdown("🧠 原始数据已捕获。AI 正在进行 **语义筛选 (漏斗模式)** ...")
                                
                                # 第二轮：漏斗筛选
                                analysis_messages = api_messages.copy()
                                analysis_messages.append({
                                    "role": "system", 
                                    "content": f"【数据注入】我通过撒网捕获了 {len(df_result)} 本书（去重后）。\n数据池：\n{ai_context_str}\n\n现在，请执行“严出”策略：根据用户最原始的要求（比如全彩、剧情等），阅读每一个标题和标签。只推荐最符合的 3-5 本，并告诉我你为什么选它们（比如：虽然没标签，但标题有Color）。"
                                })
                                
                                analysis_resp = client.chat.completions.create(
                                    model="deepseek-chat", messages=analysis_messages,
                                    temperature=0.7, 
                                    response_format={ 'type': 'json_object' }
                                )
                                analysis_act = json.loads(analysis_resp.choices[0].message.content)
                                analysis_text = analysis_act.get("content", "筛选完毕。")
                                
                                status_ph.markdown(analysis_text)
                                st.session_state.messages.append({"role": "assistant", "content": analysis_text})
                                st.session_state.messages.append({"role": "system", "content": f"Context: {ai_context_str}"})

                            else:
                                status_ph.error(ui_msg)
                                st.session_state.messages.append({"role": "assistant", "content": ui_msg})

                        elif tool_type == "download":
                            ids = action["params"].get("id_list", [])
                            if not ids: status_ph.warning("⚠️ 没找到有效 ID。")
                            else:
                                status_ph.markdown(f"🚀 启动下载: {', '.join(map(str, ids))}")
                                dl_targets = [{"ID": str(i), "书名": f"ID_{i}", "系列ID": "", "系列名": ""} for i in ids]
                                log_msg = tool_download_executor(dl_targets) 
                                status_ph.success(log_msg)
                                st.session_state.messages.append({"role": "assistant", "content": log_msg})

                        elif tool_type == "chat":
                            reply = action.get("content", "...")
                            status_ph.markdown(reply)
                            st.session_state.messages.append({"role": "assistant", "content": reply})

                    except Exception as e:
                        status_ph.error(f"❌ 运行错误: {e}")

# ==========================================
# TAB 2 & 3 (保持原样)
# ==========================================
with tab2:
    st.header("🕵️‍♂️ 可视化批量")
    col_input, col_btn = st.columns([4, 1])
    with col_input: raw_text = st.text_input("👇 粘贴 ID:", placeholder="350234, 112233")
    with col_btn: scan_btn = st.button("🔍 扫描分析", type="primary")
    if 'scan_results' not in st.session_state: st.session_state.scan_results = None
    if scan_btn and raw_text:
        found_ids = crack_hidden_code(raw_text)
        if found_ids:
            with st.spinner("正在侦察..."):
                results_list = scan_books_details(found_ids)
                st.session_state.scan_results = pd.DataFrame(results_list)
                if not st.session_state.scan_results.empty: st.session_state.scan_results.insert(0, "下载", True)
    if st.session_state.scan_results is not None:
        st.divider()
        edited_df = st.data_editor(st.session_state.scan_results, hide_index=True, use_container_width=True)
        selected_rows = edited_df[edited_df["下载"] == True]
        count = len(selected_rows)
        st.markdown("---")
        col_folder, col_check, col_action = st.columns([3, 2, 2])
        with col_folder: custom_folder = st.text_input("📂 存入文件夹:", placeholder="默认")
        with col_check: 
            st.write("")
            group_series = st.checkbox("📂 归类系列", value=True)
        with col_action: 
            st.write("")
            if st.button(f"🚀 下载 {count} 本", disabled=(count==0), type="primary"):
                with st.spinner("下载中..."):
                    msg = tool_download_executor(selected_rows.to_dict('records'), custom_folder, group_series)
                st.success(msg)

with tab3:
    st.header("📡 阅读服务器")
    local_ip = get_local_ip()
    url = f"http://{local_ip}:9999"
    col_qr, col_info = st.columns([1, 3])
    with col_qr: st.image(f"https://api.qrserver.com/v1/create-qr-code/?size=150x150&data={url}")
    with col_info: 
        st.success(f"**阅读地址:** [{url}]({url})")
        st.info("请确保已运行 `run_server.py`")
