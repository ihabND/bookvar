@echo off
rem Starts the reader on this computer and opens it in the browser. Close this window to stop it.
title Book Simplifier
cd /d "%~dp0"
set "ADDRESS=http://127.0.0.1:8000/"

if not exist ".venv\Scripts\python.exe" (
    echo The project is not set up yet. Follow docs\setup.md first.
    pause
    exit /b 1
)

rem If the reader is already running, only open it.
curl -sf -m 3 -o nul %ADDRESS%
if not errorlevel 1 (
    start "" %ADDRESS%
    exit /b 0
)

rem Ollama finds the passages for new questions. It also answers them if Claude Code is not installed.
tasklist /fi "imagename eq ollama.exe" | find /i "ollama.exe" >nul
if errorlevel 1 if exist "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe" start "" /min "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe"

echo Starting the reader. The browser opens by itself in a few seconds.
echo Close this window to stop the reader.
echo.

rem Waits in the background until the reader answers, then opens the browser.
start "" /b cmd /c "curl -sf --retry 60 --retry-delay 1 --retry-connrefused -o nul %ADDRESS% && start %ADDRESS%"

".venv\Scripts\python.exe" -X utf8 -m uvicorn app:app --port 8000 --log-level warning

echo.
echo The reader has stopped.
pause
