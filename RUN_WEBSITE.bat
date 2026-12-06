@echo off
title NIMACT Advanced Calculator - Website
cd /d "%~dp0"
set "PY=C:\Program Files (x86)\Microsoft Visual Studio\Shared\Python39_64\python.exe"
if not exist "%PY%" set "PY=python"
echo ============================================
echo   NIMACT Advanced Calculator - Website
echo ============================================
"%PY%" --version
if errorlevel 1 (
  echo Python 3.9 nahi mila. Python ka sahi path set karein.
  pause
  exit /b 1
)
echo.
echo Installing website packages...
"%PY%" -m pip install --upgrade pip
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Package installation failed. Internet check karein.
  pause
  exit /b 1
)
echo.
echo Website starting...
echo Browser mein http://127.0.0.1:5000 kholein.
start "" http://127.0.0.1:5000
"%PY%" app.py
pause
