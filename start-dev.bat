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
REM Open the repo folder as a workspace so the extension sees it
REM and run the extension in development mode at the same time.
code --extensionDevelopmentPath=%~dp0extension "%~dp0"

echo.
echo ===================================
echo Development environment started!
echo   - Backend: http://127.0.0.1:3000
echo   - Extension: Running in new VS Code window
echo ===================================
echo.
pause
