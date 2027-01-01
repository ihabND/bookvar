# Installs Bookvar, tries it, installs it again over itself and removes it. Only for a computer that may be changed.
param([string]$Setup = "build\Bookvar-Setup.exe")
$ErrorActionPreference = "Stop"
$app = "$env:LOCALAPPDATA\Programs\Čitač knjiga"   # a name that is hard for some programs
$own = "$env:LOCALAPPDATA\Bookvar"
function Assert($what, $text) { if (-not $what) { throw "Failed: $text" }; Write-Host "OK: $text" }
function Install {
  $done = Start-Process $Setup -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/DIR=`"$app`"" -Wait -PassThru
  Assert ($done.ExitCode -eq 0) "the installer ends well"
}
function Check {
  & "$app\python\python.exe" "$app\start.py" --check | Write-Host
  Assert ($LASTEXITCODE -eq 0) "notes, questions, dictionary and voice work"
}

function Open {   # exactly as from the Start menu, with a window
  $script:bookvar = Start-Process "$app\python\pythonw.exe" -ArgumentList "`"$app\start.py`"" -PassThru
  $name = ""
  for ($i = 0; $name -ne "Bookvar" -and $i -lt 60; $i++) {
    Start-Sleep 1
    try { $name = (Invoke-RestMethod "http://127.0.0.1:27182/api/settings" -TimeoutSec 2).app } catch { }
  }
  Assert ($name -eq "Bookvar") "Bookvar starts"
  Start-Sleep 5
  Assert (-not $bookvar.HasExited) "it stays open with its window"
}
function Close {
  Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" | Where-Object { $_.CommandLine -like "*$own\window*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  Assert ($bookvar.WaitForExit(30000)) "it stops after its window has closed"
}

Install
Check
Open
Close
$command = (Get-ItemProperty "HKCU:\Software\Classes\Bookvar.Book\shell\open\command")."(default)"
Assert ($command -eq "`"$app\python\pythonw.exe`" `"$app\start.py`" `"%1`"") "a double-click opens book files"
Assert (Test-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Bookvar.lnk") "Bookvar is in the Start menu"

New-Item "$app\python\old.txt", "$own\my notes.txt", "$own\window\my notes.txt" -ItemType File | Out-Null
Install
Check
Open
Close
Assert (-not (Test-Path "$app\python\old.txt")) "an update removes old files"
Assert (Test-Path "$own\window\my notes.txt") "the window still has its notes after an update"

$done = Start-Process "$app\unins000.exe" -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -Wait -PassThru
Assert ($done.ExitCode -eq 0) "the uninstaller ends well"
for ($i = 0; (Test-Path $app) -and $i -lt 30; $i++) { Start-Sleep 1 }
Assert (-not (Test-Path $app)) "the program is gone"
Assert (-not (Test-Path "HKCU:\Software\Classes\Bookvar.Book")) "book files are not connected any more"
Assert ((Test-Path "$own\my notes.txt") -and (Test-Path "$own\books")) "notes and books are still there"
