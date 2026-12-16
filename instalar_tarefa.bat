@echo off
rem Cria a tarefa que abre o bot sempre que voce entrar no Windows
schtasks /Create /TN "Bot Shopee PRATIK" /TR "\"%~dp0iniciar_bot.bat\"" /SC ONLOGON /RL LIMITED /F
if %errorlevel%==0 (echo Tarefa criada.) else (echo Falhou. Abra como administrador.)
pause
