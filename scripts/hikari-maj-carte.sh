#!/bin/bash
# Mise à jour sans clavier : lancé au démarrage par cloud-init quand preparer-carte-sd.bat a copié une
# nouvelle version sur une carte déjà installée (option « cloud-init=enabled » + nouvel instance_id).
# Copie la version de la carte, installe ce qui manque (internet seulement si un paquet manque) et redémarre.
BOOT=/boot/firmware; [ -d "$BOOT" ] || BOOT=/boot
LOG="$BOOT/hikari-install.log"
exec >>"$LOG" 2>&1
echo "=== $(date '+%d/%m/%Y %H:%M:%S') : mise à jour depuis la carte SD"
exec 9>/run/hikari-install.lock
if ! flock -n 9; then echo "Une installation est déjà en cours : rien à faire."; exit 0; fi
# cloud-init ne doit plus tourner aux démarrages suivants
if grep -q ' cloud-init=enabled' "$BOOT/cmdline.txt" 2>/dev/null; then
  sed -i 's/ cloud-init=enabled//' "$BOOT/cmdline.txt"
  sync
fi
if bash "$BOOT/hikari-darts/scripts/mettre-a-jour.sh"; then
  :                                    # mettre-a-jour.sh redémarre le Raspberry
else
  echo "=== Échec de la mise à jour (voir ci-dessus)."
  sync
fi
