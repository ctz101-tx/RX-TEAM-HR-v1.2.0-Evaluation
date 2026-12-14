$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
if (-not (Test-Path ".venv\Scripts\Activate.ps1")) { throw "Run scripts\setup-windows.ps1 first." }
& .\.venv\Scripts\Activate.ps1
$env:DATABASE_ENGINE = "sqlite"
$env:DJANGO_DEBUG = "1"
Push-Location backend
python manage.py makemigrations core
python manage.py migrate
python manage.py check
python manage.py test core
Pop-Location
