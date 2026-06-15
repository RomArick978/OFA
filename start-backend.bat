@echo off
echo Starting OFA Veille Backend...
cd /d "%~dp0backend"
py -m pip install -r requirements.txt -q
py -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
