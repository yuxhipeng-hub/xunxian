@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  where py.exe >nul 2>nul
  if errorlevel 1 (python -m venv .venv) else (py -3.12 -m venv .venv)
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -c "import sys;assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32" || goto fail
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || goto fail
".venv\Scripts\python.exe" -X utf8 tools\prepare.py || goto fail
echo OK. Run start.cmd.
exit /b 0
:fail
echo Setup failed. Check Python 3.12 x64, PyPI and NuGet connectivity.
pause
exit /b 1
