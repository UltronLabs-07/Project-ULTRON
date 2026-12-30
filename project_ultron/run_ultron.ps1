$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "[PROJECT ULTRON] Creating virtual environment..." -ForegroundColor Red
    if (Get-Command py -ErrorAction SilentlyContinue) {
        py -3.13 -m venv .venv
    } else {
        python -m venv .venv
    }
    Write-Host "[PROJECT ULTRON] Installing dependencies..." -ForegroundColor Red
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -r requirements.txt
}

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
}

Write-Host "[PROJECT ULTRON] Initializing desktop core..." -ForegroundColor Red
& $venvPython main.py
