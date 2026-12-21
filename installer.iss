[Setup]
AppName=Formulate
AppVersion=1.0
DefaultDirName={autopf}\Formulate
DefaultGroupName=Formulate
UninstallDisplayIcon={app}\Formulate.exe
SetupIconFile=C:\gform\app_icon.ico
OutputDir=Output
OutputBaseFilename=Formulate_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "C:\gform\dist\Formulate\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Formulate"; Filename: "{app}\Formulate.exe"
Name: "{autodesktop}\Formulate"; Filename: "{app}\Formulate.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkablealone

[Run]
Filename: "{app}\Formulate.exe"; Description: "{cm:LaunchProgram,Formulate}"; Flags: nowait postinstall skipifsilent
