; Installatore di Viva voce per Windows (Inno Setup 6).
; Si installa per il solo utente: niente permessi di amministratore. I dati restano in %USERPROFILE%\VivaVoce.
; Costruzione: ISCC.exe /DAppVersion=1.1.0 packaging\windows\VivaVoce.iss   (dopo PyInstaller)
#ifndef AppVersion
  #define AppVersion "1.2.1"
#endif

[Setup]
AppId={{4F7C2A9E-3B1D-4C8A-9E5F-6A2B8D1C7E30}
AppName=Viva voce
AppVersion={#AppVersion}
AppVerName=Viva voce {#AppVersion}
AppPublisher=Viva voce
DefaultDirName={autopf}\Viva voce
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=Viva voce Setup
SetupIconFile=..\icona.ico
UninstallDisplayIcon={app}\VivaVoce.exe
UninstallDisplayName=Viva voce
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=force
RestartApplications=no

[Languages]
Name: "italiano"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "Crea un'icona sul desktop"; GroupDescription: "Icone:"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\..\dist\VivaVoce\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Viva voce"; Filename: "{app}\VivaVoce.exe"
Name: "{autodesktop}\Viva voce"; Filename: "{app}\VivaVoce.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\VivaVoce.exe"; Description: "Apri Viva voce"; Flags: nowait postinstall skipifsilent
