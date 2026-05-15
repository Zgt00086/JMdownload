import os
import socket
import logging
import json
import shutil
import string
from flask import request, jsonify
from plugin_jm_server import JmServer

# ===== 🚑 紧急修复：拦截并绕过底层的乱码盘符扫描 =====
try:
    import plugin_jm_server.driver
    def safe_get_winDriver():
        # 使用 Python 原生安全方法直接获取存在的盘符（如 C:\, D:\ 等），彻底干掉 psutil 的报错
        return [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]
    plugin_jm_server.driver.get_winDriver = safe_get_winDriver
except Exception as e:
    pass
# ==========================================

# =================配置区域=================
ROOT_DIR = r"D:\我的漫画下载器\download"
PORT = 9999
HISTORY_FILE = os.path.join(ROOT_DIR, 'reading_history.json')
# =========================================pp

log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR) 

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return {'done': {}, 'progress': {}}
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return {'done': {}, 'progress': {}}

def save_history(data):
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"保存失败: {e}")

# 🔥 V35.2 终极整合脚本 (绝对路径嗅探+智能回城版) 🔥
V35_2_SCRIPT = """
<style>
body { font-family: "Microsoft YaHei", sans-serif; padding-top: 60px; }
#jm-bar {
    position: fixed; top: 10px; left: 50%; transform: translateX(-50%);
    background: rgba(0,0,0,0.85); padding: 8px 12px; border-radius: 30px; z-index: 999999;
    border: 1px solid #444; display: flex; gap: 8px; align-items: center;
    box-shadow: 0 5px 15px rgba(0,0,0,0.5); backdrop-filter: blur(5px);
    max-width: 95%; white-space: nowrap; overflow-x: auto;
}
.jm-btn { 
    background: transparent; color: #aaa; border: 1px solid #555; 
    padding: 6px 12px; cursor: pointer; border-radius: 15px; font-size: 13px; 
    transition: all 0.2s;
}
.jm-btn.active { background: #28a745; color: white; border-color: #28a745; font-weight: bold; }
#jm-search {
    background: rgba(255,255,255,0.1); border: 1px solid #555; color: white;
    padding: 6px 10px; border-radius: 15px; width: 60px; font-size: 13px;
    transition: width 0.3s, background 0.3s;
}
#jm-search::placeholder { color: #888; }
#jm-search:focus { width: 120px; background: rgba(0,0,0,0.8); border-color: #28a745; outline: none; }
#jm-bookmarks {
    background: rgba(255,255,255,0.1); border: 1px solid #555; color: white;
    padding: 6px 8px; border-radius: 15px; font-size: 13px; max-width: 100px;
    outline: none; cursor: pointer;
}
#jm-bookmarks option { background: #333; color: white; }

@media (max-width: 768px) {
    #jm-bar { top: 5px; padding: 5px 8px; width: 95%; justify-content: space-between; gap: 4px; }
    .jm-btn { padding: 4px 8px; font-size: 12px; }
    #jm-ver-tag { display: none; }
    #jm-search { width: 40px; }
    #jm-search:focus { width: 90px; }
    #jm-bookmarks { max-width: 75px; padding: 4px; font-size: 12px; }
}

.jm-read-row { opacity: 0.5; background-color: #eee !important; }
.jm-check-icon { color: #28a745; margin-right: 2px; font-weight: bold; }
#jm-toast {
    display: none; position: fixed; top: 15%; left: 50%; transform: translateX(-50%);
    background: rgba(0, 0, 0, 0.7); color: #fff; padding: 8px 16px;
    border-radius: 20px; font-size: 13px; z-index: 9999999;
    pointer-events: none; white-space: nowrap;
}
#jm-float-btn {
    position: fixed; bottom: 80px; right: 20px; width: 50px; height: 50px;
    background: #dc3545; color: white; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 24px; box-shadow: 0 4px 10px rgba(0,0,0,0.3); z-index: 99999;
    cursor: pointer; opacity: 0.8; transition: opacity 0.3s;
}
#jm-float-btn:active { opacity: 1; transform: scale(0.9); }
</style>

<div id="jm-bar">
    <div id="jm-ver-tag" style="color:#0f0; font-size:10px; font-weight:bold;">V35.2</div>
    <button class="jm-btn" onclick="handleModeClick('all', this)">全部</button>
    <button class="jm-btn" onclick="handleModeClick('read', this)">已阅</button>
    <button class="jm-btn" onclick="handleModeClick('unread', this)">未阅</button>
    
    <select id="jm-bookmarks" onchange="handleBookmarkChange(this)">
        <option value="">⭐ 书签</option>
    </select>
    <button class="jm-btn" style="padding: 4px 8px;" onclick="addBookmark()" title="收藏当前路径">➕</button>
    <input type="text" id="jm-search" placeholder="搜..." oninput="render()">
</div>

<div id="jm-toast">☁️ 数据同步中...</div>

<script>
// 🟢 V35.2：阅读页精准判断
window.isReadingPage = false;
if (window.location.href.includes('path=')) {
    var hasSelect = false;
    document.querySelectorAll('select').forEach(function(s) { if(s.options.length > 2) hasSelect = true; });
    var hasLazyImgs = document.querySelectorAll('img[data-src], img[data-original], img.lazy').length > 0;
    var isDirList = document.querySelector('th') !== null || document.body.innerText.includes('回到原点') || document.body.innerText.includes('大小');
    if ((hasSelect || hasLazyImgs) && !isDirList) window.isReadingPage = true;
}

// 🟢 V35.2 核心修复：用完整的网址（href）来判断是否在已读文件夹
var fullUrlDecoded = decodeURIComponent(window.location.href);
var inReadFolder = fullUrlDecoded.includes('已读') && !window.isReadingPage;

window.serverData = { done: {}, progress: {} };
window.isSynced = false;

// 记忆系统：如果在已读区就锁定为 read；如果在根目录，看有没有带着记忆跳回来，没有就默认 all
window.currentMode = inReadFolder ? 'read' : (sessionStorage.getItem('jm_target_mode') || 'all');
sessionStorage.removeItem('jm_target_mode'); 

// 寻找回大厅的专用通道
function getRootUrl() {
    var links = document.querySelectorAll('a');
    for(var i=0; i<links.length; i++) {
        var txt = links[i].innerText.trim();
        if (txt.includes('回到原点') || txt.includes('Parent Directory')) {
            return links[i].getAttribute('href');
        }
    }
    return '/'; // 保底跳根目录
}

function updateReadFolderUrl() {
    var links = document.querySelectorAll('a');
    for(var i=0; i<links.length; i++) {
        var txt = links[i].innerText.trim();
        if(txt === '已读' || txt === '已读/' || txt === '/已读') {
            var realHref = links[i].getAttribute('href');
            if (realHref) { localStorage.setItem('JM_REAL_READ_URL', realHref); return realHref; }
        }
    }
    return null;
}

function handleModeClick(mode, btn) {
    if (mode === 'read') {
        if (inReadFolder) return; // 已经在已读区，忽略点击，不弹回！
        var targetUrl = updateReadFolderUrl() || localStorage.getItem('JM_REAL_READ_URL');
        if (targetUrl) {
            window.location.href = targetUrl;
        } else {
            alert("找不到已读文件夹地址，请在列表页重试");
        }
    } else {
        // 如果点击【全部】或【未阅】
        if (inReadFolder) {
            // 身在已读区，想要看全部/未阅，立刻送回大厅
            sessionStorage.setItem('jm_target_mode', mode);
            window.location.href = getRootUrl();
        } else {
            // 本来就在大厅，原地切换状态
            setMode(mode, btn);
        }
    }
}

function setMode(mode, btn) {
    window.currentMode = mode;
    document.querySelectorAll('.jm-btn').forEach(function(b) { b.classList.remove('active'); });
    if(btn) {
        btn.classList.add('active');
    } else {
        // 自动高亮正确按钮
        document.querySelectorAll('.jm-btn').forEach(function(b) {
            var txt = b.innerText.trim();
            if(mode === 'all' && txt === '全部') b.classList.add('active');
            if(mode === 'unread' && txt === '未阅') b.classList.add('active');
            if(mode === 'read' && txt === '已阅') b.classList.add('active');
        });
    }
    render();
}

function quickWakeUp() {
    var needsRender = false;
    for(var i=0; i<localStorage.length; i++) {
        var k = localStorage.key(i);
        if(k.startsWith('JM_DONE_')) {
            var id = k.replace('JM_DONE_', '');
            if (window.serverData.done[id] !== localStorage.getItem(k)) {
                window.serverData.done[id] = localStorage.getItem(k);
                needsRender = true;
            }
        }
    }
    if (needsRender && !window.isReadingPage) render();
    syncWithServer(); 
}

window.addEventListener('pageshow', quickWakeUp);
document.addEventListener('visibilitychange', function() { if (document.visibilityState === 'visible') quickWakeUp(); });

async function syncWithServer() {
    var localDone = {};
    var localProg = {};
    for(var i=0; i<localStorage.length; i++) {
        var k = localStorage.key(i);
        if(k.startsWith('JM_DONE_')) localDone[k.replace('JM_DONE_', '')] = localStorage.getItem(k);
        if(k.startsWith('JM_PROG_')) localProg[k.replace('JM_PROG_', '')] = localStorage.getItem(k);
    }
    try {
        var res = await fetch('/api/sync_history', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ done: localDone, progress: localProg })
        });
        var newData = await res.json();
        window.serverData = newData;
        window.isSynced = true;
        for(var id in newData.done) localStorage.setItem('JM_DONE_'+id, '1');
        for(var id in newData.progress) localStorage.setItem('JM_PROG_'+id, newData.progress[id]);
        requestAnimationFrame(render);
    } catch(e) { window.isSynced = true; render(); }
}

function markAsRead(id) {
    window.serverData.done[id] = '1';
    localStorage.setItem('JM_DONE_' + id, '1');
    render(); 
    fetch('/api/mark_read', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ id: id }) });
}

function saveProgress(id, pageIndex) {
    window.serverData.progress[id] = pageIndex;
    localStorage.setItem('JM_PROG_' + id, pageIndex);
    fetch('/api/save_progress', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ id: id, page: pageIndex }) });
}

function getId(path) {
    if(!path) return null;
    try {
        var d = decodeURIComponent(path).replace(/\\\\/g, '/');
        if(d.endsWith('/')) d = d.slice(0, -1);
        return d.split('/').pop().trim();
    } catch(e) { return null; }
}

function loadBookmarks() {
    var sel = document.getElementById('jm-bookmarks');
    if(!sel) return;
    var saved = JSON.parse(localStorage.getItem('JM_BOOKMARKS') || '[]');
    sel.innerHTML = '<option value="">⭐ 书签</option>';
    saved.forEach(function(b) {
        var opt = document.createElement('option');
        opt.value = b.url; opt.innerText = b.name; sel.appendChild(opt);
    });
    if(saved.length > 0) {
        var optClear = document.createElement('option');
        optClear.value = "CLEAR"; optClear.innerText = "🗑️ 清空书签"; sel.appendChild(optClear);
    }
}

function addBookmark() {
    if(window.isReadingPage) { alert("请在列表页添加书签！"); return; }
    var currentName = decodeURIComponent(window.location.pathname).split('/').pop() || "根目录";
    var name = prompt("给这个书签起个名字：", currentName);
    if(!name) return;
    var saved = JSON.parse(localStorage.getItem('JM_BOOKMARKS') || '[]');
    saved.push({name: name, url: window.location.href});
    localStorage.setItem('JM_BOOKMARKS', JSON.stringify(saved));
    loadBookmarks();
}

function handleBookmarkChange(selectElement) {
    var val = selectElement.value;
    if(!val) return;
    if(val === 'CLEAR') {
        if(confirm('清空书签？')) { localStorage.removeItem('JM_BOOKMARKS'); loadBookmarks(); }
    } else { window.location.href = val; }
}
loadBookmarks();

function render() {
    if(window.isReadingPage || !window.isSynced) return; 
    window.currentMode = window.currentMode || 'all'; 
    
    updateReadFolderUrl();
    
    var searchTerm = document.getElementById('jm-search').value.toLowerCase().trim();
    var rows = document.querySelectorAll('tr, li.item, div.file-item, li'); 
    rows.forEach(function(row) {
        if(row.querySelector('th')) return;
        var targetLink = row._jm_target_link; 
        if (!targetLink) {
            var links = row.querySelectorAll('a[href*="path="]');
            for (var i = 0; i < links.length; i++) {
                if (links[i].querySelector('img') || links[i].innerText.trim() === "") continue;
                targetLink = links[i]; break;
            }
            if (!targetLink && links.length > 0) targetLink = links[0];
            if (targetLink) row._jm_target_link = targetLink;
        }
        var isComic = false; var id = "无"; var isRead = false;
        
        if (targetLink) {
            var href = targetLink.getAttribute('href') || "";
            var text = targetLink.innerText || "";
            if (!text.includes("Parent Directory") && !text.includes("<DIR>") && !text.includes("回到原点")) {
                if (!row._jm_comic_id) {
                     var pathPart = href.includes('path=') ? href.split('path=')[1] : "";
                     var tempId = getId(pathPart);
                     if (tempId && tempId !== 'download' && !tempId.match(/\.(jpg|jpeg|png|gif|webp|zip|rar|cbz)$/i)) row._jm_comic_id = tempId;
                     else row._jm_comic_id = "ignore";
                }
                if (row._jm_comic_id && row._jm_comic_id !== "ignore") { isComic = true; id = row._jm_comic_id; }
            }
        }
        
        if (isComic) {
            isRead = (window.serverData.done[id] === '1');
            if (isRead) {
                row.classList.add('jm-read-row');
                if (!targetLink.querySelector('.jm-check-icon')) {
                    var checkSpan = document.createElement('span');
                    checkSpan.className = 'jm-check-icon'; checkSpan.innerText = '✅ ';
                    targetLink.insertBefore(checkSpan, targetLink.firstChild);
                }
            } else {
                row.classList.remove('jm-read-row');
                var icon = targetLink.querySelector('.jm-check-icon'); if(icon) icon.remove();
            }
        }
        
        var shouldShow = true;
        
        // 如果人在已读区，不用过滤直接全显示，省事又防丢
        if (inReadFolder) {
            shouldShow = true;
        } else {
            if (!isComic) { if (window.currentMode === 'read') shouldShow = false; }
            else {
                if (window.currentMode === 'read' && !isRead) shouldShow = false;
                if (window.currentMode === 'unread' && isRead) shouldShow = false;
            }
        }
        
        if (searchTerm && shouldShow) { if (!row.innerText.toLowerCase().includes(searchTerm)) shouldShow = false; }
        row.style.display = shouldShow ? '' : 'none';
    });
}

// 页面加载完成后，立刻拨正按钮的显示状态
setTimeout(function() { setMode(window.currentMode, null); }, 50);

if(window.isReadingPage) {
    document.getElementById('jm-bar').style.display = 'none';
    var p = new URLSearchParams(window.location.search).get('path');
    var cid = getId(p);
    function initReader() {
        var pageSelect = document.querySelector('select');
        if (!pageSelect) document.querySelectorAll('select').forEach(function(s) { if(s.options.length > 10) pageSelect = s; });
        if (pageSelect) {
            var lastIndex = window.serverData.progress[cid];
            if (lastIndex) {
                setTimeout(function(){
                    pageSelect.selectedIndex = parseInt(lastIndex);
                    pageSelect.dispatchEvent(new Event('change', { bubbles: true }));
                    var t = document.getElementById('jm-toast');
                    t.innerText = "☁️ 同步进度: " + (parseInt(lastIndex)+1) + "页";
                    t.style.display = 'block'; setTimeout(function(){ t.style.display='none'; }, 2000);
                }, 800);
            }
            setInterval(function() {
                var currentIdx = pageSelect.selectedIndex;
                if (currentIdx.toString() !== window.serverData.progress[cid]) saveProgress(cid, currentIdx);
            }, 2000);
        }
    }
    var checkSync = setInterval(function(){ if(window.isSynced) { clearInterval(checkSync); initReader(); } }, 500);
    var btn = document.createElement('div');
    btn.id = 'jm-float-btn'; btn.innerHTML = '✔'; 
    btn.onclick = function() {
        markAsRead(cid);
        var t = document.getElementById('jm-toast');
        t.innerText = "✅ 自动收纳中..."; t.style.display = 'block';
        setTimeout(function(){ t.style.display='none'; }, 2500);
        btn.style.background = '#666'; 
    };
    document.body.appendChild(btn);
    function preloadNextImages() {
        var imgs = document.querySelectorAll('img');
        var viewportBottom = window.scrollY + window.innerHeight;
        var preloadedCount = 0;
        for(var i=0; i<imgs.length; i++) {
            var img = imgs[i];
            var absoluteTop = window.scrollY + img.getBoundingClientRect().top;
            if (absoluteTop > viewportBottom - 800) {
                var dataSrc = img.getAttribute('data-src') || img.getAttribute('data-original') || img.getAttribute('data-url');
                if (dataSrc && img.getAttribute('src') !== dataSrc) {
                    img.setAttribute('src', dataSrc); img.classList.remove('lazy', 'lazyload'); preloadedCount++;
                }
            }
            if (preloadedCount >= 10) break; 
        }
    }
    window.addEventListener('scroll', function() { if(window._plTimer) clearTimeout(window._plTimer); window._plTimer = setTimeout(preloadNextImages, 150); });
    setTimeout(preloadNextImages, 1500);
}
syncWithServer();
setInterval(syncWithServer, 10000); 
</script>
"""

if __name__ == "__main__":
    if not os.path.exists(ROOT_DIR):
        print(f"❌ 错误：找不到下载目录 -> {ROOT_DIR}"); input("..."); exit()

    print("=" * 60)
    print("      🚀 V35.2 云同步终极版 (绝对路径嗅探修复) 🚀")
    print("=" * 60)

    server = JmServer(ROOT_DIR, None)

    @server.app.route('/api/sync_history', methods=['POST'])
    def sync_history():
        client_data = request.json
        server_history = load_history()
        for k, v in client_data.get('done', {}).items(): server_history['done'][k] = v
        for k, v in client_data.get('progress', {}).items():
            try:
                if int(v) > int(server_history['progress'].get(k, 0)): server_history['progress'][k] = v
            except: pass
        save_history(server_history)
        return jsonify(server_history)

    @server.app.route('/api/mark_read', methods=['POST'])
    def api_mark_read():
        data = request.json
        cid = data.get('id')
        if cid:
            hist = load_history(); hist['done'][cid] = '1'; save_history(hist)
            try:
                read_dir = os.path.join(ROOT_DIR, "已读")
                os.makedirs(read_dir, exist_ok=True)
                for root, dirs, files in os.walk(ROOT_DIR):
                    if "已读" in dirs: dirs.remove("已读") 
                    if cid in dirs:
                        src_path = os.path.join(root, cid)
                        rel_path = os.path.relpath(src_path, ROOT_DIR)
                        dst_path = os.path.join(read_dir, rel_path)
                        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
                        if not os.path.exists(dst_path):
                            shutil.move(src_path, dst_path)
                            print(f"📦 物理收纳成功：已平移入 [已读\\{rel_path}]")
                        break
            except Exception as e: print(f"❌ 物理移动失败: {e}")
        return "ok"

    @server.app.route('/api/save_progress', methods=['POST'])
    def api_save_progress():
        data = request.json
        cid, page = data.get('id'), data.get('page')
        if cid:
            hist = load_history(); hist['progress'][cid] = page; save_history(hist)
        return "ok"

    @server.app.after_request
    def inject_features(response):
        if response.content_type and 'text/html' in response.content_type:
            try:
                content = response.get_data(as_text=True) + V35_2_SCRIPT
                response.set_data(content); 
                if 'Content-Length' in response.headers: del response.headers['Content-Length']
            except: pass
        return response
    
    server.run(host='0.0.0.0', port=PORT, threaded=True)
