#!/bin/bash
# Mise à jour sans clavier depuis la carte SD.
# preparer-carte-sd.bat ajoute à cmdline.txt, sur une carte déjà installée :
#   systemd.run=/boot/firmware/hikari-darts/scripts/hikari-maj-carte.sh
#   systemd.run_success_action=reboot systemd.run_failure_action=reboot
# Au démarrage suivant, systemd lance ce script à la place de la borne (démarrage minimal, sans réseau),
# puis redémarre normalement. Le script retire d'abord ces options : il ne tourne qu'une fois.
BOOT=/boot/firmware; [ -d "$BOOT" ] || BOOT=/boot
CMD="$BOOT/cmdline.txt"
if [ -s "$CMD" ] && grep -q 'root=' "$CMD"; then
  sed -i -e 's# systemd\.run=[^ ]*##g' -e 's# systemd\.run_success_action=[^ ]*##g' \
         -e 's# systemd\.run_failure_action=[^ ]*##g' -e 's# cloud-init=enabled##g' "$CMD"
  sync
fi

LOG="$BOOT/hikari-install.log"
exec >>"$LOG" 2>&1
echo "=== $(date '+%d/%m/%Y %H:%M:%S') : mise à jour depuis la carte SD"
# mettre-a-jour.sh copie la version de la carte (réglages et données gardés), installe ce qui manque
# (internet seulement si un paquet manque) et redémarre.
bash "$BOOT/hikari-darts/scripts/mettre-a-jour.sh" || echo "=== Échec de la mise à jour (voir ci-dessus)."
echo "=== $(date '+%d/%m/%Y %H:%M:%S') : fin de la mise à jour, redémarrage"
sync
exit 0
