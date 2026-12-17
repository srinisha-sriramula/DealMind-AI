@echo off
cd /d "%~dp0"
if not exist .env (
  echo Missing .env file. Copy .env.example to .env and add GROQ_API_KEY first.
  pause
  exit /b 1
)
for /f "usebackq tokens=1,* delims==" %%A in (`findstr /R /V "^[ ]*#" ".env"`) do set "%%A=%%B"
if "%GROQ_API_KEY%"=="replace_with_your_groq_api_key" (
  echo Add your real GROQ_API_KEY to .env first.
  pause
  exit /b 1
)
set HINDSIGHT_API_LLM_PROVIDER=groq
set HINDSIGHT_API_LLM_API_KEY=%GROQ_API_KEY%
set HINDSIGHT_API_LLM_MODEL=%HINDSIGHT_API_LLM_MODEL%
set HINDSIGHT_API_LLM_BASE_URL=https://api.groq.com/openai/v1
echo Starting Hindsight API on http://localhost:8888
call .venv\Scripts\hindsight-api.exe
if errorlevel 1 hindsight-api
pause
