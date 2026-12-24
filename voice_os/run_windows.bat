@echo off
setlocal
cd /d E:\voice_os

if not exist .venv\Scripts\python.exe (
  echo [ERROR] Virtual environment not found. Run setup_windows.bat first.
  pause
  exit /b 1
)

if "%GEMINI_API_KEY%"=="" (
  echo [WARNING] GEMINI_API_KEY is not set in this shell.
  echo Set it temporarily with: set GEMINI_API_KEY=your_ai_studio_key
  echo Dictation works locally without a key; Gemini agents require GEMINI_API_KEY.
)

.venv\Scripts\python.exe app.py
