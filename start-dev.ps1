#!/usr/bin/env pwsh
# PowerShell script to start both backend and extension with setup steps
Write-Host "=== Starting thiCodingAssistant ===" -ForegroundColor Cyan

# Load configuration from config.env if it exists
if (Test-Path "$PSScriptRoot\config.env") {
	Write-Host "Loading configuration from config.env..." -ForegroundColor Gray
	Get-Content "$PSScriptRoot\config.env" | ForEach-Object {
		if ($_ -match '^\s*([^#][^=]*)=(.*)$') {
			$name = $matches[1].Trim()
			$value = $matches[2].Trim()
			[Environment]::SetEnvironmentVariable($name, $value, 'Process')
		}
	}
}

Write-Host "`n[0/2] Preparing environment (Node + Python)..." -ForegroundColor Yellow
Push-Location $PSScriptRoot
try {
	npm run install:all | Out-Null
	if ($LASTEXITCODE -ne 0) { throw "Node install failed" }
	npm --prefix extension run build | Out-Null
	if ($LASTEXITCODE -ne 0) { throw "Extension build failed" }
} catch {
	Pop-Location
	Write-Host "`nBuild/setup failed: $($_.Exception.Message)" -ForegroundColor Red
	exit 1
}
Pop-Location

# Ensure Python venv exists and has requirements
if (!(Test-Path "$PSScriptRoot\backend\venv\Scripts\python.exe")) {
	Write-Host "Creating Python virtual environment..." -ForegroundColor Yellow
	Push-Location "$PSScriptRoot\backend"
	py -3 -m venv venv
	if ($LASTEXITCODE -ne 0) {
		Pop-Location
		Write-Host "Failed to create Python venv. Is Python 3 installed?" -ForegroundColor Red
		exit 1
	}
	.\venv\Scripts\pip.exe install -r requirements.txt
	Pop-Location
}

# Set default port if not already set
if (-not $env:PORT) { $env:PORT = "3000" }

# Start backend in a new PowerShell window (may prompt for GROQ_API_KEY on first run)
Write-Host "`n[1/2] Starting Backend Server..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\backend'; .\venv\Scripts\python.exe check_api_key.py; .\venv\Scripts\python.exe app.py"

# Wait for backend to start
Write-Host "Waiting for backend to initialize..." -ForegroundColor Gray
Start-Sleep -Seconds 3

# Start extension development host
Write-Host "`n[2/2] Starting VS Code Extension Host..." -ForegroundColor Yellow
code --extensionDevelopmentPath="$PSScriptRoot\extension" "$PSScriptRoot"

Write-Host "`n✓ Development environment started!" -ForegroundColor Green
Write-Host "  - Backend: http://127.0.0.1:$env:PORT" -ForegroundColor Gray
Write-Host "  - Extension: Running in new VS Code window" -ForegroundColor Gray
Write-Host "`nPress any key to exit this window..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
