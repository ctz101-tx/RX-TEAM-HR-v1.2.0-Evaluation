$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env"; throw "Edit .env and set strong unique DJANGO_SECRET_KEY and POSTGRES_PASSWORD, then rerun." }
$envText = Get-Content ".env" -Raw
if ($envText -match "CHANGE_ME") { throw "Replace all CHANGE_ME values in .env before deployment." }
docker compose --env-file .env -f infrastructure\docker-compose.yml up -d --build
Write-Host "API starting at http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "Create the initial admin with: docker compose --env-file .env -f infrastructure\docker-compose.yml exec api python manage.py bootstrap_admin --generate-password" -ForegroundColor Yellow
