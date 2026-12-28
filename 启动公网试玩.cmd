@echo off
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" -B -X utf8 trial.py --public
pause
