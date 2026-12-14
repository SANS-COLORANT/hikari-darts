"""
Reprend le câblage d'une borne RaspyDarts : matrice, codes des segments, LED.

    python3 -m hikari.tools.import_raspydarts ~/.raspydarts/raspydarts.cfg
    python3 -m hikari.tools.import_raspydarts ~/.raspydarts/raspydarts.cfg --write

Sans --write, affiche ce qui serait importé. Avec --write :
  data/keys.ini     codes des segments ([SectionKeys])
  data/ledmap.ini   LED des zones ([LEDTarget])
et affiche les lignes [matrix] / [leds] à recopier dans config/hardware.ini.
"""
from __future__ import annotations

import argparse
import configparser
import sys

from ..config import save_keys, save_ledmap
from ..led.mapping import LedMap

SEGMENTS = [f'{m}{n}' for m in ('S', 'D', 'T') for n in range(1, 21)] + ['SB', 'DB']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cfg', help='raspydarts.cfg (ou pydarts.cfg)')
    ap.add_argument('--write', action='store_true')
    args = ap.parse_args()
    cp = configparser.ConfigParser(inline_comment_prefixes=('#',), interpolation=None, strict=False)
    cp.optionxform = str
    if not cp.read(args.cfg, encoding='utf-8'):
        sys.exit(f'Fichier introuvable : {args.cfg}')

    def pins(sec):
        if not cp.has_section(sec):
            return []
        return [v.strip() for v in cp[sec].values() if v.strip().isdigit()]

    lines, cols = pins('Raspberry_BoardPinsIns'), pins('Raspberry_BoardPinsOuts')
    keys = {}
    buttons = {}
    inner = {}
    if cp.has_section('SectionKeys'):
        for k, v in cp['SectionKeys'].items():
            v = v.strip()
            if not v:
                continue
            if k in SEGMENTS:
                keys[k] = v
            elif k.startswith('s') and k[1:].isdigit():
                inner[k[1:]] = v                    # RaspyDarts : s = simple intérieur
            elif k in ('PLAYERBUTTON', 'MISSDART', 'BACKUPBUTTON', 'GAMEBUTTON'):
                action = {'PLAYERBUTTON': 'next', 'MISSDART': 'miss', 'BACKUPBUTTON': 'undo', 'GAMEBUTTON': 'menu'}[k]
                buttons[action] = v
    for n, code in inner.items():                   # la cible distingue les deux simples
        keys['SI' + n] = code
        if 'S' + n in keys:
            keys['SO' + n] = keys.pop('S' + n)
    ledmap = None
    if cp.has_section('LEDTarget'):
        sec = {k: v for k, v in cp['LEDTarget'].items() if v.strip()}
        if sec:
            ledmap = LedMap.from_section(sec)
    leds = dict(cp['Raspberry_Leds']) if cp.has_section('Raspberry_Leds') else {}

    print('[matrix]')
    print('driver = gpio')
    print('lines = ' + ', '.join(lines))
    print('columns = ' + ', '.join(cols))
    print()
    if leds.get('PIN_TARGETLED') not in (None, '', '0'):
        print('[leds]')
        print('driver = ws281x')
        print(f"gpio = {leds['PIN_TARGETLED']}")
        print(f"order = {leds.get('TYP_TARGETLED', 'grb').upper()}")
        print(f"brightness = {leds.get('BRI_TARGETLED', '0.5')}")
        print()
    print(f'{len(keys)} codes de segments, {len(buttons)} boutons, '
          f'{ledmap.count if ledmap else 0} LED dans [LEDTarget]')
    if args.write:
        save_keys(keys, {a: ('m:' + c) for a, c in buttons.items() if len(c) > 2})
        gpio_buttons = {a: c for a, c in buttons.items() if len(c) <= 2}
        if gpio_buttons:
            print('[buttons]')
            for a, c in gpio_buttons.items():
                print(f'{a} = {c}')
        if ledmap:
            save_ledmap(ledmap.to_section(), ledmap.count)
        print('Écrit : data/keys.ini' + (' et data/ledmap.ini' if ledmap else ''))
        print('Recopiez les sections [matrix] / [leds] ci-dessus dans config/hardware.ini.')


if __name__ == '__main__':
    main()
