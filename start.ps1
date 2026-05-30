param(
    [int]$BackendPort = 18000,
    [int]$FrontendPort = 3000
)

$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "=== Personalized Learning Agent System ===" -ForegroundColor Cyan
Write-Host "Backend Port: $BackendPort"
Write-Host "Frontend Port: $FrontendPort"
Write-Host ""

# Update frontend proxy target
$viteConfig = Join-Path $root "frontend\vite.config.ts"
if (Test-Path $viteConfig) {
    $content = Get-Content $viteConfig -Raw -Encoding UTF8
    $updated = $content -replace "target: 'http://127.0.0.1:\d+'", "target: 'http://127.0.0.1:${BackendPort}'"
    if ($updated -ne $content) {
        Set-Content $viteConfig $updated -Encoding UTF8 -NoNewline
        Write-Host "[config] Frontend proxy updated -> http://127.0.0.1:${BackendPort}" -ForegroundColor Green
    }
}

# Start backend
Write-Host "[backend] Starting backend service..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-NoProfile",
    "-Command",
    "cd '$root\backend'; .\venv\Scripts\Activate.ps1; Write-Host 'Backend running at http://127.0.0.1:${BackendPort}' -ForegroundColor Green; uvicorn main:app --host 127.0.0.1 --port ${BackendPort} --reload"
)

Start-Sleep -Seconds 1

# Start frontend
Write-Host "[frontend] Starting frontend service..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-NoProfile",
    "-Command",
    "cd '$root\frontend'; Write-Host 'Frontend running...' -ForegroundColor Green; npm run dev"
)

Start-Sleep -Seconds 3

Write-Host ""
Write-Host "=== Startup Complete ===" -ForegroundColor Cyan
Write-Host "Backend: http://localhost:${BackendPort}/docs" -ForegroundColor Green
Write-Host "Frontend: http://localhost:${FrontendPort}" -ForegroundColor Green
Write-Host ""
Write-Host "To stop: close the two opened terminal windows." -ForegroundColor Gray
