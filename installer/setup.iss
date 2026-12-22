#define AppName "KoePad"

[Setup]
AppId={{AD6A3782-2D29-4536-9943-9EC5A6790753}
AppName=KoePad
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\{#AppName}
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=yes
OutputDir=..\out
OutputBaseFilename=KoePad-Setup
SetupIconFile=..\app\icon.ico
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
UninstallDisplayIcon={app}\KoePad.exe

[Languages]
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[Files]
Source: "..\dist\KoePad\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\KoePad"; Filename: "{app}\KoePad.exe"
Name: "{autodesktop}\KoePad"; Filename: "{app}\KoePad.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\KoePad.exe"; Description: "{cm:LaunchProgram,KoePad}"; Flags: nowait postinstall

[Code]
// アンインストールで自動起動の登録も消す
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'KoePad');
end;
