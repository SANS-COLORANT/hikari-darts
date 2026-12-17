#!/bin/bash
# Lance l'écran de la borne en plein écran (Chromium en mode kiosque).
# Chromium démarre tout de suite sur un écran d'attente local (web/boot.html) pendant que le serveur
# se lance : les deux démarrages se font en même temps au lieu de l'un après l'autre.
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
URL="${HIKARI_URL:-http://localhost:8080/?kiosk=1}"
# déjà lancé (autostart labwc + autostart XDG) : on ne double pas
pgrep -f -- "--kiosk.*hikari" >/dev/null && exit 0
pgrep -f -- "--kiosk.*8080" >/dev/null && exit 0
BOOT_PAGE="file://$APP_DIR/web/boot.html?url=$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1],safe=""))' "$URL" 2>/dev/null || echo "")"
[ -f "$APP_DIR/web/boot.html" ] || BOOT_PAGE="$URL"
# Aucun écran branché (tablette seule) : pas de navigateur, le Pi 3 garde sa puissance pour la cible,
# les LED et le Bluetooth. Un écran branché plus tard sera utilisé au démarrage suivant.
# HIKARI_KIOSK=1 force le lancement (écran que le Pi ne détecte pas).
STATUS="$(cat /sys/class/drm/card*-*/status 2>/dev/null)"
if [ "${HIKARI_KIOSK:-}" != 1 ] && [ -n "$STATUS" ] && ! grep -qx connected <<<"$STATUS"; then
  logger -t hikari-kiosk "aucun écran branché : navigateur non lancé (tablette seule)" 2>/dev/null
  exit 0
fi
BROWSER="$(command -v chromium || command -v chromium-browser)"
exec "$BROWSER" --kiosk --noerrdialogs --disable-infobars --disable-session-crashed-bubble \
  --autoplay-policy=no-user-gesture-required --check-for-update-interval=31536000 \
  --disable-features=Translate,TranslateUI,MediaRouter --overscroll-history-navigation=0 --disable-pinch \
  --password-store=basic --no-first-run --no-default-browser-check --disable-component-update \
  --disable-background-networking --disable-sync --start-fullscreen \
  --user-data-dir="$HOME/.config/hikari-kiosk" --class=hikari "$BOOT_PAGE"
