"""Voix de l'annonceur pendant le jeu (Kokoro, voix « am_michael » comme les awards).

    kokoro-env\\Scripts\\python voix_annonces.py --sortie voix_annonces [--cles v_t20,v_score60]

Un WAV par annonce, puis : python3 tools/sons/sons_voix.py voix_annonces web/sounds
Noms : le nom du fichier est la clé du son (v_score140.mp3 -> « v_score140 ») ; un suffixe _1, _2…
donne des variantes tirées au hasard (v_bust_1, v_bust_2).
"""
import argparse
import os

ONES = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve',
        'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen']
TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety']


def words(n: int) -> str:
    """Nombre en anglais britannique, comme un arbitre de fléchettes : 140 -> one hundred and forty."""
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ('-' + ONES[n % 10] if n % 10 else '')
    h, r = divmod(n, 100)
    return ONES[h] + ' hundred' + (' and ' + words(r) if r else '')


def lines() -> dict:
    out = {}
    for n in range(1, 21):
        out[f'v_t{n}'] = f'Triple {words(n)}!'
        out[f'v_d{n}'] = f'Double {words(n)}!'
    out['v_bull'] = 'Bull!'
    out['v_dbull'] = 'Double bull!'
    out['v_score0'] = 'No score!'
    for n in range(1, 181):
        out[f'v_score{n}'] = words(n).capitalize() + '!'
    for n in range(2, 171):
        out[f'v_require{n}'] = f'You require {words(n)}.'
    out['v_bust_1'] = 'Bust!'
    out['v_bust_2'] = 'Busted!'
    out['v_gameshot'] = 'Game shot!'
    out['v_gameshot_match'] = 'Game shot, and the match!'
    out['v_next_1'] = 'Next player!'
    out['v_next_2'] = 'Up next!'
    out['v_next_3'] = 'Your throw!'
    for n in range(2, 21):
        out[f'v_round{n}'] = f'Round {words(n)}!'
    out['v_last_round'] = 'Last round!'
    for n in range(2, 6):
        out[f'v_leg{n}'] = f'Leg {words(n)}!'
    out['v_onfire'] = 'On fire!'
    return out


def main():
    import numpy as np
    import soundfile as sf
    from kokoro_onnx import Kokoro
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument('--voix', default='am_michael')
    ap.add_argument('--sortie', default=os.path.join(here, 'voix_annonces'))
    ap.add_argument('--cles', default='')
    ap.add_argument('--vitesse', type=float, default=0.95)
    a = ap.parse_args()
    k = Kokoro(os.path.join(here, 'kokoro', 'kokoro-v1.0.fp16.onnx'), os.path.join(here, 'kokoro', 'voices-v1.0.bin'))
    os.makedirs(a.sortie, exist_ok=True)
    table = lines()
    keys = [c for c in a.cles.split(',') if c] or list(table)
    for i, key in enumerate(keys):
        samples, sr = k.create(table[key], voice=a.voix, speed=a.vitesse, lang='en-us')
        sf.write(os.path.join(a.sortie, key + '.wav'), np.asarray(samples, dtype=np.float32), sr)
        if i % 25 == 0:
            print(i, '/', len(keys), key, flush=True)
    print('fini', len(keys), 'annonces')


if __name__ == '__main__':
    main()
