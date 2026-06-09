# start.ps1
# Start the DumpIQ V2 Simulation Services using the workspace virtual environment

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "                Starting DumpIQ V2 Services               " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# Virtual Environment Python Path
$VenvPython = "$PSScriptRoot\venv\Scripts\python.exe"

# Start DumpMap Server (Port 8000)
Write-Host "Starting DumpMap central authority on Port 8000..." -ForegroundColor Green
$DumpMapProc = Start-Process $VenvPython -ArgumentList "dumpmap_server/server.py" -PassThru -NoNewWindow

# Wait 3 seconds for server to initialize
Start-Sleep -Seconds 3

# Start Truck Agent Server (Port 8001)
Write-Host "Starting Truck Agent server on Port 8001..." -ForegroundColor Green
$TruckProc = Start-Process $VenvPython -ArgumentList "truck_agent_server/server.py" -PassThru -NoNewWindow

# Start React Frontend
Write-Host "Starting Vite development server for React UI..." -ForegroundColor Green
Set-Location frontend
$ViteProc = Start-Process npm.cmd -ArgumentList "run dev -- --open" -PassThru -NoNewWindow
Set-Location ..

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "All services launched." -ForegroundColor Cyan
Write-Host "DumpMap API: http://localhost:8000" -ForegroundColor Yellow
Write-Host "Truck API: http://localhost:8001" -ForegroundColor Yellow
Write-Host "Press Ctrl+C in this terminal to exit." -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# Keep script running and handle cleanup on exit
try {
    while ($true) {
        Start-Sleep -Seconds 1
    }
} finally {
    Write-Host "Stopping all background services..." -ForegroundColor Red
    Stop-Process -Id $DumpMapProc.Id -ErrorAction SilentlyContinue
    Stop-Process -Id $TruckProc.Id -ErrorAction SilentlyContinue
    Stop-Process -Id $ViteProc.Id -ErrorAction SilentlyContinue
    Write-Host "Shutdown complete." -ForegroundColor Green
}
