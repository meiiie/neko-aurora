@echo off
setlocal
cd /d "%~dp0"
where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 -X utf8 iphone.py install
) else (
    where python.exe >nul 2>nul
    if errorlevel 1 (
        echo Install Python 3 from https://www.python.org/downloads/windows/ and reopen this file.
        pause
        exit /b 1
    )
    python -X utf8 iphone.py install
)
set "aurora_exit=%errorlevel%"
pause
exit /b %aurora_exit%
