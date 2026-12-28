@echo off
setlocal
cd /d "%~dp0"
".venv\Scripts\python.exe" -B -X utf8 app.py --inbox
if errorlevel 1 pause
