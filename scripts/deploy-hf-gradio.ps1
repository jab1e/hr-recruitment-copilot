param(
    [string]$SpaceRepo = "toskakahve/hr-recruitment-copilot",
    [string]$Title = "HR Recruitment Copilot"
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$TempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("hf-gradio-" + [System.Guid]::NewGuid().ToString("N").Substring(0, 8))

Write-Host "Menyiapkan build frontend dengan VITE_DEMO_MODE=true..." -ForegroundColor Cyan
Push-Location (Join-Path $RootDir "frontend")
$env:VITE_DEMO_MODE = "true"
npm run build
$buildExit = $LASTEXITCODE
Remove-Item Env:VITE_DEMO_MODE -ErrorAction SilentlyContinue
Pop-Location
if ($buildExit -ne 0) {
    throw "Frontend build gagal."
}

Write-Host "Menyiapkan paket Hugging Face Space (Gradio SDK) di $TempDir..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force $TempDir | Out-Null

try {
    Copy-Item -Recurse (Join-Path $RootDir "backend\app") (Join-Path $TempDir "backend\app")
    New-Item -ItemType Directory -Force (Join-Path $TempDir "backend\data\cv_files") | Out-Null
    New-Item -ItemType Directory -Force (Join-Path $TempDir "scripts") | Out-Null
    Copy-Item (Join-Path $RootDir "scripts\seed_demo.py") (Join-Path $TempDir "scripts\seed_demo.py")
    New-Item -ItemType Directory -Force (Join-Path $TempDir "frontend") | Out-Null
    Copy-Item -Recurse (Join-Path $RootDir "frontend\dist") (Join-Path $TempDir "frontend\dist")

    $Reqs = (Get-Content (Join-Path $RootDir "backend\requirements.txt") -Raw).TrimEnd()
    Set-Content -Path (Join-Path $TempDir "requirements.txt") -Value ($Reqs + "`ngradio>=5.0.0`n") -Encoding UTF8

    $AppPy = @"
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
os.chdir(BACKEND_DIR)
sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("APP_ENV", "production")
os.environ.setdefault("DEMO_MODE", "true")
os.environ.setdefault("AI_PROVIDER", "mock")
os.environ.setdefault("DATABASE_URL", "sqlite:///./data/hr_copilot.db")
os.environ.setdefault("STORAGE_DIR", "./data/cv_files")
if not os.environ.get("APP_SECRET_KEY"):
    os.environ["APP_SECRET_KEY"] = os.urandom(36).hex()

if os.environ.get("DEMO_MODE") == "true":
    subprocess.run([sys.executable, str(ROOT / "scripts" / "seed_demo.py")], check=False)

import gradio as gr
import uvicorn
from app.main import app as fastapi_app

with gr.Blocks(title="HR Recruitment Copilot Status") as status_ui:
    gr.Markdown(
        "# HR Recruitment & Operations Copilot\n"
        "Aplikasi utama berjalan di root `/` (React SPA + FastAPI API `/api/*`).\n\n"
        "- **HR Admin Demo**: ``hr@kantor.local`` / ``hradmin123``\n"
        "- **Hiring Manager Demo**: ``hm@kantor.local`` / ``hm123456``\n"
    )

# Move SPA catch-all route to the end so /gradio stays reachable
spa_routes = [r for r in fastapi_app.router.routes if getattr(r, "name", "") == "serve_spa"]
for r in spa_routes:
    fastapi_app.router.routes.remove(r)

app = gr.mount_gradio_app(fastapi_app, status_ui, path="/gradio")
for r in spa_routes:
    app.router.routes.append(r)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    uvicorn.run(app, host="0.0.0.0", port=port, workers=1)
"@
    Set-Content -Path (Join-Path $TempDir "app.py") -Value $AppPy -Encoding UTF8

    $ReadmeContent = @"
---
title: $Title
emoji: 💼
colorFrom: indigo
colorTo: blue
sdk: gradio
app_file: app.py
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
    git commit -m "Deploy HR Recruitment Copilot demo to Hugging Face Spaces (Gradio)" | Out-Null
    $RemoteUrl = "https://huggingface.co/spaces/$SpaceRepo"
    git remote add space $RemoteUrl
    Write-Host "Push ke $RemoteUrl ..." -ForegroundColor Yellow
    git push --force space main
    Pop-Location

    Write-Host ""
    Write-Host "Berhasil push ke Hugging Face Space: $RemoteUrl" -ForegroundColor Green
    Write-Host "Live URL: https://$($SpaceRepo.Replace('/', '-')).hf.space" -ForegroundColor Cyan
} finally {
    if (Test-Path $TempDir) {
        Remove-Item -Recurse -Force $TempDir -ErrorAction SilentlyContinue
    }
}
