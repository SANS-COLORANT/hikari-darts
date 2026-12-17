"""Textures de la cible réaliste (à lancer une fois avec Python + Pillow, pas dans Blender).

    python3 textures_cible.py      ->  trous.png (nid d'abeille des segments), ailette.png (impression des ailettes)

trous.png se répète sans raccord : 8 trous hexagonaux en largeur, 8 rangées en quinconce en hauteur
(pas de 2,4 mm sur la cible : la carreau de 512 × 443 px couvre 19,2 × 16,6 mm). Blanc = plastique, noir = trou,
avec un léger dégradé au bord des trous pour le relief.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))


def holes(path, cols=8, pitch=64, ss=4):
    rows = 8
    w = cols * pitch
    h = round(rows * pitch * math.sqrt(3) / 2)
    W, H = w * ss, h * ss
    im = Image.new('L', (W, H), 255)
    d = ImageDraw.Draw(im)
    r = 0.37 * pitch * ss                      # rayon du trou (sommets)
    dy = H / rows
    for j in range(-1, rows + 1):
        y = (j + 0.5) * dy
        off = (pitch * ss / 2) if j % 2 else 0
        for i in range(-1, cols + 1):
            x = i * pitch * ss + off + pitch * ss / 4
            pts = [(x + r * math.cos(math.radians(30 + 60 * k)), y + r * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
            d.polygon(pts, fill=0)
    im = im.resize((w, h), Image.LANCZOS)
    edge = im.filter(ImageFilter.GaussianBlur(1.6))  # bord arrondi : relief plus doux au rendu
    Image.blend(im, edge, 0.55).save(path)


def flight(path, size=512):
    """Ailette : fond bleu nuit, éclat de lumière cyan -> magenta en biais, mot HIKARI le long de l'aile."""
    im = Image.new('RGB', (size, size), (30, 40, 120))
    px = im.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * size)
            band = max(0.0, 1 - abs((x - y * 0.6) - size * 0.32) / (size * 0.16))
            c0 = (57, 230, 255)
            c1 = (255, 61, 168)
            c = [int(c0[k] * (1 - t) + c1[k] * t) for k in range(3)]
            base = px[x, y]
            px[x, y] = tuple(min(255, int(base[k] * (0.7 + 0.6 * t) + c[k] * band ** 1.2)) for k in range(3))
    d = ImageDraw.Draw(im)
    for k in range(5):                         # fines lignes parallèles (effet vitesse)
        o = size * (0.55 + 0.06 * k)
        d.line([(o, 0), (o - size * 0.6, size)], fill=(57, 230, 255) if k % 2 else (255, 61, 168), width=3)
    font = None
    for name in ('Saira-BlackItalic.ttf', 'SairaCondensed-ExtraBold.ttf'):
        p = os.path.join(HERE, name)
        if os.path.exists(p):
            font = ImageFont.truetype(p, int(size * 0.2))
            break
    txt = Image.new('RGBA', (size, int(size * 0.3)), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    td.text((size * 0.06, size * 0.02), 'HIKARI', font=font, fill=(255, 255, 255, 235))
    txt = txt.rotate(90, expand=True)
    im.paste(txt, (int(size * 0.64), 0), txt)
    im.save(path)


if __name__ == '__main__':
    holes(os.path.join(HERE, 'trous.png'))
    flight(os.path.join(HERE, 'ailette.png'))
    print('trous.png, ailette.png')
