#ifndef MyAppVersion
#define MyAppVersion "0.1.0"
#endif

#define MyAppName "EnjoySoundValue Local"
#define MyAppExeName "EnjoySoundValueLocal.exe"

[Setup]
AppId={{7C3E9A14-2B58-4F0D-9E61-8A4D6C1B0F27}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=EnjoyDamul
DefaultDirName={localappdata}\EnjoySoundValue\Companion
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=EnjoySoundValueLocal-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
LicenseFile=INSTALL_NOTICE.txt
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Files]
Source: "dist\EnjoySoundValueLocal\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "로컬 서버를 지금 실행"; Flags: nowait postinstall skipifsilent
