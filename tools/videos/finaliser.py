"""Finition des animations rendues par Blender : halo lumineux (bloom) et encodage pour la borne.

    python3 tools/videos/finaliser.py DOSSIER_DES_RENDUS web/videos [--force]

Entrée : award_ton80.mkv, winner.mkv… (rendu Blender sans perte, fond noir).
Sortie : award_ton80.mp4… en H.264 1280×720 30 i/s, profil High 4.0, yuv420p, « faststart » :
le décodeur vidéo du Raspberry Pi 3 les lit sans effort, comme les téléphones.

Le halo est calculé à partir de l'image elle-même (couleurs gardées), en quart et huitième de
résolution pour rester rapide. Le noir reste noir : la borne peut superposer la vidéo à l'écran.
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


def bloom(frame, gain=(0.40, 0.32, 0.26)):
    """Halo en trois tailles, ajouté (saturation à 255) à l'image d'origine."""
    q = cv2.resize(frame, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    e = cv2.resize(q, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    g1 = cv2.GaussianBlur(q, (0, 0), 2.0)
    g2 = cv2.GaussianBlur(q, (0, 0), 6.0)
    g3 = cv2.GaussianBlur(e, (0, 0), 7.0)
    glow = cv2.addWeighted(g1, gain[0], g2, gain[1], 0)
    glow = cv2.add(cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR),
                   cv2.resize(cv2.convertScaleAbs(g3, alpha=gain[2]), (W, H), interpolation=cv2.INTER_LINEAR))
    return cv2.add(frame, glow)


def process(src, dst):
    w, h, rate = probe(src)
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-vf', f'scale={W}:{H}:flags=lanczos',
                            '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
                            '-s', f'{W}x{H}', '-r', rate, '-i', '-',
                            '-c:v', 'libx264', '-preset', 'slow', '-crf', '19', '-profile:v', 'high',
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
