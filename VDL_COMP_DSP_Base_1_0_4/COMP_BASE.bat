@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 run.py %*
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo ERROR: Install Python 3 and enable PATH. No portable Python required.
    pause
    exit /b 1
  )
  python run.py %*
)
set "VDL_SAT_RESULT=%ERRORLEVEL%"
if not "%VDL_SAT_RESULT%"=="0" pause
exit /b %VDL_SAT_RESULT%
