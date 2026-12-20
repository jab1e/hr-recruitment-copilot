param(
    [Parameter(Mandatory = $true)]
    [string]$SpaceRepo,
    [string]$Title = "HR Recruitment Copilot"
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$TempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("hf-space-" + [System.Guid]::NewGuid().ToString("N").Substring(0, 8))

Write-Host "Menyiapkan repo Hugging Face Space sementara di $TempDir..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force $TempDir | Out-Null

try {
    Copy-Item (Join-Path $RootDir "Dockerfile") $TempDir
    Copy-Item -Recurse (Join-Path $RootDir "backend") (Join-Path $TempDir "backend")
    Copy-Item -Recurse (Join-Path $RootDir "frontend") (Join-Path $TempDir "frontend")
    New-Item -ItemType Directory -Force (Join-Path $TempDir "scripts") | Out-Null
    Copy-Item (Join-Path $RootDir "scripts\seed_demo.py") (Join-Path $TempDir "scripts\seed_demo.py")

    # Bersihkan folder berat/rahasia agar upload ke Space ringan dan aman
    foreach ($p in @(
        "backend\data",
        "backend\tests",
        "backend\.pytest_cache",
        "frontend\node_modules",
        "frontend\dist",
        "frontend\e2e"
    )) {
        $target = Join-Path $TempDir $p
        if (Test-Path $target) {
            Remove-Item -Recurse -Force $target
        }
    }

    $ReadmeContent = @"
---
title: $Title
emoji: 💼
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# $Title

Demo publik **HR Recruitment & Operations Copilot** (FastAPI + React + TypeScript + SQLAlchemy + Tailwind).

- Source code: https://github.com/jab1e/hr-recruitment-copilot
- **HR Admin Demo**: ``hr@kantor.local`` / ``hradmin123``
- **Hiring Manager Demo**: ``hm@kantor.local`` / ``hm123456``
"@
    Set-Content -Path (Join-Path $TempDir "README.md") -Value $ReadmeContent -Encoding UTF8

    Push-Location $TempDir
    git init -b main | Out-Null
    git add .
    git commit -m "Deploy HR Recruitment Copilot demo to Hugging Face Spaces" | Out-Null
    $RemoteUrl = "https://huggingface.co/spaces/$SpaceRepo"
    git remote add space $RemoteUrl
    Write-Host "Push ke $RemoteUrl ..." -ForegroundColor Yellow
    git push --force space main
    Pop-Location

    Write-Host ""
    Write-Host "Berhasil push ke Hugging Face Space: $RemoteUrl" -ForegroundColor Green
    Write-Host "Pastikan di Settings -> Variables and secrets Space sudah diisi:" -ForegroundColor Cyan
    Write-Host "  APP_ENV = production"
    Write-Host "  DEMO_MODE = true"
    Write-Host "  AI_PROVIDER = mock"
    Write-Host "  PORT = 7860"
    Write-Host "  APP_SECRET_KEY = <string acak minimal 32 karakter> (Secret)"
} finally {
    if (Test-Path $TempDir) {
        Remove-Item -Recurse -Force $TempDir -ErrorAction SilentlyContinue
    }
}
