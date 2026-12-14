#!/bin/bash
# Mise à jour de HIKARI DARTS depuis la carte SD.
#
#   1. Sur le PC : copiez la nouvelle version dans le dossier hikari-darts de la carte SD
#      (partition de démarrage, celle qui s'ouvre sous Windows).
#   2. Sur le Raspberry (internet nécessaire seulement si un nouveau paquet est à installer) :
#        sudo bash /boot/firmware/hikari-darts/scripts/mettre-a-jour.sh
#
# Vos réglages et données sont gardés : config/hardware.ini, data/ (calibration, LED, profils, sons).
set -e
if [ "$(id -u)" -ne 0 ]; then echo "Lancez avec sudo : sudo bash $0"; exit 1; fi

SRC="$(cd "$(dirname "$0")/.." && pwd)"
USER_NAME="${SUDO_USER:-}"
[ -n "$USER_NAME" ] && [ "$USER_NAME" != root ] || USER_NAME="$(getent passwd | awk -F: '$3>=1000 && $3<60000 && $7 ~ /bash$/ && $1!="rpi-first-boot-wizard" {print $1; exit}')"
USER_HOME="$(getent passwd "$USER_NAME" | cut -d: -f6)"
DEST="$USER_HOME/hikari-darts"

if [ "$SRC" = "$DEST" ]; then
  echo "Lancez ce script depuis la carte SD (/boot/firmware/hikari-darts/scripts/mettre-a-jour.sh)."
  exit 1
fi

echo "== Copie de $SRC vers $DEST (réglages et données gardés)"
mkdir -p "$DEST"
if command -v rsync >/dev/null; then
  rsync -a --delete --exclude '.venv/' --exclude 'data/' --exclude 'config/hardware.ini' \
    --exclude '.git/' --exclude 'android/' --exclude '__pycache__/' "$SRC/" "$DEST/"
else
  ( cd "$SRC" && tar cf - --exclude ./.venv --exclude ./data --exclude ./config/hardware.ini \
      --exclude ./.git --exclude ./android . ) | ( cd "$DEST" && tar xf - )
fi
chown -R "$USER_NAME:$USER_NAME" "$DEST"

echo "== Installation (seulement ce qui manque)"
bash "$DEST/scripts/install.sh" --user "$USER_NAME" --hotspot

echo "== Redémarrage dans 5 secondes"
sync
sleep 5
reboot
