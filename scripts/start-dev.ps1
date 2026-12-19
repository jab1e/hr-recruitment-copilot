param(
    [switch]$SeedDemo
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtualenv tidak ditemukan di $VenvPython. Buat venv & install backend/requirements.txt terlebih dahulu."
    exit 1
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Error "frontend\node_modules belum tersedia. Jalankan 'npm install' di folder frontend terlebih dahulu."
    exit 1
}

if ($SeedDemo) {
    Write-Host "Menjalankan seed data demo..." -ForegroundColor Cyan
    Push-Location $BackendDir
    & $VenvPython (Join-Path $RootDir "scripts\seed_demo.py")
    $seedExit = $LASTEXITCODE
    Pop-Location
    if ($seedExit -ne 0) {
        exit $seedExit
    }
}

Write-Host "Menjalankan Backend (FastAPI) dan Frontend (Vite)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackendDir'; & '$VenvPython' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FrontendDir'; npm run dev"

Write-Host ""
Write-Host "URL Aplikasi :" -ForegroundColor Yellow
Write-Host "  Frontend : http://127.0.0.1:5173"
Write-Host "  API Docs : http://127.0.0.1:8000/docs"
Write-Host ""
Write-Host "Akun Default :" -ForegroundColor Yellow
Write-Host "  HR Admin       : hr@kantor.local / hradmin123"
Write-Host "  Hiring Manager : hm@kantor.local / hm123456"
