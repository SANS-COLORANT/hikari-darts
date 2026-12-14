"""Petites fonctions de couleur (r, g, b en flottants 0..255)."""
from __future__ import annotations

import colorsys

BLACK = (0.0, 0.0, 0.0)
WHITE = (255.0, 255.0, 255.0)
WARM = (255.0, 214.0, 160.0)
GOLD = (255.0, 190.0, 40.0)
RED = (255.0, 30.0, 40.0)
GREEN = (40.0, 255.0, 90.0)
CYAN = (40.0, 220.0, 255.0)
PINK = (255.0, 45.0, 130.0)
BLUE = (40.0, 90.0, 255.0)

# Couleurs des familles de segments (écran + LED)
FAMILY = {'S': WARM, 'D': PINK, 'T': CYAN, 'BULL': GOLD, 'MISS': (60.0, 60.0, 80.0)}


def rgb(value) -> tuple:
    if isinstance(value, (tuple, list)):
        return (float(value[0]), float(value[1]), float(value[2]))
    s = str(value).lstrip('#')
    if len(s) == 3:
        s = ''.join(c * 2 for c in s)
    return (float(int(s[0:2], 16)), float(int(s[2:4], 16)), float(int(s[4:6], 16)))


def to_hex(c) -> str:
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(round(v)))) for v in c)


def scale(c, k: float) -> tuple:
    return (c[0] * k, c[1] * k, c[2] * k)


def mix(a, b, t: float) -> tuple:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def add(a, b) -> tuple:
    return (min(255.0, a[0] + b[0]), min(255.0, a[1] + b[1]), min(255.0, a[2] + b[2]))


def hsv(h: float, s: float = 1.0, v: float = 1.0) -> tuple:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (r * 255.0, g * 255.0, b * 255.0)
