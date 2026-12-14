"""Finition des animations rendues par Blender : halo lumineux (bloom) et encodage pour la borne.

    python3 tools/videos/finaliser.py DOSSIER_DES_RENDUS web/videos [--force]

Entrée : award_ton80.mkv, winner.mkv… (rendu Blender sans perte, fond noir).
Sortie : award_ton80.mp4… en H.264 1280×720 30 i/s, profil High 4.0, yuv420p, « faststart » :
le décodeur vidéo du Raspberry Pi 3 les lit sans effort, comme les téléphones.

Le halo est calculé à partir des zones claires de l'image (couleurs gardées), en quart et huitième de
résolution pour rester rapide, avec une traînée horizontale sur les points les plus brillants. Le noir
reste noir : la borne peut superposer la vidéo à l'écran.
"""
import argparse
import os
import subprocess
import sys

import cv2
import numpy as np

W, H = 1280, 720


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height,r_frame_rate', '-of', 'csv=p=0', path],
                         capture_output=True, text=True, check=True).stdout.strip()
    w, h, rate = out.split(',')[:3]
    return int(w), int(h), rate


# seuil de la passe lumineuse : seules les zones vraiment claires (néons, reflets, titres) font un halo
LUT_BRIGHT = np.clip((np.arange(256) - 175) * (255 / 80), 0, 255).astype(np.uint8)
STREAK_TINT = (1.0, 0.86, 0.72)                      # traînée horizontale blanc bleuté (BGR)


def bloom(frame, gain=(0.20, 0.17, 0.15), streak=0.09):
    """Halo en trois tailles + traînée horizontale « anamorphique » sur les points les plus brillants,
    ajoutés (saturation à 255) à l'image d'origine. La cible sombre ne voile pas : seules les zones
    claires passent le seuil."""
    q = cv2.LUT(cv2.resize(frame, (W // 4, H // 4), interpolation=cv2.INTER_AREA), LUT_BRIGHT)
    e = cv2.resize(q, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    g1 = cv2.GaussianBlur(q, (0, 0), 2.0)
    g2 = cv2.GaussianBlur(q, (0, 0), 6.0)
    g3 = cv2.GaussianBlur(e, (0, 0), 7.0)
    glow = cv2.addWeighted(g1, gain[0], g2, gain[1], 0)
    hot = cv2.LUT(e, LUT_BRIGHT)                                 # encore plus sélectif pour la traînée
    st = cv2.GaussianBlur(cv2.cvtColor(hot, cv2.COLOR_BGR2GRAY), (0, 0), sigmaX=14, sigmaY=0.5)
    st = cv2.merge([cv2.convertScaleAbs(st, alpha=c * streak * 3.0) for c in STREAK_TINT])
    low = cv2.add(cv2.convertScaleAbs(g3, alpha=gain[2]), st)
    glow = cv2.add(cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR),
                   cv2.resize(low, (W, H), interpolation=cv2.INTER_LINEAR))
    return cv2.add(frame, glow)


def process(src, dst):
    w, h, rate = probe(src)
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-vf', f'scale={W}:{H}:flags=lanczos',
                            '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
                            '-s', f'{W}x{H}', '-r', rate, '-i', '-',
                            '-c:v', 'libx264', '-preset', 'slow', '-crf', '26', '-profile:v', 'high',
                            '-level', '4.0', '-pix_fmt', 'yuv420p', '-g', '30', '-bf', '2',
                            '-movflags', '+faststart', '-an', dst], stdin=subprocess.PIPE)
    size = W * H * 3
    n = 0
    while True:
        buf = dec.stdout.read(size)
        if len(buf) < size:
            break
        frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        enc.stdin.write(bloom(frame).tobytes())
        n += 1
    dec.wait()
    enc.stdin.close()
    enc.wait()
    if enc.returncode != 0 or n == 0:
        raise RuntimeError(f'échec de l\'encodage de {src}')
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('src')
    ap.add_argument('dst')
    ap.add_argument('--force', action='store_true', help='refaire même si la vidéo finale est plus récente')
    a = ap.parse_args()
    os.makedirs(a.dst, exist_ok=True)
    files = sorted(f for f in os.listdir(a.src) if f.lower().endswith(('.mkv', '.mp4', '.mov')) and not f.startswith('_'))
    if not files:
        sys.exit('aucune vidéo dans ' + a.src)
    for f in files:
        src = os.path.join(a.src, f)
        dst = os.path.join(a.dst, os.path.splitext(f)[0] + '.mp4')
        if not a.force and os.path.exists(dst) and os.path.getmtime(dst) > os.path.getmtime(src):
            continue
        n = process(src, dst)
        print(f'{f} -> {os.path.basename(dst)} : {n} images, {os.path.getsize(dst) // 1024} Ko')


if __name__ == '__main__':
    main()
