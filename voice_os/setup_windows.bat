@echo off
setlocal
cd /d E:\voice_os

echo === Voice OS Windows Setup ===
where py >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python launcher 'py' not found. Install Python 3.12 ^(recommended^) or 3.15.
  pause
  exit /b 1
)

echo Checking available Python versions...
py --list

REM Prefer Python 3.12 if installed (reliable wheels for PyQt6, pygame, faster-whisper/ctranslate2).
py -3.12 --version >nul 2>nul
if not errorlevel 1 (
  echo Creating .venv with Python 3.12...
  py -3.12 -m venv .venv
) else (
  echo Python 3.12 not found. Falling back to default Python launcher...
  py -m venv .venv
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo.
echo Optional fallback: faster-whisper ^(CPU int8^). Skip if using OpenWhispr desktop bridge.
choice /M "Attempt to install faster-whisper now"
if errorlevel 2 goto skip_fw
python -m pip install faster-whisper
if errorlevel 1 (
  echo [WARNING] faster-whisper failed to install ^(likely missing ctranslate2 wheel for your Python version^).
  echo OpenWhispr local CLI or Python 3.12 venv is recommended.
)
:skip_fw

echo.
echo Running unit tests...
python -m unittest discover -s tests -v
echo.
echo Setup complete. Next: set GEMINI_API_KEY and run run_windows.bat
pause
