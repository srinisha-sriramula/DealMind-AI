@echo off                                                            

cd /d "%~dp0"
echo ==========================================
echo DealMind AI - Windows first-time setup
echo ==========================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found. Install Python 3.11 or 3.12 from https://www.python.org/downloads/
  pause
  exit /b 1
)
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js was not found. Install Node.js LTS from https://nodejs.org/
  pause
  exit /b 1
)
if not exist .venv py -3.11 -m venv .venv
if errorlevel 1 (
  echo Could not create Python 3.11 environment. Try: py -3 -m venv .venv
  pause
  exit /b 1
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
pip install hindsight-api
if errorlevel 1 (
  echo Hindsight installation failed. See README troubleshooting and official docs.
  pause
  exit /b 1
)
cd frontend
call npm install
if errorlevel 1 (
  echo Frontend dependencies could not be installed.
  pause
  exit /b 1
)
cd ..
if not exist .env copy .env.example .env
echo.
echo Setup finished. Edit .env and add your Groq API key.
echo Then open start_hindsight.bat, backend\run_backend.bat and frontend\run_frontend.bat in separate terminals.
pause
