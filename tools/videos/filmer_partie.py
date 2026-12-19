"""Démo d'une partie vue sur la tablette, filmée image par image avec l'horloge des effets figée,
puis le son (effets, voix, vidéos) mixé d'après le journal des sons de la page.

    python3 -m hikari --sim --port 8099                    (dans un autre terminal, HIKARI_DATA vide)
    python3 tools/videos/filmer_partie.py /tmp/partie 1280 768 && ffmpeg ... (voir README de tools/videos)

Toutes les animations CSS, les vidéos et les effets du canvas avancent au même pas (30 i/s) : la vidéo
finale montre exactement ce que la tablette affiche en temps réel, sans saccade.
"""
import asyncio
import json
import os
import sys

import websockets
from playwright.async_api import async_playwright

PORT = 8099
FPS = 30

# partie de démonstration : 301, sortie double, un joueur
SCRIPT = [
    ('wait', 0.8),
    ('hit', 'T20', 1.3), ('hit', 'S19', 0.9), ('hit', 'S20', 3.0),          # 99 : beau tour
    ('next', 4.0),
    ('hit', 'T19', 1.2), ('hit', 'T14', 1.6), ('hit', 'MISS', 3.0),        # 2 triples, 99
    ('next', 4.4),                                                          # 103 : you require
    ('hit', 'T20', 1.3), ('hit', 'S3', 0.9), ('hit', 'S20', 4.6),          # 83 : ON FIRE (3e tour à 60+)
    ('next', 4.4),                                                          # 20 : you require
    ('hit', 'T20', 2.4),                                                    # BUST
    ('next', 4.4),
    ('hit', 'D10', 9.5),                                                    # GAME SHOT, AND THE MATCH, vainqueur
]

STEP = """async (T) => {
  window.__T = T;
  window.__hikariFx.draw();
  await new Promise((r) => setTimeout(r, 0));
  for (const a of document.getAnimations()) {
    if (a.__t0 === undefined) { a.__t0 = T; a.pause(); }
    a.currentTime = Math.max(0, (T - a.__t0) * 1000);
  }
  const waits = [];
  for (const v of document.querySelectorAll('video')) {
    if (v.__t0 === undefined) { v.__t0 = T; v.dispatchEvent(new Event('playing')); }
    const target = T - v.__t0;
    if (v.duration && target >= v.duration - 0.02) {
      if (!v.__ended) { v.__ended = true; v.dispatchEvent(new Event('ended')); }
      continue;
    }
    if (Math.abs(v.currentTime - target) > 0.001) {
      waits.push(new Promise((r) => { v.addEventListener('seeked', r, { once: true }); setTimeout(r, 800); }));
      v.currentTime = target;
    }
  }
  await Promise.all(waits);
}"""


async def ws_send(msgs, gap=0.3):
    async with websockets.connect(f'ws://localhost:{PORT}/ws') as ws:
        await ws.send(json.dumps({'t': 'hello', 'view': 'script'}))
        for m in msgs:
            await ws.send(json.dumps(m))
            await asyncio.sleep(gap)


async def main(out, w, h):
    os.makedirs(out, exist_ok=True)
    n = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome',
                                    args=['--no-proxy-server', '--autoplay-policy=no-user-gesture-required'])
        pg = await b.new_page(viewport={'width': w, 'height': h}, has_touch=True)
        # vidéos : jamais lues en temps réel, on les avance image par image
        await pg.add_init_script("HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };")
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        await pg.goto(f'http://localhost:{PORT}/remote')
        await pg.wait_for_timeout(1500)
        # 301 (premier jeu), sortie double, un joueur, puis on commence
        await ws_send([{'t': 'action', 'a': 'ok'}, {'t': 'action', 'a': 'ok', 'cat': 0, 'item': 0},
                       {'t': 'action', 'a': 'right', 'row': 1}, {'t': 'action', 'a': 'left', 'row': 5}], 0.4)
        await pg.wait_for_timeout(600)
        await pg.evaluate("() => { window.__T = 0; const c = window.__hikariFx.fxClock; c.manual = true; c.now = () => window.__T; }")
        await ws_send([{'t': 'action', 'a': 'ok', 'row': 99}], 0.1)
        await pg.wait_for_timeout(400)
        T = 0.0

        async def film(seconds):
            nonlocal n, T
            for _ in range(int(round(seconds * FPS))):
                await pg.evaluate(STEP, T)
                n += 1
                await pg.screenshot(path=f'{out}/{n:04d}.jpg', type='jpeg', quality=90)
                T += 1 / FPS

        await film(4.0)                                           # GAME ON (vidéo de début de partie)
        for step in SCRIPT:
            if step[0] == 'wait':
                await film(step[1])
                continue
            if step[0] == 'hit':
                await ws_send([{'t': 'hit', 'seg': step[1]}], 0.05)
            else:
                await ws_send([{'t': 'action', 'a': 'next'}], 0.05)
            await pg.wait_for_timeout(350)                        # état et événements arrivent
            await film(step[-1])
        log = await pg.evaluate('() => window.__sndLog || []')
        print('images', n, 'sons', len(log), 'erreurs', errs[:5])
        await b.close()
    json.dump({'fps': FPS, 'frames': n, 'sounds': log}, open(f'{out}/sons.json', 'w'), indent=1)


if len(sys.argv) > 4:                       # essai rapide : seulement les N premières étapes
    SCRIPT = SCRIPT[:int(sys.argv[4])]
asyncio.run(main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3])))
