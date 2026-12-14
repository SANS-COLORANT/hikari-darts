@echo off
REM Essai sur PC Windows, sans cible ni LED : il faut Python 3 (python.org)
cd /d "%~dp0"
python -m pip install --quiet aiohttp
start "" http://localhost:8080/
python -m hikari --sim
