@echo off
:: 设置控制台编码为 UTF-8 以防中文乱码
chcp 65001 >nul
title JMComic 环境一键配置脚本

echo ===================================================
echo     JMComic 及 plugin-jm-server 环境一键配置脚本
echo ===================================================
echo.

:: 1. 检查 Python 环境
echo [1/3] 检查 Python 环境变量...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未检测到 Python！
    echo 请先前往 https://www.python.org/ 下载安装 Python ^(版本需大于等于 3.9^)。
    echo [重要提示] 安装时请务必勾选底部的 "Add Python to PATH" ！
    echo 安装完成后，再重新运行此脚本。
    echo.
    pause
    exit /b
)
echo 检测到 Python，准备配置环境...
echo.

:: 2. 更新 pip
echo [2/3] 升级 pip 核心组件...
python -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple
echo.

:: 3. 安装依赖库
echo [3/3] 开始安装核心项目依赖...
echo.
echo ^> 正在安装 jmcomic (JMComic-Crawler-Python)...
pip install jmcomic -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo ^> 正在安装 plugin_jm_server...
pip install plugin_jm_server -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo ===================================================
echo 环境配置完毕！
echo 既然你的网页和代码都还在，现在你可以直接双击运行你原有的 Python 启动脚本了。
echo ===================================================
pause
