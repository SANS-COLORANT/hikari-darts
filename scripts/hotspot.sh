#!/bin/bash
# Si le Raspberry n'a trouvé aucun Wi-Fi connu au bout de 40 s, il crée son propre réseau :
#   nom HIKARI-DARTS, mot de passe hikaridarts, borne sur http://10.42.0.1:8080/remote
SSID="${HIKARI_SSID:-HIKARI-DARTS}"
PASS="${HIKARI_PASS:-hikaridarts}"
for i in $(seq 1 40); do
  nmcli -t -f STATE general 2>/dev/null | grep -q '^connected' && exit 0
  sleep 1
done
nmcli device wifi hotspot ifname wlan0 ssid "$SSID" password "$PASS"
