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
if "%result%"=="9009" echo Install Python 3 from https://www.python.org/downloads/ then reopen update.bat.
pause
exit /b %result%
