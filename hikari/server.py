"""
Serveur HIKARI DARTS : pages web (borne + télécommande), WebSocket, matériel.

    python3 -m hikari                 lance avec le matériel décrit dans config/hardware.ini
    python3 -m hikari --sim           sans matériel (cible virtuelle à l'écran, pour essayer sur PC)

Puis ouvrir http://<ip-du-pi>:8080/ (écran borne) ou http://<ip-du-pi>:8080/remote (tablette).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import socket
import time

from aiohttp import web, WSMsgType

from . import __version__
from .board import ZONES
from .config import ROOT, DATA_DIR, load_hardware, load_settings
from .led.drivers import make_driver
from .led.engine import LedEngine
from .led.mapping import LedMap, generate_layout
from .ranking import BOARDS as RANK_BOARDS, PERIODS as RANK_PERIODS
from .session import Session, SYSTEM_ITEMS

log = logging.getLogger('hikari')
WEB = ROOT / 'web'
USER_SOUNDS = DATA_DIR / 'sounds'
USER_VIDEOS = DATA_DIR / 'videos'
SOUND_EXT = ('.mp3', '.ogg', '.wav', '.m4a')
VIDEO_EXT = ('.mp4', '.webm', '.m4v')


def lan_urls(port: int) -> list[str]:
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith('127.'):
                ips.append(ip)
    except OSError:
        pass
    host = socket.gethostname()
    urls = [f'http://{ip}:{port}/remote' for ip in ips]
    urls.append(f'http://{host}.local:{port}/remote')
    return urls


def embedded_sounds() -> dict:
    """Sons fournis (web/sounds) seulement : la liste web/sounds/liste.json, embarquée dans l'APK, en est
    la copie (l'appli trouve ses sons même si le Raspberry a une version plus ancienne)."""
    out = {}
    for f in sorted((WEB / 'sounds').iterdir()):
        if f.suffix.lower() in SOUND_EXT:
            name = f.stem.lower()
            key = name.rsplit('_', 1)[0] if name.rsplit('_', 1)[-1].isdigit() and '_' in name else name
            out.setdefault(key, []).append('/static/sounds/' + f.name)
    return out


def list_sounds() -> dict:
    """Sons enregistrés disponibles : web/sounds (fournis) puis data/sounds (les vôtres, prioritaires)."""
    out = {}
    for base, prefix in ((WEB / 'sounds', '/static/sounds/'), (USER_SOUNDS, '/user-sounds/')):
        if not base.exists():
            continue
        for f in sorted(base.iterdir()):
            if f.suffix.lower() in SOUND_EXT:
                name = f.stem.lower()
                key = name.rsplit('_', 1)[0] if name.rsplit('_', 1)[-1].isdigit() and '_' in name else name
                out.setdefault(key, [])
                if prefix == '/user-sounds/' and any(u.startswith('/static/') for u in out[key]):
                    out[key] = [u for u in out[key] if not u.startswith('/static/')]
                out[key].append(prefix + f.name)
    return out


def list_videos() -> dict:
    """Animations vidéo : web/videos (fournies) puis data/videos (les vôtres, prioritaires).
    Nom du fichier = moment : award_hat_trick.mp4, award.mp4 (tous les awards), game_start.mp4,
    winner.mp4, next_player.mp4."""
    out = {}
    for base, prefix in ((WEB / 'videos', '/static/videos/'), (USER_VIDEOS, '/user-videos/')):
        if base.exists():
            for f in sorted(base.iterdir()):
                if f.suffix.lower() in VIDEO_EXT:
                    out[f.stem.lower()] = prefix + f.name
    return out


class Hub:
    def __init__(self, session: Session, engine: LedEngine, port: int, hw_status: dict):
        self.session = session
        self.engine = engine
        self.port = port
        self.hw_status = hw_status
        self.clients: dict[web.WebSocketResponse, dict] = {}
        self._dirty = False
        self._last_preview = None

    def notify(self, kind, payload):
        if kind == 'state':
            if not self._dirty:
                self._dirty = True
                asyncio.get_event_loop().call_soon(lambda: asyncio.ensure_future(self.flush_state()))
        elif kind == 'events':
            # l'état passe avant les événements : l'écran anime sur des données à jour
            self._dirty = True
            asyncio.ensure_future(self._events(payload))

    async def _events(self, events):
        await self.flush_state()
        await self.broadcast({'t': 'events', 'ev': events})

    async def flush_state(self):
        if not self._dirty:
            return
        self._dirty = False
        st = self.session.state()
        views = [c.get('view') for c in self.clients.values()]
        st['clients'] = {'borne': views.count('borne'), 'remote': views.count('remote')}
        await self.broadcast({'t': 'state', 's': st})

    async def broadcast(self, msg):
        if not self.clients:
            return
        data = json.dumps(msg, ensure_ascii=False, default=str)
        for ws in list(self.clients):
            try:
                await ws.send_str(data)
            except Exception:
                self.clients.pop(ws, None)
                close = getattr(ws, 'abort', None)
                if close:
                    close()

    def info(self, client=None):
        sounds = list_sounds()
        videos = list_videos()
        if getattr(client, 'transport', 'ws') == 'bt':
            # l'appli n'a que les sons et vidéos fournis (embarqués) : les vôtres restent sur la borne
            sounds = {k: [u for u in v if u.startswith('/static/')] for k, v in sounds.items()}
            sounds = {k: v for k, v in sounds.items() if v}
            embedded = {f.stem.lower(): '/static/videos/' + f.name for f in sorted((WEB / 'videos').glob('*'))
                        if f.suffix.lower() in VIDEO_EXT} if (WEB / 'videos').exists() else {}
            videos = embedded
        return {'t': 'info', 'version': __version__, 'zones': ZONES, 'presets': self.session.presets,
                'categories': self.session.cats, 'system': SYSTEM_ITEMS, 'urls': lan_urls(self.port),
                'ranking': RANK_BOARDS, 'periods': [label for _, label, _ in RANK_PERIODS],
                'sounds': sounds, 'videos': videos, 'hw': self.hw_status,
                'transport': getattr(client, 'transport', 'ws')}

    async def preview_loop(self):
        while True:
            await asyncio.sleep(0.05)
            subs = [ws for ws, c in self.clients.items() if c.get('leds')]
            if not subs:
                continue
            p = self.engine.preview()
            if p == self._last_preview:
                continue
            self._last_preview = p
            data = json.dumps({'t': 'leds', 'd': p})
            for ws in subs:
                try:
                    await ws.send_str(data)
                except Exception:
                    self.clients.pop(ws, None)

    async def tick_loop(self):
        while True:
            await asyncio.sleep(0.05)
            try:
                self.session.tick()
                g = self.session.game
                if self.session.screen == 'game' and g is not None and g.led_game and g.phase == 'throw':
                    if int(time.monotonic() * 4) != getattr(self, '_q', None):
                        self._q = int(time.monotonic() * 4)
                        self.session.changed()
            except Exception:
                log.exception('tick')

    # ---- clients : WebSocket (navigateur) ou Bluetooth (appli Android), tous deux avec send_str()
    def attach(self, client, view='borne'):
        self.clients[client] = {'view': view, 'leds': False}

    def detach(self, client):
        if self.clients.pop(client, None) is not None:
            self.session.changed()

    async def greet(self, client):
        await client.send_str(json.dumps(self.info(client), ensure_ascii=False))
        await client.send_str(json.dumps({'t': 'state', 's': self.session.state()}, ensure_ascii=False, default=str))

    def receive(self, client, text):
        try:
            m = json.loads(text)
        except ValueError:
            return
        if not isinstance(m, dict) or client not in self.clients:
            return
        try:
            self.handle(client, m)
        except Exception:
            log.exception('message %s', m)

    async def handle_ws(self, request):
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        self.attach(ws)
        await self.greet(ws)
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    self.receive(ws, msg.data)
        finally:
            self.detach(ws)
        return ws

    def handle(self, ws, m):
        t = m.get('t')
        s = self.session
        if t == 'hello':
            view = m.get('view', 'borne')
            self.clients[ws].update({'view': view if view in ('borne', 'remote') else 'remote',
                                     'leds': bool(m.get('leds'))})
            self.session.changed()
        elif t == 'leds':
            self.clients[ws]['leds'] = bool(m.get('on'))
            self._last_preview = None
        elif t == 'action':
            s.action(m)
        elif t == 'hit':
            s.on_segment(str(m.get('seg', '')), time.monotonic())
        elif t == 'code':                      # code brut simulé (tests)
            s.on_code(str(m.get('code', '')))
        elif t == 'ledmap':
            s.ledmap_op(m)
        elif t == 'profile':
            s.profile_op(m)
        elif t == 'resync':                    # appli Android : page rechargée sur une liaison ouverte
            asyncio.ensure_future(self.greet(ws))
        elif t == 'ping':
            asyncio.ensure_future(ws.send_str(json.dumps({'t': 'pong', 'at': m.get('at')})))


@web.middleware
async def no_cache(request, handler):
    resp = await handler(request)
    if request.path.endswith(('.js', '.mjs', '.css', '.html')) or request.path in ('/', '/remote'):
        resp.headers['Cache-Control'] = 'no-cache'
    return resp


def build_app(args) -> web.Application:
    hw = load_hardware(args.config)
    settings = load_settings()
    if args.sim:
        hw['matrix']['driver'] = 'none'
        hw['leds']['driver'] = 'none'

    # ---- LED
    lm_section = hw['ledmap']
    if lm_section:
        ledmap = LedMap.from_section(lm_section, hw['leds']['count'] or None)
    elif hw['ledgen']:
        g = hw['ledgen']
        ledmap = generate_layout({k: int(g.get(k, 0)) for k in ('E', 'D', 'SO', 'T', 'SI')},
                                 serpentine=g.get('serpentine', 'oui').lower() in ('1', 'oui', 'yes', 'true'),
                                 bull=(int(g.get('SB', 2)), int(g.get('DB', 1))))
    else:
        ledmap = LedMap({}, hw['leds']['count'] or 0)
    L = hw['leds']
    count = max(ledmap.count, L['count'])
    driver = make_driver(L['driver'], count, gpio=L['gpio'], order=L['order'], dma=L['dma'],
                         bus=L['spi_bus'], device=L['spi_device']) if count else make_driver('none', 0)
    engine = LedEngine(driver, ledmap, fps=L['fps'], brightness=settings.get('brightness', L['brightness']),
                       max_ma=settings.get('max_current_ma') or L['max_current_ma'],
                       ma_per_channel=L['ma_per_channel'], gamma=L['gamma'])

    hw_status = {'matrix': hw['matrix']['driver'], 'leds': getattr(driver, 'name', 'aucun'), 'led_count': count,
                 'keys': len(hw['keys']), 'sim': bool(args.sim), 'config': hw['path']}

    hub_ref = {}

    def notify(kind, payload):
        hub_ref['hub'].notify(kind, payload)

    session = Session(hw, settings, engine, notify)
    session.apply_settings()
    hub = Hub(session, engine, hw['server']['port'] if not args.port else args.port, hw_status)
    hub_ref['hub'] = hub

    app = web.Application(middlewares=[no_cache])
    app['hub'] = hub
    app['engine'] = engine
    app['session'] = session
    app['hw'] = hw

    async def index(request):
        return web.FileResponse(WEB / 'index.html')

    async def api_state(request):
        return web.json_response(session.state(), dumps=lambda o: json.dumps(o, default=str))

    app.router.add_get('/', index)
    app.router.add_get('/remote', index)
    app.router.add_get('/borne', index)
    app.router.add_get('/ws', hub.handle_ws)
    app.router.add_get('/api/state', api_state)
    app.router.add_static('/static/', WEB)
    USER_SOUNDS.mkdir(parents=True, exist_ok=True)
    app.router.add_static('/user-sounds/', USER_SOUNDS)
    USER_VIDEOS.mkdir(parents=True, exist_ok=True)
    app.router.add_static('/user-videos/', USER_VIDEOS)

    async def on_start(app):
        loop = asyncio.get_event_loop()
        engine.start()
        app['tasks'] = [loop.create_task(hub.preview_loop()), loop.create_task(hub.tick_loop())]
        M = hw['matrix']
        if M['driver'] == 'gpio' and M['lines'] and M['columns']:
            from .hw.matrix import GpioMatrix

            def on_code(code, t):
                loop.call_soon_threadsafe(session.on_code, code, t)
            app['matrix'] = GpioMatrix(M['lines'], M['columns'], on_code, M['release'], M['hold_max'],
                                       M['chip'], M['mode']).start()
        gpio_buttons = {}
        for action, spec in hw['buttons'].items():
            if spec.isdigit():
                gpio_buttons[action] = int(spec)
        if gpio_buttons and not args.sim:
            from .hw.buttons import GpioButtons
            app['buttons'] = GpioButtons(gpio_buttons, lambda a: loop.call_soon_threadsafe(
                session.action, {'a': a})).start()
        BT = hw['bluetooth']
        if BT['enabled'] and not args.sim:
            from .bt.bridge import BluetoothBridge
            app['bt'] = BluetoothBridge(hub, name=BT['name'], channel=BT['channel'])
            app['tasks'].append(loop.create_task(app['bt'].run()))
        log.info('HIKARI DARTS %s prêt : %s', __version__, ', '.join(lan_urls(hub.port)))

    async def on_stop(app):
        for t in app.get('tasks', []):
            t.cancel()
        if 'matrix' in app:
            app['matrix'].stop()
        if 'buttons' in app:
            app['buttons'].stop()
        if 'bt' in app:
            await app['bt'].stop()
        engine.close()

    app.on_startup.append(on_start)
    app.on_cleanup.append(on_stop)
    return app


def main():
    ap = argparse.ArgumentParser(description='HIKARI DARTS')
    ap.add_argument('--sim', action='store_true', help='sans matériel : cible virtuelle à l\'écran')
    ap.add_argument('--port', type=int, default=None)
    ap.add_argument('--config', default=None, help='chemin de hardware.ini')
    ap.add_argument('--debug', action='store_true')
    args = ap.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO,
                        format='%(asctime)s %(name)s %(levelname)s %(message)s', datefmt='%H:%M:%S')
    app = build_app(args)
    port = args.port or app['hw']['server']['port']
    web.run_app(app, host=app['hw']['server']['host'], port=port, print=None)


if __name__ == '__main__':
    main()
