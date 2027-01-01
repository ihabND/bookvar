; Makes build\Bookvar-Setup.exe from the folder that build.py has made.
; ISCC /DVersion=(the one in settings.py) windows\bookvar.iss

[Setup]
AppId={{FB8E7E3C-5651-4EAD-85E3-EE1D90E75A00}
AppName=Bookvar
AppVersion={#Version}
AppPublisher=Ihab Novalić
AppPublisherURL=https://github.com/ihabND/bookvar
AppSupportURL=https://github.com/ihabND/bookvar/issues
VersionInfoVersion={#Version}
; for this user only, so that nobody needs the password of an administrator
PrivilegesRequired=lowest
DefaultDirName={autopf}\Bookvar
DisableDirPage=yes
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; start.py holds this name while Bookvar runs. Setup then asks the reader to close it
AppMutex=BookvarRunning
ChangesAssociations=yes
OutputDir=..\build
OutputBaseFilename=Bookvar-Setup
SetupIconFile=..\static\icon.ico
UninstallDisplayIcon={app}\static\icon.ico
UninstallDisplayName=Bookvar
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes

[Tasks]
Name: desktopicon; Description: "Put an icon on the desktop"; Flags: unchecked

[InstallDelete]
; an update must not leave old files between the new ones
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\simplifier"
Type: filesandordirs; Name: "{app}\static"
Type: filesandordirs; Name: "{app}\books"
Type: filesandordirs; Name: "{app}\licences"

[Files]
Source: "..\build\Bookvar\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Bookvar"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\start.py"""; WorkingDir: "{app}"; IconFilename: "{app}\static\icon.ico"; Comment: "Read classic books more easily"
Name: "{autodesktop}\Bookvar"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\start.py"""; WorkingDir: "{app}"; IconFilename: "{app}\static\icon.ico"; Tasks: desktopicon

[Registry]
; a double-click on a book file adds the book
Root: HKA; Subkey: "Software\Classes\.bookvar"; ValueType: string; ValueData: "Bookvar.Book"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Bookvar.Book"; ValueType: string; ValueData: "Bookvar book"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Bookvar.Book\DefaultIcon"; ValueType: string; ValueData: "{app}\static\icon.ico"
Root: HKA; Subkey: "Software\Classes\Bookvar.Book\shell\open\command"; ValueType: string; ValueData: """{app}\python\pythonw.exe"" ""{app}\start.py"" ""%1"""

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\start.py"""; WorkingDir: "{app}"; Description: "Open Bookvar"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; finished recordings of the voice
Type: filesandordirs; Name: "{%TEMP}\bookvar"

[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if (Step = usPostUninstall) and not UninstallSilent and DirExists(ExpandConstant('{localappdata}\Bookvar')) then
    if MsgBox('Delete your notes and added books too?' + #13#10#13#10 + 'Choose No if you may install Bookvar again.',
              mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{localappdata}\Bookvar'), True, True, True);
end;
