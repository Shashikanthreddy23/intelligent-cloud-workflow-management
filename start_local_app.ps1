$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$backend = Join-Path $PSScriptRoot 'backend'
Set-Location $backend

if (-not (Test-Path '.venv')) {
    Write-Host 'Creating virtual environment...'
    python -m venv .venv
}

Write-Host 'Activating virtual environment...'
. .\.venv\Scripts\Activate.ps1

Write-Host 'Installing backend dependencies...'
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

Write-Host 'Starting Flask app...'
python app.py
