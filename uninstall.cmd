@echo off
set SCRIPT_DIR=%~dp0
where py >nul 2>nul
if %ERRORLEVEL%==0 (
  py -3 "%SCRIPT_DIR%uninstall.py"
  goto :eof
)
where python >nul 2>nul
if %ERRORLEVEL%==0 (
  python "%SCRIPT_DIR%uninstall.py"
  goto :eof
)
echo Python 3 not found. Please install Python 3 first.
exit /b 1
