; Instalador do StrikerCSBR - Performer (Inno Setup 6)
; Gera dist\Performer-Setup-<versão>.exe com tudo embutido (funciona em Windows recém-formatado).
; Instala só para o usuário atual: não pede administrador e permite atualizar sem UAC.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8F3C2B1A-5D4E-4C7B-9A21-6E0F1D2C3B4A}
AppName=StrikerCSBR - Performer
AppVersion={#AppVersion}
AppVerName=StrikerCSBR - Performer {#AppVersion}
AppPublisher=StrikerCSBR
AppPublisherURL=https://github.com/StrikerCSBR/Performer
AppSupportURL=https://github.com/StrikerCSBR/Performer/issues
AppUpdatesURL=https://github.com/StrikerCSBR/Performer/releases
DefaultDirName={localappdata}\Programs\StrikerCSBR Performer
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Performer-Setup-{#AppVersion}
SetupIconFile=..\performer\assets\icon.ico
UninstallDisplayIcon={app}\Performer.exe
UninstallDisplayName=StrikerCSBR - Performer
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
VersionInfoVersion={#AppVersion}
VersionInfoCompany=StrikerCSBR
VersionInfoProductName=StrikerCSBR - Performer

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Remove arquivos da versão anterior antes de copiar a nova (evita sobras de bibliotecas antigas)
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Performer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\StrikerCSBR Performer"; Filename: "{app}\Performer.exe"
Name: "{autodesktop}\StrikerCSBR Performer"; Filename: "{app}\Performer.exe"; Tasks: desktopicon

[Run]
; Instalação normal: caixa "Abrir o Performer" no final
Filename: "{app}\Performer.exe"; Description: "{cm:LaunchProgram,StrikerCSBR Performer}"; Flags: nowait postinstall skipifsilent
; Atualização automática (modo silencioso): reabre o programa sozinho
Filename: "{app}\Performer.exe"; Flags: nowait; Check: WizardSilent
