@echo off
setlocal
chcp 65001 >nul
title Aula Privat Assistent - log ind
set "PY=%LOCALAPPDATA%\AulaPrivatAssistent\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Aula Privat Assistent er ikke installeret endnu. Start med installer.cmd.
  pause
  exit /b 1
)
"%PY%" -m aula_privat login
echo.
echo Genstart Claude-appen, hvis den var aaben, mens du loggede ind.
pause
