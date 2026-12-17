@echo off
setlocal
pushd "%~dp0"
if not exist "%~dp0runtime\python.exe" (
    echo Bundled Python is missing. Extract the entire ZIP, then try again.
    popd
    pause
    exit /b 2
)
"%~dp0runtime\python.exe" -B "%~dp0scripts\check_windows_updates.py" %*
set "RVL_RESULT=%ERRORLEVEL%"
popd
if "%~1"=="" pause
exit /b %RVL_RESULT%
