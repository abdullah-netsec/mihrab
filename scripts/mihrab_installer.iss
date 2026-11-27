#ifndef AppVersion
  #define AppVersion "1.0.2"
#endif
#ifndef ReleaseTag
  #define ReleaseTag "v1.0.2"
#endif

[Setup]
AppId={{B7D2B8E1-6C49-4B8F-9A45-9D5E8B31C201}
AppName=Mihrab
AppVersion={#AppVersion}
AppVerName=Mihrab {#AppVersion}
AppPublisher=Mihrab
AppPublisherURL=https://github.com/abdullah-netsec/mihrab
DefaultDirName={localappdata}\Programs\Mihrab
DefaultGroupName=Mihrab
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\release
OutputBaseFilename=Mihrab-{#ReleaseTag}-windows-x64-setup
SetupIconFile=..\assets\mihrab.ico
UninstallDisplayIcon={app}\Mihrab.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop icon"; GroupDescription: "Additional shortcuts:"
Name: "startup"; Description: "Start Mihrab when Windows starts"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\Mihrab.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\assets\mihrab.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Mihrab"; Filename: "{app}\Mihrab.exe"; IconFilename: "{app}\mihrab.ico"
Name: "{group}\Uninstall Mihrab"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Mihrab"; Filename: "{app}\Mihrab.exe"; IconFilename: "{app}\mihrab.ico"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Mihrab"; ValueData: """{app}\Mihrab.exe"""; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\Mihrab.exe"; Description: "Launch Mihrab"; Flags: nowait postinstall skipifsilent
