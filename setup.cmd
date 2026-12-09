@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0"
if errorlevel 1 goto directory_error
set "PYTHONUTF8=1"
set "PYLAUNCHER_ALLOW_INSTALL="
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"

if exist ".venv\Scripts\python.exe" goto check_venv
py -3 -I -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 goto create_with_launcher
python -I -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 goto python_missing
python -m venv ".venv"
if errorlevel 1 goto failed
goto check_venv

:create_with_launcher
py -3 -m venv ".venv"
if errorlevel 1 goto failed

:check_venv
".venv\Scripts\python.exe" -I -c "import sys; sys.exit(sys.version_info < (3, 10) or sys.prefix == sys.base_prefix)"
if errorlevel 1 goto invalid_venv
".venv\Scripts\python.exe" -m pip --disable-pip-version-check install -r "requirements.txt"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" "setup_model.py"
if errorlevel 1 goto failed
echo Setup complete. Double-click start.cmd to watch your folder.
pause
popd
exit /b 0

:python_missing
echo Install Python 3.10 or newer from https://www.python.org/downloads/windows/
echo Enable the Python launcher or "Add python.exe to PATH", then run setup.cmd again.
goto failed

:invalid_venv
echo The local .venv is unusable. Close the watcher, rename .venv and run setup.cmd again.
goto failed

:failed
echo Setup stopped. Check the message above, then run setup.cmd again.
popd
pause
exit /b 1

:directory_error
echo Cannot open the program folder. Extract the ZIP to a writable folder first.
pause
exit /b 1
