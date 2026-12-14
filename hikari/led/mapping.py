"""
Correspondance zones de la cible -> numéros de LED sur le ruban.

Format (section [ledmap] de hardware.ini, même esprit que [LEDTarget] de RaspyDarts) :
    D20  = 0-3          (LED 0, 1, 2, 3)
    SO20 = 4,5,6
    T20  = 7
    SI20 = 8-10
    E20  = 11, 12       (anneau des numéros, facultatif)
    SB   = 200-202
    DB   = 203
Une clé S20 (format RaspyDarts : tous les simples d'un secteur) est acceptée : ses LED servent
alors au simple extérieur et au simple intérieur.
"""
from __future__ import annotations

from ..board import ZONE_INDEX, ZONES, BOARD_ORDER


def parse_indices(text) -> list[int]:
    out = []
    for part in str(text or '').replace(';', ',').split(','):
        part = part.strip()
        if not part:
            continue
        if '-' in part:
            a, b = part.split('-', 1)
            a, b = int(a), int(b)
            step = 1 if b >= a else -1
            out.extend(range(a, b + step, step))
        else:
            out.append(int(part))
    return out


def format_indices(leds: list[int]) -> str:
    """[0,1,2,3,7,9,8] -> '0-3, 7, 9-8'"""
    if not leds:
        return ''
    parts = []
    start = prev = leds[0]
    step = 0
    for x in leds[1:]:
        d = x - prev
        if step == 0 and d in (1, -1):
            step = d
        elif d != step or d not in (1, -1):
            parts.append(_rng(start, prev))
            start = x
            step = 0
        prev = x
    parts.append(_rng(start, prev))
    return ', '.join(parts)


def _rng(a, b):
    return str(a) if a == b else f'{a}-{b}'


class LedMap:
    def __init__(self, zone_leds: dict | None = None, count: int | None = None):
        self.zone_leds = {}
        for z, leds in (zone_leds or {}).items():
            if z in ZONE_INDEX and leds:
                self.zone_leds[z] = list(leds)
        mx = max((max(v) for v in self.zone_leds.values()), default=-1)
        self.count = max(count or 0, mx + 1)
        self._build()

    def _build(self):
        self.pairs = [(ZONE_INDEX[z], leds) for z, leds in self.zone_leds.items()]
        cover = {}
        for zi, leds in self.pairs:
            for l in leds:
                cover[l] = cover.get(l, 0) + 1
        self.shared = any(v > 1 for v in cover.values())

    @classmethod
    def from_section(cls, section: dict, count: int | None = None) -> 'LedMap':
        zl = {}
        for key, value in section.items():
            k = key.strip().upper()
            leds = parse_indices(value)
            if not leds:
                continue
            if k.startswith('S') and k[1:].isdigit():            # RaspyDarts : S20 = tous les simples
                zl.setdefault(f'SO{k[1:]}', []).extend(leds)
                zl.setdefault(f'SI{k[1:]}', []).extend(leds)
            elif k in ZONE_INDEX:
                zl.setdefault(k, []).extend(leds)
        return cls(zl, count)

    def to_section(self) -> dict:
        out = {}
        for z in ZONES:
            if z in self.zone_leds:
                out[z] = format_indices(self.zone_leds[z])
        return out

    def to_json(self) -> dict:
        return {'count': self.count, 'zones': self.zone_leds}

    def render(self, zone_bytes: list) -> bytearray:
        """zone_bytes : liste de (r, g, b) entiers par zone -> tampon RGB pour le ruban."""
        buf = bytearray(3 * self.count)
        if self.shared:
            for zi, leds in self.pairs:
                r, g, b = zone_bytes[zi]
                if r or g or b:
                    for l in leds:
                        j = 3 * l
                        if r > buf[j]:
                            buf[j] = r
                        if g > buf[j + 1]:
                            buf[j + 1] = g
                        if b > buf[j + 2]:
                            buf[j + 2] = b
        else:
            for zi, leds in self.pairs:
                c = zone_bytes[zi]
                if c[0] or c[1] or c[2]:
                    px = bytes(c)
                    for l in leds:
                        buf[3 * l:3 * l + 3] = px
        return buf


def generate_layout(per_zone: dict, sector_order: str = 'board', ring_first: bool = False,
                    serpentine: bool = True, bull=(2, 1)) -> LedMap:
    """
    Génère une correspondance pour un câblage régulier : chaque secteur est câblé de l'extérieur
    vers le centre (D, SO, T, SI), un secteur après l'autre dans le sens horaire en partant du 20.
    per_zone : nombre de LED par zone, ex. {'E': 0, 'D': 3, 'SO': 4, 'T': 2, 'SI': 4}.
    serpentine : un secteur sur deux est câblé du centre vers l'extérieur (le ruban fait des allers-retours).
    """
    kinds = ['E', 'D', 'SO', 'T', 'SI']
    zl = {}
    i = 0
    order = BOARD_ORDER
    for s, n in enumerate(order):
        seq = kinds if not (serpentine and s % 2) else list(reversed(kinds))
        for k in seq:
            c = int(per_zone.get(k, 0))
            if c:
                leds = list(range(i, i + c))
                if serpentine and s % 2:
                    leds.reverse()
                zl[f'{k}{n}'] = leds
                i += c
    sb, db = bull
    if sb:
        zl['SB'] = list(range(i, i + sb))
        i += sb
    if db:
        zl['DB'] = list(range(i, i + db))
        i += db
    return LedMap(zl, i)
