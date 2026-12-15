# AURIC One-Command Local Launcher (Windows PowerShell)
# Copyright (c) Dev Kumar Sharma (Team The Orchestrators · AUreka 2026 Track UC2)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendPython = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
$UvicornExe = Join-Path $RepoRoot "backend\.venv\Scripts\uvicorn.exe"

if (-not (Test-Path $BackendPython)) {
    Write-Host "[AURIC] Creating Python 3.12 virtualenv via uv..." -ForegroundColor Yellow
    uv venv (Join-Path $RepoRoot "backend\.venv") --python 3.12
    uv pip install --python $BackendPython -e "$RepoRoot\backend[dev]"
}

if (-not (Test-Path (Join-Path $RepoRoot "frontend\node_modules"))) {
    Write-Host "[AURIC] Installing frontend npm dependencies..." -ForegroundColor Yellow
    npm --prefix (Join-Path $RepoRoot "frontend") install
}

Write-Host "[AURIC] Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$RepoRoot\backend'; & '$UvicornExe' app.api.main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "[AURIC] Starting Next.js Workbench on http://127.0.0.1:3000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$RepoRoot\frontend'; npm run dev"

Write-Host "[AURIC] Open http://127.0.0.1:3000 in your browser." -ForegroundColor Magenta
