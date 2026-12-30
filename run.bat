@echo off
chcp 65001 >nul
cd /d %~dp0
if not exist .venv\Scripts\python.exe (
  echo [run.bat] creating .venv ...
  python -m venv .venv
  .venv\Scripts\python -m pip install --quiet -r requirements.txt
)
.venv\Scripts\python app.py
pause
