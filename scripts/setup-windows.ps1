$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
Write-Host "RX-TEAM HR setup" -ForegroundColor Green
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env"; throw "Created .env. Edit DJANGO_SECRET_KEY and POSTGRES_PASSWORD, set POSTGRES_HOST=127.0.0.1, then rerun." }
$envText = Get-Content ".env" -Raw
if ($envText -match "CHANGE_ME") { throw "Replace all CHANGE_ME values in .env before setup." }
if (-not (Test-Path ".venv")) { py -3.12 -m venv .venv }
& .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
Write-Host "Ensure PostgreSQL is running and POSTGRES_HOST/credentials in .env are correct." -ForegroundColor Yellow
Push-Location backend
python manage.py makemigrations core
python manage.py migrate
python manage.py check
python manage.py bootstrap_admin
Pop-Location
Write-Host "Setup complete. Start the API with scripts\run-api-windows.ps1" -ForegroundColor Green
