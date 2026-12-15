@echo off
setlocal
cd /d "%~dp0" || exit /b 1
for %%G in ("%ProgramFiles%\Git\bin\bash.exe" "%LocalAppData%\Programs\Git\bin\bash.exe") do (
  if exist "%%~G" (
    set "BASH_EXE=%%~G"
    goto run
  )
)
echo Git Bash is required. See installation-guide.md for Windows instructions.
pause
exit /b 1
:run
"%BASH_EXE%" ./install.sh
set "result=%errorlevel%"
pause
exit /b %result%
