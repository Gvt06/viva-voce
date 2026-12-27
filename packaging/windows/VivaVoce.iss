; Installatore di Viva voce per Windows (Inno Setup 6).
; Si installa per il solo utente: niente permessi di amministratore. I dati restano in %USERPROFILE%\VivaVoce.
; Nome e versione stanno in vv/nome.py e vv/server.py: li passano packaging\costruisci-windows.ps1 e GitHub.
; Costruzione a mano, dopo PyInstaller: ISCC.exe "/DNome=..." /DAppVersion=... packaging\windows\VivaVoce.iss
#ifndef AppVersion
  #error Manca /DAppVersion
#endif
#ifndef Nome
  #error Manca /DNome
#endif
; Se un giorno il nome cambia: AppId, VivaVoce.exe e la cartella dei dati restano questi, le vecchie icone si tolgono da sole.
#define PrimoNome "Viva voce"

[Setup]
AppId={{4F7C2A9E-3B1D-4C8A-9E5F-6A2B8D1C7E30}
AppName={#Nome}
AppVersion={#AppVersion}
AppVerName={#Nome} {#AppVersion}
AppPublisher={#Nome}
DefaultDirName={autopf}\{#Nome}
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename={#Nome} Setup
SetupIconFile=..\icona.ico
UninstallDisplayIcon={app}\VivaVoce.exe
UninstallDisplayName={#Nome}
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
#if Nome != PrimoNome
Type: files; Name: "{autoprograms}\{#PrimoNome}.lnk"
Type: files; Name: "{autodesktop}\{#PrimoNome}.lnk"
#endif

[Files]
Source: "..\..\dist\VivaVoce\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#Nome}"; Filename: "{app}\VivaVoce.exe"
Name: "{autodesktop}\{#Nome}"; Filename: "{app}\VivaVoce.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\VivaVoce.exe"; Description: "Apri {#Nome}"; Flags: nowait postinstall skipifsilent
