"""Sons des moments de jeu (total du tour, bust, game shot, score à finir, série), calés sur web/js/hitfx.js.

    python3 tools/sons/sons_jeu.py web/sounds

Fichiers : score_none, score_low, score_mid, score_high, bust, gameshot, require, onfire, combo (.mp3).
"""
import os
import sys

import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generer_sons as G  # noqa: E402
from generer_sons import SR, Bus, cymbal, filt, glock, impact, noise, norm, note, riser, shimmer, tt, whoosh  # noqa: E402
from sons_touches import finish, ping, slash_swish, sub_drop  # noqa: E402


def lin(dur, a, b):
    return np.linspace(a, b, int(dur * SR))


def s_score_none():
    """0 point : note grave qui s'affaisse, sourde."""
    m = Bus(0.9)
    t = tt(0.7)
    fr = 220 * 2 ** (-1.0 * t / 0.7)
    tone = filt(signal.sawtooth(2 * np.pi * np.cumsum(fr) / SR), 'lowpass', 900, 2) * np.exp(-t / 0.3) * np.minimum(1, t / 0.02)
    m.add(norm(tone), 0.0, 0.32)
    m.add(norm(filt(noise(len(t), 201), 'lowpass', 300) * np.exp(-t / 0.08)), 0.0, 0.35)
    return finish(m, 0.5, wet=0.15, seconds=1.0)


def s_score_low():
    """Petit total : deux notes claires et un souffle (le chiffre arrive)."""
    m = Bus(0.9)
    m.add(whoosh(0.22, seed=211, f0=1200, f1=5000, width=0.5), 0.0, 0.18, pan=lin(0.22, -0.4, 0.4))
    m.add(ping(note(84), 0.5, 0.6), 0.16, 0.22, pan=-0.2)
    m.add(ping(note(91), 0.5, 0.6), 0.22, 0.2, pan=0.2)
    return finish(m, 0.55, wet=0.2, seconds=1.2)


def s_score_mid():
    """Total moyen : trois notes qui montent, petit choc."""
    m = Bus(1.1)
    m.add(whoosh(0.25, seed=221, f0=900, f1=6000, width=0.5), 0.0, 0.2, pan=lin(0.25, -0.5, 0.5))
    m.add(impact(seed=222, weight=0.5), 0.18, 0.28)
    for k, n in enumerate((84, 88, 91, 96)):
        m.add(ping(note(n), 0.55), 0.18 + 0.05 * k, 0.2, pan=-0.4 + 0.27 * k)
    m.add(shimmer(0.5, seed=223), 0.25, 0.08)
    return finish(m, 0.65, wet=0.22, seconds=1.4)


def s_score_high():
    """Beau tour (60 à 99) : coup de cuivres doré, arpège de célesta, éclat."""
    m = Bus(1.6)
    m.add(riser(0.18, seed=231), 0.0, 0.25)
    m.add(impact(seed=232, weight=0.9), 0.18, 0.55)
    m.add(G.brass_chord([60, 67, 72, 76], 0.32, attack=0.01, bright=1.1), 0.18, 0.3)
    for k, n in enumerate((84, 88, 91, 96, 100)):
        m.add(glock(note(n), 0.7), 0.24 + 0.05 * k, 0.12, pan=-0.5 + 0.25 * k)
    m.add(shimmer(0.8, seed=233), 0.3, 0.14)
    m.add(cymbal(1.0, seed=234), 0.18, 0.1)
    return finish(m, 0.72, wet=0.24, seconds=1.8)


def glass(dur=0.9, seed=241):
    """Verre qui éclate : craquement large bande + éclats aigus résonants qui tombent."""
    t = tt(dur)
    rng = np.random.default_rng(seed)
    crack = filt(noise(len(t), seed), 'highpass', 1800) * np.exp(-t / 0.035)
    x = 1.2 * norm(crack)
    for _ in range(26):                                                    # éclats : petites résonances aiguës
        t0 = rng.uniform(0.0, 0.5) ** 1.6
        f0 = rng.uniform(2500, 9000)
        n0 = int(t0 * SR)
        tl = t[: len(t) - n0]
        x[n0:] += rng.uniform(0.15, 0.4) * np.sin(2 * np.pi * f0 * tl) * np.exp(-tl / rng.uniform(0.02, 0.08))
    return norm(x)


def s_bust():
    """BUST : l'écran se brise, accord de cuivres qui s'écroule, choc grave."""
    m = Bus(1.5)
    m.add(impact(seed=242, weight=1.2), 0.0, 0.8)
    m.add(glass(0.9), 0.0, 0.55, pan=lin(0.9, -0.3, 0.3))
    t = tt(0.9)
    for k, n in enumerate((52, 58, 63)):                                   # triton : faux, qui dégringole
        fr = note(n) * 2 ** (-0.6 * np.clip(t - 0.15, 0, None) / 0.75)
        saw = filt(signal.sawtooth(2 * np.pi * np.cumsum(fr) / SR), 'lowpass', 1800, 2)
        m.add(norm(saw) * np.minimum(1, t / 0.015) * np.exp(-t / 0.45), 0.02, 0.17, pan=-0.3 + 0.3 * k)
    m.add(sub_drop(90, 32, 0.9, 0.1), 0.0, 0.6)
    return finish(m, 0.78, wet=0.2, seconds=1.4)


def s_gameshot():
    """GAME SHOT : choc, accord de cuivres majeur tenu, cymbale, cascade de célesta et de pièces."""
    m = Bus(2.6)
    m.add(riser(0.25, seed=251), 0.0, 0.3)
    m.add(impact(seed=252, weight=1.5), 0.25, 0.9)
    m.add(G.brass_chord([60, 64, 67, 72, 76], 0.9, attack=0.012, bright=1.2, vib=1.0), 0.25, 0.4)
    m.add(cymbal(2.0, seed=253), 0.25, 0.25)
    for k, n in enumerate((84, 88, 91, 96, 100, 103, 108)):
        m.add(glock(note(n), 0.8), 0.32 + 0.06 * k, 0.12, pan=-0.6 + 0.2 * k)
    m.add2(G.coin_rain(1.2, seed=254), 0.45, 0.1)
    m.add(shimmer(1.2, seed=255), 0.4, 0.16)
    return finish(m, 0.82, wet=0.28, seconds=2.4)


def s_require():
    """Score finissable : carillon d'attention (deux notes)."""
    m = Bus(1.1)
    m.add(glock(note(88), 0.9), 0.0, 0.3, pan=-0.2)
    m.add(glock(note(95), 0.9), 0.12, 0.3, pan=0.2)
    m.add(ping(note(100), 0.6, 0.5), 0.12, 0.1)
    return finish(m, 0.5, wet=0.25, seconds=1.4)


def fire_roar(dur=1.4, seed=261):
    """Embrasement : grondement filtré qui monte, crépitements."""
    t = tt(dur)
    n = noise(len(t), seed)
    body = filt(n, 'lowpass', 700) * (np.minimum(1, t / 0.25)) * np.exp(-np.maximum(t - 0.5, 0) / 0.5)
    rng = np.random.default_rng(seed + 1)
    crackle = np.zeros(len(t))
    for _ in range(int(dur * 70)):
        i = int(rng.uniform(0, len(t) - 400))
        crackle[i:i + 300] += rng.uniform(0.2, 1) * np.exp(-np.arange(300) / 40) * rng.choice([-1, 1])
    crackle = filt(crackle, 'highpass', 1500)
    return norm(norm(body) + 0.35 * norm(crackle) * np.exp(-t / 1.0))


def s_onfire():
    m = Bus(1.8)
    m.add(fire_roar(1.5), 0.0, 0.6, pan=lin(1.5, -0.3, 0.3))
    m.add(whoosh(0.6, seed=262, f0=300, f1=3500, width=0.6), 0.0, 0.35)
    m.add(impact(seed=263, weight=1.0), 0.32, 0.5)
    m.add(G.brass_chord([57, 64, 69], 0.5, attack=0.01, bright=1.2), 0.32, 0.25)
    return finish(m, 0.75, wet=0.22, seconds=1.8)


def s_combo():
    """Série (deux triples dans le tour) : éclair bref et notes qui montent."""
    m = Bus(0.9)
    m.add(slash_swish(0.2, seed=271, f0=9000, f1=2000), 0.0, 0.2, pan=lin(0.2, 0.6, -0.6))
    for k, n in enumerate((91, 96, 100, 103)):
        m.add(ping(note(n), 0.45), 0.04 + 0.04 * k, 0.15, pan=-0.3 + 0.2 * k)
    return finish(m, 0.55, wet=0.2, seconds=1.2)


def s_fx_bull():
    """Effet 3D BULL (web/fx3d/bull.mp4) : l'emblème fonce vers la caméra (souffle 0 à 0,16 s), choc à
    l'image 5 (0,167 s), anneau métallique et scintillement pendant qu'il tourne, aspiration finale."""
    m = Bus(1.6)
    HIT = 5 / 30
    m.add(whoosh(0.2, seed=281, f0=400, f1=4500, width=0.5), 0.0, 0.35, pan=lin(0.2, -0.2, 0.2))
    m.add(impact(seed=282, weight=1.3), HIT, 0.75)
    m.add(sub_drop(80, 34, 0.6, 0.08), HIT, 0.5)
    m.add(G.brass_chord([55, 62, 67, 71], 0.35, attack=0.008, bright=1.25), HIT, 0.24)
    m.add(cymbal(1.2, seed=283), HIT, 0.14)
    for k, n in enumerate((84, 91, 96, 100, 103)):
        m.add(glock(note(n), 0.7), HIT + 0.08 + 0.045 * k, 0.1, pan=-0.5 + 0.25 * k)
    m.add(shimmer(0.9, seed=284), HIT + 0.1, 0.12)
    m.add(whoosh(0.22, seed=285, f0=5000, f1=900, width=0.4), 1.1, 0.12)     # l'emblème se ramasse et part
    m.add(ping(note(103), 0.6, 0.6), 1.3, 0.12)
    return finish(m, 0.8, wet=0.24, seconds=1.8)


SOUNDS = {'score_none': s_score_none, 'score_low': s_score_low, 'score_mid': s_score_mid, 'score_high': s_score_high,
          'bust': s_bust, 'gameshot': s_gameshot, 'require': s_require, 'onfire': s_onfire, 'combo': s_combo,
          'fx_bull': s_fx_bull}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'web/sounds'
    only = sys.argv[2].split(',') if len(sys.argv) > 2 else list(SOUNDS)
    os.makedirs(out, exist_ok=True)
    for name in only:
        path = os.path.join(out, name + '.mp3')
        G.write_mp3(SOUNDS[name](), path)
        print(name, os.path.getsize(path) // 1024, 'Ko')


if __name__ == '__main__':
    main()
