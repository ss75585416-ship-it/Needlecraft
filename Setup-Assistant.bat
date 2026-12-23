@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Start Start-Windows.bat once to install the studio, then run this setup again.
  pause
  exit /b 1
)
"%PY%" -c "import mcp.server.fastmcp" >nul 2>nul
if not errorlevel 1 goto configure
"%PY%" -m ensurepip --upgrade
if errorlevel 1 goto failed
"%PY%" -m pip install "mcp>=1.9,<2"
if errorlevel 1 goto failed
:configure
"%PY%" configure_assistant.py
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Could not configure the assistant. Check the messages above.
pause
exit /b 1
