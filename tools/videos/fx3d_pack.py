"""Effets 3D transparents : images PNG RGBA de Blender -> vidéo « couleur + masque » pour la tablette.

    python3 tools/videos/fx3d_pack.py DOSSIER_PNG web/fx3d/bull.mp4 [--coups 5:1.0,7:0.6] [--fond capture.jpg --apercu a.mp4]

La vidéo fait deux fois la hauteur de l'effet : en haut la couleur prémultipliée (halo compris), en bas le
masque. La tablette la joue dans un canvas WebGL (web/js/fx3d.js) : couleur + fond × (1 − masque). Le halo
est de la lumière pure (couleur sans masque) : il éclaire l'écran de jeu sans le cacher.
Halo, traînées anamorphiques et aberration chromatique aux coups sont ajoutés ici (OpenCV, en uint8).
"""
import argparse
import os
import subprocess

import cv2
import numpy as np


def parse_hits(txt):
    out = []
    for part in (txt or '').split(','):
        if part.strip():
            f, s = part.split(':')
            out.append((int(f), float(s)))
    return out


def punch(fr, hits, decay=2.2):
    return min(1.4, sum(s * np.exp(-(fr - f) / decay) for f, s in hits if fr >= f))


def bloom(premult):
    """Halo : parties très claires floutées à plusieurs échelles (calcul en quart de taille), plus une
    traînée horizontale sur les points les plus chauds."""
    h, w = premult.shape[:2]
    small = cv2.resize(premult, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    lum = small.max(axis=2)
    bright = small.copy()
    bright[lum < 205] = 0
    bright = cv2.subtract(bright, (150, 150, 150, 0))
    halo = cv2.addWeighted(cv2.GaussianBlur(bright, (0, 0), 3), 0.8, cv2.GaussianBlur(bright, (0, 0), 10), 0.6, 0)
    halo = cv2.addWeighted(halo, 1.0, cv2.GaussianBlur(bright, (0, 0), 26), 0.4, 0)
    hot = small.copy()
    hot[lum < 245] = 0
    streak = cv2.blur(hot, (61, 1))
    streak = cv2.addWeighted(streak, 0.9, cv2.blur(hot, (151, 1)), 0.6, 0)
    out = cv2.add(halo, cv2.multiply(streak, (1.0, 0.85, 0.75, 1.0)))
    return cv2.resize(out, (w, h), interpolation=cv2.INTER_LINEAR)


def chroma_shift(img, px):
    if px < 0.5:
        return img
    h, w = img.shape[:2]
    out = img.copy()
    for ch, k in ((0, -1), (2, 1)):                 # bleu vers la gauche, rouge vers la droite, depuis le centre
        sc = 1 + k * px / (w / 2)
        M = np.float32([[sc, 0, (1 - sc) * w / 2], [0, sc, (1 - sc) * h / 2]])
        out[:, :, ch] = cv2.warpAffine(img[:, :, ch], M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    return out


def process(rgba, fr, hits):
    bgr = rgba[:, :, :3]
    a = rgba[:, :, 3]
    a3 = cv2.merge([a, a, a])
    premult = cv2.multiply(bgr, a3, scale=1 / 255.0)
    p = punch(fr, hits)
    glow = bloom(cv2.merge([premult, a]))[:, :, :3]
    color = cv2.add(premult, cv2.multiply(glow, (1 + 0.6 * p,) * 3))
    if p > 0.05:
        color = chroma_shift(color, 3.5 * p)
        a = cv2.max(a, chroma_shift(a3, 3.5 * p).max(axis=2))
    return color, a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('out')
    ap.add_argument('--coups', default='')
    ap.add_argument('--fond', default='')
    ap.add_argument('--apercu', default='')
    ap.add_argument('--fps', type=int, default=30)
    a = ap.parse_args()
    hits = parse_hits(a.coups)
    files = sorted(f for f in os.listdir(a.src) if f.endswith('.png'))
    first = cv2.imread(os.path.join(a.src, files[0]), cv2.IMREAD_UNCHANGED)
    h, w = first.shape[:2]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    enc = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{w}x{h * 2}', '-r', str(a.fps), '-i', '-',
           '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', a.out]
    pk = subprocess.Popen(enc, stdin=subprocess.PIPE)
    pv = None
    bg = None
    if a.apercu and a.fond:
        bg = cv2.resize(cv2.imread(a.fond), (w, h), interpolation=cv2.INTER_AREA)
        pv = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{w}x{h}', '-r', str(a.fps),
                               '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', a.apercu],
                              stdin=subprocess.PIPE)
    for i, f in enumerate(files):
        rgba = cv2.imread(os.path.join(a.src, f), cv2.IMREAD_UNCHANGED)
        color, alpha = process(rgba, i + 1, hits)
        pk.stdin.write(np.vstack([color, cv2.merge([alpha, alpha, alpha])]).tobytes())
        if pv:                                      # aperçu : composé comme sur la tablette
            inv = cv2.merge([255 - alpha] * 3)
            pv.stdin.write(cv2.add(color, cv2.multiply(bg, inv, scale=1 / 255.0)).tobytes())
    pk.stdin.close()
    pk.wait()
    if pv:
        pv.stdin.close()
        pv.wait()
    print(a.out, len(files), 'images', f'{w}x{h}')


if __name__ == '__main__':
    main()
