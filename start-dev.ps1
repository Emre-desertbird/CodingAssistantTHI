# PowerShell script to start both backend and extension
Write-Host "=== Starting thiCodingAssistant ===" -ForegroundColor Cyan

# Start backend in a new PowerShell window
Write-Host "`n[1/2] Starting Backend Server..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\backend'; .\venv\Scripts\python.exe check_api_key.py; .\venv\Scripts\python.exe app.py"

# Wait for backend to start
Write-Host "Waiting for backend to initialize..." -ForegroundColor Gray
Start-Sleep -Seconds 3

# Start extension development host
Write-Host "`n[2/2] Starting VS Code Extension Host..." -ForegroundColor Yellow
Set-Location "$PSScriptRoot\extension"
code --extensionDevelopmentPath="$PSScriptRoot\extension"

Write-Host "`n✓ Development environment started!" -ForegroundColor Green
Write-Host "  - Backend: http://127.0.0.1:3000" -ForegroundColor Gray
Write-Host "  - Extension: Running in new VS Code window" -ForegroundColor Gray
Write-Host "`nPress any key to exit this window..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
