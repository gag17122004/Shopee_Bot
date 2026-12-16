@echo off
cd /d "%~dp0"
if not exist venv (
  python -m venv venv
  call venv\Scripts\activate
  pip install -r requirements.txt
  playwright install chromium
) else (
  call venv\Scripts\activate
)
:loop
python bot.py
if %errorlevel%==2 (
  echo O bot parou porque a Shopee pediu verificacao. Resolva no navegador e abra de novo.
  pause
  exit /b 2
)
echo Bot parou. Reiniciando em 30s...
timeout /t 30 /nobreak >nul
goto loop
