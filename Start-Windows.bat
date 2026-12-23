@echo off
setlocal
cd /d "%~dp0"
title Needlecraft - Image to DST
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto check
echo Initial setup. Extract all files to a writable folder. Internet required once.
where uv >nul 2>nul
if not errorlevel 1 (
  uv venv --python 3.11 .venv
  if exist "%PY%" goto check
)
for %%V in (3.11 3.12 3.13) do (
  py -%%V -c "import sys;assert sys.maxsize>2**32" >nul 2>nul
  if not errorlevel 1 (
    py -%%V -m venv .venv
    if exist "%PY%" goto check
  )
)
python -c "import sys;assert sys.maxsize>2**32 and (3,11)<=sys.version_info[:2]<=(3,13)" >nul 2>nul
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto fail
:check
"%PY%" -c "import engine" >nul 2>nul
if not errorlevel 1 goto launch
echo Installing required packages for the local converter...
where uv >nul 2>nul
if errorlevel 1 goto pip
uv pip install --python "%PY%" -r requirements.txt
if not errorlevel 1 goto launch
:pip
"%PY%" -m ensurepip --upgrade
"%PY%" -m pip install --only-binary=:all: -r requirements.txt
if errorlevel 1 goto fail
:launch
echo Keep this window open while you use the converter.
"%PY%" studio.py
if errorlevel 1 goto fail
exit /b 0
:missing
echo Please install 64-bit Python 3.11, 3.12 or 3.13, or install uv.
:fail
echo Setup or launch failed. Check the messages above and README.md.
pause
exit /b 1
