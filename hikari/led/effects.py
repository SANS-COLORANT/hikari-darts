"""
Effets LED temporaires (flash, onde, balayage, feu d'artifice…), calculés par zone.

Une image (frame) est une liste de NB_ZONES listes [r, g, b] (0..255, flottants).
Chaque effet a un début et une durée ; la session les déclenche sur les événements du jeu.
"""
from __future__ import annotations

import math
import random

from ..board import NB_ZONES, ZONE_GEO, ZONE_INDEX, ZONES, zone_kind, ring_zones
from ..colors import rgb, mix, hsv, WHITE, GOLD, RED, CYAN, PINK, GREEN, FAMILY

XS = [g[0] for g in ZONE_GEO]
YS = [g[1] for g in ZONE_GEO]
AS = [g[2] for g in ZONE_GEO]
RS = [g[3] for g in ZONE_GEO]
IS_BULL = [zone_kind(z) in ('SB', 'DB') for z in ZONES]
ALL = list(range(NB_ZONES))
ALL_ZONES = list(ZONES)


def black_frame():
    return [[0.0, 0.0, 0.0] for _ in range(NB_ZONES)]


def add_px(frame, i, c, k):
    f = frame[i]
    f[0] = min(255.0, f[0] + c[0] * k)
    f[1] = min(255.0, f[1] + c[1] * k)
    f[2] = min(255.0, f[2] + c[2] * k)


def over_px(frame, i, c, k):
    f = frame[i]
    f[0] += (c[0] - f[0]) * k
    f[1] += (c[1] - f[1]) * k
    f[2] += (c[2] - f[2]) * k


def idx(zones):
    return [ZONE_INDEX[z] for z in zones if z in ZONE_INDEX]


def zone_center(zone):
    g = ZONE_GEO[ZONE_INDEX[zone]]
    return g[0], g[1]


class Effect:
    def __init__(self, start: float, duration: float):
        self.start = start
        self.duration = max(0.01, duration)

    def done(self, now):
        return now - self.start >= self.duration

    def apply(self, frame, now):
        t = now - self.start
        if t < 0:
            return
        self.render(frame, t, min(1.0, t / self.duration))

    def render(self, frame, t, p):
        pass


class Flash(Effect):
    """Les zones s'allument d'un coup (avec un cœur blanc) puis s'éteignent."""
    def __init__(self, start, zones, color, duration=0.55, white_core=True):
        super().__init__(start, duration)
        self.ids = idx(zones)
        self.color = rgb(color)
        self.white = white_core

    def render(self, frame, t, p):
        k = (1 - p) ** 1.6
        c = mix(WHITE, self.color, min(1.0, t / 0.09)) if self.white else self.color
        for i in self.ids:
            over_px(frame, i, c, k)


class Ripple(Effect):
    """Un anneau de lumière part d'une zone et s'élargit (speed < 0 et r0 > 0 : il se referme, comme un iris)."""
    def __init__(self, start, color, origin=(0.0, 0.0), duration=1.1, speed=1.7, width=0.17, r0=0.0):
        super().__init__(start, duration)
        self.color = rgb(color)
        self.ox, self.oy = origin
        self.speed = speed
        self.width = width
        self.r0 = r0

    def render(self, frame, t, p):
        ring = self.r0 + self.speed * t
        fade = (1 - p) ** 1.2 if self.speed >= 0 else 0.4 + 0.6 * p
        c = self.color
        for i in ALL:
            d = math.hypot(XS[i] - self.ox, YS[i] - self.oy)
            x = (d - ring) / self.width
            if -3 < x < 3:
                add_px(frame, i, c, math.exp(-x * x) * fade)


class Wipe(Effect):
    """Remplit les zones du centre vers l'extérieur puis s'efface."""
    def __init__(self, start, zones, color, duration=0.9):
        super().__init__(start, duration)
        ids = idx(zones)
        self.ids = sorted(ids, key=lambda i: RS[i])
        self.color = rgb(color)

    def render(self, frame, t, p):
        n = len(self.ids)
        fill = min(1.0, p / 0.45)
        fade = 1.0 if p < 0.6 else (1 - p) / 0.4
        for j, i in enumerate(self.ids):
            if j / max(1, n) <= fill:
                over_px(frame, i, self.color, fade)


class Sweep(Effect):
    """Un rayon de lumière fait le tour de la cible."""
    def __init__(self, start, color, duration=1.0, turns=1.0, width=0.5, a0=0.0, rainbow=False):
        super().__init__(start, duration)
        self.color = rgb(color)
        self.turns, self.width, self.a0, self.rainbow = turns, width, a0, rainbow

    def render(self, frame, t, p):
        a = self.a0 + self.turns * 2 * math.pi * p
        fade = 1.0 if p < 0.8 else (1 - p) / 0.2
        for i in ALL:
            if IS_BULL[i]:
                continue
            behind = (a - AS[i]) % (2 * math.pi)       # distance angulaire derrière la tête du rayon
            ahead = (AS[i] - a) % (2 * math.pi)
            k = math.exp(-behind / self.width) if behind < self.width * 5 else 0.0
            if ahead < 0.12:
                k = max(k, 1 - ahead / 0.12)
            if k > 0.01:
                c = hsv(AS[i] / (2 * math.pi) + p) if self.rainbow else self.color
                add_px(frame, i, c, k * fade)


class Strobe(Effect):
    def __init__(self, start, color, duration=0.8, hz=10.0, zones=None):
        super().__init__(start, duration)
        self.color = rgb(color)
        self.hz = hz
        self.ids = idx(zones) if zones else ALL

    def render(self, frame, t, p):
        if int(t * self.hz * 2) % 2:
            return
        for i in self.ids:
            over_px(frame, i, self.color, 1.0 - p * 0.5)


class Pulse(Effect):
    """La cible entière (ou des zones) respire n fois."""
    def __init__(self, start, color, duration=1.0, count=2, zones=None, blend='over'):
        super().__init__(start, duration)
        self.color = rgb(color)
        self.count = count
        self.ids = idx(zones) if zones else ALL
        self.blend = over_px if blend == 'over' else add_px

    def render(self, frame, t, p):
        k = math.sin(math.pi * ((p * self.count) % 1.0)) ** 2
        for i in self.ids:
            self.blend(frame, i, self.color, k)


class Spokes(Effect):
    """Rayons de lumière qui partent du centre et tournent (le bull)."""
    def __init__(self, start, color, duration=1.1, n=8, turn=0.35, width=0.16, a0=0.0):
        super().__init__(start, duration)
        self.color = rgb(color)
        self.n, self.turn, self.width, self.a0 = n, turn, width, a0

    def render(self, frame, t, p):
        env = min(1.0, t / 0.12) * (1 - p) ** 1.3
        reach = 0.25 + 0.9 * min(1.0, t / 0.25)
        step = 2 * math.pi / self.n
        rot = self.a0 + self.turn * 2 * math.pi * p
        for i in ALL:
            if RS[i] > reach:
                continue
            d = (AS[i] - rot) % step
            d = min(d, step - d)
            k = math.exp(-(d / self.width) ** 2)
            if k > 0.02:
                add_px(frame, i, self.color, k * env)


class Sparkle(Effect):
    def __init__(self, start, color=None, duration=2.0, density=0.35, seed=None):
        super().__init__(start, duration)
        self.color = rgb(color) if color is not None else None
        r = random.Random(seed)
        self.phase = [r.random() * 6.28 for _ in ALL]
        self.rate = [3 + r.random() * 6 for _ in ALL]
        self.hue = [r.random() for _ in ALL]
        self.density = density

    def render(self, frame, t, p):
        env = min(1.0, t / 0.2) * (1.0 if p < 0.7 else (1 - p) / 0.3)
        thr = 1 - self.density
        for i in ALL:
            s = (math.sin(t * self.rate[i] + self.phase[i]) + 1) / 2
            if s > thr:
                k = ((s - thr) / self.density) ** 2 * env
                c = self.color if self.color is not None else hsv(self.hue[i])
                add_px(frame, i, c, k)


class Rainbow(Effect):
    def __init__(self, start, duration=2.5, speed=0.6, intensity=1.0):
        super().__init__(start, duration)
        self.speed = speed
        self.intensity = intensity

    def render(self, frame, t, p):
        env = min(1.0, t / 0.3) * (1.0 if p < 0.75 else (1 - p) / 0.25) * self.intensity
        for i in ALL:
            c = hsv(AS[i] / (2 * math.pi) + t * self.speed + RS[i] * 0.4)
            over_px(frame, i, c, env)


class Fireworks(Effect):
    """Plusieurs ondes colorées qui partent de points au hasard."""
    def __init__(self, start, duration=3.0, count=7, seed=None, colors=None):
        super().__init__(start, duration)
        r = random.Random(seed)
        self.bursts = []
        for k in range(count):
            a = r.random() * 6.28
            d = 0.25 + r.random() * 0.65
            c = rgb(colors[k % len(colors)]) if colors else hsv(r.random())
            self.bursts.append((k * duration * 0.75 / count, d * math.sin(a), -d * math.cos(a), c))

    def render(self, frame, t, p):
        for (t0, ox, oy, c) in self.bursts:
            tt = t - t0
            if tt < 0 or tt > 0.9:
                continue
            ring = 1.6 * tt
            fade = (1 - tt / 0.9) ** 1.4
            for i in ALL:
                d = math.hypot(XS[i] - ox, YS[i] - oy)
                x = (d - ring) / 0.16
                if -3 < x < 3:
                    add_px(frame, i, c, math.exp(-x * x) * fade)
                if d < 0.15 and tt < 0.15:
                    add_px(frame, i, WHITE, 1 - tt / 0.15)


class Spiral(Effect):
    """Comète qui part du centre en spirale."""
    def __init__(self, start, color, duration=1.4, turns=2.0):
        super().__init__(start, duration)
        self.color = rgb(color)
        self.turns = turns

    def render(self, frame, t, p):
        a = self.turns * 2 * math.pi * p
        r = 1.05 * p
        cx, cy = r * math.sin(a), -r * math.cos(a)
        for i in ALL:
            d = math.hypot(XS[i] - cx, YS[i] - cy)
            if d < 0.45:
                add_px(frame, i, self.color, math.exp(-(d / 0.16) ** 2))


# ---------------------------------------------------------------------------- catalogue

def hit_effects(hit: dict, player_color, now: float) -> list:
    """Effet par défaut quand une fléchette touche (hit = Hit.to_dict())."""
    from ..board import parse_hit
    if hit['ring'] == 'MISS':
        return [Pulse(now, (90, 0, 10), 0.35, 1, zones=ring_zones('E'), blend='add')]
    h = parse_hit(hit['code'])
    fam = hit['family']
    col = mix(FAMILY[fam], rgb(player_color), 0.25)
    zones = h.zones()
    if hit['ring'] == 'DB':
        # comme à l'écran : un iris de lumière se referme sur le bull, puis tout explose
        T = 0.18
        return [Ripple(now, GOLD, (0, 0), T, speed=-1.15 / T, width=0.12, r0=1.15),
                Flash(now + T, ALL_ZONES, (255, 236, 190), 0.5),
                Ripple(now + T, GOLD, (0, 0), 1.0, speed=1.6, width=0.2),
                Ripple(now + T + 0.12, WHITE, (0, 0), 0.8, speed=1.9, width=0.1),
                Spokes(now + T, GOLD, 1.2, n=10, turn=0.3),
                Sparkle(now + T + 0.2, GOLD, 1.1, density=0.25)]
    if fam == 'BULL':
        return [Flash(now, zones, GOLD, 0.8), Ripple(now, GOLD, (0, 0), 0.9, speed=1.7, width=0.18),
                Spokes(now, GOLD, 1.0, n=8, turn=0.3)]
    fx = [Flash(now, zones, col, 0.55 if fam == 'S' else 0.75)]
    ox, oy = zone_center(zones[0])
    if hit['code'] == 'T20':
        # l'éclair : le quartier du 20 crépite, deux ondes, des étincelles cyan
        fx += [Strobe(now, (200, 250, 255), 0.4, 14, zones=['SO20', 'SI20', 'T20', 'D20']),
               Ripple(now, col, (ox, oy), 0.8, speed=2.2, width=0.12),
               Ripple(now + 0.08, WHITE, (ox, oy), 0.7, speed=2.4, width=0.08),
               Sparkle(now + 0.05, CYAN, 0.6, density=0.3)]
    elif fam == 'T':
        for k in range(3):
            fx.append(Ripple(now + 0.05 * k, col, (ox, oy), 0.7, speed=2.0 + 0.3 * k, width=0.1))
    elif fam == 'D':
        for k in range(2):
            fx.append(Ripple(now + 0.07 * k, col, (ox, oy), 0.75, speed=1.9 + 0.3 * k, width=0.12))
    else:
        fx.append(Ripple(now, col, (ox, oy), 0.5, speed=1.6, width=0.08))
    return fx


def named_effects(name: str, now: float, color=WHITE, **args) -> list:
    """Effets demandés par les jeux (événement 'led') et awards."""
    c = rgb(color)
    if name == 'flash':
        return [Flash(now, args.get('zones', []), c, args.get('duration', 0.6))]
    if name == 'ripple':
        o = zone_center(args['zone']) if args.get('zone') else (0.0, 0.0)
        return [Ripple(now, c, o, args.get('duration', 1.1))]
    if name == 'wipe':
        return [Wipe(now, args.get('zones', []), c, args.get('duration', 0.9))]
    if name == 'bust':
        return [Pulse(now, RED, 1.1, 2), Strobe(now, (255, 0, 0), 0.35, 14, zones=ring_zones('E'))]
    if name == 'next':
        return [Sweep(now, c, 0.7, 1.0, 0.45)]
    if name == 'menu_move':
        return [Ripple(now, c, (0, 0), 0.6, speed=2.4, width=0.1)]
    if name == 'menu_ok':
        return [Flash(now, ['SB', 'DB'], GOLD, 0.4), Ripple(now, c, (0, 0), 0.8, speed=2.0)]
    # ---- awards
    if name in ('hat_trick', 'three_black'):
        cc = GOLD if name == 'hat_trick' else (255, 20, 30)
        fx = []
        for k in range(3):
            fx.append(Flash(now + k * 0.33, ['SB', 'DB'], cc, 0.4))
            fx.append(Ripple(now + k * 0.33, cc, (0, 0), 1.0))
        fx.append(Sparkle(now + 0.9, cc, 1.8))
        if name == 'three_black':
            fx.append(Strobe(now + 1.0, (255, 255, 255), 0.6, 12, zones=['DB']))
        return fx
    if name == 'ton80':
        return [Strobe(now, WHITE, 1.0, 12, zones=['T20']), Sweep(now + 0.3, GOLD, 1.6, 2.0, 0.6),
                Fireworks(now + 1.2, 2.6, 8, colors=[GOLD, WHITE, CYAN, PINK])]
    if name == 'high_ton':
        return [Sweep(now, c, 1.4, 2.0, 0.55), Ripple(now + 0.6, GOLD, (0, 0), 1.2)]
    if name == 'low_ton':
        return [Sweep(now, c, 1.0, 1.0, 0.5), Ripple(now + 0.4, c, (0, 0), 1.0)]
    if name == 'three_bed':
        zones = args.get('zones') or []
        return [Flash(now + k * 0.25, zones, c, 0.35) for k in range(3)] + [Ripple(now + 0.6, c, (0, 0))]
    if name == 'white_horse':
        return [Wipe(now, [z for z in ZONES if zone_kind(z) != 'E'], WHITE, 1.2), Sparkle(now + 0.8, WHITE, 1.8)]
    if name.startswith('marks'):
        n = int(name[5:])
        return [Ripple(now + k * 0.28, c, (0, 0), 1.0) for k in range(n - 3)] + [Sparkle(now, c, 1.6, 0.25)]
    if name in ('shanghai', 'win'):
        return [Rainbow(now, 3.2), Fireworks(now + 0.4, 3.6, 9)]
    if name == 'checkout':
        return [Spiral(now, GOLD, 1.2), Fireworks(now + 0.6, 2.4, 6, colors=[GOLD, WHITE, c])]
    if name == 'half':
        return [Pulse(now, (255, 40, 0), 1.2, 2)]
    if name == 'perfect':
        return [Wipe(now, [z for z in ZONES if zone_kind(z) != 'E'], GREEN, 1.0), Sparkle(now + 0.6, GREEN, 1.4)]
    if name == 'killer':
        return [Strobe(now, RED, 0.9, 9), Ripple(now + 0.3, RED, (0, 0), 1.0)]
    if name == 'jackpot':
        return [Sparkle(now, GOLD, 1.8, 0.4), Sweep(now, GOLD, 1.2, 1.0)]
    return [Ripple(now, c, (0, 0))]
