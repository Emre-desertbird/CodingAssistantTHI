@echo off
REM THI Coding Assistant - Extension Only
REM Start the VS Code extension without backend
REM Useful for frontend development when backend is already running

echo.
echo ========================================
echo  THI Coding Assistant - Extension Only
echo ========================================
echo.
echo Starting VS Code extension...

REM Compile the extension, then open VS Code with the workspace folder
cd /d %~dp0extension
call npm run compile
code --extensionDevelopmentPath="%~dp0extension" "%~dp0"

echo.
echo Extension started!
echo Note: Make sure backend is running separately if you need code review functionality.
echo.
