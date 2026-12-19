#!/bin/bash
# Diagnostic de la borne, écrit sur la partition de démarrage (lisible depuis un PC sous Windows) :
#   hikari-diagnostic.txt  (service, Bluetooth, réseau, alimentation, journaux)
# Usage : hikari-diag.sh [attente_en_secondes] [--installer]
#   --installer : installe aussi le service hikari-etat (diagnostic à chaque démarrage) et retire
#                 « cloud-init=enabled » de cmdline.txt (option ajoutée seulement pour lancer ce script).
BOOT=/boot/firmware; [ -d "$BOOT" ] || BOOT=/boot
OUT="$BOOT/hikari-diagnostic.txt"
WAIT="${1:-60}"

if [ "$2" = "--installer" ]; then
  # plus besoin de relancer cloud-init aux démarrages suivants
  if grep -q ' cloud-init=enabled' "$BOOT/cmdline.txt" 2>/dev/null; then
    sed -i 's/ cloud-init=enabled//' "$BOOT/cmdline.txt"
    sync
  fi
  install -m 755 "$0" /usr/local/bin/hikari-diag
  cat > /etc/systemd/system/hikari-etat.service <<'UNIT'
[Unit]
Description=HIKARI DARTS - diagnostic sur la carte SD (hikari-diagnostic.txt)
After=hikari.service bluetooth.service
[Service]
Type=simple
ExecStart=/usr/local/bin/hikari-diag 60
[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable hikari-etat.service
fi

sleep "$WAIT"
USER_NAME="$(getent passwd | awk -F: '$3>=1000 && $3<60000 && $7 ~ /bash$/ && $1!="rpi-first-boot-wizard" {print $1; exit}')"
T() { timeout 15 "$@" 2>&1; }
{
  echo "=== Diagnostic HIKARI DARTS : $(date '+%d/%m/%Y %H:%M:%S'), allumé depuis $(uptime -p)"
  echo
  echo "--- Système"
  tr -d '\0' </proc/device-tree/model; echo
  uname -srm
  echo "Alimentation (throttled=0x0 = parfait, 0x50005 ou autre = tension trop basse) : $(T vcgencmd get_throttled)"
  echo "Température : $(T vcgencmd measure_temp)"
  echo
  echo "--- Réseau"
  T nmcli -t -f DEVICE,STATE,CONNECTION device
  ip -4 -o addr show 2>/dev/null | awk '{print $2, $4}'
  echo
  echo "--- Service hikari"
  T systemctl status hikari --no-pager -l | head -25
  echo
  echo "--- Journal hikari (ce démarrage)"
  T journalctl -u hikari -b --no-pager -n 100
  echo
  echo "--- Bluetooth"
  T rfkill list
  echo "bluetooth : $(systemctl is-active bluetooth)  hciuart : $(systemctl is-active hciuart 2>/dev/null)"
  T bluetoothctl show | head -25
  echo
  echo "--- Journal Bluetooth (ce démarrage)"
  T journalctl -u bluetooth -u hciuart -b --no-pager -n 40
  echo
  echo "--- Utilisateur"
  [ -n "$USER_NAME" ] && T id "$USER_NAME"
  echo
  echo "--- Erreurs du démarrage"
  T journalctl -b -p err --no-pager -n 40
} > "$OUT.tmp" 2>&1
mv -f "$OUT.tmp" "$OUT"
sync
