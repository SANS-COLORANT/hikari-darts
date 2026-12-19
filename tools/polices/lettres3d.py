"""Contours de la police Saira (900 italique, licence OFL) pour les titres en relief de la cible 3D.

    python3 tools/polices/lettres3d.py   ->  web/js/lettres3d.json

Format : {"em": 1000, "glyphs": {"A": {"w": avance, "p": "M x y L x y Q cx cy x y C c1x c1y c2x c2y x y Z ..."}}}
Les y vont vers le haut (unités de la police). board3d/titres3d.js en fait des formes à extruder.
"""
import io
import json
import pathlib

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

ICI = pathlib.Path(__file__).resolve().parent
WEB = ICI.parent.parent / 'web'
CHARS = ("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 !?&-'.:,/+%#×"
         "ÀÂÄÇÉÈÊËÎÏÔÖÙÛÜ")


class Pen(BasePen):
    def __init__(self, glyphset):
        super().__init__(glyphset)
        self.out = []

    def r(self, v):
        s = f'{round(v, 1):.1f}'
        return s[:-2] if s.endswith('.0') else s

    def _moveTo(self, p):
        self.out.append(f'M {self.r(p[0])} {self.r(p[1])}')

    def _lineTo(self, p):
        self.out.append(f'L {self.r(p[0])} {self.r(p[1])}')

    def _qCurveToOne(self, p1, p2):
        self.out.append(f'Q {self.r(p1[0])} {self.r(p1[1])} {self.r(p2[0])} {self.r(p2[1])}')

    def _curveToOne(self, p1, p2, p3):
        self.out.append('C ' + ' '.join(self.r(v) for p in (p1, p2, p3) for v in p))

    def _closePath(self):
        self.out.append('Z')

    _endPath = _closePath


def main():
    src = WEB / 'fonts' / 'saira-latin-900-italic.woff2'
    font = TTFont(io.BytesIO(src.read_bytes()))
    cmap = font.getBestCmap()
    gs = font.getGlyphSet()
    em = font['head'].unitsPerEm
    out = {'em': em, 'asc': font['hhea'].ascent, 'desc': font['hhea'].descent, 'glyphs': {}}
    for ch in CHARS:
        name = cmap.get(ord(ch))
        if not name:
            continue
        pen = Pen(gs)
        gs[name].draw(pen)
        out['glyphs'][ch] = {'w': gs[name].width, 'p': ' '.join(pen.out)}
    dst = WEB / 'js' / 'lettres3d.json'
    dst.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    print(dst, len(out['glyphs']), 'glyphes', dst.stat().st_size // 1024, 'Ko')
    manque = [c for c in CHARS if c not in out['glyphs']]
    if manque:
        print('absents de la police :', ''.join(manque))


if __name__ == '__main__':
    main()
