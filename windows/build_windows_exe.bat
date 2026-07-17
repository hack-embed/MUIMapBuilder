@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found.
  echo Install Python 3.11 or newer from https://www.python.org/downloads/windows/
  pause
  exit /b 1
)

python -m venv .venv
if errorlevel 1 goto fail

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto fail

python -m pip install pyinstaller
if errorlevel 1 goto fail

pyinstaller ^
  --noconfirm ^
  --clean ^
  --onefile ^
  --windowed ^
  --name "MUI Map Builder" ^
  mui_map_builder_win.py
if errorlevel 1 goto fail

echo.
echo Build complete:
echo %CD%\dist\MUI Map Builder.exe
pause
exit /b 0

:fail
echo.
echo Build failed.
pause
exit /b 1
