@echo off
echo Starting OFA Veille Frontend...
cd /d "%~dp0frontend"
call npm install
call npm run dev
