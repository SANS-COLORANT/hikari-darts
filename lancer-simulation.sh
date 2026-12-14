#!/bin/bash
# Essai sur PC (Linux / macOS), sans cible ni LED
cd "$(dirname "$0")"
python3 -m pip install --quiet aiohttp 2>/dev/null || python3 -m pip install --quiet --break-system-packages aiohttp
( sleep 2; xdg-open http://localhost:8080/ 2>/dev/null || open http://localhost:8080/ ) &
python3 -m hikari --sim
