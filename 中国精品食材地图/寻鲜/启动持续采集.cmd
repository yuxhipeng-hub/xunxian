@echo off
setlocal
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
set "PY=..\..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=..\..\runtime\python\python.exe"
if not exist "%PY%" (
 echo 请先运行项目根目录 setup.cmd。
 pause
 exit /b 1
)
"%PY%" -E -s -B -X utf8 "引擎\local_monitor.py" --resume
pause
