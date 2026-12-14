"""Animations de fond : mode attente (attract), menus avec croix directionnelle sur la cible."""
from __future__ import annotations

import math

from ..board import NB_ZONES, ZONE_INDEX, ZONES
from ..colors import hsv, mix, scale, WHITE, GOLD, CYAN, PINK
from .effects import AS, RS, IS_BULL, black_frame

TAU = 2 * math.pi
KIND = [ZONES[i][:2] if ZONES[i][:2] in ('SO', 'SI') else ZONES[i][0] for i in range(NB_ZONES)]


def _rainbow_spin(t, f):
    for i in range(NB_ZONES):
        c = hsv(AS[i] / TAU - t * 0.12 + RS[i] * 0.25)
        k = 0.55 + 0.45 * math.sin(t * 1.5 - RS[i] * 5)
        f[i] = list(scale(c, k))


def _comets(t, f):
    for i in range(NB_ZONES):
        if KIND[i] in ('E', 'D'):
            heads = (t * 1.3, -t * 0.9 + 3.1)
            k = 0.0
            for h, col in zip(heads, (CYAN, PINK)):
                d = (h - AS[i]) % TAU
                kk = math.exp(-d * 2.2) if KIND[i] == 'E' else math.exp(-d * 3.0) * 0.6
                f[i] = list(mix(f[i], col, min(1.0, kk))) if kk > 0.02 else f[i]
                k = max(k, kk)
        elif IS_BULL[i]:
            f[i] = list(scale(GOLD, 0.25 + 0.2 * math.sin(t * 3)))


def _radar(t, f):
    a = (t * 1.8) % TAU
    for i in range(NB_ZONES):
        if IS_BULL[i]:
            f[i] = list(scale(CYAN, 0.6))
            continue
        d = (a - AS[i]) % TAU
        k = math.exp(-d * 1.6)
        f[i] = list(scale(mix(CYAN, WHITE, k * 0.5), k * 0.9 + 0.03))


def _pinwheel(t, f):
    shift = int(t * 2.0)
    for i in range(NB_ZONES):
        if IS_BULL[i]:
            f[i] = list(hsv(t * 0.2, 1, 0.6))
            continue
        s = int(round(AS[i] / (TAU / 20))) % 20
        even = (s + shift) % 2 == 0
        ring_even = KIND[i] in ('D', 'T', 'E')
        c = hsv(t * 0.05 + (0.0 if even else 0.5), 0.9, 1.0)
        f[i] = list(scale(c, 0.85 if even == ring_even else 0.12))


def _rings(t, f):
    for i in range(NB_ZONES):
        w = math.sin(RS[i] * 9 - t * 4.0)
        k = max(0.0, w) ** 3
        f[i] = list(scale(hsv(0.55 + 0.35 * math.sin(t * 0.3)), 0.05 + 0.9 * k))


def _twinkle(t, f):
    for i in range(NB_ZONES):
        s = (math.sin(t * (2.0 + (i * 7919 % 13) * 0.4) + i * 1.7) + 1) / 2
        k = s ** 10
        f[i] = list(mix(scale((20, 30, 90), 0.5), WHITE, k))


PROGRAMS = [_rainbow_spin, _comets, _radar, _pinwheel, _rings, _twinkle]
PROGRAM_TIME = 14.0


def attract(now: float, intensity: float = 1.0) -> list:
    n = len(PROGRAMS)
    slot = int(now / PROGRAM_TIME)
    t_in = now - slot * PROGRAM_TIME
    cur = black_frame()
    PROGRAMS[slot % n](now, cur)
    if t_in < 1.0:
        prev = black_frame()
        PROGRAMS[(slot - 1) % n](now, prev)
        k = t_in
        cur = [[p[0] + (c[0] - p[0]) * k, p[1] + (c[1] - p[1]) * k, p[2] + (c[2] - p[2]) * k]
               for p, c in zip(prev, cur)]
    if intensity != 1.0:
        cur = [[c[0] * intensity, c[1] * intensity, c[2] * intensity] for c in cur]
    return cur


# Croix directionnelle : haut (20), droite (6), bas (3), gauche (11), bull = OK
DPAD = {'up': 20, 'right': 6, 'down': 3, 'left': 11}
DPAD_SECTORS = {
    'up': (5, 20, 1), 'right': (13, 6, 10), 'down': (17, 3, 19), 'left': (14, 11, 8),
}


def dpad_direction(number: int) -> str | None:
    for d, nums in DPAD_SECTORS.items():
        if number in nums:
            return d
    return None


def menu(now: float, show_dpad: bool = True) -> list:
    f = attract(now, 0.18)
    if not show_dpad:
        return f
    pulse = 0.5 + 0.5 * math.sin(now * 3.0)
    for d, n in DPAD.items():
        for z in (f'E{n}', f'D{n}', f'SO{n}'):
            f[ZONE_INDEX[z]] = list(scale(WHITE, 0.25 + 0.35 * pulse))
    for z in ('SB', 'DB'):
        f[ZONE_INDEX[z]] = list(scale(GOLD, 0.35 + 0.5 * pulse))
    return f
