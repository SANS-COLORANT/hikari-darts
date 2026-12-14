"""Sons des animations de HIKARI DARTS, ambiance casino, calés sur les vidéos, avec voix d'annonceur.

    python3 tools/sons/generer_sons.py DOSSIER_VOIX web/sounds [--seulement award_ton80,win]

DOSSIER_VOIX : un WAV par annonce (award_ton80.wav, game_start.wav, win.wav…), voir voix_kokoro.py.
Tous les instruments sont synthétisés ici (aucun échantillon extérieur) : cuivres, cloches de jackpot,
glockenspiel, pluie de pièces, timbales, cymbales, roulement de caisse claire, applaudissements.

Chronologie des vidéos 3D (30 images/s, image 1 = 0 s), voir tools/blender/hikari_animations.py :
  awards      fléchettes plantées images 9, 19, 29 (une seule à l'image 22 pour CHECK OUT et KILLER),
              vague de lumière sur la cible 36-46, titre écrasé image 48, éclat 52-70, fin 3,2 s
  half        fléchettes qui rebondissent 9, 19, 29, titre 48, le titre tombe 76-96
  game_start  la cible s'allume 4-30, titre écrasé image 34, éclat 38-56, fin 2,6 s
  win         trophée qui monte 6-22, titre écrasé image 12, éclats 18 et 66, fin 4 s
  next        fléchette du haut 2-20 (gauche -> droite), du bas 5-23 (droite -> gauche), croisement 12
La borne lance le son à la première image de la vidéo : ils restent synchrones.
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
FPS = 30


def f(frame):
    return (frame - 1) / FPS


def note(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def tt(dur):
    return np.arange(int(dur * SR)) / SR


def noise(n, seed):
    return np.random.default_rng(seed).standard_normal(n)


def filt(x, kind, fc, order=4):
    return signal.sosfilt(signal.butter(order, fc, btype=kind, fs=SR, output='sos'), x)


def norm(x, peak=1.0):
    m = np.max(np.abs(x))
    return x * (peak / m) if m > 0 else x


class Bus:
    """Piste stéréo : on y dépose des sons mono (avec panoramique) ou stéréo à un instant donné."""

    def __init__(self, dur):
        self.x = np.zeros((int(dur * SR), 2))

    def add(self, mono, t, gain=1.0, pan=0.0):
        a = int(t * SR)
        if a >= len(self.x) or len(mono) == 0:
            return
        b = min(len(self.x), a + len(mono))
        seg = mono[:b - a] * gain
        p = np.full(len(seg), pan) if np.ndim(pan) == 0 else np.resize(pan, len(seg))
        th = (p + 1) * np.pi / 4
        self.x[a:b, 0] += seg * np.cos(th)
        self.x[a:b, 1] += seg * np.sin(th)

    def add2(self, st, t, gain=1.0):
        a = int(t * SR)
        b = min(len(self.x), a + len(st))
        if b > a:
            self.x[a:b] += st[:b - a] * gain


# =============================================================================== instruments
def brass(freq, dur, attack=0.025, bright=1.0, vib=0.0, release=0.08, seed=1):
    """Cuivre synthétique : trois dents de scie désaccordées, filtre qui s'ouvre à l'attaque."""
    t = tt(dur + release)
    rng = np.random.default_rng(seed)
    cutoff = (900 + 1500 * bright) + (3500 * bright) * np.exp(-t / 0.09)
    vibrato = 1 + vib * 0.006 * np.sin(2 * np.pi * 5.6 * t) * np.minimum(1, t / 0.35)
    out = np.zeros(len(t))
    for det in (-0.0045, 0.0, 0.0052):
        f0 = freq * (1 + det)
        phase = 2 * np.pi * np.cumsum(f0 * vibrato) / SR + rng.uniform(0, 6.28)
        for h in range(1, int(11000 / f0) + 1):
            g = 1.0 / (1.0 + (h * f0 / cutoff) ** 4)
            out += (g / h) * np.sin(h * phase)
    env = np.minimum(1, t / attack) * np.where(t > dur, np.exp(-(t - dur) / (release / 3)), 1.0)
    breath = filt(noise(len(t), seed + 7), 'bandpass', [800, 3000], 2) * np.exp(-t / 0.04) * 0.15
    return norm(out) * env + breath * env


def brass_chord(notes, dur, **kw):
    return norm(sum(brass(note(n), dur, seed=i + 3, **kw) for i, n in enumerate(notes)))


RISSET = [(0.56, 1, 1.0), (0.56 + 1 / 440, 0.67, 0.9), (0.92, 1, 0.65), (0.92 + 1.7 / 440, 1.8, 0.55),
          (1.19, 2.67, 0.325), (1.7, 1.67, 0.35), (2.0, 1.46, 0.25), (2.74, 1.33, 0.2), (3.0, 1.33, 0.15),
          (3.76, 1.0, 0.1), (4.07, 1.33, 0.075)]


def bell(freq, dur=2.0):
    """Cloche (partiels inharmoniques de Risset), longue résonance."""
    t = tt(dur)
    x = sum(a * np.exp(-t / (d * dur / 4)) * np.sin(2 * np.pi * freq * r * t) for r, a, d in RISSET)
    return norm(x) * np.minimum(1, t / 0.002)


def glock(freq, dur=0.6):
    """Glockenspiel / célesta : clair et brillant, pour les ritournelles de machine à sous."""
    t = tt(dur)
    x = (np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.35) + 0.45 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t / 0.12)
         + 0.25 * np.sin(2 * np.pi * freq * 5.40 * t) * np.exp(-t / 0.05) + 0.1 * np.sin(2 * np.pi * freq * 8.93 * t) * np.exp(-t / 0.02))
    return norm(x) * np.minimum(1, t / 0.001)


def alarm_bell(dur, rate=19.0, base=1150.0, seed=11):
    """Sonnerie électrique de jackpot : un marteau frappe une cloche métallique ~19 fois par seconde."""
    n = int(dur * SR)
    exc = np.zeros(n)
    rng = np.random.default_rng(seed)
    k = 0.0
    while k < dur:
        i = int(k * SR)
        exc[i] = rng.uniform(0.7, 1.0)
        k += 1 / rate * rng.uniform(0.92, 1.08)
    t = tt(0.4)
    modes = [(1.0, 1.0, 0.22), (2.32, 0.6, 0.12), (4.25, 0.45, 0.07), (6.63, 0.3, 0.04), (1.47, 0.4, 0.15)]
    ir = sum(a * np.exp(-t / d) * np.sin(2 * np.pi * base * r * t) for r, a, d in modes)
    x = signal.fftconvolve(exc, ir)[:n]
    env = np.minimum(1, tt(dur) / 0.01) * np.minimum(1, (dur - tt(dur)) / 0.15)
    return norm(x) * np.clip(env, 0, 1)


def coin(seed):
    """Une pièce qui tinte : modes inharmoniques aigus, très courts."""
    rng = np.random.default_rng(seed)
    base = rng.uniform(2300, 4200)
    t = tt(rng.uniform(0.12, 0.3))
    x = sum(a * np.exp(-t / d) * np.sin(2 * np.pi * base * r * t + rng.uniform(0, 6.28))
            for r, a, d in ((1.0, 1.0, 0.06), (1.55, 0.7, 0.045), (2.28, 0.5, 0.03), (2.83, 0.35, 0.02)))
    click = filt(noise(len(t), seed + 1), 'highpass', 5000) * np.exp(-t / 0.002) * 0.6
    return norm(x + click)


def coin_rain(dur, rate=55.0, seed=21):
    """Pluie de pièces dans le bac : densité qui monte puis retombe, stéréo."""
    st = Bus(dur + 0.4)
    rng = np.random.default_rng(seed)
    t = 0.0
    i = 0
    while t < dur:
        dens = rate * np.sin(np.pi * min(1, t / dur)) ** 0.5 + 6
        t += rng.exponential(1 / dens)
        st.add(coin(seed * 1000 + i), t, rng.uniform(0.25, 0.7), pan=rng.uniform(-0.85, 0.85))
        i += 1
    tray = filt(noise(len(st.x), seed + 5), 'bandpass', [300, 1200], 2) * 0.05
    env = np.sin(np.pi * np.clip(tt(len(st.x) / SR) / dur, 0, 1)) ** 2
    st.x += (tray * env)[:, None]
    return st.x


def timpani(freq, dur=1.4, seed=31):
    t = tt(dur)
    pitch = freq * (1 + 0.04 * np.exp(-t / 0.05))
    ph = 2 * np.pi * np.cumsum(pitch) / SR
    x = np.sin(ph) * np.exp(-t / 0.55) + 0.5 * np.sin(1.5 * ph) * np.exp(-t / 0.3) + 0.25 * np.sin(1.99 * ph) * np.exp(-t / 0.2)
    mallet = filt(noise(len(t), seed), 'lowpass', 1500) * np.exp(-t / 0.012) * 0.6
    return norm(x + mallet)


def cymbal(dur=2.2, seed=41):
    """Cymbale crash : souffle métallique brillant qui s'éteint lentement."""
    t = tt(dur)
    n = noise(len(t), seed)
    bright = filt(n, 'highpass', 4500) * np.exp(-t / 0.55)
    body = filt(n, 'bandpass', [2500, 7000], 2) * np.exp(-t / 0.25)
    sq = sum(np.sign(np.sin(2 * np.pi * fr * t)) for fr in (205.3, 304.4, 369.6, 522.7, 540.0, 800.0))
    metal = filt(sq, 'highpass', 6000) * np.exp(-t / 0.4) * 0.3
    return norm(bright + 0.7 * body + metal) * np.minimum(1, t / 0.003)


def snare_roll(dur, seed=51, rate=28):
    """Roulement de caisse claire en crescendo, avant le choc."""
    out = np.zeros(int(dur * SR))
    rng = np.random.default_rng(seed)
    t = tt(0.08)
    k = 0.0
    while k < dur - 0.02:
        hit = (filt(noise(len(t), int(k * 1e4) + seed), 'bandpass', [1500, 7000], 2) * np.exp(-t / 0.025)
               + 0.6 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.03))
        i = int(k * SR)
        out[i:i + len(t)] += hit[:len(out) - i] * (0.15 + 0.85 * (k / dur) ** 1.6) * rng.uniform(0.8, 1.0)
        k += 1 / rate
    return norm(out)


def applause(dur, density=45.0, seed=61):
    """Applaudissements de salle : beaucoup de petites claques filtrées, dispersées en stéréo."""
    st = Bus(dur + 0.2)
    rng = np.random.default_rng(seed)
    t0 = tt(0.03)
    k = 0.0
    i = 0
    while k < dur:
        env = np.sin(np.pi * min(1.0, k / dur)) ** 0.7
        k += rng.exponential(1 / (density * (0.3 + 0.7 * env) + 1))
        c = rng.uniform(900, 2600)
        clap = filt(noise(len(t0), seed * 7919 + i), 'bandpass', [c * 0.6, c * 1.6], 2) * np.exp(-t0 / rng.uniform(0.006, 0.014))
        st.add(clap, k, rng.uniform(0.3, 1.0) * env, pan=rng.uniform(-0.9, 0.9))
        i += 1
    return norm(st.x)


def impact(seed=2, weight=1.0):
    """Choc grave sous le cuivre : sub qui plonge + claquement."""
    t = tt(1.2)
    freq = 36 + 64 * np.exp(-t / 0.08)
    sub = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / (0.35 * weight))
    n = noise(len(t), seed)
    click = filt(n, 'highpass', 2500) * np.exp(-t / 0.005)
    body = filt(n, 'lowpass', 1200) * np.exp(-t / 0.06)
    x = 1.2 * sub + 0.8 * norm(click) + 0.6 * norm(body)
    return np.tanh(1.5 * x) / np.tanh(1.5)


def riser(dur, seed=71):
    """Souffle qui monte jusqu'au choc."""
    x = noise(int(dur * SR), seed)
    fr, ti, Z = signal.stft(x, SR, nperseg=1024)
    c = np.geomspace(400, 7000, len(ti))
    mask = np.exp(-0.5 * ((np.log2(np.maximum(fr, 1))[:, None] - np.log2(c)[None, :]) / 0.6) ** 2)
    _, y = signal.istft(Z * mask, SR, nperseg=1024)
    y = np.resize(y, len(x))
    return norm(y) * (tt(dur) / dur) ** 2


def whoosh(dur, seed=81, f0=3500, f1=600, width=0.45):
    x = noise(int(dur * SR), seed)
    fr, ti, Z = signal.stft(x, SR, nperseg=1024)
    c = np.geomspace(f0, f1, len(ti))
    mask = np.exp(-0.5 * ((np.log2(np.maximum(fr, 1))[:, None] - np.log2(c)[None, :]) / width) ** 2)
    _, y = signal.istft(Z * mask, SR, nperseg=1024)
    y = np.resize(y, len(x))
    return norm(y) * np.sin(np.pi * np.clip(tt(dur) / dur, 0, 1)) ** 1.5


def zap(seed=6):
    t = tt(0.07)
    n = noise(len(t), seed)
    x = np.sign(np.sin(2 * np.pi * 120 * t)) * 0.4 + filt(n, 'bandpass', [1200, 6000], 2) * 3
    return norm(x * np.exp(-t / 0.025))


def sad_trombone():
    """Le « wah wah wah waaah » des machines quand on perd."""
    bus = Bus(2.2)
    for i, (n, t0, d) in enumerate(((58, 0.0, 0.32), (57, 0.36, 0.32), (56, 0.72, 0.32), (55, 1.08, 0.95))):
        tone = brass(note(n), d, attack=0.06, bright=0.35, vib=1.5 if d > 0.5 else 0.0, seed=90 + i)
        t = tt(len(tone) / SR)
        wah = 0.55 + 0.45 * np.sin(np.pi * np.clip(t / (d + 0.08), 0, 1))
        bus.add(filt(tone, 'lowpass', 2200) * wah, t0, 0.9)
    return bus.x[:, 0] + bus.x[:, 1]


def dart_thock(seed=1, weight=1.0):
    """« Tchac » d'une fléchette à pointe plastique qui se plante dans une cible électronique."""
    t = tt(0.3)
    n = noise(len(t), seed)
    tick = filt(n, 'highpass', 3500) * np.exp(-t / 0.0012)
    f0 = 520 * np.exp(-t / 0.05) + 330
    body = np.sin(2 * np.pi * np.cumsum(f0) / SR) * np.exp(-t / 0.035)
    thud = filt(n, 'lowpass', 700) * np.exp(-t / 0.018)
    res = filt(n, 'bandpass', [1500, 2300], 2) * np.exp(-t / 0.012)
    rattle = filt(n, 'bandpass', [2500, 5000], 2) * np.exp(-t / 0.06) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 70 * t)))
    x = 1.0 * norm(tick) + 0.8 * body + 0.7 * norm(thud) + 0.4 * norm(res) + 0.12 * norm(rattle)
    return np.tanh(1.6 * weight * x) / np.tanh(1.6)


def bounce_clack(seed=4):
    """Fléchette qui rebondit sur la couronne : claquement sec puis chute."""
    t = tt(0.35)
    n = noise(len(t), seed)
    clack = filt(n, 'bandpass', [1800, 6000], 2) * np.exp(-t / 0.004)
    ring_ = np.sin(2 * np.pi * 2900 * t) * np.exp(-t / 0.03) * 0.4
    x = norm(clack) + ring_
    x2 = np.zeros(len(t))
    k = int(0.16 * SR)                                          # petit rebond au sol
    x2[k:] = 0.35 * norm(filt(n[:len(t) - k], 'bandpass', [600, 2500], 2)) * np.exp(-t[:len(t) - k] / 0.01)
    return norm(x + x2)


def bleep(freq, dur=0.07):
    """Bip de borne électronique : onde carrée adoucie."""
    t = tt(dur + 0.05)
    x = signal.square(2 * np.pi * freq * t) * 0.6 + np.sin(2 * np.pi * freq * 2 * t) * 0.3
    x = filt(x, 'lowpass', 6000, 2)
    env = np.minimum(t / 0.003, 1) * np.exp(-t / (dur * 0.55))
    return x * env


def machine_hit(zone, n0):
    """Son « touché » de la cible selon la case : simple, double, triple, bulls."""
    out = np.zeros(int(0.8 * SR))

    def put(x, t, g=1.0):
        a = int(t * SR)
        b = min(len(out), a + len(x))
        out[a:b] += x[:b - a] * g

    if zone == 'T':
        for i, k in enumerate((0, 7, 12)):
            put(bleep(note(n0 + k), 0.05), i * 0.042, 0.8)
        put(glock(note(n0 + 24), 0.6), 0.13, 0.9)
    elif zone == 'D':
        put(bleep(note(n0), 0.06), 0.0, 0.8)
        put(bleep(note(n0 + 12), 0.06), 0.06, 0.8)
        put(glock(note(n0 + 19), 0.5), 0.12, 0.6)
    elif zone in ('DB', 'SB'):
        t = tt(0.32)
        fr = note(n0 - 12) * 2 ** (2 * np.clip(t / 0.18, 0, 1))
        bw = signal.square(2 * np.pi * np.cumsum(fr) / SR) * 0.5 + np.sin(2 * np.pi * np.cumsum(fr) / SR) * 0.5
        put(filt(bw, 'lowpass', 5000, 2) * np.minimum(t / 0.004, 1) * np.exp(-t / 0.12), 0.0, 0.8)
        if zone == 'DB':
            put(bell(note(n0 + 24), 0.9), 0.08, 0.7)
    else:
        put(bleep(note(n0), 0.07), 0.0, 0.8)
    return out


def shimmer(dur=0.7, seed=91):
    """Éclat qui balaie le titre : souffle aigu qui monte + harmoniques de cloche."""
    x = noise(int(dur * SR), seed)
    fr, ti, Z = signal.stft(x, SR, nperseg=512)
    c = np.geomspace(5000, 12000, len(ti))
    mask = np.exp(-0.5 * ((np.log2(np.maximum(fr, 1))[:, None] - np.log2(c)[None, :]) / 0.25) ** 2)
    _, y = signal.istft(Z * mask, SR, nperseg=512)
    y = np.resize(y, len(x))
    t = tt(dur)
    y = norm(y) * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    for k, (fq, g) in enumerate(((4186, 0.25), (5274, 0.2), (6272, 0.15))):
        y += g * np.sin(2 * np.pi * fq * t) * np.exp(-np.maximum(t - 0.1 * k, 0) / 0.25) * (t >= 0.1 * k)
    return norm(y)


def slide_down(dur=0.7):
    """Sifflet qui descend (le titre HALF-IT qui tombe)."""
    t = tt(dur)
    fr = 1400 * 2 ** (-2.2 * t / dur)
    x = np.sin(2 * np.pi * np.cumsum(fr) / SR) * (1 + 0.15 * np.sin(2 * np.pi * 6 * t))
    return x * np.minimum(t / 0.02, 1) * np.exp(-t / (dur * 0.8))


def power_up(dur):
    """Mise sous tension de la cible : bourdon électrique qui monte + scintillement."""
    t = tt(dur)
    fr = 55 * 2 ** (2.5 * (t / dur) ** 1.4)
    hum = signal.sawtooth(2 * np.pi * np.cumsum(fr) / SR) * 0.5 + np.sin(2 * np.pi * np.cumsum(fr * 2) / SR) * 0.4
    hum = filt(hum, 'lowpass', 2500, 2) * (t / dur) ** 1.2
    sparkle = filt(noise(len(t), 93), 'highpass', 6000) * (np.random.default_rng(94).random(len(t)) > 0.9985)
    return norm(hum) + 0.3 * norm(filt(sparkle, 'lowpass', 12000, 2))


# =============================================================================== traitements
def reverb(st, seconds=2.2, wet=0.25, seed=9, pre=0.018):
    """Salle de casino : réflexions précoces + queue diffuse plus sombre que le début."""
    t = tt(seconds)
    out = st.copy()
    for ch in range(2):
        n = noise(len(t), seed + ch)
        tail = filt(n, 'highpass', 2500) * np.exp(-t / (seconds / 9)) + filt(n, 'lowpass', 2500) * np.exp(-t / (seconds / 5.5))
        ir = np.zeros(len(t))
        p = int(pre * SR)
        ir[p:] = tail[: len(t) - p]
        rng = np.random.default_rng(seed + 10 + ch)
        for _ in range(8):
            ir[int(rng.uniform(0.005, 0.06) * SR)] += rng.uniform(0.3, 0.8) * rng.choice([-1, 1])
        ir /= np.sqrt(np.sum(ir ** 2))
        out[:, ch] += wet * signal.fftconvolve(st[:, ch], ir)[: len(st)]
    return out


def compress(x, thr=0.25, ratio=4.0, att=0.004, rel=0.12):
    """Compresseur simple (suiveur d'enveloppe), mono ou stéréo."""
    m = np.max(np.abs(x), axis=1) if x.ndim == 2 else np.abs(x)
    a_att, a_rel = np.exp(-1 / (att * SR)), np.exp(-1 / (rel * SR))
    env = signal.lfilter([1 - a_rel], [1, -a_rel], m)
    env = np.maximum(env, signal.lfilter([1 - a_att], [1, -a_att], m) * 0.5)
    over = np.maximum(env / thr, 1.0)
    g = over ** (1 / ratio - 1)
    return x * (g[:, None] if x.ndim == 2 else g)


def announcer(path, pitch=0.97, echo=True):
    """Voix d'annonceur de casino : présence, compression, écho de salle, grande réverbération."""
    sr, x = wavfile.read(path)
    x = x.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if np.issubdtype(np.asarray(x).dtype, np.integer) or np.max(np.abs(x)) > 2:
        x /= 32768.0
    a = np.abs(x)
    idx = np.where(a > 0.02 * a.max())[0]
    x = x[max(0, idx[0] - int(0.005 * sr)): idx[-1] + int(0.04 * sr)]
    y = signal.resample(x, int(len(x) * SR / sr / pitch))
    y = filt(y, 'highpass', 75, 2)
    y = y + 0.45 * filt(y, 'bandpass', [100, 240], 2) + 0.55 * filt(y, 'bandpass', [2000, 5000], 2)
    air = filt(np.tanh(3 * filt(y, 'highpass', 3000, 2)), 'highpass', 6500, 2)
    y = norm(y + 0.12 * norm(air))
    y = norm(compress(y, thr=0.18, ratio=5.0, att=0.003, rel=0.1))
    y = np.tanh(1.4 * y) / np.tanh(1.4)
    st = np.zeros((len(y) + int(1.0 * SR), 2))
    st[:len(y)] += y[:, None]
    hz = int(0.011 * SR)                                        # léger élargissement stéréo
    st[hz:hz + len(y), 1] += 0.12 * y
    st[:len(y), 0] += 0.12 * y
    if echo:                                                    # écho de salle aller-retour
        for k, (d, g) in enumerate(((0.21, 0.26), (0.42, 0.15), (0.63, 0.08))):
            s = int(d * SR)
            e = filt(y, 'lowpass', 3500 - 700 * k, 2) * g
            ch = k % 2
            st[s:s + len(e), ch] += e[: len(st) - s]
            st[s:s + len(e), 1 - ch] += 0.35 * e[: len(st) - s]
    return reverb(st, 2.4, 0.22, seed=33)


def duck(music, voice, depth=0.5):
    """La musique s'efface un peu quand l'annonceur parle."""
    env = signal.lfilter([0.003], [1, -0.997], np.max(np.abs(voice), axis=1))
    env = env / (env.max() + 1e-9)
    return music * (1 - depth * np.clip(env * 1.6, 0, 1))[:, None]


def master(x, fade_from=None):
    if fade_from is not None:
        n0 = int(fade_from * SR)
        if n0 < len(x):
            x[n0:] *= np.linspace(1, 0, len(x) - n0)[:, None] ** 1.5
    x = norm(x)
    x = compress(x, thr=0.35, ratio=3.0, att=0.002, rel=0.15)
    x = np.tanh(1.3 * norm(x)) / np.tanh(1.3)
    x = norm(x, 0.89)
    # même volume perçu pour tous les sons : RMS de la partie active ramené à -15 dBFS au plus
    active = np.abs(x).max(axis=1) > 0.02
    rms = np.sqrt(np.mean(x[active] ** 2)) if active.any() else 0
    target = 10 ** (-15 / 20)
    return x * min(1.0, target / rms) if rms > 0 else x


# =============================================================================== moments
# racine (MIDI), niveau : 3 = gros award (cloches, pièces, applaudissements), 2 = moyen, 1 = petit
AWARDS = {
    'ton80': (60, 3, True), 'hat_trick': (62, 3, False), 'three_black': (57, 3, False), 'white_horse': (64, 3, False),
    'marks9': (65, 3, False), 'jackpot': (60, 3, True), 'perfect': (62, 3, False),
    'high_ton': (64, 2, False), 'three_bed': (62, 2, False), 'marks8': (64, 2, False), 'marks7': (62, 2, False),
    'shanghai': (62, 2, True), 'checkout': (64, 2, True), 'killer': (57, 2, False),
    'low_ton': (60, 1, False), 'marks6': (60, 1, False), 'marks5': (59, 1, False),
    'half': (58, 0, False), '': (60, 2, False),
}


def win_jingle(root, start, bus, count=12, rate=15.0, gain=0.5):
    """Ritournelle de machine à sous : arpège montant très rapide, cloche finale."""
    steps = [0, 4, 7, 12, 16, 19, 24, 28, 31, 36]
    for i in range(count):
        n = root + 12 + steps[i % len(steps)] + 12 * (i // len(steps))
        g = glock(note(n), 0.5)
        bus.add(g, start + i / rate, gain * (0.7 + 0.3 * i / count), pan=-0.6 + 1.2 * i / max(1, count - 1))
    bus.add(bell(note(root + 36), 2.0), start + count / rate, gain * 0.9, pan=0.1)


def stab(root, bus, t, gain=0.6, weight=1.0):
    """Coup d'orchestre : accord de cuivres + timbale + cymbale + sub."""
    chord = [root - 12, root, root + 4, root + 7, root + 12]
    bus.add(brass_chord(chord, 0.45, attack=0.008, bright=1.2), t, gain, pan=-0.1)
    bus.add(timpani(note(root - 24)), t, 0.55 * weight)
    bus.add(cymbal(2.2, seed=root), t, 0.32 * weight, pan=0.25)
    bus.add(impact(seed=root, weight=weight), t, 0.65 * weight)


# zones touchées par les fléchettes de chaque award (comme dans la vidéo)
DARTS = {
    'ton80': 'T T T', 'hat_trick': 'SB DB SB', 'three_black': 'DB DB DB', 'three_bed': 'T T T',
    'white_horse': 'T T T', 'high_ton': 'T T T', 'low_ton': 'T SO SI', 'marks9': 'T T T', 'marks8': 'T T D',
    'marks7': 'T T SO', 'marks6': 'T D SO', 'marks5': 'T D OUT', 'shanghai': 'SO D T', 'jackpot': 'DB T SB',
    'checkout': 'D', 'killer': 'D', 'perfect': 'DB DB SB', 'half': 'OUT OUT OUT', '': 'T SB T',
}
TITLE = 48


def throws(key, m, root):
    """Les fléchettes : souffle du vol, « tchac » à l'impact, puis le bip de la case (de plus en plus aigu)."""
    zones = DARTS.get(key, DARTS['']).split()
    impacts = (22,) if len(zones) == 1 else (9, 19, 29)
    for i, (z, imp) in enumerate(zip(zones, impacts)):
        fl = 12 if len(zones) == 1 else 7
        pan = np.linspace(0.6, 0.0, int((fl / FPS + 0.04) * SR))
        m.add(whoosh(fl / FPS + 0.04, seed=86 + i, f0=1500, f1=5200, width=0.5), f(imp - fl), 0.22, pan=pan)
        if z == 'OUT':
            m.add(bounce_clack(seed=4 + i), f(imp), 0.55, pan=0.1 * (i - 1))
            m.add(bleep(note(48 - 2 * i), 0.18), f(imp) + 0.05, 0.25)
        else:
            m.add(dart_thock(seed=1 + i), f(imp), 0.85, pan=0.1 * (i - 1))
            m.add(machine_hit(z, root + 12 + (0, 4, 7)[i]), f(imp) + 0.015, 0.42, pan=0.15 * (i - 1))


def led_wave(m, start, end, root, gain=0.16):
    """La vague de lumière sur la cible : glissando de petits bips qui monte."""
    n = 14
    for i in range(n):
        m.add(bleep(note(root + 12 + int(24 * i / n)), 0.035), start + (end - start) * i / n, gain * (0.6 + 0.4 * i / n),
              pan=-0.7 + 1.4 * i / n)


def award_sound(key, voice=None):
    root, tier, money = AWARDS.get(key, AWARDS[''])
    m = Bus(3.4)
    hit = f(TITLE)
    throws(key, m, root)
    build = f(31)
    m.add(riser(hit - build, seed=71), build, 0.3 + 0.08 * tier)
    if tier >= 2:
        m.add(snare_roll(hit - f(34), seed=52), f(34), 0.28)
    if key == 'half':
        m.add(impact(seed=3, weight=0.6), hit, 0.55)
        m.add(sad_trombone(), hit + 0.4, 0.5)
        m.add(slide_down(0.7), f(76), 0.22)
    else:
        led_wave(m, f(36), f(46), root)
        stab(root, m, hit, gain=0.55, weight=0.75 + 0.15 * tier)
        win_jingle(root, hit + 0.06, m, count=8 + 2 * tier, gain=0.32 + 0.05 * tier)
        if tier >= 2:
            m.add(alarm_bell(0.9 + 0.4 * tier), hit + 0.1, 0.12 + 0.05 * tier, pan=0.35)
        if tier >= 3:
            m.add2(applause(1.8, density=55), hit + 0.25, 0.22)
        if money:
            m.add2(coin_rain(1.6, rate=45 + 15 * tier, seed=root), hit + 0.2, 0.35)
        m.add(shimmer(0.7), f(52), 0.12, pan=np.linspace(-0.6, 0.6, int(0.7 * SR)))
    m.x = reverb(m.x, 2.0, 0.2)
    if voice is not None:
        v = Bus(len(m.x) / SR)
        v.add2(voice, hit + 0.07)
        m.x = duck(m.x, v.x, 0.45) + v.x * 1.05
    return master(m.x, fade_from=3.1)


def game_start_sound(voice=None):
    m = Bus(2.75)
    hit = f(34)
    m.add(power_up(f(30) - f(4)), f(4), 0.3)
    led_wave(m, f(6), f(30), 60, gain=0.14)
    m.add(riser(hit - f(18), seed=72), f(18), 0.4)
    m.add(snare_roll(hit - f(22), seed=53), f(22), 0.28)
    stab(60, m, hit, gain=0.55, weight=1.0)
    for i, n in enumerate((60, 64, 67, 72, 76, 79, 84, 88)):      # montée « crédits », comme une mise
        m.add(glock(note(n + 12), 0.4), hit + 0.1 + i * 0.05, 0.24, pan=-0.6 + i * 0.17)
    m.add(shimmer(0.7, seed=92), f(38), 0.12, pan=np.linspace(-0.6, 0.6, int(0.7 * SR)))
    m.x = reverb(m.x, 2.0, 0.2)
    if voice is not None:
        v = Bus(len(m.x) / SR)
        v.add2(voice, hit + 0.06)
        m.x = duck(m.x, v.x, 0.45) + v.x * 1.05
    return master(m.x, fade_from=2.45)


def win_sound(voice=None):
    m = Bus(4.25)
    hit = f(12)
    m.add(riser(hit, seed=73), 0.0, 0.5)
    m.add(snare_roll(hit, seed=54), 0.0, 0.4)
    m.add(whoosh(0.55, seed=87, f0=500, f1=3000, width=0.5), f(6), 0.25)          # le trophée qui monte
    stab(60, m, hit, gain=0.55, weight=1.2)
    m.add(alarm_bell(3.0, rate=20), hit + 0.15, 0.17, pan=0.4)
    m.add2(coin_rain(2.9, rate=70, seed=9), hit + 0.2, 0.36)
    m.add2(applause(3.4, density=70, seed=62), hit + 0.2, 0.26)
    # fanfare « ta-ta-ta-taaa » après l'annonce
    t0 = 1.6
    for i, (n, dt, d) in enumerate(((67, 0.0, 0.11), (67, 0.14, 0.11), (67, 0.28, 0.11), (72, 0.42, 1.5))):
        chord = [n - 12, n, n + 4, n + 7] if d > 1 else [n - 12, n]
        m.add(brass_chord(chord, d, attack=0.01, bright=1.1, vib=1.0 if d > 1 else 0.0), t0 + dt, 0.5, pan=-0.05)
        m.add(timpani(note(n - 24 if d < 1 else 48)), t0 + dt, 0.35)
    m.add(cymbal(2.4, seed=77), t0 + 0.42, 0.3, pan=-0.2)
    win_jingle(72, t0 + 0.45, m, count=12, gain=0.3)
    for fr in (18, 66):
        m.add(shimmer(0.7, seed=90 + fr), f(fr), 0.1, pan=np.linspace(-0.6, 0.6, int(0.7 * SR)))
    m.x = reverb(m.x, 2.4, 0.22)
    if voice is not None:
        v = Bus(len(m.x) / SR)
        v.add2(voice, hit + 0.08)
        m.x = duck(m.x, v.x, 0.5) + v.x * 1.05
    return master(m.x, fade_from=3.7)


def next_sound():
    """Changement de joueur : à chaque tour, donc court et discret (deux passages + petit carillon)."""
    m = Bus(1.3)
    d1, d2 = f(21) - f(2), f(24) - f(5)
    m.add(whoosh(d1, seed=84, f0=800, f1=4200, width=0.4), f(2), 0.35, pan=np.linspace(-0.95, 0.95, int(d1 * SR)))
    m.add(whoosh(d2, seed=85, f0=4200, f1=800, width=0.4), f(5), 0.3, pan=np.linspace(0.95, -0.95, int(d2 * SR)))
    m.add(glock(note(88), 0.6), f(12), 0.35, pan=-0.2)
    m.add(glock(note(93), 0.8), f(12) + 0.075, 0.35, pan=0.2)
    m.x = reverb(m.x, 1.4, 0.18)
    return master(m.x, fade_from=1.05) * 0.6                 # revient à chaque tour : plus discret


# =============================================================================== sortie
def write_mp3(st, path):
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
        wavfile.write(tmp.name, SR, (np.clip(st, -1, 1) * 32767).astype(np.int16))
    try:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp.name, '-c:a', 'libmp3lame', '-b:a', '192k', path],
                       check=True)
    finally:
        os.unlink(tmp.name)


def main():
    args = sys.argv[1:]
    only = None
    if '--seulement' in args:
        i = args.index('--seulement')
        only = set(args[i + 1].split(','))
        args = args[:i] + args[i + 2:]
    if len(args) < 2:
        sys.exit(__doc__)
    voices_dir, out = args
    os.makedirs(out, exist_ok=True)

    def voice(name):
        p = os.path.join(voices_dir, name + '.wav')
        return announcer(p) if os.path.exists(p) else None

    jobs = {('award_' + k if k else 'award'): (lambda k=k: award_sound(k, voice('award_' + k) if k else None))
            for k in AWARDS}
    jobs['game_start'] = lambda: game_start_sound(voice('game_start'))
    jobs['win'] = lambda: win_sound(voice('win'))
    jobs['next'] = next_sound
    for name, make in jobs.items():
        if only and name not in only:
            continue
        path = os.path.join(out, name + '.mp3')
        write_mp3(make(), path)
        print(name, os.path.getsize(path) // 1024, 'Ko')


if __name__ == '__main__':
    main()
