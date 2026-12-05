@echo off
setlocal
cd /d "%~dp0"
set "aurora_action=install"
if /i "%~1"=="verify" set "aurora_action=verify"
for %%D in ("%LOCALAPPDATA%\Programs\iPASide" "%ProgramFiles%\iPASide" "%ProgramFiles(x86)%\iPASide") do (
    if exist "%%~D\engine\python\python.exe" (
        "%%~D\engine\python\python.exe" -I -X utf8 iphone.py %aurora_action%
        goto finished
    )
)
where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 -X utf8 iphone.py %aurora_action%
    goto finished
)
echo Install iPASide from https://github.com/pwnapplehat/iPASide/releases/latest then reopen this file.
if /i "%aurora_action%"=="install" pause
exit /b 1
:finished
set "aurora_exit=%errorlevel%"
if /i "%aurora_action%"=="install" pause
exit /b %aurora_exit%
