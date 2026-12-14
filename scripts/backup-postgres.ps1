param([string]$OutputDirectory = ".\backups")
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
if (-not (Test-Path ".env")) { throw ".env file not found." }
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$file = Join-Path $OutputDirectory "rxteam-hr-$stamp.dump"
$command = "docker compose --env-file .env -f infrastructure\docker-compose.yml exec -T db pg_dump -U rxteam -Fc rxteam_hr > `"$file`""
cmd.exe /c $command
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $file) -or (Get-Item $file).Length -lt 100) { throw "Database backup failed or output is unexpectedly small." }
Write-Host "Backup created: $file" -ForegroundColor Green
Write-Host "Copy this file to encrypted off-device storage and periodically test restoration." -ForegroundColor Yellow
