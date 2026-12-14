# Windows Installer Build

1. Build the Flutter Windows release using `scripts/build-windows.ps1`.
2. Confirm the output directory `desktop/build/windows/x64/runner/Release` contains `rx_team_hr.exe` and all runtime files.
3. Install Inno Setup 6 and compile `installer/RX-TEAM-HR.iss`.
4. Test install, launch, repair/upgrade, uninstall, and reinstall on a clean Windows 11 x64 VM.
5. Test Windows 10 only if it remains in the supported product matrix.
6. Sign the executable and setup package with an organization-controlled code-signing certificate.

The installer does not bundle or install the Django/PostgreSQL server. The customer deployment guide must provision the server separately or a future all-in-one installer must be engineered and tested.
