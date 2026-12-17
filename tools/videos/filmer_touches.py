"""Démo vidéo des effets de touche, vue tablette, filmée image par image à 30 i/s (horloge figée).

    python3 -m hikari --sim --port 8099          (dans un autre terminal)
    python3 tools/videos/filmer_touches.py S20,D16,T5,T20,SB,DB,MISS /tmp/touches 1280 800

Chaque fléchette est filmée puis annulée. Écrit les images et timeline.json (instants des touches, pour le son).
"""
import asyncio, json, sys, os
from playwright.async_api import async_playwright
import websockets

PORT = 8099
FPS = 30
DUR = {'S': 0.9, 'D': 1.0, 'T': 1.05, 'T20': 1.3, 'BULL': 1.35, 'DBULL': 1.65, 'MISS': 0.85}

def kind(seg):
    if seg == 'MISS': return 'MISS'
    if seg == 'T20': return 'T20'
    if seg == 'DB': return 'DBULL'
    if seg == 'SB': return 'BULL'
    return seg[0]

async def ws_send(msgs, gap=0.25):
    async with websockets.connect(f'ws://localhost:{PORT}/ws') as ws:
        for m in msgs:
            await ws.send(json.dumps(m)); await asyncio.sleep(gap)

SET_T = """(t) => {
  window.__T = t;
  for (const a of document.getAnimations()) { if (a.__s === 0) a.currentTime = Math.max(0, t * 1000); }
  window.__hikariFx.draw();
}"""

async def main(segs, out, w, h):
    os.makedirs(out, exist_ok=True)
    n = 0
    timeline = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-proxy-server'])
        pg = await b.new_page(viewport={'width': w, 'height': h}, has_touch=True)
        # pendant qu'on filme une touche, les minuteries longues (fin du texte, du voile) attendent l'horloge figée
        await pg.add_init_script("""window.__slow = 1; { const st = window.setTimeout;
          window.setTimeout = (f, d, ...a) => st(f, (d || 0) >= 500 ? d * window.__slow : d, ...a); }""")
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(f'http://localhost:{PORT}/remote')
        await pg.wait_for_timeout(1200)
        await ws_send([{'t': 'action', 'a': 'ok'}, {'t': 'action', 'a': 'ok', 'cat': 0, 'item': 0}, {'t': 'action', 'a': 'ok', 'row': 99}], 0.4)
        await pg.wait_for_timeout(7000)
        await pg.evaluate("() => { window.__T = 0; const c = window.__hikariFx.fxClock; c.manual = true; c.now = () => window.__T; }")
        async def shot():
            nonlocal n
            n += 1
            await pg.screenshot(path=f'{out}/{n:04d}.jpg', type='jpeg', quality=92)
        for _ in range(int(0.6 * FPS)):          # un temps de calme avant la première fléchette
            await shot()
        for seg in segs:
            await pg.evaluate("() => { window.__T = 0; window.__slow = 40; window.__old = new Set(document.getAnimations()); }")
            await ws_send([{'t': 'hit', 'seg': seg}], 0.05)
            await pg.wait_for_timeout(250)
            await pg.evaluate("() => { for (const a of document.getAnimations()) if (!window.__old.has(a)) { a.pause(); a.__s = 0; } }")
            timeline.append((n / FPS, seg))
            frames = int((DUR[kind(seg)] + 0.3) * FPS)
            for i in range(frames):
                await pg.evaluate(SET_T, i / FPS)
                await shot()
            await pg.evaluate(SET_T, 5.0)
            await pg.evaluate("() => { for (const a of document.getAnimations()) if (a.__s === 0) { a.__s = 1; try { a.finish(); } catch (e) { a.play(); } } }")
            await pg.evaluate("() => { window.__slow = 1; }")
            await ws_send([{'t': 'action', 'a': 'undo'}], 0.05)
            await pg.wait_for_timeout(1700)
        print('images', n, 'erreurs', errs)
        await b.close()
    json.dump(timeline, open(f'{out}/timeline.json', 'w'))

asyncio.run(main(sys.argv[1].split(','), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])))
