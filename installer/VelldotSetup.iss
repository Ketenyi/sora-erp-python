; Closed-distribution Velldot ERP installer.

#define AppName "Velldot ERP"
#define AppPublisher "Overdott Technologies Limited"
#define AppVersion "1.0.0"
#define AppExeName "VelldotSetup.exe"

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\VELLDOT\ERP
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir=..\dist
OutputBaseFilename=VelldotERP-{#AppVersion}-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
SetupIconFile=..\static\brand\velldot-mark.ico
WizardSmallImageFile=..\static\brand\velldot-mark.png

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Files]
Source: "..\dist\VelldotSetup\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\VelldotSetup\VelldotSetup.exe"; DestDir: "{app}"; DestName: "VelldotSetup.exe"; Flags: ignoreversion
Source: "..\dist\VelldotERP\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\VelldotERP.exe"; DestDir: "{app}"; DestName: "VelldotERP.exe"; Flags: ignoreversion
Source: "..\dist\VelldotERP.xml"; DestDir: "{app}"; DestName: "VelldotERP.xml"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Run database and organization setup"; Flags: runascurrentuser postinstall skipifsilent
