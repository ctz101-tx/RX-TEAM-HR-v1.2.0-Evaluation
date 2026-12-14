$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $ProjectRoot "desktop")
if (-not (Get-Command flutter -ErrorAction SilentlyContinue)) { throw "Flutter SDK is required." }
if (-not (Test-Path "windows\CMakeLists.txt")) { flutter create --platforms=windows . }
flutter pub get
flutter analyze
flutter test
flutter build windows --release
Write-Host "Build output: desktop\build\windows\x64\runner\Release" -ForegroundColor Green
Write-Host "This output is unsigned. Complete code signing and clean-machine acceptance tests before customer delivery." -ForegroundColor Yellow
