; ODReview — Windows setup wizard (Inno Setup 6.3+).
;
;   iscc /DAppVersion=18.1.0 installer\windows\nkreview.iss
;
; Packs the staged release folder (tools/build_release.py → build\release\
; ODReview) plus a private Python 3.12 (the NuGet package "python", its
; tools\ folder → build\python-nuget\tools) and, after copying, runs
; install.bat --unattended --no-shortcut: the pip venv in {app}\.venv with
; PyTorch (CUDA build with an NVIDIA GPU) and requirements.txt, and model ft.
; install.bat finds the bundled Python by itself ({app}\python\python.exe).
;
; Per user, no admin: {localappdata}\Programs\ODReview. Never Program Files —
; the updater (update_install.prepare / update_apply) writes into the app
; folder while running as the user. update_apply only swaps the entries a
; release contains, so python\, .venv\, unins000.* and lizenz.odr stay put.
;
; A lizenz.odr lying next to the Setup.exe ({src}) is copied into the app
; folder; the app adopts it on first start (license.adopt_file). That is how
; ODReview Management hands out licence packages.
;
; Licence before installing: after the terms (which can be accepted only
; once scrolled to the end) comes a "Lizenzkey" page - skipped when a valid
; key is found in {src}\lizenz.odr, {app}\lizenz.odr or the app settings of
; an earlier installation. The check is tools\license_check.py run with the
; bundled Python, extracted to {tmp} beforehand (hence the Python entry first
; in [Files]: solid compression). If that cannot run, the page only checks
; the key's form - install.bat --unattended verifies it with the installed
; Python and refuses to install without a valid one.
;
; Signing (Smart App Control blocks unsigned code without reputation): with
; /DSign the compiler signs ODReview-Setup.exe and the uninstaller it
; embeds through the sign tool "odr", which the command line must define:
;   iscc /DSign "/Sodr=powershell -NoProfile -ExecutionPolicy Bypass -File tools\sign_windows.ps1 $f" ...
; The .pyd modules in SourceDir are already signed by tools/build_release.py.

#ifndef AppVersion
  #define AppVersion "0.0.0-dev"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\build\release\ODReview"
#endif
#ifndef PythonDir
  #define PythonDir "..\..\build\python-nuget\tools"
#endif
#ifndef OutputDir
  #define OutputDir "..\..\dist"
#endif

#if !FileExists(AddBackslash(SourceDir) + "install.bat")
  #error SourceDir has no install.bat - run tools/build_release.py first or pass /DSourceDir=...
#endif
#if !FileExists(AddBackslash(PythonDir) + "python.exe")
  #error PythonDir has no python.exe - extract the NuGet package "python" 3.12 (its tools\ folder) or pass /DPythonDir=...
#endif

[Setup]
; Never change the AppId: Windows recognises reinstalls/updates by it.
AppId={{7B1D2E64-3C5A-4F0E-9A8D-0D4E6C2B91A7}
AppName=ODReview
AppVersion={#AppVersion}
AppVerName=ODReview {#AppVersion}
AppPublisher=Finn Dreisigacker
DefaultDirName={localappdata}\Programs\ODReview
DisableDirPage=yes
DefaultGroupName=ODReview
DisableProgramGroupPage=yes
DisableWelcomePage=no
LicenseFile={#SourceDir}\LICENSE
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile={#SourceDir}\assets\icon.ico
UninstallDisplayIcon={app}\assets\icon.ico
UninstallDisplayName=ODReview
OutputDir={#OutputDir}
OutputBaseFilename=ODReview-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
SetupLogging=yes
#ifdef Sign
SignTool=odr
SignedUninstaller=yes
#endif

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Messages]
; The LICENSE text is shown and must be accepted, but as "Nutzungsbedingungen"
de.WizardLicense=Nutzungsbedingungen
de.LicenseLabel=Bitte die Nutzungsbedingungen lesen, bevor es weitergeht.
de.LicenseLabel3=Bitte die Nutzungsbedingungen bis zum Ende lesen. Erst dann lassen sie sich akzeptieren.
de.LicenseAccepted=Ich &akzeptiere die Bedingungen
de.LicenseNotAccepted=Ich &lehne die Bedingungen ab
en.WizardLicense=Terms of use
en.LicenseLabel=Please read the terms of use before continuing.
en.LicenseLabel3=Please read the terms of use to the end. Only then can they be accepted.
en.LicenseAccepted=I &accept the terms
en.LicenseNotAccepted=I &do not accept the terms

[CustomMessages]
de.PkgTitle=Programmpakete werden installiert
de.PkgDesc=Python-Pakete (Qt, Cellpose, PyTorch und weitere) werden aus dem Internet geladen: rund 1 GB, mit NVIDIA-Grafikkarte rund 3 GB. Beim ersten Mal 5 bis 20 Minuten.
de.PkgStart=Starte install.bat …
de.PkgFailed=Die Programmpakete konnten nicht installiert werden (Fehlercode %1).%n%nDetails stehen in:%n%2%n%nHäufigste Ursache: keine Internetverbindung oder ein Proxy. „Wiederholen“ versucht es erneut; mit „Abbrechen“ bleibt ODReview installiert, und install.bat im Programmordner kann später erneut gestartet werden.
de.LaunchApp=ODReview starten
de.LicTitle=Lizenzkey
de.LicDesc=Ohne gültigen Lizenzkey wird ODReview nicht installiert.
de.LicText=Bitte den Lizenzkey einfügen, den deine Arbeitsgruppe zusammen mit der Lizenz bekommen hat. Er beginnt mit ODR1-.
de.LicLoad=Aus Datei laden …
de.LicBad=Dieser Key ist ungültig oder abgelaufen. Bitte den ganzen Key einfügen, auch den Teil nach dem Punkt.
de.LicHint=Liegt die Datei lizenz.odr im selben Ordner wie ODReview-Setup.exe, wird diese Seite übersprungen.
en.PkgTitle=Installing program packages
en.PkgDesc=Python packages (Qt, Cellpose, PyTorch and others) are downloaded: about 1 GB, about 3 GB with an NVIDIA graphics card. 5 to 20 minutes the first time.
en.PkgStart=Starting install.bat …
en.PkgFailed=The program packages could not be installed (error code %1).%n%nDetails are in:%n%2%n%nMost common cause: no internet connection or a proxy. "Retry" tries again; with "Cancel" ODReview stays installed and install.bat in the program folder can be run again later.
en.LaunchApp=Start ODReview
en.LicTitle=Licence key
en.LicDesc=ODReview is not installed without a valid licence key.
en.LicText=Please paste the licence key your group received with the licence. It starts with ODR1-.
en.LicLoad=Load from file …
en.LicBad=This key is invalid or has expired. Please paste the whole key, including the part after the dot.
en.LicHint=If lizenz.odr lies in the same folder as ODReview-Setup.exe, this page is skipped.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; The package folder is replaced as a whole: modules left over from an older
; release would win the import - an old .pyd is loaded before a new .pyc,
; and an unsigned .pyd is what Smart App Control blocks
; (docs/windows-smart-app-control.md).
Type: filesandordirs; Name: "{app}\nkreview"

[Files]
; Python first: the licence page extracts it early, and with solid compression
; everything listed before it would have to be unpacked too.
Source: "{#PythonDir}\*"; DestDir: "{app}\python"; Excludes: "__pycache__"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SourceDir}\*"; DestDir: "{app}"; Excludes: ".venv\*,.update\*,__pycache__,lizenz.odr,install.log"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{src}\lizenz.odr"; DestDir: "{app}"; Flags: external skipifsourcedoesntexist ignoreversion

[Icons]
; pythonw: no console window. run.bat --konsole in the folder still shows one, for troubleshooting.
; AppUserModelID = splash.APP_ID, which the app sets for itself: the running window
; and a pinned shortcut are one taskbar entry with the ODReview icon, not Python's.
Name: "{autoprograms}\ODReview"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: "-m nkreview"; WorkingDir: "{app}"; IconFilename: "{app}\assets\icon.ico"; AppUserModelID: "ODReview.ODReview"
Name: "{autodesktop}\ODReview"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: "-m nkreview"; WorkingDir: "{app}"; IconFilename: "{app}\assets\icon.ico"; AppUserModelID: "ODReview.ODReview"; Tasks: desktopicon

[Run]
Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: "-m nkreview"; WorkingDir: "{app}"; Description: "{cm:LaunchApp}"; Flags: postinstall nowait skipifsilent; Check: PackagesInstalled

[UninstallDelete]
; Everything the setup did not copy itself: the venv, updates swapped in by
; the updater (not in the uninstall log), caches, the install log. Study data
; never lives here — it sits next to the images.
Type: filesandordirs; Name: "{app}"

[Code]
type
  TScrollInfo = record
    cbSize: UINT;
    fMask: UINT;
    nMin: Integer;
    nMax: Integer;
    nPage: Integer;           { UINT in Win32; same size, values far below 2^31 }
    nPos: Integer;
    nTrackPos: Integer;
  end;

function GetScrollInfo(hWnd: HWND; BarFlag: Integer; var ScrollInfo: TScrollInfo): BOOL;
  external 'GetScrollInfo@user32.dll stdcall';
function SetTimer(hWnd: HWND; nIDEvent, uElapse: LongWord; lpTimerFunc: LongWord): LongWord;
  external 'SetTimer@user32.dll stdcall';
function KillTimer(hWnd: HWND; uIDEvent: LongWord): BOOL;
  external 'KillTimer@user32.dll stdcall';

const
  SB_VERT = 1;
  SIF_ALL = 23;

var
  PkgPage: TOutputMarqueeProgressWizardPage;
  PkgOk: Boolean;
  LogFile: String;
  TermsRead: Boolean;
  TermsTimer: LongWord;
  LicPage: TWizardPage;
  KeyMemo: TNewMemo;
  KeyErr: TNewStaticText;
  LicFound: Boolean;
  EnteredKey: String;
  CheckerPy: String;

{ ---- terms: "I accept" only once scrolled to the end ---- }
procedure UpdateTermsGate;
var
  si: TScrollInfo;
begin
  if TermsRead or (WizardForm.CurPageID <> wpLicense) then
    exit;
  si.cbSize := SizeOf(si);
  si.fMask := SIF_ALL;
  { no scroll bar (the text fits) or the last page reached }
  if not GetScrollInfo(WizardForm.LicenseMemo.Handle, SB_VERT, si) then
    TermsRead := True
  else if si.nPos + si.nPage >= si.nMax then
    TermsRead := True;
  WizardForm.LicenseAcceptedRadio.Enabled := TermsRead;
  if not TermsRead then
    WizardForm.LicenseNotAcceptedRadio.Checked := True;
end;

procedure TermsTimerProc(Wnd: HWND; Msg: UINT; Event: LongWord; Time: LongWord);
begin
  UpdateTermsGate;
end;

{ ---- licence: tools\license_check.py with the bundled Python ---- }
function Quoted(const Dir: String): String;
begin
  { "C:\" would end in \" - an escaped quote for Python's argv }
  Result := '"' + AddBackslash(Dir) + '."';
end;

function RunChecker(const Args: String): Integer;
var
  Code: Integer;
begin
  Result := -1;                       { -1: the checker cannot run here }
  try
    if CheckerPy = '' then
    begin
      ExtractTemporaryFiles('{app}\python\*');
      ExtractTemporaryFile('license_check.py');
      // the files keep their unexpanded DestDir under {tmp}: {tmp}\{app}\python\...
      if FileExists(ExpandConstant('{tmp}\') + '{app}\python\python.exe') then
        CheckerPy := ExpandConstant('{tmp}\') + '{app}\python\python.exe'
      else if FileExists(ExpandConstant('{tmp}\python\python.exe')) then
        CheckerPy := ExpandConstant('{tmp}\python\python.exe')
      else
        CheckerPy := '-';
    end;
    if CheckerPy = '-' then
      exit;
    if Exec(CheckerPy, '-I "' + ExpandConstant('{tmp}\license_check.py') + '" ' + Args, '',
            SW_HIDE, ewWaitUntilTerminated, Code) then
      Result := Code;
  except
    Log('Licence check not run: ' + GetExceptionMessage);
    CheckerPy := '-';
  end;
end;

function LooksLikeKey(const Key: String): Boolean;
begin
  Result := (Pos('ODR1-', Key) = 1) and (Pos('.', Key) > 10) and (Length(Key) > 40);
end;

procedure FindLicence;
var
  Code: Integer;
begin
  Code := RunChecker('find ' + Quoted(ExpandConstant('{src}')) + ' ' + Quoted(WizardDirValue));
  if Code = -1 then
    { cannot verify here: install.bat does it }
    LicFound := FileExists(ExpandConstant('{src}\lizenz.odr')) or FileExists(AddBackslash(WizardDirValue) + 'lizenz.odr')
  else
    LicFound := Code = 0;
  Log('Licence found before install: ' + IntToStr(Ord(LicFound)) + ' (checker ' + IntToStr(Code) + ')');
end;

procedure LoadKeyClick(Sender: TObject);
var
  FileName: String;
  S: AnsiString;
begin
  FileName := '';
  if GetOpenFileName('', FileName, ExpandConstant('{src}'), 'Lizenz (*.odr;*.txt)|*.odr;*.txt|*.*|*.*', 'odr') then
    if LoadStringFromFile(FileName, S) then
    begin
      KeyMemo.Text := Trim(String(S));
      KeyErr.Visible := False;
    end;
end;

procedure KeyChange(Sender: TObject);
begin
  KeyErr.Visible := False;
end;

procedure CreateLicencePage;
var
  Intro, Hint: TNewStaticText;
  LoadBtn: TNewButton;
begin
  LicPage := CreateCustomPage(wpLicense, CustomMessage('LicTitle'), CustomMessage('LicDesc'));
  Intro := TNewStaticText.Create(LicPage);
  Intro.Parent := LicPage.Surface;
  Intro.WordWrap := True;
  Intro.Width := LicPage.SurfaceWidth;
  Intro.Caption := CustomMessage('LicText');
  KeyMemo := TNewMemo.Create(LicPage);
  KeyMemo.Parent := LicPage.Surface;
  KeyMemo.Top := Intro.Top + Intro.Height + ScaleY(10);
  KeyMemo.Width := LicPage.SurfaceWidth;
  KeyMemo.Height := ScaleY(84);
  KeyMemo.ScrollBars := ssVertical;
  KeyMemo.WantReturns := False;
  KeyMemo.Font.Name := 'Consolas';
  KeyMemo.OnChange := @KeyChange;
  LoadBtn := TNewButton.Create(LicPage);
  LoadBtn.Parent := LicPage.Surface;
  LoadBtn.Top := KeyMemo.Top + KeyMemo.Height + ScaleY(8);
  LoadBtn.Width := ScaleX(130);
  LoadBtn.Height := WizardForm.NextButton.Height;
  LoadBtn.Caption := CustomMessage('LicLoad');
  LoadBtn.OnClick := @LoadKeyClick;
  KeyErr := TNewStaticText.Create(LicPage);
  KeyErr.Parent := LicPage.Surface;
  KeyErr.WordWrap := True;
  KeyErr.Left := LoadBtn.Left + LoadBtn.Width + ScaleX(12);
  KeyErr.Top := LoadBtn.Top + ScaleY(4);
  KeyErr.Width := LicPage.SurfaceWidth - KeyErr.Left;
  KeyErr.Font.Color := $3A3AB8;      { BGR of #B83A3A }
  KeyErr.Caption := CustomMessage('LicBad');
  KeyErr.Visible := False;
  Hint := TNewStaticText.Create(LicPage);
  Hint.Parent := LicPage.Surface;
  Hint.WordWrap := True;
  Hint.Top := LoadBtn.Top + LoadBtn.Height + ScaleY(24);
  Hint.Width := LicPage.SurfaceWidth;
  Hint.Caption := CustomMessage('LicHint');
end;

function CheckEnteredKey: Boolean;
var
  Key, KeyFile: String;
  Code: Integer;
begin
  Key := Trim(KeyMemo.Text);
  StringChangeEx(Key, #13, '', True);
  StringChangeEx(Key, #10, '', True);
  StringChangeEx(Key, ' ', '', True);
  Result := False;
  if Key = '' then
    exit;
  KeyFile := ExpandConstant('{tmp}\key.txt');
  if not SaveStringToFile(KeyFile, Key, False) then
    exit;
  Code := RunChecker('check "' + KeyFile + '"');
  if Code = -1 then
    Result := LooksLikeKey(Key)        { install.bat verifies the signature }
  else
    Result := Code = 0;
  if Result then
    EnteredKey := Key;
end;

procedure InitializeWizard;
begin
  CreateLicencePage;
  TermsTimer := SetTimer(0, 0, 300, CreateCallback(@TermsTimerProc));
end;

procedure DeinitializeSetup;
begin
  if TermsTimer <> 0 then
    KillTimer(0, TermsTimer);
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpLicense then
    UpdateTermsGate;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (LicPage <> nil) and (PageID = LicPage.ID) and LicFound;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = wpLicense then
    FindLicence
  else if (LicPage <> nil) and (CurPageID = LicPage.ID) then
  begin
    Result := CheckEnteredKey;
    KeyErr.Visible := not Result;
  end;
end;

function PackagesInstalled: Boolean;
begin
  Result := PkgOk;
end;

procedure OnInstallOutput(const S: String; const Error, FirstLine: Boolean);
begin
  SaveStringToFile(LogFile, S + #13#10, True);
  if Trim(S) <> '' then
    PkgPage.SetText(CustomMessage('PkgTitle'), Trim(S));
  PkgPage.Animate;
end;

function RunInstallBat: Integer;
var
  ResultCode: Integer;
begin
  ResultCode := -1;
  SaveStringToFile(LogFile, '--- install.bat ' + GetDateTimeString('yyyy-mm-dd hh:nn:ss', '-', ':') + #13#10, True);
  try
    { cmd /c with the whole command line quoted once more: the app path may contain spaces }
    if not ExecAndLogOutput(ExpandConstant('{cmd}'),
        '/c ""' + ExpandConstant('{app}\install.bat') + '" --unattended --no-shortcut"',
        ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, ResultCode, @OnInstallOutput) then
      ResultCode := -1;
  except
    SaveStringToFile(LogFile, GetExceptionMessage + #13#10, True);
    ResultCode := -1;
  end;
  Result := ResultCode;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
begin
  if CurStep <> ssPostInstall then
    exit;
  LogFile := ExpandConstant('{app}\install.log');
  if EnteredKey <> '' then
    SaveStringToFile(ExpandConstant('{app}\lizenz.odr'), EnteredKey + #13#10, False);
  PkgPage := CreateOutputMarqueeProgressPage(CustomMessage('PkgTitle'), CustomMessage('PkgDesc'));
  PkgPage.SetText(CustomMessage('PkgStart'), '');
  PkgPage.Show;
  try
    repeat
      Code := RunInstallBat;
      PkgOk := Code = 0;
    until PkgOk or (SuppressibleMsgBox(FmtMessage(CustomMessage('PkgFailed'), [IntToStr(Code), LogFile]),
                                       mbError, MB_RETRYCANCEL, IDCANCEL) <> IDRETRY);
  finally
    PkgPage.Hide;
  end;
end;
