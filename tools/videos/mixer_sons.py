"""Mixe le son d'une démo filmée par filmer_partie.py : chaque son du journal (sons.json) est posé à son
instant, puis l'image et le son sont assemblés en MP4.

    python3 tools/videos/mixer_sons.py /tmp/partie web demo.mp4
"""
import json
import os
import subprocess
import sys

import numpy as np

SR = 44100


def decode(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)


def main(folder, web, out):
    d = json.load(open(os.path.join(folder, 'sons.json')))
    dur = d['frames'] / d['fps']
    mix = np.zeros((int((dur + 3) * SR), 2), dtype=np.float32)
    cache = {}
    for s in d['sounds']:
        rel = s['url'].split('/static/', 1)[-1]
        path = os.path.join(web, rel)
        if path not in cache:
            cache[path] = decode(path)
        x = cache[path]
        a = max(0, int(s['t'] * SR))
        b = min(len(mix), a + len(x))
        mix[a:b] += x[: b - a]
    mix = mix[: int(dur * SR)]
    peak = np.max(np.abs(mix))
    mix = np.tanh(1.2 * mix / max(peak, 1e-6) * 1.05) / np.tanh(1.2) * 0.92      # limiteur doux
    wav = os.path.join(folder, 'son.f32')
    mix.astype(np.float32).tofile(wav)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(d['fps']), '-i', os.path.join(folder, '%04d.jpg'),
                    '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', wav,
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], check=True)
    print(out, round(dur, 1), 's,', len(d['sounds']), 'sons')


if __name__ == '__main__':
    main(*sys.argv[1:4])
