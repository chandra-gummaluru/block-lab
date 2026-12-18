@echo off
rem BlockLab launcher for Windows. Double-click this file.
rem It checks for Python, installs what BlockLab needs (once, into your user folder), and starts it.
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title BlockLab
echo.
echo   BlockLab
echo   ========
echo.

rem ---- Python 3.10 or newer ("py" is the Python launcher that python.org installs) ----
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=py -3"
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY goto :nopython

rem ---- a private Python environment for BlockLab, outside OneDrive so it isn't synced ----
set "VENV=%LOCALAPPDATA%\BlockLab\venv"
if not exist "%VENV%\Scripts\python.exe" (
  echo   Setting up Python for BlockLab. The first time takes a minute...
  %PY% -m venv "%VENV%"
  if errorlevel 1 ( echo   Could not set up Python. See the messages above. & goto :fail )
)
set "STAMP=%VENV%\installed.txt"
fc /b requirements.txt "%STAMP%" >nul 2>nul
if errorlevel 1 (
  echo   Installing what BlockLab needs...
  "%VENV%\Scripts\python.exe" -m pip install --quiet --upgrade pip
  "%VENV%\Scripts\python.exe" -m pip install --quiet -r requirements.txt
  if errorlevel 1 ( echo. & echo   Installing failed. See the messages above. & goto :fail )
  copy /y requirements.txt "%STAMP%" >nul
  echo.
)

rem ---- choose ----
set "CHOICE=%~1"
if not "%CHOICE%"=="" goto :chosen
echo   1  Play alone
echo   2  Host a shared world (others on your network can join)
echo   3  Quit
echo.
set /p CHOICE=  Choose 1, 2 or 3: 
:chosen
if "%CHOICE%"=="1" goto :single
if "%CHOICE%"=="2" goto :host
goto :eof

:single
"%VENV%\Scripts\python.exe" -m blocklab
goto :stopped

:host
set "WORLD=classroom"
set /p WORLD=  Name of the shared world [classroom]: 
echo.
echo   If Windows asks whether Python may use the network, allow it on private networks.
"%VENV%\Scripts\python.exe" -m blocklab --host --world "%WORLD%"
goto :stopped

:nopython
echo   BlockLab needs Python 3.10 or newer.
echo.
where winget >nul 2>nul
if errorlevel 1 (
  echo   Install it from https://www.python.org/downloads/ and run this file again.
  goto :fail
)
set /p YN=  Install Python now with winget? [Y/n] 
if /i "!YN!"=="n" ( echo   Install it from https://www.python.org/downloads/ and run this file again. & goto :fail )
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
echo.
echo   Python is installed. Close this window and run this file again (Windows needs a fresh window to find it).
goto :fail

:stopped
echo.
echo   BlockLab stopped.
:fail
echo.
pause
