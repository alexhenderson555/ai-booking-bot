@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo Синк demo-chat.local.js из .env ...
python tools\sync_landing_demo.py
if errorlevel 1 exit /b 1
echo.
echo Запуск бота (API :8787) и лендинга (:8080). Стоп: Ctrl+C
echo Открой в браузере: http://127.0.0.1:8080/#demo-chat
echo.
python tools\start_landing_demo.py
