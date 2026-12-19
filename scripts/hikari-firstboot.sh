#!/bin/bash
# Installation automatique de HIKARI DARTS au premier démarrage du Raspberry.
# Lancé par cloud-init (ligne ajoutée dans user-data par preparer-carte-sd.bat).
# Le journal est écrit sur la partition de démarrage : hikari-install.log, lisible depuis un PC.
BOOT=/boot/firmware; [ -d "$BOOT" ] || BOOT=/boot
SRC="$BOOT/hikari-darts"
LOG="$BOOT/hikari-install.log"
exec >>"$LOG" 2>&1
echo "=== $(date '+%d/%m/%Y %H:%M:%S') : installation automatique de HIKARI DARTS"
# Une seule installation à la fois (deux lancements en même temps se marchent dessus).
exec 9>/run/hikari-install.lock
if ! flock -n 9; then echo "Une installation est déjà en cours : rien à faire."; exit 0; fi

retry_next_boot() {
  cat > /etc/systemd/system/hikari-firstboot.service <<UNIT
[Unit]
Description=HIKARI DARTS - installation automatique (nouvel essai)
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/bin/bash $SRC/scripts/hikari-firstboot.sh
[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable hikari-firstboot.service
  echo "Nouvel essai au prochain démarrage."
  sync
}

# Pas encore d'utilisateur (assistant « Welcome to the Raspberry Pi Desktop » pas terminé) :
# on réessaie au démarrage suivant, une fois l'assistant fini.
USER_NAME="$(getent passwd | awk -F: '$3>=1000 && $3<60000 && $7 ~ /bash$/ && $1!="rpi-first-boot-wizard" {print $1; exit}')"
if [ -z "$USER_NAME" ]; then
  echo "Pas encore d'utilisateur : terminez l'assistant de démarrage, l'installation suivra au redémarrage."
  retry_next_boot
  exit 0
fi
USER_HOME="$(getent passwd "$USER_NAME" | cut -d: -f6)"

# Wi-Fi corrigé après coup dans network-config (sur la carte, depuis le PC) : cloud-init ne relit ce fichier
# qu'au tout premier démarrage, donc on crée nous-mêmes les connexions NetworkManager correspondantes.
wifi_from_card() {
  command -v nmcli >/dev/null 2>&1 || return 0
  [ -f "$BOOT/network-config" ] || return 0
  python3 - "$BOOT/network-config" <<'PY' | while IFS=$'\t' read -r ssid psk; do
import sys
try:
    import yaml
    d = yaml.safe_load(open(sys.argv[1], encoding='utf-8')) or {}
    aps = d['network']['wifis']['wlan0']['access-points'] or {}
except Exception:
    sys.exit(0)
for name, v in aps.items():
    print('%s\t%s' % (name, (v or {}).get('password', '') or ''))
PY
    [ -n "$ssid" ] || continue
    con="hikari-wifi-$(printf '%s' "$ssid" | md5sum | cut -c1-8)"
    nmcli connection delete "$con" >/dev/null 2>&1
    if [ -n "$psk" ]; then
      nmcli connection add type wifi ifname wlan0 con-name "$con" ssid "$ssid" \
        wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$psk" connection.autoconnect yes >/dev/null 2>&1
    else
      nmcli connection add type wifi ifname wlan0 con-name "$con" ssid "$ssid" connection.autoconnect yes >/dev/null 2>&1
    fi && echo "Wi-Fi de la carte enregistré : « $ssid »"
  done
  nmcli radio wifi on >/dev/null 2>&1
}

# Réseaux que le Raspberry voit (pour vérifier le nom exact du partage de connexion de l'iPhone)
wifi_seen() {
  command -v nmcli >/dev/null 2>&1 || return 0
  nmcli device wifi rescan >/dev/null 2>&1
  sleep 4
  echo "Wi-Fi visibles : $(nmcli -t -f SSID device wifi list 2>/dev/null | grep -v '^$' | sort -u | sed 's/.*/« & »/' | paste -sd ' ')"
  sync
}

wifi_from_card
echo "Attente d'internet (partage de connexion de l'iPhone allumé, « Maximiser la compatibilité »)…"
wifi_seen
sync
NET=""
for i in $(seq 1 120); do
  if curl -s --max-time 8 -o /dev/null http://deb.debian.org/ || ping -c1 -W3 deb.debian.org >/dev/null 2>&1; then
    NET=1
    break
  fi
  sleep 5
done
if [ -z "$NET" ]; then
  echo "Pas d'internet après 10 minutes : vérifiez le Wi-Fi (nom exact, majuscules comprises, et mot de passe)."
  wifi_seen
  retry_next_boot
  exit 1
fi

if [ ! -f "$USER_HOME/hikari-darts/hikari/server.py" ]; then
  echo "Copie du logiciel dans $USER_HOME/hikari-darts"
  cp -r "$SRC" "$USER_HOME/hikari-darts"
  chown -R "$USER_NAME:$USER_NAME" "$USER_HOME/hikari-darts"
fi

if bash "$USER_HOME/hikari-darts/scripts/install.sh" --user "$USER_NAME" --hotspot; then
  echo "=== $(date '+%H:%M:%S') : installation terminée, redémarrage sur la borne"
  systemctl disable hikari-firstboot.service 2>/dev/null
  rm -f /etc/systemd/system/hikari-firstboot.service
  touch "$BOOT/hikari-installe.txt"
  sync
  sleep 3
  reboot
else
  echo "=== Échec de l'installation (voir ci-dessus)."
  retry_next_boot
fi
