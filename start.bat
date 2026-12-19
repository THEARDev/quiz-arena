@echo off
title QUIZ GAME SERVER
cd /d "%~dp0"

echo ===============================
echo  Cleaning old server (if any)...
echo ===============================
:: Purane atke hue python process ko band karo
taskkill /F /IM python.exe >nul 2>&1
timeout /t 1 /nobreak >nul

call venv\Scripts\activate.bat

echo ===============================
echo  Quiz Game Server Starting...
echo ===============================
echo  Browser opening in 2 seconds...
echo ===============================

:: Browser kholo
start "" "http://localhost:5000"

:: Server chalao
python app.py

pause