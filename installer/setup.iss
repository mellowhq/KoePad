#define AppName "Yamabiko"

[Setup]
AppId={{9883E460-4953-4F81-B305-622FDA009D98}
AppName=やまびこ
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\{#AppName}
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=yes
OutputDir=..\out
OutputBaseFilename=Yamabiko-Setup
SetupIconFile=..\app\icon.ico
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
UninstallDisplayIcon={app}\Yamabiko.exe

[Languages]
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[Files]
Source: "..\dist\Yamabiko\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\やまびこ"; Filename: "{app}\Yamabiko.exe"
Name: "{autodesktop}\やまびこ"; Filename: "{app}\Yamabiko.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Yamabiko.exe"; Description: "{cm:LaunchProgram,やまびこ}"; Flags: nowait postinstall
