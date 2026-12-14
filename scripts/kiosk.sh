#!/bin/bash
# Lance l'écran de la borne en plein écran (Chromium en mode kiosque).
URL="${HIKARI_URL:-http://localhost:8080/?kiosk=1}"
# déjà lancé (autostart labwc + autostart XDG) : on ne double pas
pgrep -f -- "--kiosk.*8080" >/dev/null && exit 0
for i in $(seq 1 60); do
  curl -s -o /dev/null "http://localhost:8080/api/state" && break
  sleep 1
done
BROWSER="$(command -v chromium || command -v chromium-browser)"
exec "$BROWSER" --kiosk --noerrdialogs --disable-infobars --disable-session-crashed-bubble \
  --autoplay-policy=no-user-gesture-required --check-for-update-interval=31536000 \
  --disable-features=Translate,TranslateUI --overscroll-history-navigation=0 --disable-pinch \
  --password-store=basic --no-first-run --start-fullscreen "$URL"
