"""Sons à thème des animations HIKARI DARTS version 3 (scènes 3D de 5 s), calés image par image.

    python3 tools/sons/sons_v3.py tools/sons/voix web/sounds [--seulement award_ton80,win]

Les instruments de base (cuivres, cloches, pièces, timbales, réverbération, voix d'annonceur, mastering)
viennent de generer_sons.py ; ce fichier ajoute les bruitages de chaque décor et la chronologie de chaque
scène (mêmes numéros d'image que tools/blender/hk_scenes.py ; image 1 = 0 s, 30 images/s).
"""
import os
import sys

import math

import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generer_sons as G  # noqa: E402
from generer_sons import (SR, Bus, applause, bell, brass_chord, coin_rain, cymbal, f, filt, glock, impact, norm,  # noqa: E402
                          note, noise, reverb, riser, shimmer, snare_roll, stab, timpani, tt, whoosh, win_jingle)

DUR = 5.0


# =============================================================================== bruitages
def rocket_whistle(dur, seed=1, f0=700, f1=2600):
    """Fusée de feu d'artifice qui monte : sifflement qui grimpe + souffle."""
    t = tt(dur)
    fr = f0 * (f1 / f0) ** ((t / dur) ** 0.8) * (1 + 0.012 * np.sin(2 * np.pi * 7 * t))
    tone = np.sin(2 * np.pi * np.cumsum(fr) / SR)
    hiss = filt(noise(len(t), seed), 'bandpass', [2500, 9000], 2)
    env = np.minimum(t / 0.05, 1) * (0.4 + 0.6 * t / dur)
    return (0.55 * tone + 0.35 * norm(hiss)) * env


def boom(seed=3, size=1.0, dist=0.0):
    """Explosion de feu d'artifice : coup sourd + souffle + claquement ; dist > 0 = lointaine (plus sourde)."""
    d = 1.6 + 0.8 * size
    t = tt(d)
    n = noise(len(t), seed)
    fr = 42 + 30 * np.exp(-t / 0.08)
    thump = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t / (0.35 * size))
    body = filt(n, 'lowpass', 900 - 500 * dist) * np.exp(-t / (0.45 * size))
    crack = filt(n, 'highpass', 2500) * np.exp(-t / 0.03) * (1 - dist)
    x = 1.0 * thump + 0.8 * norm(body) + 0.5 * norm(crack)
    if dist:
        x = filt(x, 'lowpass', 2200 - 1500 * dist)
    return np.tanh(1.8 * norm(x)) / np.tanh(1.8)


def crackle(dur, rate=180, seed=5, bright=1.0):
    """Crépitement d'étincelles (paillettes) : petits claquements aléatoires qui s'espacent."""
    st = np.zeros((int(dur * SR), 2))
    rng = np.random.default_rng(seed)
    t = 0.0
    while t < dur:
        t += rng.exponential(1.0 / (rate * np.exp(-t / (dur * 0.5)) + 1e-3))
        a = int(t * SR)
        if a >= len(st) - 600:
            break
        n = int(rng.uniform(0.002, 0.008) * SR)
        click = filt(noise(n + 64, int(rng.integers(1e9))), 'bandpass', [2000 * bright, 9000], 2)[:n] * np.exp(-np.arange(n) / (n / 3))
        g = rng.uniform(0.2, 1.0) * np.exp(-t / dur)
        p = rng.uniform(-0.9, 0.9)
        th = (p + 1) * np.pi / 4
        st[a:a + n, 0] += click * g * np.cos(th)
        st[a:a + n, 1] += click * g * np.sin(th)
    return st / (np.abs(st).max() + 1e-9)


def swish(dur=0.22, seed=7, f0=5000, f1=1200):
    return whoosh(dur, seed=seed, f0=f0, f1=f1, width=0.5)


def crowd_cheer(dur, seed=11):
    """Foule qui acclame : brouhaha de voix (bruit formanté) + sifflets + applaudissements."""
    t = tt(dur)
    st = np.zeros((len(t), 2))
    for ch in range(2):
        n = noise(len(t), seed + ch)
        roar = sum(filt(n, 'bandpass', [fc * 0.8, fc * 1.25], 2) * (0.6 + 0.4 * np.sin(2 * np.pi * r * t + ch))
                   for fc, r in ((500, 1.3), (900, 1.7), (1600, 2.3), (2600, 2.9)))
        st[:, ch] = norm(roar)
    env = np.minimum(t / 0.25, 1) * np.exp(-np.maximum(t - dur * 0.5, 0) / (dur * 0.35))
    st *= env[:, None]
    ap = applause(dur, density=70, seed=seed + 5)
    st[: min(len(st), len(ap))] += 0.8 * ap[: len(st)]
    rng = np.random.default_rng(seed + 9)
    for _ in range(3):                                          # sifflets de supporters
        t0 = rng.uniform(0.1, dur * 0.5)
        w = tt(0.45)
        fr = 2200 + 600 * np.sin(np.pi * w / 0.45)
        wh = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.sin(np.pi * w / 0.45) * 0.25
        a = int(t0 * SR)
        b = min(len(st), a + len(wh))
        st[a:b, int(rng.integers(2))] += wh[: b - a]
    return st / (np.abs(st).max() + 1e-9)


def letter_clinks(m, start, n, stagger, root, gain=0.18):
    """Chaque lettre qui arrive : petit souffle + tintement métallique de plus en plus aigu."""
    for i in range(n):
        tt0 = f(start + i * stagger)
        m.add(swish(0.25, seed=200 + i), tt0, gain, pan=-0.7 + 1.4 * i / max(1, n - 1))
        m.add(glock(note(root + 24 + [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24, 26, 28, 31, 33][i % 15]), 0.35),
              tt0 + 0.3, gain * 0.9, pan=-0.7 + 1.4 * i / max(1, n - 1))


def title_hit(m, t, root, tier=3, money=False, crowd=True, jingle=True):
    """Le titre se pose : coup d'orchestre, ritournelle, cloches, foule (selon le niveau de l'award)."""
    stab(root, m, t, gain=0.55, weight=0.8 + 0.15 * tier)
    if jingle:
        win_jingle(root, t + 0.05, m, count=8 + 2 * tier, gain=0.28 + 0.04 * tier)
    if tier >= 2:
        m.add(G.alarm_bell(0.9 + 0.35 * tier), t + 0.1, 0.1 + 0.04 * tier, pan=0.35)
    if crowd and tier >= 2:
        m.add2(crowd_cheer(DUR - t, seed=root), t + 0.05, 0.22 + 0.04 * tier)
    if money:
        m.add2(coin_rain(1.6, rate=50 + 15 * tier, seed=root), t + 0.2, 0.3)


def finish(m, voice, voice_t, wet=0.2, fade=4.62):
    m.x = reverb(m.x, 2.2, wet)
    if voice is not None:
        v = Bus(len(m.x) / SR)
        v.add2(voice, voice_t)
        m.x = G.duck(m.x, v.x, 0.45) + v.x * 1.05
    return G.master(m.x, fade_from=fade)


# =============================================================================== scènes
def land_frame(start, letters, stagger, dur):
    """Image où la dernière lettre du titre est posée (comme Title.fly_in dans hk_kit.py)."""
    return start + (letters - 1) * stagger + dur


def s_ton80(voice):
    """Comètes 4/10/16 -> 44-46, explosion 46, lettres 48 (5 lettres, pas 2, 13 images) -> posé 69,
    bouquets 58, 72, 86, 98, 110, 122, éclats 74 et 112."""
    m = Bus(DUR + 0.3)
    for i, (a, b) in enumerate(((4, 44), (10, 45), (16, 46))):
        d = f(b) - f(a)
        m.add(rocket_whistle(d, seed=10 + i, f0=600 + 80 * i, f1=2300 + 150 * i), f(a), 0.22,
              pan=np.linspace(-0.5 + 0.5 * i, 0, int(d * SR)))
    m.add(riser(f(46) - f(24), seed=71), f(24), 0.25)
    m.add(boom(seed=3, size=1.3), f(46), 0.95)
    m.add2(crackle(2.2, rate=260, seed=5), f(47), 0.32)
    m.add(G.cymbal(2.2, seed=46), f(46), 0.25)
    land = land_frame(48, 5, 2, 13)
    letter_clinks(m, 48, 5, 2, 60)
    title_hit(m, f(land), 60, tier=3, money=True)
    for n, fr in enumerate((58, 72, 86, 98, 110, 122)):
        m.add(boom(seed=30 + n, size=0.8, dist=0.55), f(fr), 0.35, pan=(-0.6, 0.6, 0.0, -0.7, 0.7, 0.1)[n])
        m.add2(crackle(1.4, rate=120, seed=40 + n), f(fr) + 0.25, 0.12)
    m.add(shimmer(0.7, seed=93), f(74), 0.1, pan=np.linspace(-0.6, 0.6, int(0.7 * SR)))
    m.add(shimmer(0.7, seed=94), f(112), 0.08, pan=np.linspace(-0.6, 0.6, int(0.7 * SR)))
    return finish(m, voice, f(land) + 0.05)


def s_ton80_v4(voice):
    """TON 80 « grand spectacle » (hk_scenes.award_ton80_v4) : ralenti macro 1-24 (ondes 5/11/17), coupe 25,
    comètes 25-49, impacts T20 50/58/66, surcharge 66-76, explosion 76, lettres 84/87/90/93/96, néon 97,
    anneaux 98/102, éclats 104-120 et 130-142, feux d'artifice 104/116/128/140."""
    m = Bus(DUR + 0.3)
    # plan 1 : ralenti, grave et feutré
    m.add(drone(f(25), f0=34.0, seed=5), 0.0, 0.42)
    m.add(whoosh(f(25), seed=81, f0=900, f1=180, width=0.6), 0.0, 0.3, pan=np.linspace(-0.8, 0.5, int(f(25) * SR)))
    for k, fr in enumerate((5, 11, 17)):                  # ondes de choc dorées au ralenti
        t_ = tt(0.7)
        whomp = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t_ / 0.25) + 28) / SR) * np.exp(-t_ / 0.3)
        m.add(norm(whomp), f(fr), 0.5 - 0.06 * k)
        m.add(filt(whoosh(0.6, seed=300 + k, f0=700, f1=200), 'lowpass', 900), f(fr), 0.18)
    m.add(riser(f(25) - f(10), seed=72), f(10), 0.3)
    # coupe : accélération brutale
    m.add(whoosh(0.3, seed=83, f0=7000, f1=900, width=0.35), f(24), 0.55, pan=np.linspace(-0.6, 0.6, int(0.3 * SR)))
    m.add(impact(seed=25, weight=0.7), f(25), 0.45)
    # plan 2 : trois comètes, aurores et projecteurs
    for i, (a, b) in enumerate(((25, 50), (28, 58), (31, 66))):
        d = f(b) - f(a)
        m.add(rocket_whistle(d, seed=10 + i, f0=520 + 90 * i, f1=2400 + 200 * i), f(a), 0.3 - 0.04 * i,
              pan=np.linspace(-0.6 + 0.6 * i, 0, int(d * SR)))
    m.add(crystal_pad(f(50) - f(25), [72, 76, 79, 83], seed=21), f(25), 0.15)
    m.add(wind(1.2, seed=9), f(25), 0.12, pan=np.linspace(0.4, -0.4, int(1.2 * SR)))
    # plan 3 : trois impacts dans le T20, de plus en plus forts (mi, sol, si... -> do au titre)
    for k, (fr, root) in enumerate(((50, 52), (58, 55), (66, 59))):
        m.add(dart_thock_big(seed=40 + k), f(fr), 0.7)
        m.add(boom(seed=50 + k, size=0.8 + 0.2 * k), f(fr), 0.55 + 0.1 * k)
        stab(root, m, f(fr), gain=0.32 + 0.06 * k, weight=0.6 + 0.15 * k)
        m.add2(crackle(0.9, rate=200, seed=60 + k), f(fr) + 0.04, 0.16)
    # surcharge 66-76 : la cible grésille et monte en tension
    d = f(75) - f(66)                                   # ... puis 1 image de silence avant l'explosion
    m.add(G.power_up(d) * np.minimum((d - tt(d)) / 0.03, 1), f(66), 0.4)
    m.add(neon_buzz(d, seed=6) * np.linspace(0.2, 1, int(d * SR)), f(66), 0.22)
    m.add(snare_roll(d, seed=51, rate=34) * np.linspace(0.3, 1, int(d * SR)), f(66), 0.35)
    m.add2(crackle(d, rate=320, seed=70, bright=1.4), f(66), 0.25)
    # explosion 76
    m.add(boom(seed=3, size=1.7), f(76), 1.0)
    m.add(thunder(seed=10, dur=2.4), f(76), 0.45)
    m.add2(glass_shatter(seed=20, dur=1.8), f(76), 0.38)
    m.add(G.cymbal(2.4, seed=76), f(76), 0.32)
    m.add2(crackle(2.4, rate=240, seed=77), f(77), 0.3)
    m.add(riser(f(84) - f(78), seed=79), f(78), 0.28)
    # plan 4 : cinq lettres qui claquent en rythme (do ré mi sol do)
    for i, fr in enumerate((84, 87, 90, 93, 96)):
        m.add(stomp(seed=80 + i), f(fr), 0.45 + 0.04 * i)
        m.add(brass_chord([60 + n for n in (0, 2, 4, 7, 12)][i:i + 1] + [48 + (0, 2, 4, 7, 12)[i]], 0.16, attack=0.006,
                          bright=1.3), f(fr), 0.3 + 0.03 * i, pan=-0.6 + 0.3 * i)
        m.add(glock(note(84 + (0, 2, 4, 7, 12)[i]), 0.4), f(fr) + 0.02, 0.14, pan=-0.6 + 0.3 * i)
    m.add(switch_clack(seed=24), f(97), 0.3)            # le contour néon s'allume
    m.add(neon_buzz(1.2, seed=7) * np.exp(-tt(1.2) / 0.5), f(97), 0.1)
    title_hit(m, f(96), 60, tier=3, money=True)
    for fr, p in ((98, -0.5), (102, 0.5)):              # anneaux gyroscopiques
        m.add(whoosh(0.5, seed=fr, f0=2500, f1=5000, width=0.4), f(fr), 0.16, pan=p)
    for fr in (104, 112, 120, 130, 136, 142):          # éclats en étoile
        m.add(shimmer(0.6, seed=fr), f(fr), 0.07, pan=np.linspace(-0.5, 0.5, int(0.6 * SR)))
    for n, fr in enumerate((104, 116, 128, 140)):       # feux d'artifice derrière le titre
        m.add(boom(seed=30 + n, size=0.75, dist=0.6), f(fr), 0.3, pan=(-0.6, 0.6, -0.2, 0.4)[n])
        m.add2(crackle(1.3, rate=130, seed=90 + n), f(fr) + 0.2, 0.11)
    return finish(m, voice, f(85), fade=4.6)


def s_demo_cible(voice):
    """Cible réaliste (hk_board.scene_demo) : ralenti macro (impact 18), fléchettes 46 et 58 + ondes de lumière,
    vue éclatée 76-100 (moteurs, balayage des LED), fermeture « clac » 102, recul + néon TON 80 118-124."""
    m = Bus(DUR + 0.3)
    # 1. ralenti : grave, la fléchette approche au ralenti
    m.add(drone(f(37), f0=36.0, seed=7), 0.0, 0.38)
    m.add(filt(whoosh(f(18) - f(3), seed=301, f0=700, f1=160, width=0.7), 'lowpass', 1200), f(3), 0.42,
          pan=np.linspace(-0.7, 0.1, int((f(18) - f(3)) * SR)))
    m.add(dart_thock_big(seed=61), f(18), 0.85)
    m.add(clunk(seed=62), f(18) + 0.01, 0.25)                     # le segment s'enfonce et revient
    m.add(magic_chime(64, seed=1), f(18) + 0.03, 0.16, pan=0.2)
    # 2. coupe, deux fléchettes, ondes de lumière
    m.add(whoosh(0.28, seed=302, f0=6000, f1=900, width=0.35), f(36), 0.4)
    for k, (f0_, fh, root) in enumerate(((40, 46, 67), (52, 58, 71))):
        d = f(fh) - f(f0_)
        m.add(whoosh(d, seed=310 + k, f0=2500, f1=5500, width=0.3), f(f0_), 0.35, pan=np.linspace(0.6, 0, int(d * SR)))
        m.add(G.dart_thock(seed=70 + k, weight=1.2), f(fh), 0.75)
        m.add(tick(seed=72 + k, f0=1500), f(fh), 0.3)
        m.add(glock(note(root + 12), 0.8), f(fh) + 0.02, 0.18)
        m.add(whoosh(0.7, seed=320 + k, f0=1500, f1=7000, width=0.25), f(fh) + 0.04, 0.14,
              pan=np.linspace(0, 0.8 * (1 - 2 * k), int(0.7 * SR)))   # l'onde de lumière balaie la cible
    m.add(riser(f(76) - f(60), seed=73), f(60), 0.4)
    # 3. vue éclatée : moteurs, balayage des LED, grésillement électronique
    d = f(90) - f(75)
    m.add(engine(np.linspace(45, 130, int(d * SR)), seed=14) * np.linspace(0.3, 1, int(d * SR)), f(75), 0.32)
    m.add(neon_buzz(f(100) - f(76), seed=8) * 0.6, f(76), 0.15)
    for k, fr in enumerate(range(74, 100, 3)):
        m.add(tick(seed=80 + k, f0=2600 + 120 * (k % 4)), f(fr), 0.18, pan=math.sin(k * 0.9) * 0.7)
    m.add(G.power_up(f(102) - f(96)) * 0.8, f(96), 0.18)
    # fermeture : « clac » des segments + éclair doré
    m.add(clunk(seed=90), f(102), 0.55)
    m.add(switch_clack(seed=91), f(102), 0.45)
    m.add(impact(seed=92, weight=0.9), f(103), 0.5)
    m.add(shimmer(0.8, seed=93), f(104), 0.16)
    # 4. recul dans le bar : titre, foule, néon qui grésille en s'allumant
    title_hit(m, f(105), 60, tier=2, money=False)
    for fr in (118, 121, 124):
        m.add(switch_clack(seed=95 + fr), f(fr), 0.12)
    m.add(neon_buzz(1.0, seed=9) * np.exp(-tt(1.0) / 0.6), f(118), 0.12)
    return finish(m, voice, f(86), fade=4.62)


def s_demo_hattrick(voice):
    """HAT TRICK réaliste (hk_board.scene_hattrick) : fléchettes dans le bull en 14, 26, 38 (anneaux de lumière),
    macro en orbite 41-80, la cible ondule en 86, 97, 108 + spirale, néon HAT TRICK 120-126."""
    m = Bus(DUR + 0.3)
    m.add(drone(f(41), f0=38.0, seed=11), 0.0, 0.3)
    m.add(neon_buzz(f(14), seed=12) * 0.5, 0.0, 0.05)
    for k, (h, root) in enumerate(((14, 60), (26, 64), (38, 67))):
        d = f(h) - f(h - 7)
        m.add(whoosh(d, seed=400 + k, f0=2200, f1=5200, width=0.3), f(h - 7), 0.38, pan=np.linspace(0.5, 0, int(d * SR)))
        m.add(G.dart_thock(seed=410 + k, weight=1.3), f(h), 0.8)
        t_ = tt(0.5)
        sub = np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t_ / 0.05) + 42) / SR) * np.exp(-t_ / 0.16)
        m.add(norm(sub), f(h), 0.55)                                      # le bull : coup sourd
        for i in range(6):                                                # les anneaux s'éloignent : notes qui montent
            m.add(glock(note(root + 12 + (0, 4, 7, 12, 16, 19)[i]), 0.5), f(h) + 0.05 * i + 0.02, 0.10 + 0.012 * i,
                  pan=(-1) ** i * 0.15 * i)
    m.add(whoosh(0.3, seed=420, f0=5000, f1=900, width=0.35), f(40), 0.35)
    m.add(crystal_pad(f(81) - f(41), [67, 71, 74, 79], seed=13), f(41), 0.13)
    m.add(shimmer(1.0, seed=421), f(44), 0.08)
    # la cible ondule : trois battements de haut-parleur + spirale
    for k, p in enumerate((86, 97, 108)):
        t_ = tt(0.6)
        thump = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t_ / 0.08) + 38) / SR) * np.exp(-t_ / 0.22)
        m.add(norm(thump), f(p), 0.7 - 0.08 * k)
        m.add(whoosh(0.45, seed=430 + k, f0=600, f1=2600, width=0.5), f(p) - 0.05, 0.18)
    for k, fr in enumerate(range(82, 116, 2)):
        m.add(tick(seed=440 + k, f0=2400 + 200 * (k % 3)), f(fr), 0.11, pan=math.sin(k * 0.8) * 0.8)
    m.add(riser(f(116) - f(100), seed=450), f(100), 0.3)
    title_hit(m, f(116), 64, tier=2, money=False)
    for fr in (120, 123, 126):
        m.add(switch_clack(seed=460 + fr), f(fr), 0.12)
    m.add(neon_buzz(1.0, seed=13) * np.exp(-tt(1.0) / 0.6), f(120), 0.12)
    return finish(m, voice, f(48), fade=4.62)


def s_demo_explosion(voice):
    """THREE IN THE BLACK « explosion » (hk_board.scene_explosion, 180 images = 6 s) : 3e fléchette 7 -> 14,
    charge 14-30, détonation 30, arrêt sur image 40-94, rembobinage 95-131 (« clac » 131), flash doré 135,
    néon 142-148."""
    root = 57
    m = Bus(6.15)
    m.add(drone(f(30), f0=36.0, seed=31), 0.0, 0.25)
    m.add(neon_buzz(f(14), seed=32) * 0.5, 0.0, 0.05)
    # la troisième fléchette
    d = f(14) - f(7)
    m.add(whoosh(d, seed=700, f0=2200, f1=5200, width=0.3), f(7), 0.4, pan=np.linspace(0.6, 0, int(d * SR)))
    m.add(dart_thock_big(seed=701), f(14), 0.85)
    # la charge : sifflement qui monte, grésillement électrique, sub qui gonfle
    d = f(30) - f(14)
    t_ = tt(d)
    whine = np.sin(2 * np.pi * np.cumsum(180 * (2400 / 180) ** ((t_ / d) ** 1.6)) / SR) * (t_ / d) ** 2
    m.add(whine, f(14), 0.16)
    m.add(riser(d, seed=702), f(14), 0.45)
    m.add(fuse_sizzle(d, seed=703) * np.linspace(0.2, 1, int(d * SR)), f(14), 0.22)
    swell = np.sin(2 * np.pi * 38 * t_) * (t_ / d) ** 3
    m.add(swell, f(14), 0.5)
    # détonation
    m.add(boom(seed=704, size=2.2), f(30), 1.0)
    m.add(thunder(seed=705, dur=2.2), f(30), 0.55)
    m.add2(glass_shatter(seed=706, dur=1.4), f(30) + 0.02, 0.35)
    m.add2(crackle(2.0, rate=320, seed=707, bright=0.8), f(31), 0.28)
    m.add(G.cymbal(2.0, seed=708), f(30), 0.22)
    # arrêt sur image : tout ralentit et s'étouffe, acouphène, cœur qui bat
    t_ = tt(0.7)
    slow = np.sin(2 * np.pi * np.cumsum(900 * np.exp(-t_ / 0.18) + 45) / SR) * np.exp(-t_ / 0.5)
    m.add(norm(slow), f(38), 0.5)
    m.add(whoosh(0.7, seed=709, f0=4000, f1=150, width=0.5), f(37), 0.35)
    d = f(95) - f(39)
    t_ = tt(d)
    m.add(filt(drone(d, f0=31.0, seed=710), 'lowpass', 260) * np.minimum(t_ / 0.4, 1), f(39), 0.55)
    ring = np.sin(2 * np.pi * 3700 * t_) * np.exp(-t_ / 0.9) * np.minimum(t_ / 0.05, 1)
    m.add(ring, f(39), 0.045)
    for fr in (50, 70, 88):                          # battements de cœur (double coup sourd)
        for k, dt in enumerate((0.0, 0.2)):
            t2 = tt(0.4)
            beat = np.sin(2 * np.pi * np.cumsum(60 * np.exp(-t2 / 0.05) + 34) / SR) * np.exp(-t2 / 0.12)
            m.add(norm(beat), f(fr) + dt, 0.55 - 0.2 * k)
    m.add(shimmer(1.4, seed=711), f(46), 0.05)
    # rembobinage : bande qui repart à l'envers, explosion inversée qui se referme sur la cible
    t_ = tt(0.35)
    zip_ = np.sin(2 * np.pi * np.cumsum(120 * (3000 / 120) ** (t_ / 0.35)) / SR) * np.minimum(t_ / 0.02, 1)
    m.add(zip_, f(95), 0.12)
    rb = boom(seed=712, size=1.8)[::-1]
    rb = rb[-int((f(131) - f(96)) * SR):]
    m.add(rb, f(96), 0.75)
    d = f(131) - f(97)
    m.add(whoosh(d, seed=713, f0=300, f1=5000, width=0.5), f(97), 0.3)
    m.add2(crackle(d, rate=200, seed=714, bright=0.9)[::-1], f(97), 0.18)
    m.add(impact(seed=715, weight=1.2), f(131), 0.8)
    m.add(switch_clack(seed=716), f(131), 0.35)
    # flash doré, titre, néon
    title_hit(m, f(135), root, tier=3)
    for fr in (142, 145, 148):
        m.add(switch_clack(seed=720 + fr), f(fr), 0.12)
    m.add(neon_buzz(1.2, seed=33) * np.exp(-tt(1.2) / 0.7), f(142), 0.12)
    return finish(m, voice, f(133), fade=5.72)


def s_demo_trounoir(voice):
    """THREE IN A BED « trou noir » (hk_board.scene_trou_noir, 180 images = 6 s) : fléchettes 4-10, 16-22, 28-34,
    le trou naît en 38, tourbillon 50-108, effondrement 108-121, silence 121-124, retour 125, néon 142-149."""
    root = 62
    m = Bus(6.15)
    m.add(drone(f(38), f0=40.0, seed=41), 0.0, 0.18)
    for k, (a, b) in enumerate(((4, 10), (16, 22), (28, 34))):
        d = f(b) - f(a)
        m.add(whoosh(d, seed=800 + k, f0=2200, f1=5200, width=0.3), f(a), 0.35, pan=np.linspace(0.5, 0, int(d * SR)))
        m.add(dart_thock_big(seed=803 + k), f(b), 0.75)
        for i, n in enumerate((0, 7, 12)):                                # le triple 20 s'allume, de plus en plus haut
            m.add(glock(note(root + 12 + 5 * k + n), 0.5), f(b) + 0.03 + 0.04 * i, 0.10 + 0.02 * k, pan=-0.2 + 0.2 * i)
    # naissance du trou : coup sourd aspiré
    t_ = tt(1.2)
    womp = np.sin(2 * np.pi * np.cumsum(30 + 60 * np.exp(-t_ / 0.25)) / SR) * np.exp(-t_ / 0.6) * np.minimum(1, t_ / 0.03)
    m.add(norm(womp), f(38), 0.8)
    m.add(riser(f(40) - f(31), seed=806)[::-1], f(38), 0.25)
    # tourbillon : grondement qui monte, souffle qui tourne autour de la tête, notes qui glissent vers le bas
    d = f(121) - f(40)
    t_ = tt(d)
    k_ = (t_ / d) ** 1.5
    rumble = filt(noise(len(t_), 807), 'lowpass', 140) * (0.3 + 0.7 * k_)
    m.add(norm(rumble), f(40), 0.55)
    swirl = filt(noise(len(t_), 808), 'bandpass', [600, 3500], 2) * (0.15 + 0.85 * k_)
    pan = np.sin(2 * np.pi * np.cumsum(0.6 + 5.5 * k_) / SR)                 # le souffle tourne de plus en plus vite
    m.add(norm(swirl), f(40), 0.30, pan=pan)
    for i, n in enumerate((74, 79, 83, 86)):
        fr = note(n) * 2 ** (-2.0 * (t_ / d) ** 1.2)                         # tout glisse vers le bas (le temps ralentit)
        tone = np.sin(2 * np.pi * np.cumsum(fr * (1 + 0.004 * np.sin(2 * np.pi * (3 + i) * t_))) / SR)
        m.add(tone * np.minimum(1, t_ / 0.8) * (0.4 + 0.6 * k_), f(40), 0.035, pan=-0.45 + 0.3 * i)
    # effondrement : aspiration qui accélère, puis plus rien
    d2 = f(121) - f(106)
    m.add(riser(d2, seed=809), f(106), 0.6)
    t2 = tt(d2)
    m.add(np.sin(2 * np.pi * np.cumsum(120 + 2200 * (t2 / d2) ** 3) / SR) * (t2 / d2) ** 2, f(106), 0.18)
    ring_ = tt(0.13)
    m.add(np.sin(2 * np.pi * 4200 * ring_) * np.exp(-ring_ / 0.06), f(121), 0.05)
    m.x[int(f(121) * SR) + int(0.13 * SR):int(f(125) * SR)] *= 0.0             # silence avant le retour
    # retour : la cible revient d'un coup
    m.add(boom(seed=810, size=1.9), f(125), 1.0)
    m.add(impact(seed=811, weight=1.3), f(125), 0.7)
    m.add2(glass_shatter(seed=812, dur=1.2)[::-1][-int(0.35 * SR):], f(125) - 0.35, 0.25)
    m.add(whoosh(0.6, seed=813, f0=400, f1=6000, width=0.5), f(125), 0.3)
    m.add2(crackle(1.4, rate=240, seed=814, bright=0.9), f(126), 0.2)
    title_hit(m, f(127), root, tier=3)
    for fr in (143, 146, 149):
        m.add(switch_clack(seed=820 + fr), f(fr), 0.12)
    m.add(neon_buzz(1.2, seed=34) * np.exp(-tt(1.2) / 0.7), f(143), 0.12)
    return finish(m, voice, f(134), fade=5.72)


def dart_thock_big(seed=1):
    """Impact de fléchette géante : « tchac » de G.dart_thock grossi par un sub qui plonge."""
    t = tt(0.6)
    sub = np.sin(2 * np.pi * np.cumsum(55 * np.exp(-t / 0.06) + 40) / SR) * np.exp(-t / 0.2)
    return norm(mix(G.dart_thock(seed=seed, weight=1.4), 0.9 * sub))


# =============================================================================== bruitages des décors
def mix(*parts):
    """Additionne des sons mono de longueurs différentes (complète par du silence)."""
    n = max(len(p) for p in parts)
    out = np.zeros(n)
    for p in parts:
        out[:len(p)] += p
    return out


def pop(seed=1, pitch=900):
    t = tt(0.25)
    click = filt(noise(len(t), seed), 'bandpass', [800, 5000], 2) * np.exp(-t / 0.006)
    tone = np.sin(2 * np.pi * pitch * (1 + 0.6 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.05)
    return norm(click + 0.7 * tone)


def magic_chime(root, seed=0):
    """Glissando de carillon qui monte (tour de magie)."""
    out = np.zeros(int(1.4 * SR))
    for i, k in enumerate((0, 4, 7, 12, 16, 19, 24, 28)):
        g = glock(note(root + 24 + k), 0.5)
        a = int(i * 0.045 * SR)
        out[a:a + len(g)] += g[: len(out) - a] * (0.6 + 0.05 * i)
    return norm(out)


def gulp(seed=3):
    t = tt(0.45)
    fr = 240 * np.exp(-t / 0.12) + 38
    x = np.tanh(2.5 * np.sin(2 * np.pi * np.cumsum(fr) / SR)) * np.exp(-t / 0.18)
    return norm(x + 0.3 * filt(noise(len(t), seed), 'lowpass', 300) * np.exp(-t / 0.1))


def drone(dur, f0=41.0, seed=5):
    t = tt(dur)
    x = np.sin(2 * np.pi * f0 * t) + 0.5 * np.sin(2 * np.pi * f0 * 1.5 * t + 1) + 0.3 * np.sin(2 * np.pi * f0 * 2.02 * t)
    rumble = filt(np.cumsum(noise(len(t), seed)) / 400, 'lowpass', 180)
    lfo = 0.7 + 0.3 * np.sin(2 * np.pi * 0.35 * t)
    return norm((0.7 * x + norm(rumble)) * lfo) * np.minimum(t / 0.6, 1)


def neon_buzz(dur, seed=6):
    t = tt(dur)
    x = signal.square(2 * np.pi * 120 * t) * 0.3 + np.sin(2 * np.pi * 240 * t) * 0.4
    return filt(x, 'lowpass', 2500, 2) * (0.8 + 0.2 * noise(len(t), seed).clip(-1, 1))


def spring_boing(seed=7, f0=190):
    t = tt(0.7)
    fr = f0 * (1 + 0.08 * np.sin(2 * np.pi * 9 * t) * np.exp(-t / 0.3))
    x = np.sin(2 * np.pi * np.cumsum(fr) / SR) + 0.35 * np.sin(2 * np.pi * np.cumsum(fr * 2.7) / SR)
    return x * np.exp(-t / 0.22)


def pillow_thud(seed=8):
    t = tt(0.4)
    x = filt(noise(len(t), seed), 'lowpass', 380) * np.exp(-t / 0.06)
    return norm(x + 0.6 * np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.08))


def wind(dur, seed=9):
    t = tt(dur)
    n = noise(len(t), seed)
    out = np.zeros(len(t))
    for k, (lo, hi, r) in enumerate(((250, 600, 0.17), (500, 1400, 0.23), (1200, 3000, 0.31))):
        out += filt(n, 'bandpass', [lo, hi], 2) * (0.6 + 0.4 * np.sin(2 * np.pi * r * t + k * 2))
    return norm(out)


def thunder(seed=10, dur=2.6):
    t = tt(dur)
    n = noise(len(t), seed)
    crack = filt(n, 'highpass', 1500) * np.exp(-t / 0.03)
    rumble = filt(np.cumsum(n) / 300, 'lowpass', 220)
    rng = np.random.default_rng(seed)
    env = np.exp(-t / (dur * 0.35)) * (0.6 + 0.4 * np.abs(np.sin(2 * np.pi * rng.uniform(1.5, 3) * t)))
    return norm(0.6 * norm(crack) + norm(rumble) * env)


def stomp(seed=11):
    return norm(mix(impact(seed=seed, weight=1.2), 0.8 * timpani(55.0, 0.8, seed=seed)))


def gallop(dur, bpm=150, seed=12):
    """Galop (rythme ternaire) de sabots sur un sol dur."""
    out = np.zeros(int(dur * SR))
    beat = 60.0 / bpm
    t0 = 0.0
    k = 0
    while t0 < dur:
        for off, g in ((0.0, 1.0), (0.11, 0.7), (0.22, 0.85)):
            a = int((t0 + off) * SR)
            hit = filt(noise(int(0.06 * SR), seed + k), 'bandpass', [300, 2500], 2) * np.exp(-np.arange(int(0.06 * SR)) / (0.012 * SR))
            hit += 0.6 * np.sin(2 * np.pi * 140 * np.arange(len(hit)) / SR) * np.exp(-np.arange(len(hit)) / (0.02 * SR))
            if a + len(hit) < len(out):
                out[a:a + len(hit)] += hit * g
            k += 1
        t0 += beat
    return norm(out)


def rocket_roar(dur, seed=13):
    t = tt(dur)
    n = noise(len(t), seed)
    brown = filt(np.cumsum(n) / 300, 'highpass', 30)
    roar = filt(brown, 'lowpass', 900) + 0.3 * filt(n, 'bandpass', [800, 3000], 2)
    crack = (np.random.default_rng(seed).random(len(t)) > 0.997) * filt(n, 'highpass', 2000) * 6
    env = np.minimum(t / 0.15, 1) * np.where(t > dur * 0.6, np.exp(-(t - dur * 0.6) / (dur * 0.35)), 1.0)
    cut = np.clip(1 - (t / dur) ** 2 * 0.6, 0.3, 1)
    x = roar * cut + 0.3 * crack
    return norm(x) * env


def engine(freqs, seed=14):
    """Moteur qui monte en régime : freqs = fréquence (Hz) à chaque échantillon."""
    ph = 2 * np.pi * np.cumsum(freqs) / SR
    x = signal.sawtooth(ph) * 0.6 + 0.4 * np.sin(ph * 0.5) + 0.25 * signal.square(ph * 2)
    am = 0.75 + 0.25 * np.sin(ph * 0.5)
    x = filt(x * am, 'lowpass', 1800, 2)
    return norm(np.tanh(1.6 * x))


def tick(seed=15, f0=3200):
    t = tt(0.03)
    return np.sin(2 * np.pi * f0 * t) * np.exp(-t / 0.004) + 0.5 * filt(noise(len(t), seed), 'highpass', 3000) * np.exp(-t / 0.002)


def gong(f0=82.0, dur=3.5):
    t = tt(dur)
    x = sum(a * np.sin(2 * np.pi * f0 * r * t + r) * np.exp(-t / (dur * d)) for r, a, d in
            ((1.0, 1.0, 0.5), (1.48, 0.6, 0.35), (2.13, 0.5, 0.28), (2.71, 0.35, 0.2), (3.9, 0.25, 0.12), (5.2, 0.15, 0.08)))
    x *= 1 + 0.08 * np.sin(2 * np.pi * 3.2 * t)
    return norm(x * np.minimum(t / 0.01, 1))


def pluck(freq, dur=1.0, seed=16, bright=0.5):
    """Corde pincée (Karplus-Strong), façon guzheng."""
    n = int(dur * SR)
    p = max(2, int(SR / freq))
    buf = np.random.default_rng(seed).uniform(-1, 1, p)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        j = (i + 1) % p
        buf[i % p] = 0.996 * (bright * buf[i % p] + (1 - bright) * buf[j])
    return norm(out) * np.exp(-np.arange(n) / (dur * SR * 0.4))


def ratchet(dur=0.3, rate=28, seed=17):
    out = np.zeros(int(dur * SR))
    for k in range(int(dur * rate)):
        a = int(k / rate * SR)
        c = tick(seed + k, 1800)
        out[a:a + len(c)] += c[: len(out) - a]
    return out


def reel_whir(dur, rate0=40, rate1=8, seed=18):
    out = np.zeros(int(dur * SR))
    t = 0.0
    k = 0
    while t < dur:
        r = rate0 + (rate1 - rate0) * (t / dur) ** 1.5
        a = int(t * SR)
        c = filt(noise(300, seed + k), 'bandpass', [900, 4000], 2) * np.exp(-np.arange(300) / 50)
        if a + 300 < len(out):
            out[a:a + 300] += c
        t += 1.0 / r
        k += 1
    return norm(out)


def clunk(seed=19):
    return norm(mix(impact(seed=seed, weight=0.7), 0.5 * tick(seed, 900)))


def glass_shatter(seed=20, dur=1.6):
    st = np.zeros((int(dur * SR), 2))
    t = tt(0.12)
    n = noise(len(t), seed)
    crash = filt(n, 'highpass', 1500) * np.exp(-t / 0.035)
    st[:len(t)] += crash[:, None]
    rng = np.random.default_rng(seed)
    for _ in range(90):
        t0 = rng.exponential(0.25)
        if t0 > dur - 0.3:
            continue
        f0 = rng.uniform(2200, 7500)
        d = rng.uniform(0.04, 0.25)
        tl = tt(d * 3)
        ping = sum(a * np.sin(2 * np.pi * f0 * r * tl) for r, a in ((1, 1), (2.76, 0.4), (5.4, 0.2))) * np.exp(-tl / d)
        g = rng.uniform(0.1, 0.5) * np.exp(-t0 / 0.6)
        p = rng.uniform(-0.9, 0.9)
        a = int(t0 * SR)
        b = min(len(st), a + len(ping))
        th = (p + 1) * np.pi / 4
        st[a:b, 0] += ping[: b - a] * g * np.cos(th)
        st[a:b, 1] += ping[: b - a] * g * np.sin(th)
    return st / (np.abs(st).max() + 1e-9)


def crystal_pad(dur, notes, seed=21):
    t = tt(dur)
    x = sum(np.sin(2 * np.pi * note(n) * t) * (1 + 0.3 * np.sin(2 * np.pi * (4 + i * 0.7) * t)) for i, n in enumerate(notes))
    return norm(x) * np.minimum(t / 0.8, 1) * np.minimum((dur - t) / 0.5, 1).clip(0, 1)


def fuse_sizzle(dur, seed=22):
    t = tt(dur)
    n = noise(len(t), seed)
    hiss = filt(n, 'highpass', 3000) * (0.5 + 0.5 * np.abs(filt(noise(len(t), seed + 1), 'lowpass', 30)) * 4)
    return norm(hiss) * 0.5 + crackle(dur, rate=120, seed=seed)[:, 0] * 0.6


def pfff(seed=23):
    t = tt(0.8)
    n = noise(len(t), seed)
    fc = 1400 * np.exp(-t / 0.35) + 200
    fr, ti, Z = signal.stft(n, SR, nperseg=512)
    centre = np.interp(ti, t, fc)
    mask = np.exp(-0.5 * ((fr[:, None] - centre[None, :]) / (centre[None, :] * 0.5)) ** 2)
    _, y = signal.istft(Z * mask, SR, nperseg=512)
    y = np.resize(y, len(t))
    return norm(y) * np.minimum(t / 0.04, 1) * np.exp(-t / 0.3)


def falling_whistle(dur=0.9, f0=1500, f1=500):
    t = tt(dur)
    fr = f0 * (f1 / f0) ** (t / dur)
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.minimum(t / 0.02, 1) * np.exp(-t / dur)


def switch_clack(seed=24):
    """Gros interrupteur de projecteur : clac + ronflement électrique."""
    t = tt(0.5)
    hum = np.sin(2 * np.pi * 60 * t) * 0.4 * np.exp(-t / 0.3) + 0.2 * np.sin(2 * np.pi * 120 * t) * np.exp(-t / 0.2)
    return norm(mix(impact(seed=seed, weight=0.6), hum, 0.5 * tick(seed, 1200)))


# =============================================================================== scènes
AW = G.AWARDS


def voice_time(land, latest=3.12):
    return min(f(land) + 0.05, latest)


def s_hat_trick(voice):
    root, tier, money = AW['hat_trick']
    m = Bus(DUR + 0.3)
    m.add(whoosh(0.75, seed=31, f0=400, f1=2500, width=0.6), f(2), 0.3, pan=-0.3)
    m.add(whoosh(0.75, seed=32, f0=400, f1=2500, width=0.6), f(2), 0.3, pan=0.3)
    m.add(snare_roll(f(24), seed=33), 0.0, 0.12)
    for n, pf in enumerate((26, 40, 54)):
        m.add(pop(seed=34 + n, pitch=700 + 150 * n), f(pf), 0.55, pan=(-0.4, 0.0, 0.4)[n])
        m.add(magic_chime(root + 4 * n), f(pf) + 0.03, 0.25, pan=(-0.4, 0.0, 0.4)[n])
        m.add2(crackle(0.6, rate=90, seed=37 + n), f(pf), 0.12)
    m.add(snare_roll(f(66) - f(56), seed=38), f(56), 0.3)
    m.add(boom(seed=39, size=1.0), f(66), 0.7)
    m.add2(crackle(1.6, rate=200, seed=40), f(66) + 0.1, 0.22)
    land = land_frame(68, 8, 2, 11)
    letter_clinks(m, 68, 8, 2, root)
    title_hit(m, f(land), root, tier=tier)
    return finish(m, voice, voice_time(land))


def s_three_black(voice):
    root, tier, money = AW['three_black']
    m = Bus(DUR + 0.3)
    m.add(drone(DUR, 41.0), 0.0, 0.35)
    for i, sw in enumerate((34, 44, 54)):
        d = f(sw) - f(sw - 26)
        m.add(whoosh(d, seed=50 + i, f0=3000, f1=400, width=0.6), f(sw - 26), 0.22, pan=np.linspace(-0.8 + 0.6 * i, 0, int(d * SR)))
        m.add(gulp(seed=53 + i), f(sw), 0.6)
        m.add(impact(seed=56 + i, weight=0.5), f(sw), 0.3)
    m.add(riser(f(66) - f(54), seed=59), f(54), 0.4)
    m.add(boom(seed=60, size=1.7), f(66), 1.0)
    m.add2(crackle(2.0, rate=220, seed=61, bright=0.7), f(67), 0.25)
    land = land_frame(68, 15, 1, 12)
    letter_clinks(m, 68, 15, 1, root, gain=0.12)
    title_hit(m, f(land), root, tier=tier)
    return finish(m, voice, voice_time(land))


def s_three_bed(voice):
    root, tier, money = AW['three_bed']
    m = Bus(DUR + 0.3)
    for k in range(5):                                   # tic-tac de réveil
        m.add(tick(70 + k, 2600 if k % 2 else 2000), 0.1 + k * 0.5, 0.25, pan=-0.5)
    for fr in (9, 12):
        m.add(neon_buzz(0.08), f(fr), 0.18, pan=0.5)
    m.add(neon_buzz(4.5), f(13), 0.05, pan=0.5)
    for i, h in enumerate((28, 36, 44)):
        m.add(falling_whistle(f(h) - f(h - 9), 2200 - 200 * i, 900), f(h - 9), 0.18, pan=(-0.3, 0.0, 0.3)[i])
        m.add(pillow_thud(seed=71 + i), f(h), 0.8, pan=(-0.3, 0.0, 0.3)[i])
        m.add(spring_boing(seed=74 + i, f0=170 + 25 * i), f(h) + 0.02, 0.35)
        m.add(whoosh(0.6, seed=77 + i, f0=6000, f1=2500, width=0.4), f(h) + 0.05, 0.08)
    land = land_frame(58, 11, 2, 12)
    letter_clinks(m, 58, 11, 2, root)
    for i in range(6):                                   # les Z qui s'envolent
        m.add(glock(note(root + 31 + 2 * i), 0.4), f(60 + i * 12), 0.12, pan=0.4)
    title_hit(m, f(land), root, tier=tier)
    return finish(m, voice, voice_time(land))


def s_white_horse(voice):
    root, tier, money = AW['white_horse']
    m = Bus(DUR + 0.3)
    m.add(wind(DUR, seed=80), 0.0, 0.18)
    m.add(thunder(seed=81, dur=2.0), 0.1, 0.18)
    for i, fr in enumerate((10, 18, 26)):
        m.add(G.zap(seed=82 + i), f(fr), 0.35, pan=(-0.5, 0.5, 0.0)[i])
        m.add(impact(seed=85 + i, weight=0.8), f(fr), 0.45)
    m.add(riser(f(58) - f(30), seed=88), f(30), 0.3)
    m.add(drone(f(58) - f(30) + 0.3, 36.0, seed=89), f(30), 0.3)
    m.add(thunder(seed=90, dur=2.6), f(42), 0.7)
    m.add(stomp(seed=91), f(58), 0.7)
    m.add(stomp(seed=92), f(66), 0.6)
    m.add(gallop(2.6, bpm=140), f(70), 0.2, pan=np.linspace(-0.7, 0.7, int(2.6 * SR)))
    land = land_frame(64, 10, 2, 12)
    letter_clinks(m, 64, 10, 2, root)
    title_hit(m, f(land), root, tier=tier)
    return finish(m, voice, voice_time(land))


def s_high_ton(voice):
    root, tier, money = AW['high_ton']
    m = Bus(DUR + 0.3)
    for i, fr in enumerate((6, 14, 22)):
        m.add(G.bleep(note(72 + 5 * i), 0.18), f(fr), 0.35)
    m.add(filt(noise(int(0.8 * SR), 93), 'highpass', 2500) * np.exp(-tt(0.8) / 0.3), f(10), 0.12)
    m.add(boom(seed=94, size=0.7), f(30), 0.5)
    m.add(rocket_roar(f(88) - f(30), seed=95), f(30), 0.7)
    m.add(boom(seed=96, size=1.4), f(88), 0.85)
    m.add2(crackle(1.8, rate=220, seed=97), f(89), 0.25)
    for n, fr in enumerate((96, 104, 116, 128)):
        m.add(boom(seed=98 + n, size=0.8, dist=0.55), f(fr), 0.3, pan=(-0.6, 0.6, 0.0, -0.4)[n])
    land = land_frame(90, 7, 2, 10)
    letter_clinks(m, 90, 7, 2, root)
    title_hit(m, f(land), root, tier=tier)
    return finish(m, voice, voice_time(land))


def s_low_ton(voice):
    root, tier, money = AW['low_ton']
    m = Bus(DUR + 0.3)
    sweep = [(1, 0), (8, 0), (20, 35), (32, 80), (44, 120), (46, 128), (50, 116), (54, 122), (60, 119), (150, 121)]
    tf = np.array([f(a) for a, _ in sweep])
    vv = np.array([v for _, v in sweep], float)
    t = tt(DUR)
    rpm = np.interp(t, tf, vv)
    freqs = 38 + rpm * 1.05
    eng = engine(freqs) * np.clip(np.interp(t, [0, f(8), f(60), f(80)], [0.2, 0.7, 0.7, 0.25]), 0, 1)
    m.add(eng, 0.0, 0.35)
    last = 0
    for i in range(len(t)):                              # cliquetis des graduations au passage de l'aiguille
        g = int(rpm[i] // 5)
        if g > last and t[i] < f(46):
            m.add(tick(110 + g, 2400 + 40 * g), t[i], 0.22)
            last = g
    m.add(clunk(seed=111), f(46), 0.6)
    m.add(spring_boing(seed=112, f0=330), f(46), 0.2)
    land = land_frame(52, 6, 2, 12)
    letter_clinks(m, 52, 6, 2, root)
    title_hit(m, f(land), root, tier=tier)
    return finish(m, voice, voice_time(land))


def s_marks(n):
    def make(voice):
        root, tier, money = AW[f'marks{n}']
        marks = {9: [3, 3, 3], 8: [3, 3, 2], 7: [3, 3, 1], 6: [3, 2, 1], 5: [3, 2, 0]}[n]
        m = Bus(DUR + 0.3)
        for i, (h, k) in enumerate(zip((14, 30, 46), marks)):
            m.add(whoosh(f(h - 2) - f(h - 8), seed=120 + i, f0=4000, f1=900, width=0.5), f(h - 8), 0.2,
                  pan=np.linspace(-0.8, -0.2, int((f(h - 2) - f(h - 8)) * SR)))
            if k:
                m.add(stomp(seed=123 + i), f(h), 0.5)
                for j in range(k):
                    m.add(G.bleep(note(root + 12 + 4 * i + 7 * j), 0.08), f(h) + 0.06 * j, 0.3, pan=0.3)
                m.add(neon_buzz(0.2), f(h), 0.12, pan=0.3)
            else:
                m.add(G.bleep(note(48), 0.25), f(h), 0.3)
        land = land_frame(56, 6, 2, 12)
        letter_clinks(m, 56, 6, 2, root)
        title_hit(m, f(land), root, tier=tier)
        if n == 9:
            for j, fr in enumerate((60, 76, 96, 116)):
                m.add(boom(seed=130 + j, size=0.8, dist=0.5), f(fr), 0.3, pan=(-0.6, 0.6, 0.0, -0.4)[j])
        return finish(m, voice, voice_time(land))
    return make


def s_shanghai(voice):
    root, tier, money = AW['shanghai']
    m = Bus(DUR + 0.3)
    m.add(gong(82.0, 3.5), 0.0, 0.45)
    penta = [0, 2, 4, 7, 9, 12, 14, 16]
    for i in range(10):                                  # cordes pincées pentatoniques
        m.add(pluck(note(root + penta[(i * 3) % 8]), 0.9, seed=140 + i), 0.15 + i * 0.13, 0.18, pan=-0.5 + 0.1 * i)
    for i, fr in enumerate((14, 28, 42)):
        m.add(bell(note(root + 24 + penta[2 + 2 * i]), 1.4), f(fr), 0.3, pan=(-0.4, 0.0, 0.4)[i])
    for i in range(3):
        m.add(boom(seed=150 + i, size=1.0), f(54 + i), 0.55, pan=(-0.4, 0.0, 0.4)[i])
    m.add2(crackle(1.8, rate=200, seed=153), f(56), 0.22)
    for j, fr in enumerate((72, 90, 108, 124)):
        m.add(boom(seed=154 + j, size=0.8, dist=0.55), f(fr), 0.3, pan=(-0.6, 0.6, 0.0, -0.4)[j])
    land = land_frame(56, 8, 2, 12)
    letter_clinks(m, 56, 8, 2, root)
    title_hit(m, f(land), root, tier=tier, money=money)
    return finish(m, voice, voice_time(land))


def s_jackpot(voice):
    root, tier, money = AW['jackpot']
    m = Bus(DUR + 0.3)
    m.add(ratchet(0.25), f(14), 0.35, pan=0.5)
    m.add(clunk(seed=160), f(18), 0.5, pan=0.5)
    m.add(ratchet(0.25, rate=34, seed=161), f(26), 0.25, pan=0.5)
    for i, st in enumerate((46, 58, 70)):
        d = f(st) - f(20)
        m.add(reel_whir(d, rate0=45, rate1=10, seed=162 + i), f(20), 0.16, pan=(-0.4, 0.0, 0.4)[i])
        m.add(clunk(seed=165 + i), f(st), 0.5, pan=(-0.4, 0.0, 0.4)[i])
        m.add(bell(note(root + 24 + 4 * i), 1.0), f(st) + 0.02, 0.3, pan=(-0.4, 0.0, 0.4)[i])
    m.add(G.alarm_bell(3.0, rate=20), f(72), 0.2, pan=0.2)
    m.add2(coin_rain(2.8, rate=90, seed=168), f(74), 0.45)
    win_jingle(root, f(72), m, count=16, gain=0.3)
    land = land_frame(76, 7, 2, 10)
    letter_clinks(m, 76, 7, 2, root)
    title_hit(m, f(land), root, tier=tier, money=True, jingle=False)
    return finish(m, voice, voice_time(land))


def s_checkout(voice):
    root, tier, money = AW['checkout']
    m = Bus(DUR + 0.3)
    m.add2(crowd_cheer(1.2, seed=170), 0.0, 0.08)
    d = f(30) - f(8)
    m.add(whoosh(d, seed=171, f0=2500, f1=500, width=0.7), f(8), 0.3, pan=np.linspace(0.3, 0, int(d * SR)))
    m.add(G.bounce_clack(seed=172), f(30), 0.5)
    m.add(whoosh(0.5, seed=173, f0=6000, f1=1500, width=0.5), f(30), 0.25)
    for i, x in enumerate((-0.7, 0.7)):
        m.add(boom(seed=174 + i, size=0.6), f(34), 0.45, pan=x)
    m.add2(crowd_cheer(DUR - f(34), seed=176), f(34), 0.3)
    for j, fr in enumerate((38, 52, 70, 96, 116)):
        m.add(boom(seed=177 + j, size=0.8, dist=0.5), f(fr), 0.28, pan=(-0.6, 0.6, 0.0, -0.4, 0.4)[j])
    land = land_frame(40, 8, 2, 11)
    letter_clinks(m, 40, 8, 2, root)
    title_hit(m, f(land), root, tier=tier, money=money, crowd=False)
    return finish(m, voice, voice_time(land))


def s_killer(voice):
    root, tier, money = AW['killer']
    m = Bus(DUR + 0.3)
    for i, fr in enumerate((6, 12, 17, 22, 26, 30, 33)):
        m.add(G.bleep(note(76 + i), 0.06), f(fr), 0.28)
    m.add(G.bleep(note(88), 0.3), f(36), 0.3)
    m.add(G.bleep(note(83), 0.3), f(36) + 0.12, 0.3)
    m.add(drone(DUR, 46.0, seed=180), 0.0, 0.15)
    d = f(44) - f(36)
    m.add(whoosh(d, seed=181, f0=4500, f1=900, width=0.5), f(36), 0.3)
    m.add2(glass_shatter(seed=182), f(44), 0.6)
    m.add(boom(seed=183, size=0.9), f(44), 0.6)
    land = land_frame(50, 6, 2, 10)
    letter_clinks(m, 50, 6, 2, root)
    title_hit(m, f(land), root, tier=tier)
    return finish(m, voice, voice_time(land))


def s_perfect(voice):
    root, tier, money = AW['perfect']
    m = Bus(DUR + 0.3)
    m.add(crystal_pad(DUR, [root + 12, root + 19, root + 24, root + 28]), 0.0, 0.18)
    for i, fr in enumerate((20, 30, 40)):
        m.add(bell(note(root + 31 + 5 * i), 1.6), f(fr), 0.35, pan=(-0.5, 0.5, 0.0)[i])
        m.add(shimmer(0.6, seed=190 + i), f(fr), 0.1)
    m.add(riser(f(52) - f(44), seed=193), f(44), 0.25)
    m.add(shimmer(1.0, seed=194), f(52), 0.25, pan=np.linspace(-0.6, 0.6, int(1.0 * SR)))
    m.add(bell(note(root + 36), 2.0), f(52), 0.3)
    land = land_frame(54, 7, 2, 12)
    letter_clinks(m, 54, 7, 2, root)
    title_hit(m, f(land), root, tier=tier)
    return finish(m, voice, voice_time(land))


def s_half(voice):
    root, tier, money = AW['half']
    m = Bus(DUR + 0.3)
    m.add(fuse_sizzle(f(56), seed=200), 0.0, 0.3, pan=0.3)
    m.add(snare_roll(f(66) - f(40), seed=201), f(40), 0.25)
    m.add(riser(f(66) - f(46), seed=202), f(46), 0.2)
    m.add(pfff(seed=203), f(68), 0.6)
    m.add(pop(seed=204, pitch=1200), f(70), 0.3, pan=0.2)
    m.add(G.sad_trombone(), f(74), 0.45)
    land = land_frame(84, 7, 2, 10)
    for i in range(7):
        m.add(swish(0.25, seed=205 + i, f0=3000, f1=700), f(84 + 2 * i), 0.12)
    m.add(clunk(seed=212), f(land), 0.4)
    for i in range(7):                                   # les lettres s'affaissent
        m.add(falling_whistle(0.45, 900 - 40 * i, 450 - 20 * i), f(116 + 3 * i), 0.06, pan=-0.6 + 0.2 * i)
    return finish(m, voice, voice_time(land, latest=3.0))


def s_award_generic(voice):
    root, tier, money = AW['']
    m = Bus(DUR + 0.3)
    d = f(56) - f(1)
    m.add(whoosh(d, seed=220, f0=500, f1=5000, width=0.6), 0.0, 0.3)
    for k in range(12):                                  # anneaux du tunnel qui passent
        m.add(whoosh(0.18, seed=221 + k, f0=4000, f1=1500, width=0.4), k * d / 12, 0.08, pan=(-0.5, 0.5)[k % 2])
    m.add(riser(d, seed=233), 0.0, 0.25)
    m.add(boom(seed=234, size=1.2), f(56), 0.8)
    m.add2(crackle(2.0, rate=220, seed=235), f(57), 0.22)
    title_hit(m, f(56) + 0.05, root, tier=2)
    m.add(shimmer(0.8, seed=236), f(90), 0.12, pan=np.linspace(-0.6, 0.6, int(0.8 * SR)))
    return finish(m, None, 0)


def s_game_start(voice):
    m = Bus(3.3)
    for i, fr in enumerate((4, 8, 12, 16, 20, 24)):
        m.add(switch_clack(seed=240 + i), f(fr), 0.45, pan=-0.75 + 0.3 * i)
    m.add(G.power_up(f(42) - f(26)), f(26), 0.3)
    G.led_wave(m, f(26), f(42), 60, gain=0.14)
    for i, x in enumerate((-0.7, 0.7)):
        m.add(G.zap(seed=246 + i), f(40), 0.25, pan=x)
    land = land_frame(46, 7, 1, 10)
    letter_clinks(m, 46, 7, 1, 60, gain=0.12)
    title_hit(m, f(land), 60, tier=2, crowd=True)
    m.x = reverb(m.x, 2.0, 0.2)
    if voice is not None:
        v = Bus(len(m.x) / SR)
        v.add2(voice, f(land) - 0.25)
        m.x = G.duck(m.x, v.x, 0.45) + v.x * 1.05
    return G.master(m.x, fade_from=2.75)


def s_winner(voice):
    m = Bus(6.3)
    m.add(snare_roll(f(24), seed=250), 0.0, 0.3)
    for i, fr in enumerate((4, 10, 16)):
        m.add(switch_clack(seed=251 + i), f(fr), 0.45, pan=(-0.6, 0.6, 0.0)[i])
    m.add(whoosh(f(34) - f(10), seed=254, f0=400, f1=2500, width=0.6), f(10), 0.25)
    m.add(bell(note(84), 2.0), f(34), 0.3)
    land = land_frame(24, 6, 2, 12)
    letter_clinks(m, 24, 6, 2, 60)
    stab(60, m, f(land), gain=0.55, weight=1.2)
    for i, x in enumerate((-0.7, 0.7)):
        m.add(boom(seed=255 + i, size=0.6), f(40), 0.4, pan=x)
    m.add2(crowd_cheer(6.3 - f(land), seed=257), f(land), 0.3)
    m.add(G.alarm_bell(3.0, rate=20), f(land) + 0.15, 0.12, pan=0.4)
    m.add2(coin_rain(3.0, rate=60, seed=258), f(land) + 0.2, 0.25)
    t0 = 2.3                                             # fanfare
    for i, (n, dt, d) in enumerate(((67, 0.0, 0.11), (67, 0.14, 0.11), (67, 0.28, 0.11), (72, 0.42, 1.6))):
        chord = [n - 12, n, n + 4, n + 7] if d > 1 else [n - 12, n]
        m.add(brass_chord(chord, d, attack=0.01, bright=1.1, vib=1.0 if d > 1 else 0.0), t0 + dt, 0.45, pan=-0.05)
        m.add(timpani(note(n - 24 if d < 1 else 48)), t0 + dt, 0.3)
    m.add(cymbal(2.4, seed=259), t0 + 0.42, 0.28, pan=-0.2)
    win_jingle(72, t0 + 0.45, m, count=12, gain=0.28)
    for j, fr in enumerate((44, 58, 74, 92, 110, 130, 150)):
        m.add(boom(seed=260 + j, size=0.8, dist=0.55), f(fr), 0.25, pan=(-0.6, 0.6, 0.0, -0.4, 0.4, -0.2, 0.2)[j])
    m.x = reverb(m.x, 2.4, 0.22)
    if voice is not None:
        v = Bus(len(m.x) / SR)
        v.add2(voice, f(land) + 0.05)
        m.x = G.duck(m.x, v.x, 0.5) + v.x * 1.05
    return G.master(m.x, fade_from=5.6)


def s_next(voice):
    return G.next_sound()


SOUNDS = {'award_ton80': s_ton80, 'award_ton80_v4': s_ton80_v4, 'demo_cible': s_demo_cible, 'demo_hattrick': s_demo_hattrick, 'demo_explosion': s_demo_explosion, 'demo_trounoir': s_demo_trounoir, 'award_hat_trick': s_hat_trick, 'award_three_black': s_three_black,
          'award_three_bed': s_three_bed, 'award_white_horse': s_white_horse, 'award_high_ton': s_high_ton,
          'award_low_ton': s_low_ton, 'award_shanghai': s_shanghai, 'award_jackpot': s_jackpot,
          'award_checkout': s_checkout, 'award_killer': s_killer, 'award_perfect': s_perfect, 'award_half': s_half,
          'award': s_award_generic, 'game_start': s_game_start, 'winner': s_winner, 'next_player': s_next}
for _n in (9, 8, 7, 6, 5):
    SOUNDS[f'award_marks{_n}'] = s_marks(_n)


def main():
    args = sys.argv[1:]
    only = None
    if '--seulement' in args:
        i = args.index('--seulement')
        only = set(args[i + 1].split(','))
        args = args[:i] + args[i + 2:]
    voices_dir, out = args
    os.makedirs(out, exist_ok=True)
    for name, make in SOUNDS.items():
        if only and name not in only:
            continue
        vname = {'winner': 'win', 'next_player': None, 'award_ton80_v4': 'award_ton80', 'demo_cible': 'award_ton80', 'demo_hattrick': 'award_hat_trick', 'demo_explosion': 'award_three_black', 'demo_trounoir': 'award_three_bed'}.get(name, name)
        p = os.path.join(voices_dir, (vname or '') + '.wav')
        voice = G.announcer(p) if vname and os.path.exists(p) else None
        st = make(voice)
        fname = {'winner': 'win', 'next_player': 'next'}.get(name, name)
        path = os.path.join(out, fname + '.mp3')
        G.write_mp3(st, path)
        print(name, os.path.getsize(path) // 1024, 'Ko')


if __name__ == '__main__':
    main()
