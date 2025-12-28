@echo off
REM Batch script to start both backend and extension
echo ===================================
echo Starting thiCodingAssistant
echo ===================================
echo.

REM Load configuration from config.env if it exists
if exist "%~dp0config.env" (
	echo Loading configuration from config.env...
	for /f "usebackq tokens=1,* delims==" %%a in ("%~dp0config.env") do (
		set "line=%%a"
		if not "!line:~0,1!"=="#" if not "%%a"=="" set "%%a=%%b"
	)
)

echo [0/2] Preparing environment (Node + Python)...
REM Install Node deps (root + extension) and build extension assets
pushd %~dp0
call npm run install:all >nul 2>&1
if errorlevel 1 (
	echo Failed to install Node dependencies. Ensure Node.js and npm are installed.
	goto :end
)
call npm --prefix extension run build >nul 2>&1
if errorlevel 1 (
	echo Extension build failed. See extension build output for details.
	goto :end
)
popd

REM Ensure Python venv exists and has requirements
if not exist "%~dp0backend\venv\Scripts\python.exe" (
	echo Creating Python virtual environment...
	pushd "%~dp0backend"
	py -3 -m venv venv
	if errorlevel 1 (
		echo Failed to create Python venv. Is Python 3 installed and on PATH?
		popd
		goto :end
	)
	call venv\Scripts\pip.exe install -r requirements.txt
	popd
)

REM Set default port if not already set
if not defined PORT set PORT=3000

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
echo   - Backend: http://127.0.0.1:%PORT%
echo   - Extension: Running in new VS Code window
echo ===================================
echo.

:end
pause
