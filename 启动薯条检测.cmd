@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    uv venv --python 3.12 .venv
    if errorlevel 1 goto failed
    uv pip install --python .venv\Scripts\python.exe -r requirements.txt
    if errorlevel 1 goto failed
)
if not exist "dist\index.html" (
    call npm ci --no-audit --no-fund
    if errorlevel 1 goto failed
    call npm run build
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" setup_models.py
if errorlevel 1 goto failed
echo FriesDetect - http://127.0.0.1:8371
echo Close this window to stop the server if you started it here.
".venv\Scripts\python.exe" app.py --open
if errorlevel 1 goto failed
exit /b 0
:failed
echo Could not start FriesDetect. See README.md.
pause
exit /b 1
