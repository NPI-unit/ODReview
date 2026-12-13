@echo off
REM ODReview - Windows launcher. Run install.bat first.
REM   run.bat            starts the app (console stays open for messages)
REM Keep this file CRLF + pure ASCII, same as install.bat.
setlocal
cd /d "%~dp0"
set "VPY=%CD%\.venv\Scripts\python.exe"
if exist "%VPY%" goto :start
echo [!] ODReview is not installed yet. Double-click install.bat first.
pause
exit /b 1
:start
REM -u = unbuffered output, so loading progress shows live.
"%VPY%" -u -m nkreview
if errorlevel 1 goto :failed
endlocal
exit /b 0
:failed
echo.
echo App exited with an error. Press any key to close.
pause >nul
endlocal
exit /b 1
