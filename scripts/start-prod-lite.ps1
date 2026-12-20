param(
    [string]$BindHost = "0.0.0.0",
    [int]$Port = 8000,
    [switch]$SkipPreflight
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
$BackendDir = Join-Path $RootDir "backend"
$FrontendIndex = Join-Path $RootDir "frontend\dist\index.html"
$EnvFile = Join-Path $RootDir ".env"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtualenv tidak ditemukan di $VenvPython."
    exit 1
}

if (-not (Test-Path $FrontendIndex)) {
    Write-Error "Build frontend belum ada di $FrontendIndex. Jalankan 'cd frontend; npm run build' terlebih dahulu."
    exit 1
}

if (-not (Test-Path $EnvFile)) {
    Write-Error "File .env belum ada. Jalankan 'python scripts/init_production_env.py --output .env --db sqlite --domain <IP-KANTOR>:$Port' terlebih dahulu."
    exit 1
}

if (-not $SkipPreflight) {
    Write-Host "Menjalankan pemeriksaan preflight..." -ForegroundColor Cyan
    & $VenvPython (Join-Path $RootDir "scripts\preflight_check.py") --env-file $EnvFile
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Preflight check menemukan FAIL. Perbaiki .env sebelum menjalankan server."
        exit $LASTEXITCODE
    }
}

$LanIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } | Select-Object -First 1 -ExpandProperty IPAddress)
Write-Host ""
Write-Host "Menjalankan HR Recruitment Copilot (Mode Produksi Ringan, 1 proses uvicorn)..." -ForegroundColor Green
Write-Host "  Lokal : http://127.0.0.1:$Port" -ForegroundColor Yellow
if ($LanIp) {
    Write-Host "  LAN   : http://${LanIp}:$Port" -ForegroundColor Yellow
}
Write-Host "  Health: http://127.0.0.1:$Port/health" -ForegroundColor Yellow
Write-Host ""

Push-Location $BackendDir
try {
    & $VenvPython -m uvicorn app.main:app --host $BindHost --port $Port --workers 1
} finally {
    Pop-Location
}
