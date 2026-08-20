; 米游社自动签到助手 - Inno Setup 安装脚本
; 编译：ISCC.exe packaging\installer.iss

#define MyAppName "米游社自动签到助手"
#define MyAppVersion "1.3.5"
#define MyAppPublisher "MysSign"
#define MyAppExeName "MysSign.exe"

[Setup]
AppId={{B7E0C4A2-3F1D-4E6A-9B7C-2D8E5F1A6C34}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\米游社签到助手
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=米游社签到助手-Setup-{#MyAppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\MysSign\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\MysSign-cli\*"; DestDir: "{app}\cli"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\docs\CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\docs\01-设计方案.md"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\docs\02-API接口手册.md"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\docs\03-用户使用手册.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{autoprograms}\{#MyAppName}\命令行工具"; Filename: "{app}\cli\MysSign-cli.exe"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent
