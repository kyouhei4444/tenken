; インストーラーの定義（Inno Setup 6）。pc/build.py から使う。UTF-8（BOM 付き）で保存すること。
; 管理者の権限は不要。そのパソコンを使っている人の分だけに入る。登録と点検データには触れない。
[Setup]
AppId={{7B0E6C52-6D0B-4C1B-9B52-0B7A3E5D9A41}
AppName=工事点検アプリ
AppVersion={#Ver}
AppVerName=工事点検アプリ {#Ver}
AppPublisherURL=https://github.com/kyouhei4444/tenken
VersionInfoVersion={#Ver}
PrivilegesRequired=lowest
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DefaultDirName={autopf}\KojiTenken
DisableDirPage=yes
DisableProgramGroupPage=yes
AppMutex=KojiTenkenApp
SetupIconFile=..\icons\app.ico
UninstallDisplayIcon={app}\工事点検アプリ.exe
OutputDir=..\release
OutputBaseFilename=koji-tenken-setup
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[Files]
Source: "工事点検アプリ.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\工事点検アプリ"; Filename: "{app}\工事点検アプリ.exe"
Name: "{autodesktop}\工事点検アプリ"; Filename: "{app}\工事点検アプリ.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\工事点検アプリ.exe"; Description: "{cm:LaunchProgram,工事点検アプリ}"; Flags: nowait postinstall skipifsilent
