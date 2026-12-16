@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where py >nul 2>&1
if errorlevel 1 goto python
py -3 -I -B scripts\update.py
goto done
:python
python -I -B scripts\update.py
:done
set "result=%errorlevel%"
if not "%result%"=="0" echo Check the message above. Python 3.9 or later is required. See README.md.
pause
exit /b %result%
