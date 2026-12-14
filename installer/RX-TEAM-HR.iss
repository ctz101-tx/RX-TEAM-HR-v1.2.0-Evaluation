#define AppName "RX-TEAM HR"
#define AppVersion "1.2.0"
#define AppPublisher "CRZ101"
#define AppExeName "rx_team_hr.exe"
[Setup]
AppId={{B3E25D2B-7B4C-4F6A-9A42-6F6D2E7A1200}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\RX-TEAM HR
DefaultGroupName=RX-TEAM HR
OutputDir=..\dist\installer
OutputBaseFilename=RX-TEAM-HR-Setup-{#AppVersion}-x64
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked
[Files]
Source: "..\desktop\build\windows\x64\runner\Release\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\RX-TEAM HR"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\RX-TEAM HR"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon
[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch RX-TEAM HR"; Flags: postinstall nowait skipifsilent
