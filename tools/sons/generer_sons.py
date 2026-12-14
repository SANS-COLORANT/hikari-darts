"""Sons des animations de HIKARI DARTS : effets calés sur les vidéos + voix d'annonceur.

    python3 tools/sons/generer_sons.py DOSSIER_VOIX web/sounds

DOSSIER_VOIX : un WAV par annonce (award_ton80.wav, game_start.wav, win.wav…), voir voix_windows.ps1.
Sans voix pour une animation, le son est fait des seuls effets.

Les effets sont synthétisés (aucun échantillon extérieur) et placés sur la chronologie des vidéos de
tools/blender/hikari_animations.py (30 images/s, l'image 1 = 0 s) :
  awards      choc à l'image 8 (0,23 s), ondes 8 et 11, étincelles 8-13, grésillements 30 et 47
  game_start  choc image 8, barres 14-34 (gauche -> droite) et 16-36 (droite -> gauche)
  win         choc image 9, confettis, grésillements 40 et 76
  next        barres 1-20 (gauche -> droite) et 3-22 (droite -> gauche), éclair 8-30
La borne déclenche le son à la première image de la vidéo : ils restent synchrones.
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
    """Image de la vidéo -> seconde."""
    return (frame - 1) / FPS


def note(n):
    """Numéro MIDI -> Hz."""
    return 440.0 * 2 ** ((n - 69) / 12)


class Track:
    """Piste stéréo où l'on dépose des sons à un instant donné, avec un panoramique."""

    def __init__(self, dur):
        self.x = np.zeros((int(dur * SR), 2), np.float64)

    def add(self, mono, t, gain=1.0, pan=0.0):
        a = int(t * SR)
        if a >= len(self.x):
            return
        b = min(len(self.x), a + len(mono))
        seg = mono[:b - a] * gain
        if np.ndim(pan) == 0:
            pan = np.full(len(seg), pan)
        else:
            pan = pan[:b - a]
        th = (pan + 1) * np.pi / 4                                # panoramique à puissance constante
        self.x[a:b, 0] += seg * np.cos(th)
        self.x[a:b, 1] += seg * np.sin(th)

    def add_stereo(self, st, t, gain=1.0):
        a = int(t * SR)
        b = min(len(self.x), a + len(st))
        if b > a:
            self.x[a:b] += st[:b - a] * gain


def tt(dur):
    return np.arange(int(dur * SR)) / SR


def noise(n, seed):
    return np.random.default_rng(seed).standard_normal(n)


def sos(kind, fc, order=4):
    return signal.butter(order, fc, btype=kind, fs=SR, output='sos')


def filt(x, kind, fc, order=4):
    return signal.sosfilt(sos(kind, fc, order), x)


def swept_band(x, centers, width=0.6):
    """Bande de fréquences qui se déplace dans le temps (souffle, montée) : masque sur la STFT."""
    fr, ti, Z = signal.stft(x, SR, nperseg=1024)
    c = np.interp(ti, np.linspace(0, ti[-1] if len(ti) > 1 else 1, len(centers)), centers)
    lf = np.log2(np.maximum(fr, 1.0))[:, None]
    mask = np.exp(-0.5 * ((lf - np.log2(c)[None, :]) / width) ** 2)
    _, y = signal.istft(Z * mask, SR, nperseg=1024)
    return y[:len(x)] if len(y) >= len(x) else np.pad(y, (0, len(x) - len(y)))


def norm(x, peak=1.0):
    m = np.max(np.abs(x))
    return x * (peak / m) if m > 0 else x


# ------------------------------------------------------------------------------------- briques
def riser(dur, seed=1, f0=300, f1=5000):
    """Montée avant le choc : souffle qui monte + glissando, crescendo."""
    t = tt(dur)
    k = (t / dur) ** 2
    n = swept_band(noise(len(t), seed), np.geomspace(f0, f1, 16), 0.5)
    ph = 2 * np.pi * np.cumsum(np.geomspace(f0 / 2, f1 / 6, len(t))) / SR
    tone = np.sin(ph) + 0.4 * np.sin(2 * ph)
    return norm(n) * k * 0.8 + tone * k * 0.25


def impact(seed=2, weight=1.0):
    """Choc : grave qui plonge, claquement, corps et un peu de saturation."""
    t = tt(1.2)
    freq = 38 + 62 * np.exp(-t / 0.09)
    sub = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / (0.32 * weight))
    n = noise(len(t), seed)
    click = filt(n, 'highpass', 2500) * np.exp(-t / 0.006)
    body = filt(n, 'lowpass', 1400) * np.exp(-t / 0.07)
    crack = filt(n, 'bandpass', [1800, 6500], 2) * np.exp(-t / 0.035)
    x = 1.1 * sub + 0.9 * norm(click) + 0.7 * norm(body) + 0.5 * norm(crack)
    return np.tanh(1.6 * x) / np.tanh(1.6)


def saw_stack(freqs, dur, attack=0.004, decay=0.9, bright=1.0, detune=0.006, seed=3):
    """Accord de dents de scie (synthèse additive), brillant au début puis plus doux."""
    t = tt(dur)
    rng = np.random.default_rng(seed)
    out = np.zeros(len(t))
    for fr in freqs:
        for d in (-detune, 0.0, detune):
            f0 = fr * (1 + d)
            ph0 = rng.uniform(0, 2 * np.pi)
            for h in range(1, 14):
                if f0 * h > 12000:
                    break
                amp = (1.0 / h) * np.exp(-t * (1.0 + h * 0.9 / bright) / decay)
                out += amp * np.sin(2 * np.pi * f0 * h * t + ph0 * h)
    env = np.minimum(1.0, t / attack)
    return norm(out * env)


def chord(root, minor=False):
    third = 3 if minor else 4
    return [note(root), note(root + third), note(root + 7), note(root + 12)]


def sparkles(dur, root, count=26, seed=4, lo=72, hi=96, gain=1.0):
    """Scintillements : petites cloches aiguës au hasard, notes de la gamme pentatonique."""
    rng = np.random.default_rng(seed)
    pent = [0, 2, 4, 7, 9]
    notes = [n for n in range(lo, hi) if (n - root) % 12 in pent]
    tr = Track(dur)
    for i in range(count):
        t0 = rng.uniform(0, dur * 0.8) * (i / count) ** 0.4 * 1.2
        fr = note(rng.choice(notes))
        t = tt(rng.uniform(0.08, 0.28))
        bell = (np.sin(2 * np.pi * fr * t) + 0.35 * np.sin(2 * np.pi * fr * 2.76 * t)) * np.exp(-t / 0.06)
        tr.add(bell, min(t0, dur - 0.05), gain * rng.uniform(0.25, 0.6), pan=rng.uniform(-0.8, 0.8))
    return tr.x


def whoosh(dur, seed=5, f0=3500, f1=500, width=0.45):
    """Souffle d'onde de choc ou de passage : bande de bruit qui descend."""
    t = tt(dur)
    n = swept_band(noise(len(t), seed), np.geomspace(f0, f1, 12), width)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    return norm(n) * env


def zap(seed=6):
    """Grésillement électrique du néon qui clignote."""
    t = tt(0.09)
    n = noise(len(t), seed)
    buzz = np.sign(np.sin(2 * np.pi * 120 * t)) * 0.5 + filt(n, 'bandpass', [900, 5000], 2) * 3
    return norm(buzz * np.exp(-t / 0.03) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 37 * t))))


def hum(dur):
    """Ronronnement discret d'enseigne néon."""
    t = tt(dur)
    x = sum(np.sin(2 * np.pi * 100 * k * t) / k ** 1.3 for k in range(1, 8))
    env = np.minimum(1, t / 0.2) * np.minimum(1, (dur - t) / 0.4)
    return norm(x) * np.clip(env, 0, 1)


def reverb(st, seconds=1.6, wet=0.22, seed=9, bright=5000):
    """Réverbération de salle : réponse impulsionnelle synthétique (bruit décroissant), stéréo."""
    t = tt(seconds)
    out = st.copy()
    for ch in range(2):
        ir = filt(noise(len(t), seed + ch), 'lowpass', bright) * np.exp(-t / (seconds / 6.5))
        ir[: int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))
        ir = ir / np.sqrt(np.sum(ir ** 2))
        out[:, ch] += wet * signal.fftconvolve(st[:, ch], ir)[: len(st)]
    return out


# ------------------------------------------------------------------------------------- voix
def announcer(path, pitch=0.86):
    """Voix d'annonceur : plus grave, compressée, saturée, doublée, avec écho de salle."""
    sr, x = wavfile.read(path)
    x = x.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    x /= 32768.0
    a = np.abs(x)
    idx = np.where(a > 0.02 * a.max())[0]
    x = x[max(0, idx[0] - int(0.01 * sr)): idx[-1] + int(0.05 * sr)]
    y = signal.resample(x, int(len(x) * SR / sr / pitch))       # plus grave et un peu plus lent
    y = filt(y, 'highpass', 85, 2)
    y = y + 0.8 * filt(y, 'bandpass', [110, 260], 2) + 0.9 * filt(y, 'bandpass', [2200, 4800], 2)
    y = norm(y)
    env = signal.lfilter([0.02], [1, -0.98], np.abs(y))       # compresseur simple
    env = np.maximum(env, 1e-4)
    gain = np.minimum(1.0, (0.12 / env) ** 0.6)
    y = norm(y * gain)
    y = np.tanh(2.4 * y) / np.tanh(2.4)                       # grain
    dbl1 = signal.resample(y, int(len(y) * 1.012))
    dbl2 = signal.resample(y, int(len(y) * 0.989))
    d = int(0.014 * SR)
    st = np.zeros((len(y) + int(0.6 * SR), 2))
    st[:len(y), 0] += y
    st[:len(y), 1] += y
    st[d:d + len(dbl1), 0] += 0.38 * dbl1
    st[d + 40:d + 40 + len(dbl2), 1] += 0.38 * dbl2
    for k, (delay, g) in enumerate(((0.16, 0.30), (0.32, 0.16), (0.48, 0.08))):   # échos de salle
        s = int(delay * SR)
        echo = filt(y, 'lowpass', 3200 - k * 600, 2) * g
        ch = k % 2
        st[s:s + len(echo), ch] += echo[: len(st) - s]
        st[s:s + len(echo), 1 - ch] += 0.5 * echo[: len(st) - s]
    return reverb(st, 1.4, 0.18, seed=21)


# ------------------------------------------------------------------------------------- sons
# racine MIDI, mineur, ampleur (0-1)
AWARD_STYLE = {
    'ton80': (57, False, 1.0), 'hat_trick': (62, False, 0.95), 'high_ton': (64, False, 0.85),
    'low_ton': (60, False, 0.75), 'three_bed': (55, False, 0.85), 'three_black': (57, True, 0.95),
    'white_horse': (59, False, 0.95), 'marks9': (66, False, 0.95), 'marks8': (64, False, 0.85),
    'marks7': (62, False, 0.8), 'marks6': (60, False, 0.75), 'marks5': (59, False, 0.7),
    'shanghai': (62, True, 0.9), 'jackpot': (60, False, 0.95), 'checkout': (64, False, 0.9),
    'killer': (57, True, 0.85), 'perfect': (62, False, 0.95), 'half': (55, True, 0.6), '': (60, False, 0.8),
}


def award_sound(key, voice=None):
    root, minor, big = AWARD_STYLE.get(key, AWARD_STYLE[''])
    tr = Track(2.9)
    hit = f(8)
    tr.add(riser(hit, seed=11), 0.0, 0.55 * big)
    tr.add(impact(seed=12, weight=0.8 + 0.4 * big), hit, 0.95)
    if key == 'half':                                          # award « raté » : accord qui descend
        st = saw_stack(chord(root, True), 1.6, decay=0.5)
        bend = np.interp(tt(1.6), [0, 1.6], [1.0, 0.75])
        st = np.interp(np.cumsum(bend), np.arange(len(st)), st)
        tr.add(st, hit, 0.45)
    else:
        tr.add(saw_stack(chord(root, minor), 1.7, decay=0.55, bright=1.2), hit, 0.42, pan=-0.15)
        tr.add(saw_stack(chord(root + 12, minor)[:3], 1.4, decay=0.45, seed=7), hit + 0.012, 0.22, pan=0.2)
    tr.add(whoosh(1.0, seed=13), f(8), 0.30 * big, pan=-0.3)
    tr.add(whoosh(1.1, seed=14, f0=2500, f1=350), f(11), 0.24 * big, pan=0.3)
    tr.add_stereo(sparkles(1.6, root, count=int(18 + 22 * big), seed=15), f(9), 0.55 * big)
    if key in ('jackpot', 'ton80', 'perfect'):                 # pluie de pièces / arpège montant
        for i, n in enumerate((0, 4, 7, 12, 16, 19, 24)):
            t = tt(0.25)
            tone = (np.sin(2 * np.pi * note(root + 24 + n) * t) * np.exp(-t / 0.08))
            tr.add(tone, f(12) + i * 0.055, 0.22, pan=-0.6 + i * 0.2)
    tr.add(hum(1.9), f(16), 0.05)
    for fr in (30, 47):
        tr.add(zap(seed=fr), f(fr), 0.16)
    if voice is not None:
        tr.add_stereo(voice, hit + 0.12, 0.95)
    return finish(tr.x, fade_from=2.55)


def game_start_sound(voice=None):
    tr = Track(2.5)
    hit = f(8)
    tr.add(riser(hit, seed=31), 0.0, 0.5)
    tr.add(impact(seed=32), hit, 0.9)
    tr.add(saw_stack(chord(60), 1.4, decay=0.5), hit, 0.36)
    for i, n in enumerate((0, 2, 4, 7, 9, 12, 14, 16, 19, 24)):  # montée « power-up »
        t = tt(0.22)
        tone = saw_stack([note(72 + n)], 0.22, decay=0.12, seed=40 + i)
        tr.add(tone, hit + 0.05 + i * 0.045, 0.16, pan=-0.7 + i * 0.15)
    pan_lr = np.linspace(-0.9, 0.9, int(0.7 * SR))
    tr.add(whoosh(0.7, seed=33, f0=900, f1=4200), f(14), 0.34, pan=pan_lr)
    tr.add(whoosh(0.7, seed=34, f0=4200, f1=900), f(16), 0.30, pan=-pan_lr)
    tr.add(whoosh(1.0, seed=35), f(8), 0.25)
    tr.add_stereo(sparkles(1.2, 60, count=24, seed=36), f(9), 0.5)
    if voice is not None:
        tr.add_stereo(voice, hit + 0.1, 0.95)
    return finish(tr.x, fade_from=2.2)


def win_sound(voice=None):
    tr = Track(4.2)
    hit = f(9)
    tr.add(riser(hit, seed=51), 0.0, 0.5)
    tr.add(impact(seed=52, weight=1.3), hit, 1.0)
    # petite fanfare : do, fa, sol puis do aigu tenu, avec timbales
    prog = [(60, 0.0, 0.22), (65, 0.24, 0.22), (67, 0.48, 0.22), (72, 0.72, 2.2)]
    for i, (root, t0, d) in enumerate(prog):
        st = saw_stack(chord(root), d + 0.3, attack=0.02, decay=0.9 if d > 1 else 0.35, bright=0.9, seed=60 + i)
        if d > 1:                                              # vibrato sur la note tenue
            t = tt(d + 0.3)
            st *= 1 + 0.06 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / 0.4)
        tr.add(st, hit + 0.55 + t0, 0.34, pan=-0.1 + 0.07 * i)
        tr.add(impact(seed=70 + i, weight=0.5), hit + 0.55 + t0, 0.35)
    tr.add(whoosh(1.2, seed=53), hit, 0.3)
    tr.add_stereo(sparkles(3.0, 60, count=60, seed=54), f(14), 0.5)
    for fr in (40, 76):
        tr.add(zap(seed=fr), f(fr), 0.12)
    if voice is not None:
        tr.add_stereo(voice, hit + 0.1, 1.0)
    return finish(tr.x, fade_from=3.8)


def next_sound():
    """Changement de joueur : revient à chaque tour, donc court et discret."""
    tr = Track(1.3)
    pan_lr = np.linspace(-0.95, 0.95, int(0.65 * SR))
    tr.add(whoosh(0.65, seed=81, f0=700, f1=3800, width=0.4), f(1), 0.45, pan=pan_lr)
    tr.add(whoosh(0.65, seed=82, f0=3800, f1=700, width=0.4), f(3), 0.38, pan=-pan_lr)
    t = tt(0.5)
    ping = (np.sin(2 * np.pi * note(84) * t) + 0.3 * np.sin(2 * np.pi * note(91) * t)) * np.exp(-t / 0.12)
    tr.add(ping, f(10), 0.22)
    tr.add(saw_stack([note(67), note(74)], 0.4, decay=0.18, seed=83), f(9), 0.12)
    return finish(tr.x, fade_from=1.1, wet=0.12)


def finish(x, fade_from=None, wet=0.18):
    x = reverb(x, 1.6, wet, seed=99)
    if fade_from is not None:
        n0 = int(fade_from * SR)
        if n0 < len(x):
            x[n0:] *= np.linspace(1, 0, len(x) - n0)[:, None]
    x = np.tanh(1.2 * norm(x, 1.0)) / np.tanh(1.2)            # limiteur doux
    return norm(x, 0.89)                                       # crête à -1 dB


def write_mp3(st, path):
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
        wavfile.write(tmp.name, SR, (np.clip(st, -1, 1) * 32767).astype(np.int16))
    try:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp.name, '-c:a', 'libmp3lame', '-b:a', '192k',
                        path], check=True)
    finally:
        os.unlink(tmp.name)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    voices_dir, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)

    def voice(name):
        p = os.path.join(voices_dir, name + '.wav')
        return announcer(p) if os.path.exists(p) else None

    jobs = {('award_' + k if k else 'award'): (lambda k=k: award_sound(k, voice('award_' + k) if k else None))
            for k in AWARD_STYLE}
    jobs['game_start'] = lambda: game_start_sound(voice('game_start'))
    jobs['win'] = lambda: win_sound(voice('win'))
    jobs['next'] = next_sound
    for name, make in jobs.items():
        path = os.path.join(out, name + '.mp3')
        write_mp3(make(), path)
        print(name, os.path.getsize(path) // 1024, 'Ko')


if __name__ == '__main__':
    main()
