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
PARTIE = {'item': 0, 'opts': {'out': 'Double'}, 'script': [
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
]}

# toutes les touches : Count-Up, un joueur (simple, double, triple, triple 20, bull, double bull, raté)
TOUCHES = {'item': 5, 'opts': {}, 'script': [
    ('wait', 0.6),
    ('hit', 'S20', 1.3), ('hit', 'D16', 1.4), ('hit', 'T5', 3.2),          # 67 : beau tour
    ('next', 2.4),
    ('hit', 'T20', 1.6), ('hit', 'SB', 1.7), ('hit', 'S1', 3.0),            # 111 : LOW TON (vidéo 3D)
    ('next', 2.6),
    ('hit', 'DB', 2.0), ('hit', 'MISS', 1.1), ('hit', 'MISS', 2.6),        # 50
    ('next', 2.4),
    ('hit', 'MISS', 1.0), ('hit', 'MISS', 1.0), ('hit', 'MISS', 2.4),      # NO SCORE
]}
# effet 3D BULL (pilote) : simple bull en 3D, au milieu de touches dessinées
BULL3D = {'item': 5, 'opts': {}, 'script': [
    ('wait', 0.4),
    ('hit', 'S20', 1.3), ('hit', 'SB', 2.4), ('hit', 'S5', 3.2),           # 75 : beau tour
    ('next', 2.4),
    ('hit', 'T20', 1.6), ('hit', 'SB', 2.4), ('hit', 'MISS', 3.0),         # 110 : LOW TON (vidéo)
]}
# écran « cible 3D » : 301 sortie double, deux joueurs. Intro GAME ON, TON 80, score du tour, « you require »
# et chemin de finish allumé, BUST, belle volée, puis GAME SHOT au double bull. Cyber, Néon, puis Cyber.
CIBLE3D = {'item': 0, 'opts': {'out': 'Double'}, 'players': 2, 'prefs': {'cible': '3d', 'theme3d': 'cyber', 'qualite3d': 'haute'},
           'script': [
    ('wait', 3.9),                                                          # GAME ON dans la scène
    ('hit', 'T20', 1.7), ('hit', 'T20', 1.7), ('hit', 'T20', 5.0),          # TON 80
    ('next', 3.0),
    ('hit', 'S5', 1.4), ('hit', 'MISS', 1.3), ('hit', 'D16', 3.6),          # 37
    ('theme', 'neon'),
    ('next', 3.6),                                                          # 121 : you require, T20 T15 D8 allumés
    ('hit', 'T20', 1.9), ('hit', 'T20', 3.6),                               # 1 : BUST
    ('next', 3.0),
    ('hit', 'D20', 1.6), ('hit', 'S20', 1.5), ('hit', 'S1', 3.4),           # 61 : belle volée
    ('theme', 'cyber'),
    ('next', 3.6),                                                          # 121 de nouveau
    ('hit', 'T20', 1.8), ('hit', 'S11', 1.6), ('hit', 'DB', 9.5),           # GAME SHOT au double bull
]}
# essai rapide de la cible 3D (intro + deux fléchettes)
ESSAI3D = {**CIBLE3D, 'script': [('wait', 3.9), ('hit', 'T20', 1.7), ('hit', 'DB', 2.0)]}
SCENES = {'partie': PARTIE, 'touches': TOUCHES, 'bull3d': BULL3D, 'cible3d': CIBLE3D, 'essai3d': ESSAI3D}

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
  if (window.__hikariFx.after) await window.__hikariFx.after();     // effets 3D (fx3d.js)
}"""


async def ws_send(msgs, gap=0.3):
    async with websockets.connect(f'ws://localhost:{PORT}/ws') as ws:
        await ws.send(json.dumps({'t': 'hello', 'view': 'script'}))
        for m in msgs:
            await ws.send(json.dumps(m))
            await asyncio.sleep(gap)


def state():
    import urllib.request
    return json.load(urllib.request.urlopen(f'http://localhost:{PORT}/api/state'))


async def configure(scene):
    """Menu -> jeu choisi, options voulues, un seul joueur."""
    await ws_send([{'t': 'action', 'a': 'ok'}, {'t': 'action', 'a': 'ok', 'cat': 0, 'item': scene['item']}], 0.4)
    for _ in range(12):
        rows = state()['setup']['rows']
        todo = None
        for i, r in enumerate(rows):
            want = str(scene.get('players', 1))
            if r['kind'] == 'count' and r['value'] != want:
                todo = {'t': 'action', 'a': 'left' if int(r['value']) > int(want) else 'right', 'row': i}
            elif r['kind'] == 'opt' and r['key'] in scene['opts'] and r['value'] != scene['opts'][r['key']]:
                todo = {'t': 'action', 'a': 'right', 'row': i}
            if todo:
                break
        if not todo:
            return
        await ws_send([todo], 0.3)


async def main(out, w, h, scene):
    os.makedirs(out, exist_ok=True)
    n = 0
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome',
                                    args=['--no-proxy-server', '--autoplay-policy=no-user-gesture-required',
                                          '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        pg = await b.new_page(viewport={'width': w, 'height': h}, has_touch=True)
        # vidéos : jamais lues en temps réel, on les avance image par image
        await pg.add_init_script("HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };")
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        prefs = {'cible': '2d', **scene.get('prefs', {})}                 # les anciennes démos gardent l'écran classique
        await pg.add_init_script(f"localStorage.setItem('hikari.tablette', {json.dumps(json.dumps(prefs))});")
        await pg.goto(f'http://localhost:{PORT}/remote')
        await pg.wait_for_timeout(1500)
        await configure(scene)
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
        for step in scene['script']:
            if step[0] == 'wait':
                await film(step[1])
                continue
            if step[0] == 'theme':
                await pg.evaluate("(t) => window.__hikariPrefs.setPref('theme3d', t)", step[1])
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


# python3 filmer_partie.py DOSSIER LARGEUR HAUTEUR [partie|touches|bull3d|cible3d] [N premières étapes, pour un essai]
SCENE = dict(SCENES[sys.argv[4] if len(sys.argv) > 4 else 'partie'])
if len(sys.argv) > 5:
    SCENE['script'] = SCENE['script'][:int(sys.argv[5])]
asyncio.run(main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), SCENE))
