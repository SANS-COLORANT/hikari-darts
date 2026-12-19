#!/bin/bash
# Mise à jour sans clavier depuis la carte SD.
# preparer-carte-sd.bat ajoute à cmdline.txt, sur une carte déjà installée (comme le faisait Raspberry Pi Imager) :
#   systemd.run=/boot/firmware/hikari-darts/scripts/hikari-maj-carte.sh
#   systemd.run_success_action=reboot systemd.run_failure_action=reboot systemd.unit=kernel-command-line.target
# Au démarrage suivant, systemd lance ce script à la place de la borne (démarrage minimal, sans réseau),
# puis redémarre normalement. Le script retire d'abord ces options : il ne tourne qu'une fois.
BOOT=/boot/firmware; [ -d "$BOOT" ] || BOOT=/boot
CMD="$BOOT/cmdline.txt"
if [ -s "$CMD" ] && grep -q 'root=' "$CMD"; then
  sed -i -e 's# systemd\.run=[^ ]*##g' -e 's# systemd\.run_success_action=[^ ]*##g' \
         -e 's# systemd\.run_failure_action=[^ ]*##g' -e 's# systemd\.unit=kernel-command-line\.target##g' \
         -e 's# cloud-init=enabled##g' "$CMD"
  sync
fi

LOG="$BOOT/hikari-install.log"
exec >>"$LOG" 2>&1
echo "=== $(date '+%d/%m/%Y %H:%M:%S') : mise à jour depuis la carte SD"

# État de la borne avant la mise à jour, avec les journaux du démarrage précédent (lisible depuis un PC)
USER_NAME="$(getent passwd | awk -F: '$3>=1000 && $3<60000 && $7 ~ /bash$/ && $1!="rpi-first-boot-wizard" {print $1; exit}')"
APP="$(getent passwd "$USER_NAME" | cut -d: -f6)/hikari-darts"
T() { timeout 15 "$@" 2>&1; }
{
  echo "=== Avant mise à jour : $(date '+%d/%m/%Y %H:%M:%S')"
  tr -d '\0' </proc/device-tree/model; echo; uname -srm
  echo; echo "--- Version installée"
  md5sum "$APP/hikari/bt/bridge.py" "$APP/hikari/server.py" 2>&1
  grep -c 'async def run' "$APP/hikari/bt/bridge.py" 2>&1
  echo; echo "--- Réglages Bluetooth (config/hardware.ini)"
  grep -A4 -i '^\[bluetooth\]' "$APP/config/hardware.ini" 2>&1
  echo; echo "--- Paquets et services"
  dpkg -l bluez pi-bluetooth bluez-firmware 2>&1 | tail -4
  echo "bluetooth : $(systemctl is-enabled bluetooth 2>&1)  hciuart : $(systemctl is-enabled hciuart 2>&1)  hikari : $(systemctl is-enabled hikari 2>&1)"
  [ -n "$USER_NAME" ] && id "$USER_NAME"
  ls /sys/class/bluetooth 2>&1
  T rfkill list
  for f in /var/lib/systemd/rfkill/*; do [ -f "$f" ] && echo "$f = $(cat "$f")"; done
  echo; echo "--- Noyau (puce Bluetooth et UART)"
  dmesg 2>&1 | grep -i -E 'blue|hci|uart|serial|brcm|bcm43' | tail -40
  echo; echo "--- Démarrages enregistrés"
  T journalctl --list-boots --no-pager | tail -5
  echo; echo "--- Démarrage précédent : hikari, bluetooth, hciuart"
  T journalctl -b -1 -u hikari -u bluetooth -u hciuart --no-pager -n 150
  echo; echo "--- Démarrage précédent : lignes Bluetooth du système"
  T journalctl -b -1 --no-pager | grep -i -E 'blue|hci|btuart|rfkill' | tail -60
} > "$BOOT/hikari-diagnostic-avant-maj.txt" 2>&1
sync

# Réglages du câblage posés à la racine de la carte (hikari-reglages.ini) : ils remplacent config/hardware.ini.
if [ -f "$BOOT/hikari-reglages.ini" ] && [ -n "$USER_NAME" ]; then
  mkdir -p "$APP/config" "$APP/data"
  OLD="$APP/config/hardware.ini"
  # autres GPIO pour la matrice : les codes appris avec l'ancien câblage ne veulent plus rien dire
  if [ -f "$APP/data/keys.ini" ] && ! python3 - "$OLD" "$BOOT/hikari-reglages.ini" <<'PY'
import configparser, sys
def pins(path):
    cp = configparser.ConfigParser(inline_comment_prefixes=('#', ';'), interpolation=None)
    cp.read(path, encoding='utf-8')
    return [cp.get('matrix', k, fallback='').replace(' ', '') for k in ('lines', 'columns')]
sys.exit(0 if pins(sys.argv[1]) == pins(sys.argv[2]) else 1)
PY
  then
    mv -f "$APP/data/keys.ini" "$APP/data/keys.ini.ancien-cablage"
    echo "Calibration de l'ancien câblage mise de côté (data/keys.ini.ancien-cablage) : recalibrez la cible."
  fi
  [ -f "$OLD" ] && cp -f "$OLD" "$OLD.avant-reglages"
  cp -f "$BOOT/hikari-reglages.ini" "$OLD"
  chown -R "$USER_NAME:$USER_NAME" "$APP/config" "$APP/data" 2>/dev/null
  mv -f "$BOOT/hikari-reglages.ini" "$BOOT/hikari-reglages.ini.applique"
  echo "Réglages hikari-reglages.ini appliqués (ancien fichier : config/hardware.ini.avant-reglages)."
  sync
fi

# mettre-a-jour.sh copie la version de la carte (réglages et données gardés), installe ce qui manque
# (internet seulement si un paquet manque) et redémarre.
bash "$BOOT/hikari-darts/scripts/mettre-a-jour.sh" || echo "=== Échec de la mise à jour (voir ci-dessus)."
echo "=== $(date '+%d/%m/%Y %H:%M:%S') : fin de la mise à jour, redémarrage"
sync
exit 0
