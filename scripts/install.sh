#!/bin/bash
# Installation de HIKARI DARTS sur Raspberry Pi OS (Trixie ou Bookworm, avec bureau).
#   cd hikari-darts && sudo bash scripts/install.sh
# Options : --no-kiosk (pas de lancement plein écran au démarrage), --no-leds, --hotspot, --user NOM
set -e

if [ "$(id -u)" -ne 0 ]; then echo "Lancez avec sudo : sudo bash scripts/install.sh"; exit 1; fi
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
USER_NAME="${SUDO_USER:-}"
KIOSK=1; LEDS=1; HOTSPOT=0
while [ $# -gt 0 ]; do
  case "$1" in
    --no-kiosk) KIOSK=0 ;;
    --no-leds) LEDS=0 ;;
    --hotspot) HOTSPOT=1 ;;
    --user) USER_NAME="$2"; shift ;;
  esac
  shift
done
# lancé sans sudo (installation automatique au premier démarrage) : le premier utilisateur du Pi
[ -n "$USER_NAME" ] || USER_NAME="$(getent passwd | awk -F: '$3>=1000 && $3<60000 && $7 ~ /bash$/ && $1!="rpi-first-boot-wizard" {print $1; exit}')"
[ -n "$USER_NAME" ] || USER_NAME=pi
USER_HOME="$(getent passwd "$USER_NAME" | cut -d: -f6)"
export SUDO_USER="$USER_NAME"           # raspi-config s'en sert pour la connexion automatique
APT="apt-get -o DPkg::Lock::Timeout=600"
MODEL="$(tr -d '\0' < /proc/device-tree/model 2>/dev/null || echo inconnu)"
BOOT=/boot/firmware; [ -d "$BOOT" ] || BOOT=/boot
echo "== HIKARI DARTS : $APP_DIR pour $USER_NAME sur $MODEL"

echo "== Paquets"
# Au démarrage, PackageKit (notifications de mises à jour du bureau) prend le verrou d'apt
# et se relance tout seul : on le désactive (inutile sur une borne sans clavier,
# réactivable avec : sudo systemctl unmask packagekit) et on réessaie tant que le verrou est pris.
systemctl mask --now packagekit.service 2>/dev/null || true
pkill -x packagekitd 2>/dev/null || true
for i in $(seq 1 30); do
  if $APT update; then break; fi
  [ "$i" -lt 30 ] || { echo "apt update impossible."; exit 1; }
  echo "apt occupé ou pas de réseau, nouvel essai dans 10 s…"
  pkill -x packagekitd 2>/dev/null || true
  sleep 10
done
$APT install -y python3 python3-venv python3-dev python3-aiohttp python3-lgpio python3-spidev gcc curl \
  || $APT install -y python3 python3-venv python3-dev python3-pip gcc curl
if [ "$KIOSK" = 1 ]; then $APT install -y chromium || $APT install -y chromium-browser || true; fi

echo "== Environnement Python"
# --clear : repart d'un environnement propre si une installation précédente a été interrompue.
# Pas de mise à jour de pip : celui de Raspberry Pi OS suffit, et sa mise à jour échoue sur un venv abîmé.
PIP="$APP_DIR/.venv/bin/python -m pip"
sudo -u "$USER_NAME" python3 -m venv --clear --system-site-packages "$APP_DIR/.venv"
sudo -u "$USER_NAME" $PIP install -r "$APP_DIR/requirements.txt"
if [ "$LEDS" = 1 ]; then
  case "$MODEL" in
    *"Pi 5"*) echo "Pi 5 : rpi_ws281x ne le gère pas, mettez driver = spi dans [leds]" ;;
    *) sudo -u "$USER_NAME" $PIP install rpi_ws281x || echo "rpi_ws281x non installé (driver = spi possible)" ;;
  esac
fi

echo "== Configuration"
if [ ! -f "$APP_DIR/config/hardware.ini" ]; then
  sudo -u "$USER_NAME" cp "$APP_DIR/config/hardware.example.ini" "$APP_DIR/config/hardware.ini"
fi
sudo -u "$USER_NAME" mkdir -p "$APP_DIR/data/sounds"
usermod -aG gpio,spi,audio,video "$USER_NAME" 2>/dev/null || true

if [ "$LEDS" = 1 ]; then
  echo "== SPI pour les LED (GPIO 10)"
  CFG="$BOOT/config.txt"; CMD="$BOOT/cmdline.txt"
  cp -n "$CFG" "$CFG.avant-hikari" 2>/dev/null || true
  grep -q '^dtparam=spi=on' "$CFG" || echo 'dtparam=spi=on' >> "$CFG"
  case "$MODEL" in
    *"Pi 3"*|*"Pi Zero 2"*) grep -q '^core_freq=250' "$CFG" || echo 'core_freq=250' >> "$CFG" ;;
    *"Pi 4"*|*"Pi 400"*)
      grep -q '^core_freq=500' "$CFG" || echo 'core_freq=500' >> "$CFG"
      grep -q '^core_freq_min=500' "$CFG" || echo 'core_freq_min=500' >> "$CFG" ;;
  esac
  if [ -f "$CMD" ] && ! grep -q 'spidev.bufsiz' "$CMD"; then
    cp -n "$CMD" "$CMD.avant-hikari"
    sed -i '1 s/$/ spidev.bufsiz=32768/' "$CMD"
  fi
fi

# l'assistant « Welcome to the Raspberry Pi Desktop » ne doit plus s'ouvrir (borne sans clavier)
if [ -f /etc/xdg/autostart/piwiz.desktop ] && command -v cancel-rename >/dev/null; then
  echo "== Annulation de l'assistant de premier démarrage"
  cancel-rename "$USER_NAME" || true
fi

echo "== Service"
cat > /etc/systemd/system/hikari.service <<UNIT
[Unit]
Description=HIKARI DARTS
After=network-online.target sound.target
Wants=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/.venv/bin/python -m hikari
Restart=always
RestartSec=2
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
UNIT
cat > /etc/sudoers.d/hikari <<SUDO
$USER_NAME ALL=(root) NOPASSWD: /usr/bin/systemctl restart hikari, /usr/sbin/reboot, /usr/sbin/shutdown
SUDO
chmod 440 /etc/sudoers.d/hikari
systemctl daemon-reload
systemctl enable hikari

if [ "$KIOSK" = 1 ]; then
  echo "== Écran du haut en plein écran au démarrage"
  chmod +x "$APP_DIR/scripts/kiosk.sh"
  sudo -u "$USER_NAME" mkdir -p "$USER_HOME/.config/labwc" "$USER_HOME/.config/autostart"
  AS="$USER_HOME/.config/labwc/autostart"
  grep -q 'hikari' "$AS" 2>/dev/null || echo "$APP_DIR/scripts/kiosk.sh &" | sudo -u "$USER_NAME" tee -a "$AS" >/dev/null
  # sessions X11 (anciennes installations)
  sudo -u "$USER_NAME" tee "$USER_HOME/.config/autostart/hikari-kiosk.desktop" >/dev/null <<DESK
[Desktop Entry]
Type=Application
Name=HIKARI DARTS
Exec=$APP_DIR/scripts/kiosk.sh
X-GNOME-Autostart-enabled=true
NotShowIn=labwc;
DESK
  command -v raspi-config >/dev/null && raspi-config nonint do_blanking 1 || true
  command -v raspi-config >/dev/null && raspi-config nonint do_boot_behaviour B4 || true
fi

if [ "$HOTSPOT" = 1 ]; then
  echo "== Point d'accès Wi-Fi de secours"
  chmod +x "$APP_DIR/scripts/hotspot.sh"
  cat > /etc/systemd/system/hikari-hotspot.service <<UNIT
[Unit]
Description=HIKARI DARTS - point d'accès Wi-Fi si aucun réseau connu
After=NetworkManager.service
[Service]
Type=oneshot
ExecStart=$APP_DIR/scripts/hotspot.sh
[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable hikari-hotspot
fi

echo
echo "Terminé. Redémarrez le Raspberry : sudo reboot"
echo "Puis : écran du haut = http://localhost:8080/  ·  tablette = http://$(hostname).local:8080/remote"
echo "Ensuite : Système > Calibrer la cible, puis Système > Assistant LED (depuis la tablette)."
