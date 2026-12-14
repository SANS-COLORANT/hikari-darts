"""
Modèle de la cible : segments touchés (entrée) et zones lumineuses (LED).

Segments touchés (ce que la matrice renvoie) :
    S20   simple (la matrice ED110 ne distingue pas simple intérieur / extérieur)
    SI20  simple intérieur, SO20 simple extérieur (si la cible sait les distinguer)
    D20   double, T20 triple, SB bull simple (25), DB bull double (50), MISS

Zones LED (ce qu'on peut allumer), pour chaque numéro n :
    E{n}  anneau des numéros / tour extérieur
    D{n}  double
    SO{n} simple extérieur
    T{n}  triple
    SI{n} simple intérieur
  + SB et DB pour le bull.  => 20 x 5 + 2 = 102 zones
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# Ordre des numéros dans le sens horaire, en partant du haut
BOARD_ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]
SECTOR_OF = {n: i for i, n in enumerate(BOARD_ORDER)}

RING_KINDS = ['E', 'D', 'SO', 'T', 'SI']

# Rayons normalisés (1.0 = bord extérieur du double), proportions d'une cible soft-tip
RADII = {
    'DB': (0.0, 0.065),
    'SB': (0.065, 0.135),
    'SI': (0.135, 0.56),
    'T': (0.56, 0.645),
    'SO': (0.645, 0.905),
    'D': (0.905, 1.0),
    'E': (1.0, 1.17),
}

ZONES: list[str] = []
for _n in BOARD_ORDER:
    for _k in RING_KINDS:
        ZONES.append(f'{_k}{_n}')
ZONES += ['SB', 'DB']
ZONE_INDEX = {z: i for i, z in enumerate(ZONES)}
NB_ZONES = len(ZONES)


def zone_kind(zone: str) -> str:
    if zone in ('SB', 'DB'):
        return zone
    for k in ('SO', 'SI', 'E', 'D', 'T'):
        if zone.startswith(k) and zone[len(k):].isdigit():
            return k
    raise ValueError(zone)


def zone_number(zone: str) -> int:
    if zone in ('SB', 'DB'):
        return 25
    return int(zone[len(zone_kind(zone)):])


def _geometry():
    """Centre (x, y), angle (rad, 0 = haut, sens horaire) et rayon moyen de chaque zone."""
    geo = []
    for z in ZONES:
        k = zone_kind(z)
        r0, r1 = RADII[k]
        if k in ('SB', 'DB'):
            r = (r0 + r1) / 2 if k == 'SB' else 0.0
            geo.append((0.0, 0.0, 0.0, r))
            continue
        a = SECTOR_OF[zone_number(z)] * (2 * math.pi / 20)
        r = (r0 + r1) / 2
        geo.append((r * math.sin(a), -r * math.cos(a), a, r))
    return geo


ZONE_GEO = _geometry()       # liste de (x, y, angle, rayon)


def sector_zones(n: int, kinds=('D', 'SO', 'T', 'SI')) -> list[str]:
    if n == 25:
        return ['SB', 'DB']
    return [f'{k}{n}' for k in kinds]


def ring_zones(kind: str) -> list[str]:
    if kind in ('SB', 'DB'):
        return [kind]
    return [f'{kind}{n}' for n in BOARD_ORDER]


def neighbours(n: int) -> tuple[int, int]:
    i = SECTOR_OF[n]
    return BOARD_ORDER[(i - 1) % 20], BOARD_ORDER[(i + 1) % 20]


@dataclass(frozen=True)
class Hit:
    """Une fléchette. ring : S, SI, SO, D, T, SB, DB ou MISS."""
    ring: str
    number: int         # 1..20, 25 pour le bull, 0 pour un miss

    @property
    def code(self) -> str:
        if self.ring == 'MISS':
            return 'MISS'
        if self.ring in ('SB', 'DB'):
            return self.ring
        return f'{self.ring}{self.number}'

    @property
    def mult(self) -> int:
        return {'S': 1, 'SI': 1, 'SO': 1, 'D': 2, 'T': 3, 'SB': 1, 'DB': 2, 'MISS': 0}[self.ring]

    @property
    def is_miss(self) -> bool:
        return self.ring == 'MISS'

    @property
    def is_bull(self) -> bool:
        return self.ring in ('SB', 'DB')

    @property
    def is_double(self) -> bool:       # pour les règles d'entrée / sortie
        return self.ring in ('D', 'DB')

    @property
    def is_triple(self) -> bool:
        return self.ring == 'T'

    @property
    def is_single(self) -> bool:
        return self.ring in ('S', 'SI', 'SO')

    def points(self, fat_bull: bool = False) -> int:
        if self.ring == 'MISS':
            return 0
        if self.ring == 'SB':
            return 50 if fat_bull else 25
        if self.ring == 'DB':
            return 50
        return self.number * self.mult

    @property
    def label(self) -> str:
        if self.ring == 'MISS':
            return 'MISS'
        if self.ring == 'SB':
            return 'BULL'
        if self.ring == 'DB':
            return 'D-BULL'
        prefix = {'S': 'S', 'SI': 'S', 'SO': 'S', 'D': 'D', 'T': 'T'}[self.ring]
        return f'{prefix}{self.number}'

    @property
    def family(self) -> str:
        """S, D, T, BULL, MISS : pour les couleurs et les sons."""
        if self.ring in ('S', 'SI', 'SO'):
            return 'S'
        if self.ring in ('SB', 'DB'):
            return 'BULL'
        return self.ring

    def zones(self) -> list[str]:
        """Zones LED à faire flasher pour cette fléchette."""
        if self.ring == 'MISS':
            return []
        if self.ring in ('SB', 'DB'):
            return [self.ring] if self.ring == 'DB' else ['SB', 'DB']
        if self.ring == 'S':
            return [f'SO{self.number}', f'SI{self.number}']
        return [f'{self.ring}{self.number}']

    def matches_zone(self, zone: str) -> bool:
        """La fléchette est-elle dans cette zone LED ? (S couvre SO et SI)"""
        if self.ring == 'MISS':
            return False
        k = zone_kind(zone)
        if k in ('SB', 'DB'):
            return self.ring == k
        if zone_number(zone) != self.number:
            return False
        if k == 'E':
            return False
        if self.ring == 'S':
            return k in ('SO', 'SI')
        return self.ring == k

    def to_dict(self, fat_bull=False) -> dict:
        return {'code': self.code, 'label': self.label, 'ring': self.ring, 'family': self.family,
                'number': self.number, 'mult': self.mult, 'points': self.points(fat_bull)}


MISS = Hit('MISS', 0)


def parse_hit(text: str) -> Hit:
    """'T20', 'd5', 's7' (simple intérieur, comme RaspyDarts), 'SO3', 'SB', 'DB', '25', '50', 'MISS'."""
    t = text.strip()
    u = t.upper()
    if u in ('MISS', 'M', '0', ''):
        return MISS
    if u in ('SB', 'BULL', '25', 'B'):
        return Hit('SB', 25)
    if u in ('DB', 'DBULL', 'D-BULL', '50', 'D25'):
        return Hit('DB', 25)
    if t.startswith('s') and t[1:].isdigit():       # convention RaspyDarts : s = simple intérieur
        n = int(t[1:])
        ring = 'SI'
    else:
        for ring in ('SO', 'SI', 'S', 'D', 'T'):
            if u.startswith(ring) and u[len(ring):].isdigit():
                n = int(u[len(ring):])
                break
        else:
            raise ValueError(f'segment inconnu : {text!r}')
    if n == 25:
        return Hit('DB' if ring == 'D' else 'SB', 25)
    if not 1 <= n <= 20:
        raise ValueError(f'numéro hors cible : {text!r}')
    return Hit(ring, n)


ALL_SEGMENTS = [f'{r}{n}' for r in ('S', 'D', 'T') for n in range(1, 21)] + ['SB', 'DB']
