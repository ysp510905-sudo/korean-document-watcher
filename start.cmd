@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0"
if errorlevel 1 goto directory_error
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" goto needs_setup
".venv\Scripts\python.exe" -u "app.py"
set "watcher_exit=%errorlevel%"
popd
if "%watcher_exit%"=="0" exit /b 0
echo Watcher stopped with an error. Check the message above.
pause
exit /b %watcher_exit%

:needs_setup
echo Run setup.cmd first, then start.cmd.
popd
pause
exit /b 1

:directory_error
echo Cannot open the program folder. Extract the ZIP to a writable folder first.
pause
exit /b 1
