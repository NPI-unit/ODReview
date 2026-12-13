@echo off
REM -------------------------------------------------------------------------
REM  ODReview - Windows installer (same pattern as ErysReview's install.bat)
REM
REM  Double-click this file from inside the ODReview folder. It finds
REM  Python 3.12, builds a private pip venv in .venv inside this folder,
REM  installs PyTorch (the CUDA build when an NVIDIA GPU is present) and
REM  requirements.txt, sets up the fine-tuned nucleus model "ft" (Cellpose 3 in
REM  %APPDATA%\NKReview\cellpose3, model file from vendor\models), runs the
REM  self-test and drops a desktop shortcut.
REM
REM  Options:
REM    --python "C:\...\python.exe"   use this Python 3.12
REM    --unattended                   never wait for a key press, no terms prompt
REM    --no-shortcut                  do not create the Desktop shortcut
REM
REM  Without a valid licence key nothing is installed: lizenz.odr in this
REM  folder, or the key of an earlier installation (app.json); else it asks
REM  for one (--unattended: it stops).
REM
REM  Why a plain pip venv (and never conda): mixing conda's MKL-linked numpy
REM  with a pip torch loads libiomp5md.dll twice and freezes Cellpose
REM  (OMP Error #15). A pip venv on a python.org Python has one OpenMP runtime.
REM  This script refuses a conda interpreter on purpose.
REM
REM  Batch-file house rules: CRLF line endings, pure ASCII, no
REM  EnableDelayedExpansion, no %PYEXE% / %VPY% inside ( ... ) blocks
REM  (a path with "(x86)" closes the block early) - use goto.
REM -------------------------------------------------------------------------

setlocal
cd /d "%~dp0"

set "PYEXE="
set "UNATTENDED="
set "NOSHORTCUT="
:parse_args
if "%~1"=="" goto :args_done
if /I "%~1"=="--python" (
    set "PYEXE=%~2"
    shift
    shift
    goto :parse_args
)
if /I "%~1"=="--unattended" (
    set "UNATTENDED=1"
    shift
    goto :parse_args
)
if /I "%~1"=="--no-shortcut" (
    set "NOSHORTCUT=1"
    shift
    goto :parse_args
)
echo [!] Unknown option: %1
goto :fail
:args_done

echo.
echo ============================================
echo  ODReview installer (Windows)
echo ============================================
echo.
if defined UNATTENDED goto :terms_done
if not exist "%~dp0LICENSE" goto :terms_nofile
for /f "tokens=2 delims=:" %%a in ('chcp') do set "OLDCP=%%a"
chcp 65001 >nul
echo Die Nutzungsbedingungen werden seitenweise angezeigt (Leertaste: weiter, bis zum Ende).
echo.
more < "%~dp0LICENSE"
chcp %OLDCP% >nul
goto :terms_ask
:terms_nofile
echo [!] Die Datei LICENSE fehlt im Ordner. Bitte ODReview neu kopieren.
goto :fail
:terms_ask
echo.
choice /C JN /M "Nutzungsbedingungen gelesen und akzeptiert"
if errorlevel 2 goto :terms_no
goto :terms_done
:terms_no
echo Abgebrochen: ohne Zustimmung wird nichts installiert.
exit /b 1
:terms_done
echo.

REM --- 1. Locate Python 3.12 ----------------------------------------------
if defined PYEXE goto :check_python
if exist "%CD%\python\python.exe" set "PYEXE=%CD%\python\python.exe"
if defined PYEXE goto :check_python
for /f "delims=" %%P in ('py -V:PythonCore/3.12 -c "import sys; print(sys.executable)" 2^>nul') do (
    if not defined PYEXE set "PYEXE=%%P"
)
if defined PYEXE goto :check_python
for %%P in (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Python\pythoncore-3.12-64\python.exe"
    "%ProgramFiles%\Python312\python.exe"
) do (
    if not defined PYEXE if exist "%%~P" set "PYEXE=%%~P"
)
if defined PYEXE goto :check_python

echo [!] Python 3.12 was not found.
echo     Install Python 3.12 ^(64-bit^) from python.org, then run install.bat again:
echo       winget install Python.Python.3.12
echo     ^(3.13+ does not work yet: some packages have no Windows build for it.^)
goto :fail

:check_python
"%PYEXE%" -c "import sys, os, struct; sys.exit(0 if sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8 and not os.path.isdir(os.path.join(sys.base_prefix, 'conda-meta')) else 1)" >nul 2>&1
if not errorlevel 1 goto :have_python
echo [!] This Python cannot be used:
echo         %PYEXE%
echo     ODReview needs a 64-bit Python 3.12 from python.org ^(not conda /
echo     Anaconda^). Install it with:  winget install Python.Python.3.12
goto :fail

:have_python
echo [1/5] Python: %PYEXE%

REM --- Licence: lizenz.odr here, or the key of an earlier installation -----
"%PYEXE%" -I -X utf8 "%~dp0tools\license_check.py" find "%~dp0."
if not errorlevel 1 goto :lic_done
if defined UNATTENDED goto :lic_fail
"%PYEXE%" -I -X utf8 "%~dp0tools\license_check.py" ask "%~dp0."
if not errorlevel 1 goto :lic_done
:lic_fail
echo [!] Ohne gueltigen Lizenzkey wird ODReview nicht installiert.
goto :fail
:lic_done

REM --- 2. Create (or reuse) the venv in .venv ------------------------------
set "VPY=%CD%\.venv\Scripts\python.exe"
if not exist "%VPY%" goto :make_venv
"%VPY%" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)" >nul 2>&1
if not errorlevel 1 goto :venv_ready
echo     The existing .venv is broken or not Python 3.12 - rebuilding it ...
rmdir /s /q "%CD%\.venv" >nul 2>&1
if not exist "%CD%\.venv\" goto :make_venv
echo [!] Could not delete the old .venv folder. Close ODReview and any
echo     Python window ^(a reboot settles it^), then run install.bat again.
goto :fail

:make_venv
echo [2/5] Creating the program environment ^(.venv^) ...
"%PYEXE%" -m venv "%CD%\.venv"
if errorlevel 1 goto :venv_failed
if exist "%VPY%" goto :venv_ready
:venv_failed
echo [!] Creating the venv failed - see the lines above.
goto :fail
:venv_ready
"%VPY%" -m pip install --disable-pip-version-check --upgrade pip
if errorlevel 1 goto :pip_failed

REM --- 3. PyTorch: CUDA build with an NVIDIA GPU, else CPU -------------------
REM  Installed before requirements.txt so that cellpose does not pull the
REM  CPU build. cu126 = same CUDA build as ErysReview (erysreview\engine.py).
set "TORCH_INDEX=https://download.pytorch.org/whl/cpu"
where nvidia-smi >nul 2>&1
if errorlevel 1 goto :torch_cpu
set "TORCH_INDEX=https://download.pytorch.org/whl/cu126"
echo [3/5] NVIDIA GPU found - installing PyTorch with CUDA ^(about 2.5 GB, one time^) ...
goto :torch_install
:torch_cpu
echo [3/5] No NVIDIA GPU - installing PyTorch for the CPU ...
:torch_install
REM  Same torch as the Mac lock (constraints-windows.txt), so both run the tested versions.
"%VPY%" -m pip install --disable-pip-version-check torch==2.12.0 torchvision==0.27.0 --index-url %TORCH_INDEX%
if errorlevel 1 goto :pip_failed

echo [4/5] Installing the packages ^(requirements.txt, versions as on the Mac^) ...
"%VPY%" -m pip install --disable-pip-version-check --only-binary=:all: -c constraints-windows.txt -r requirements.txt
if errorlevel 1 goto :pip_failed

REM --- Model "ft": Cellpose 3 in its own folder plus the fine-tuned weights ---
REM  nkreview\detection\proposers.py runs it with this venv's Python and puts
REM  %APPDATA%\NKReview\cellpose3 first on sys.path (cellpose 4 stays in .venv).
set "NKDIR=%APPDATA%\NKReview"
"%VPY%" -m pip install --disable-pip-version-check --only-binary=:all: --no-deps --upgrade --target "%NKDIR%\cellpose3" cellpose==3.1.1.1 numba==0.68.1 llvmlite==0.50.0
if errorlevel 1 goto :ft_failed
if not exist "%CD%\vendor\models\cellpose3_finetuned\nuclei_cwide_20261208" goto :ft_nomodel
if not exist "%NKDIR%\models\cellpose3_finetuned\" mkdir "%NKDIR%\models\cellpose3_finetuned"
copy /Y "%CD%\vendor\models\cellpose3_finetuned\nuclei_cwide_20261208*" "%NKDIR%\models\cellpose3_finetuned\" >nul
echo     Model ft installed.
goto :ft_done
:ft_nomodel
echo     [!] vendor\models\cellpose3_finetuned is missing - model ft stays off.
goto :ft_done
:ft_failed
echo     [!] Cellpose 3 for model ft could not be installed - ft stays off, the other models work.
:ft_done

"%VPY%" -c "import torch; print('    CUDA active:', torch.cuda.is_available(), '|', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
"%VPY%" -X utf8 tools\check_install.py
if errorlevel 1 goto :check_failed
goto :shortcut
:check_failed
echo [!] Self-test failed - see the 'CHECK fail' lines above and report them.
goto :fail

REM --- 5. Desktop shortcut ---------------------------------------------------
:shortcut
if defined NOSHORTCUT goto :shortcut_done
echo [5/5] Creating Desktop shortcut ...
set "ICON=%CD%\assets\icon.ico"
set "TARGET=%CD%\.venv\Scripts\pythonw.exe"
set "PSSCRIPT=%TEMP%\make_odreview_shortcut.ps1"
>  "%PSSCRIPT%" echo $ErrorActionPreference = 'Stop'
>> "%PSSCRIPT%" echo $desktop = [Environment]::GetFolderPath('Desktop')
>> "%PSSCRIPT%" echo $ws = New-Object -ComObject WScript.Shell
>> "%PSSCRIPT%" echo $sc = $ws.CreateShortcut((Join-Path $desktop 'ODReview.lnk'))
>> "%PSSCRIPT%" echo $sc.TargetPath = '%TARGET%'
>> "%PSSCRIPT%" echo $sc.WorkingDirectory = '%CD%'
>> "%PSSCRIPT%" echo $sc.Arguments = '-m nkreview'
>> "%PSSCRIPT%" echo $sc.IconLocation = '%ICON%'
>> "%PSSCRIPT%" echo $sc.Description = 'ODReview'
>> "%PSSCRIPT%" echo $sc.Save()
>> "%PSSCRIPT%" echo Write-Host ('    Shortcut: ' + $sc.FullName)
powershell -NoProfile -ExecutionPolicy Bypass -File "%PSSCRIPT%"
if errorlevel 1 echo     [!] Could not create the Desktop shortcut - start the app with run.bat instead.
del "%PSSCRIPT%" >nul 2>&1
:shortcut_done

echo.
echo ============================================
echo  Done. ODReview is installed.
echo ============================================
echo.
echo Start it with the "ODReview" shortcut on the Desktop or with run.bat.
echo Copy your studies ^(*.json^) to %APPDATA%\NKReview\studien if you bring them from the Mac.
echo.
if not defined UNATTENDED pause
endlocal
exit /b 0

:pip_failed
echo [!] pip failed - see the lines above. Check your internet / proxy
echo     settings and run install.bat again ^(it continues where it stopped^).
:fail
echo.
if not defined UNATTENDED pause
endlocal
exit /b 1
