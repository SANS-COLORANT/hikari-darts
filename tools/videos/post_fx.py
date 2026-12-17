"""Post-production « grand spectacle » d'une animation HIKARI : coups d'image calés sur les impacts.

    python3 post_fx.py master.mkv sortie.mp4 --taille 1920x1080 --crf 18 --coups 25:0.8,50:0.7,76:1.6

Pour chaque coup (image:force) : zoom radial, aberration chromatique, flash et secousse qui retombent en
quelques images. En continu : halo sur les zones claires, traînées horizontales « anamorphiques » sur les
points très brillants, vignettage et léger grain. Tout est fait en OpenCV (uint8), rapide.
"""
import argparse
import subprocess

import cv2
import numpy as np


def parse_hits(txt):
    hits = []
    for part in txt.split(','):
        if part.strip():
            f, s = part.split(':')
            hits.append((int(f), float(s)))
    return hits


def punch_at(fr, hits, decay=2.6):
    p = 0.0
    for f0, s in hits:
        if fr >= f0:
            p += s * np.exp(-(fr - f0) / decay)
    return min(p, 1.3)


class Post:
    def __init__(self, w, h, seed=3):
        self.w, self.h = w, h
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        vig = np.clip(1.0 - 0.28 * np.clip(r - 0.55, 0, None) ** 1.6, 0.6, 1.0)
        self.vig = cv2.merge([(vig * 255).astype(np.uint8)] * 3)
        rng = np.random.default_rng(seed)
        self.grain = [(rng.normal(0, 3.0, (h // 2, w // 2)) + 128).clip(0, 255).astype(np.uint8) for _ in range(6)]
        self.lut = np.clip((np.arange(256) - 175) * (255 / 80), 0, 255).astype(np.uint8)

    def bloom(self, fr_img):
        w, h = self.w, self.h
        q = cv2.LUT(cv2.resize(fr_img, (w // 4, h // 4), interpolation=cv2.INTER_AREA), self.lut)
        e = cv2.resize(q, (w // 8, h // 8), interpolation=cv2.INTER_AREA)
        g1 = cv2.GaussianBlur(q, (0, 0), 2.0 * w / 1280)
        g2 = cv2.GaussianBlur(q, (0, 0), 6.0 * w / 1280)
        g3 = cv2.GaussianBlur(e, (0, 0), 7.0 * w / 1280)
        glow = cv2.addWeighted(g1, 0.24, g2, 0.22, 0)
        hot = cv2.LUT(e, self.lut)
        st = cv2.GaussianBlur(cv2.cvtColor(hot, cv2.COLOR_BGR2GRAY), (0, 0), sigmaX=18 * w / 1280, sigmaY=0.6)
        st = cv2.merge([cv2.convertScaleAbs(st, alpha=c * 0.55) for c in (1.0, 0.86, 0.72)])
        low = cv2.add(cv2.convertScaleAbs(g3, alpha=0.2), st)
        glow = cv2.add(cv2.resize(glow, (w, h)), cv2.resize(low, (w, h)))
        k = float(np.clip(1.7 - (sum(cv2.mean(e)[:3]) / 3) / 70, 0.25, 1.0))   # image déjà claire : moins de halo
        return cv2.addWeighted(fr_img, 1.0, glow, k, 0)

    def zoom(self, img, k):
        h, w = img.shape[:2]
        M = cv2.getRotationMatrix2D((w / 2, h / 2), 0, k)
        return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    def apply(self, img, fr, p, rng):
        if p > 0.02:
            acc = img                                         # zoom radial (moyenne de copies agrandies)
            for i in range(1, 6):
                acc = cv2.addWeighted(acc, i / (i + 1), self.zoom(img, 1 + i * 0.011 * p), 1 / (i + 1), 0)
            img = acc
            b, g, r = cv2.split(img)                          # aberration chromatique
            img = cv2.merge([self.zoom(b, 1 - 0.006 * p), g, self.zoom(r, 1 + 0.006 * p)])
            dx, dy = rng.uniform(-9, 9) * p * self.w / 1920, rng.uniform(-6, 6) * p * self.w / 1920   # secousse
            img = cv2.warpAffine(img, np.float32([[1, 0, dx], [0, 1, dy]]), (self.w, self.h), borderMode=cv2.BORDER_REFLECT)
            q = min(p, 1.0)
            img = cv2.convertScaleAbs(img, alpha=1 + 0.12 * q)                # flash léger, sans délaver les noirs
            img = cv2.add(img, np.full_like(img, (int(2 * q), int(6 * q), int(11 * q))))   # ... teinté or
        img = self.bloom(img)
        img = cv2.multiply(img, self.vig, scale=1 / 255)
        gr = cv2.resize(self.grain[fr % len(self.grain)], (self.w, self.h), interpolation=cv2.INTER_NEAREST)
        img = cv2.addWeighted(img, 1.0, cv2.merge([gr] * 3), 0.06, -0.06 * 128)   # grain léger
        return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('dst')
    ap.add_argument('--taille', default='1920x1080')
    ap.add_argument('--crf', default='18')
    ap.add_argument('--coups', default='')
    a = ap.parse_args()
    w, h = map(int, a.taille.split('x'))
    hits = parse_hits(a.coups)
    cap = cv2.VideoCapture(a.src)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{w}x{h}', '-r', '30',
                            '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', a.crf, '-profile:v', 'high',
                            '-level', '4.0', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', a.dst], stdin=subprocess.PIPE)
    post = Post(w, h)
    rng = np.random.default_rng(7)
    fr = 1
    while True:
        ok, img = cap.read()
        if not ok:
            break
        if img.shape[1] != w:
            img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
        img = post.apply(img, fr, punch_at(fr, hits), rng)
        enc.stdin.write(img.tobytes())
        fr += 1
    enc.stdin.close()
    enc.wait()
    print(a.dst, fr - 1, 'images')


if __name__ == '__main__':
    main()
