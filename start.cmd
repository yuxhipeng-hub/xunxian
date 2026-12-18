@echo off
setlocal
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
if not exist ".venv\Scripts\pythonw.exe" goto setup
if not exist "runtime\wv\WebView2Loader.dll" goto setup
start "" ".venv\Scripts\pythonw.exe" -E -s -B -X utf8 "中国精品食材地图\寻鲜\引擎\desktop.py"
exit /b 0
:setup
echo 请先运行 setup.cmd 安装依赖。
pause
exit /b 1
