$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
if (-not (Test-Path ".venv\Scripts\Activate.ps1")) { throw "Run scripts\setup-windows.ps1 first." }
& .\.venv\Scripts\Activate.ps1
Set-Location backend
python manage.py runserver 127.0.0.1:8000
