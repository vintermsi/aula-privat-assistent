@echo off
setlocal
chcp 65001 >nul
title Aula Privat Assistent - frakobl
set "PY=%LOCALAPPDATA%\AulaPrivatAssistent\.venv\Scripts\python.exe"
if exist "%PY%" (
  "%PY%" -m aula_privat uninstall
  exit /b
)
call :find_uv
if not defined UVEXE (
  echo Aula Privat Assistent ser ikke ud til at vaere installeret.
  pause
  exit /b 1
)
"%UVEXE%" run --directory "%~dp0." --frozen --no-dev aula-privat uninstall
pause
exit /b

:find_uv
set "UVEXE="
for /f "delims=" %%i in ('where uv 2^>nul') do if not defined UVEXE set "UVEXE=%%i"
if not defined UVEXE if exist "%USERPROFILE%\.local\bin\uv.exe" set "UVEXE=%USERPROFILE%\.local\bin\uv.exe"
exit /b 0
