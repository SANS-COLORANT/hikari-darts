"""Annonces de la borne avec Kokoro (voix neuronales libres, hors ligne, modèle Apache 2.0).

Installation (une fois) dans le dossier de travail :
    py -3.12 -m venv kokoro-env
    kokoro-env\\Scripts\\python -m pip install kokoro-onnx soundfile
    + kokoro-v1.0.fp16.onnx et voices-v1.0.bin dans kokoro\\
      (https://github.com/thewh1teagle/kokoro-onnx/releases, model-files-v1.0)

    kokoro-env\\Scripts\\python voix_kokoro.py --voix am_michael --sortie voix_am_michael [--cles award_ton80,win]
    --voix accepte un mélange : "am_michael:0.6,am_fenrir:0.4"
"""
import argparse
import os

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__))

# style annonceur de fléchettes / casino
LINES = {
    'award_ton80': 'One hundred and eighty!',
    'award_hat_trick': 'Hat trick!',
    'award_high_ton': 'High ton!',
    'award_low_ton': 'Low ton!',
    'award_three_bed': 'Three in a bed!',
    'award_three_black': 'Three in the black!',
    'award_white_horse': 'White horse!',
    'award_marks9': 'Nine marks!',
    'award_marks8': 'Eight marks!',
    'award_marks7': 'Seven marks!',
    'award_marks6': 'Six marks!',
    'award_marks5': 'Five marks!',
    'award_shanghai': 'Shanghai!',
    'award_jackpot': 'Jackpot!',
    'award_checkout': 'Check out!',
    'award_killer': 'Killer!',
    'award_perfect': 'Perfect!',
    'award_half': 'Half it!',
    'game_start': 'Game on!',
    'win': 'We have a winner!',
}


def voice_style(k, spec):
    """« am_michael » ou mélange « am_michael:0.6,am_fenrir:0.4 »."""
    if ':' not in spec:
        return spec
    total, mix = 0.0, None
    for part in spec.split(','):
        name, w = part.split(':')
        st = k.get_voice_style(name.strip()) * float(w)
        mix = st if mix is None else mix + st
        total += float(w)
    return mix / total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--voix', default='am_michael')
    ap.add_argument('--sortie', default=None)
    ap.add_argument('--cles', default='')
    ap.add_argument('--vitesse', type=float, default=0.92)
    a = ap.parse_args()
    k = Kokoro(os.path.join(HERE, 'kokoro', 'kokoro-v1.0.fp16.onnx'), os.path.join(HERE, 'kokoro', 'voices-v1.0.bin'))
    out = a.sortie or os.path.join(HERE, 'voix_' + a.voix.replace(':', '').replace(',', '+'))
    os.makedirs(out, exist_ok=True)
    keys = [c for c in a.cles.split(',') if c] or list(LINES)
    style = voice_style(k, a.voix)
    for key in keys:
        samples, sr = k.create(LINES[key], voice=style, speed=a.vitesse, lang='en-us')
        sf.write(os.path.join(out, key + '.wav'), np.asarray(samples, dtype=np.float32), sr)
        print(key, round(len(samples) / sr, 2), 's')


if __name__ == '__main__':
    main()
