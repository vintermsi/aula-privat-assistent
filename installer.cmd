@echo off
setlocal
chcp 65001 >nul
title Aula Privat Assistent - installation
cd /d "%~dp0"

call :find_uv
if defined UVEXE goto :have_uv

echo.
echo Aula Privat Assistent bruger programmet "uv" til at hente Python og de rette pakker.
echo uv er ikke installeret endnu. Det officielle installationsprogram hentes fra
echo https://astral.sh/uv  (se README.md, hvis du hellere vil installere det selv).
echo.
choice /C JN /M "Vil du installere uv nu"
if errorlevel 2 goto :no_uv
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
call :find_uv
if not defined UVEXE goto :no_uv

:have_uv
echo.
echo Starter installationen. Foerste gang kan der gaa et minut, foer der sker noget ...
"%UVEXE%" run --quiet --directory "%~dp0." --frozen --no-dev aula-privat install --source "%~dp0."
echo.
pause
exit /b 0

:no_uv
echo.
echo Kunne ikke finde uv. Installer det (se README.md), og start installer.cmd igen.
pause
exit /b 1

:find_uv
set "UVEXE="
for /f "delims=" %%i in ('where uv 2^>nul') do if not defined UVEXE set "UVEXE=%%i"
if not defined UVEXE if exist "%USERPROFILE%\.local\bin\uv.exe" set "UVEXE=%USERPROFILE%\.local\bin\uv.exe"
exit /b 0
