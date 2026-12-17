"""Sons des effets de touche (une fléchette qui se plante), calés sur web/js/hitfx.js.

    python3 tools/sons/sons_touches.py web/sounds

Fichiers : hit_s, hit_d, hit_t, hit_t20, hit_bull, hit_dbull, miss (.mp3). Courts et percutants :
on en entend 60 par partie. Le double bull frappe à 0,18 s (l'iris de lumière se referme d'abord).
"""
import os
import sys

import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generer_sons as G  # noqa: E402
from generer_sons import SR, Bus, cymbal, filt, glock, impact, noise, norm, note, reverb, riser, shimmer, tt, whoosh  # noqa: E402


def ping(freq, dur=0.5, bright=1.0):
    """Note de verre courte (lumière qui s'allume)."""
    t = tt(dur)
    x = (np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.22) + 0.35 * bright * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t / 0.09)
         + 0.15 * bright * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-t / 0.05))
    return norm(x) * np.minimum(1, t / 0.002)


def slash_swish(dur=0.16, seed=5, f0=7000, f1=2500):
    """Lame de lumière : souffle bref et tranchant."""
    return whoosh(dur, seed=seed, f0=f0, f1=f1, width=0.35)


def sub_drop(f0=110, f1=42, dur=0.6, tau=0.07):
    t = tt(dur)
    fr = f1 + (f0 - f1) * np.exp(-t / tau)
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t / (dur * 0.4))


def zap_electric(dur=0.5, seed=7):
    """Arc électrique : craquements irréguliers + bourdonnement qui grésille."""
    t = tt(dur)
    rng = np.random.default_rng(seed)
    n = noise(len(t), seed)
    gate = (rng.random(len(t) // 220 + 1) > 0.45).repeat(220)[:len(t)].astype(float)
    gate = filt(gate, 'lowpass', 900, 2)
    crack = filt(n, 'bandpass', [1800, 9000], 2) * gate
    buzz = signal.sawtooth(2 * np.pi * (95 + 30 * np.sin(2 * np.pi * 13 * t)) * t) * 0.5
    buzz = filt(buzz, 'bandpass', [150, 2500], 2)
    env = np.exp(-t / (dur * 0.35)) * np.minimum(1, t / 0.003)
    return norm(norm(crack) + 0.45 * norm(buzz)) * env


def metal_ring(freq, dur=1.2):
    """Résonance de gong léger (le bull)."""
    t = tt(dur)
    parts = ((1.0, 1.0, 0.5), (2.32, 0.6, 0.3), (4.25, 0.4, 0.18), (6.63, 0.25, 0.1))
    x = sum(a * np.sin(2 * np.pi * freq * r * t) * np.exp(-t / d) for r, a, d in parts)
    return norm(x) * np.minimum(1, t / 0.003)


def suck_in(dur=0.18, seed=9):
    """Aspiration inversée juste avant le choc (l'iris se referme)."""
    x = riser(dur, seed=seed)
    t = tt(dur)
    tone = np.sin(2 * np.pi * np.cumsum(300 + 1800 * (t / dur) ** 2) / SR) * (t / dur) ** 3
    return norm(x + 0.4 * tone)


def finish(m, gain, wet=0.18, seconds=1.4):
    m.x = reverb(m.x, seconds, wet)
    x = G.master(m.x)
    n = len(x)
    tail = int(0.03 * SR)
    x[n - tail:] *= np.linspace(1, 0, tail)[:, None]
    return x * gain


def s_single():
    m = Bus(0.6)
    m.add(G.dart_thock(seed=101, weight=1.0), 0.0, 0.8)
    m.add(ping(note(88), 0.45, bright=0.7), 0.01, 0.22, pan=0.2)          # mi aigu
    m.add(slash_swish(0.14, seed=102), 0.0, 0.18, pan=np.linspace(-0.4, 0.4, int(0.14 * SR)))
    return finish(m, 0.62)


def s_double():
    m = Bus(0.7)
    m.add(G.dart_thock(seed=111, weight=1.1), 0.0, 0.8)
    m.add(ping(note(86), 0.5), 0.01, 0.24, pan=-0.25)
    m.add(ping(note(93), 0.5), 0.07, 0.26, pan=0.25)                     # deux notes : double
    for k, d in enumerate((0.0, 0.05)):
        m.add(slash_swish(0.15, seed=112 + k), d, 0.17, pan=np.linspace(-0.5, 0.5, int(0.15 * SR)))
    m.add(sub_drop(150, 60, 0.3, 0.04), 0.0, 0.35)
    return finish(m, 0.7)


def s_triple():
    m = Bus(0.85)
    m.add(G.dart_thock(seed=121, weight=1.2), 0.0, 0.85)
    for k, n in enumerate((86, 90, 93)):                                 # trois notes qui montent : triple
        m.add(ping(note(n), 0.5), 0.01 + 0.045 * k, 0.24 + 0.02 * k, pan=-0.3 + 0.3 * k)
    for k in range(3):
        m.add(slash_swish(0.15, seed=122 + k, f0=8000), 0.04 * k, 0.15, pan=np.linspace(-0.6, 0.6, int(0.15 * SR)))
    m.add(sub_drop(170, 55, 0.4, 0.05), 0.0, 0.45)
    m.add(shimmer(0.4, seed=125), 0.08, 0.08)
    return finish(m, 0.8)


def s_t20():
    m = Bus(1.25)
    m.add(G.dart_thock(seed=131, weight=1.3), 0.0, 0.8)
    m.add(impact(seed=132, weight=0.8), 0.0, 0.55)
    m.add(zap_electric(0.55, seed=133), 0.0, 0.5, pan=-0.3)
    m.add(zap_electric(0.45, seed=134), 0.03, 0.4, pan=0.35)
    t = tt(0.6)                                                          # synthé qui monte d'une octave
    fr = note(69) * 2 ** (np.minimum(t / 0.12, 1))
    saw = filt(signal.sawtooth(2 * np.pi * np.cumsum(fr) / SR) + signal.sawtooth(2 * np.pi * np.cumsum(fr * 1.006) / SR),
               'lowpass', 5000, 2)
    m.add(norm(saw) * np.exp(-t / 0.22) * np.minimum(1, t / 0.005), 0.0, 0.22)
    for k, n in enumerate((81, 88, 93, 100)):
        m.add(ping(note(n), 0.55), 0.06 + 0.04 * k, 0.17, pan=-0.45 + 0.3 * k)
    m.add(slash_swish(0.3, seed=135, f0=9000, f1=1500), 0.02, 0.28, pan=np.linspace(-0.8, 0.8, int(0.3 * SR)))
    m.add(shimmer(0.7, seed=136), 0.12, 0.12)
    return finish(m, 0.82, wet=0.22, seconds=1.8)


def s_bull():
    m = Bus(1.3)
    m.add(G.dart_thock(seed=141, weight=1.2), 0.0, 0.7)
    m.add(sub_drop(110, 40, 0.9, 0.06), 0.0, 0.9)
    m.add(metal_ring(note(57), 1.2), 0.0, 0.32)
    m.add(metal_ring(note(64), 1.0), 0.01, 0.2, pan=0.3)
    m.add(whoosh(0.5, seed=142, f0=600, f1=4000, width=0.5), 0.0, 0.25)  # l'onde de choc
    for k, n in enumerate((76, 81, 84)):
        m.add(glock(note(n + 12), 0.7), 0.05 + 0.05 * k, 0.13, pan=-0.3 + 0.3 * k)
    m.add(shimmer(0.9, seed=143), 0.1, 0.14)
    return finish(m, 0.85, wet=0.24, seconds=2.0)


def s_dbull():
    T = 0.18                                                             # le choc (fin de l'iris)
    m = Bus(1.85)
    m.add(suck_in(T, seed=151), 0.0, 0.45)
    m.add(G.dart_thock(seed=152, weight=1.3), T, 0.7)
    m.add(impact(seed=153, weight=1.4), T, 0.85)
    m.add(sub_drop(120, 36, 1.2, 0.08), T, 0.9)
    m.add(metal_ring(note(52), 1.5), T, 0.3)
    m.add(G.brass_chord([57, 64, 69, 73, 76], 0.55, attack=0.01, bright=1.1), T, 0.32)   # coup de cuivres (la majeur)
    m.add(cymbal(1.5, seed=154), T, 0.22)
    m.add(whoosh(0.7, seed=155, f0=500, f1=6000, width=0.5), T, 0.3)
    for k, n in enumerate((81, 85, 88, 93, 97)):
        m.add(glock(note(n + 12), 0.8), T + 0.06 + 0.045 * k, 0.12, pan=-0.5 + 0.25 * k)
    m.add(shimmer(1.0, seed=156), T + 0.1, 0.16)
    return finish(m, 0.8, wet=0.28, seconds=2.4)


def s_miss():
    m = Bus(0.6)
    t = tt(0.4)
    thud = filt(noise(len(t), 161), 'lowpass', 400) * np.exp(-t / 0.05)
    m.add(norm(thud), 0.0, 0.5)
    fr = 300 * 2 ** (-1.2 * t / 0.4)                                     # petite note qui retombe
    tone = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t / 0.18) * np.minimum(1, t / 0.01)
    m.add(filt(tone, 'lowpass', 1200), 0.02, 0.35)
    m.add(whoosh(0.25, seed=162, f0=1500, f1=300, width=0.5), 0.0, 0.15)
    return finish(m, 0.55, wet=0.12, seconds=0.9)


SOUNDS = {'hit_s': s_single, 'hit_d': s_double, 'hit_t': s_triple, 'hit_t20': s_t20,
          'hit_bull': s_bull, 'hit_dbull': s_dbull, 'miss': s_miss}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'web/sounds'
    os.makedirs(out, exist_ok=True)
    for name, make in SOUNDS.items():
        path = os.path.join(out, name + '.mp3')
        G.write_mp3(make(), path)
        print(name, os.path.getsize(path) // 1024, 'Ko')


if __name__ == '__main__':
    main()
