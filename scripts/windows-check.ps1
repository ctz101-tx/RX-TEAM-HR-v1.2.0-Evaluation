$ErrorActionPreference = "Continue"
Write-Host "=== RX-TEAM HR Environment Check ===" -ForegroundColor Green
flutter --version
flutter doctor -v
py -3.12 --version
git --version
docker --version
docker compose version
