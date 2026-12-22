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
Name: "vbcable"; Description: "VB-CABLE も入れる（通話に声を流すのに必要。VB-Audio社のドネーションウェア www.vb-cable.com）"; Check: CanInstallCable

[Files]
Source: "..\dist\KoePad\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
; VB-CABLE の配布パックは改造せずそのまま入れる（ビルド時に公式サイトから取得）
Source: "..\vbcable\*"; DestDir: "{tmp}\vbcable"; Flags: dontcopy recursesubdirs

[Icons]
Name: "{autoprograms}\KoePad"; Filename: "{app}\KoePad.exe"
Name: "{autodesktop}\KoePad"; Filename: "{app}\KoePad.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\KoePad.exe"; Description: "{cm:LaunchProgram,KoePad}"; Flags: nowait postinstall

[Code]
var
  CableAdded: Boolean;

function CableInstalled: Boolean;
var
  Found: TFindRec;
begin
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\VBAudioVACMME');
  if (not Result) and FindFirst(ExpandConstant('{sys}\drivers\vbaudio_cable*.sys'), Found) then
  begin
    Result := True;
    FindClose(Found);
  end;
end;

// 自動更新（サイレント実行）では管理者の確認や再起動を出さない
function CanInstallCable: Boolean;
begin
  Result := (not WizardSilent) and (not CableInstalled);
end;

// ドライバーの追加だけ管理者権限がいるので、そこだけ昇格して実行する
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  if not WizardIsTaskSelected('vbcable') then
    Exit;
  ExtractTemporaryFiles('{tmp}\vbcable\*');
  if ShellExec('runas', ExpandConstant('{tmp}\vbcable\VBCABLE_Setup_x64.exe'), '-i -h',
       ExpandConstant('{tmp}\vbcable'), SW_SHOW, ewWaitUntilTerminated, Code) then
    CableAdded := True
  else
    MsgBox('VB-CABLE は入りませんでした。KoePad はこのまま入ります。' + #13#10 +
           '後から www.vb-cable.com で入れられます。', mbInformation, MB_OK);
end;

function NeedRestart: Boolean;
begin
  Result := CableAdded;
end;

// アンインストールで自動起動の登録も消す
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'KoePad');
end;
