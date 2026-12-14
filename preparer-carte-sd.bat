@echo off
REM Copie HIKARI DARTS sur la carte SD du Raspberry pour une installation automatique au premier demarrage.
REM Usage : double-clic, ou "preparer-carte-sd.bat E:" si la carte est le lecteur E:
if "%~1"=="" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\preparer-carte-sd.ps1"
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\preparer-carte-sd.ps1" -Drive "%~1"
)
pause
