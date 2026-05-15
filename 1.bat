@echo off
chcp 65001
title JM 漫画航母调度中心

echo =================================================
echo        🚀 正在启动 JMComic 全能航母系统
echo =================================================
echo.

echo [1/2] 正在启动阅读服务器 (Port: 9999)...
:: ❌ 去掉了 /min，让它显示出来！
:: ⚠️ 如果这个黑窗口一闪而过或者显示 Error，请截图发给我！
start "JM阅读核心" cmd /k "python run_server.py"

echo [2/2] 正在启动下载器控制台...
start "JM下载核心" cmd /k "streamlit run app.py"

echo.
echo =================================================
echo ✅ 启动命令已发送！
echo.
echo 📢 请检查那个【JM阅读核心】的黑窗口：
echo    - 正常情况：应该显示 "Running on http://...:9999"
echo    - 异常情况：如果它显示 "Traceback..." 或报错，说明 run_server.py 代码有错！
echo.
echo 👉 如果服务器正常，请去【控制台网页 -> Tab 3】点击链接打开阅读器。
echo =================================================
pause
exit
