@echo off
echo ========================================================
echo Demarrage de l'API Interview Planner (Port 8001)
echo ========================================================
cd /d "%~dp0"
..\myenv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
pause
