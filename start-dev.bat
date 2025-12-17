@echo off
REM Batch script to start both backend and extension
echo ===================================
echo Starting thiCodingAssistant
echo ===================================
echo.

echo [1/2] Starting Backend Server...
start "Backend Server" cmd /k "cd /d %~dp0backend && venv\Scripts\python.exe check_api_key.py && venv\Scripts\python.exe app.py"

echo Waiting for backend to initialize...
timeout /t 3 /nobreak >nul

echo.
echo [2/2] Starting VS Code Extension Host...
cd /d %~dp0extension
code --extensionDevelopmentPath=%~dp0extension

echo.
echo ===================================
echo Development environment started!
echo   - Backend: http://127.0.0.1:3000
echo   - Extension: Running in new VS Code window
echo ===================================
echo.
pause
