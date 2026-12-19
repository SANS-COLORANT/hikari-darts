"""Voix de l'annonceur pendant le jeu : traitement « salle de casino » léger, en mono, queue courte.

    python3 tools/sons/sons_voix.py DOSSIER_WAV web/sounds

DOSSIER_WAV vient de voix_annonces.py (Kokoro). Les annonces passent souvent (60 par partie) et se
suivent : réverbération courte (0,9 s) pour qu'elles ne se marchent pas dessus, mono 64 kb/s pour l'APK.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import signal
from scipy.io import wavfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generer_sons import SR, compress, filt, noise, norm, tt  # noqa: E402

TAIL = 0.45          # secondes gardées après la fin de la voix (réverbération)


def room(y, seconds=0.9, wet=0.16, seed=7):
    """Petite salle : réflexions précoces + queue diffuse sombre, en mono."""
    t = tt(seconds)
    n = noise(len(t), seed)
    ir = filt(n, 'lowpass', 3200) * np.exp(-t / (seconds / 6))
    rng = np.random.default_rng(seed + 1)
    for _ in range(6):
        ir[int(rng.uniform(0.006, 0.045) * SR)] += rng.uniform(0.3, 0.7) * rng.choice([-1, 1])
    ir /= np.sqrt(np.sum(ir ** 2))
    return y + wet * signal.fftconvolve(y, ir)[: len(y)]


def process(src, dst, pitch=0.97):
    data, sr = read(src)
    a = np.abs(data)
    idx = np.where(a > 0.02 * a.max())[0]
    x = data[max(0, idx[0] - int(0.004 * sr)): idx[-1] + int(0.03 * sr)]
    y = signal.resample(x, int(len(x) * SR / sr / pitch))                  # un peu plus grave
    y = filt(y, 'highpass', 80, 2)
    y = y + 0.4 * filt(y, 'bandpass', [110, 250], 2) + 0.6 * filt(y, 'bandpass', [2000, 5000], 2)   # coffre + présence
    air = filt(np.tanh(3 * filt(y, 'highpass', 3000, 2)), 'highpass', 6500, 2)
    y = norm(y + 0.1 * norm(air))
    y = norm(compress(y, thr=0.18, ratio=5.0, att=0.003, rel=0.09))
    y = np.tanh(1.5 * y) / np.tanh(1.5)
    speech = len(y)
    z = np.zeros(speech + int(1.0 * SR))
    z[:speech] = y
    d = int(0.16 * SR)                                                     # un écho discret de salle
    z[d:d + speech] += 0.12 * filt(y, 'lowpass', 3000, 2)
    z = room(z)
    z = z[: speech + int(TAIL * SR)]
    f = int(0.12 * SR)
    z[-f:] *= np.linspace(1, 0, f) ** 2
    z = norm(z, 0.89)
    active = np.abs(z) > 0.02                                              # même volume perçu partout
    rms = np.sqrt(np.mean(z[active] ** 2))
    z *= min(1.0, 10 ** (-13 / 20) / rms)
    write_mp3(z, dst)
    return os.path.basename(dst), round(len(z) / SR, 2)


def read(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if np.max(np.abs(x)) > 2:
        x /= 32768.0
    return x, sr


def write_mp3(mono, path):
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
        wavfile.write(tmp.name, SR, (np.clip(mono, -1, 1) * 32767).astype(np.int16))
    try:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp.name, '-ac', '1', '-c:a', 'libmp3lame', '-b:a', '64k', path],
                       check=True)
    finally:
        os.unlink(tmp.name)


def main():
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    jobs = [(os.path.join(src, n), os.path.join(out, n[:-4] + '.mp3')) for n in sorted(os.listdir(src)) if n.endswith('.wav')]
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(process, *zip(*jobs)))
    print(len(res), 'annonces ; plus longue', max(res, key=lambda r: r[1]))


if __name__ == '__main__':
    main()
