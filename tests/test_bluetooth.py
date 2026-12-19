"""Liaison Bluetooth de l'appli Android : trames, file d'envoi, échange complet avec le Hub."""
import argparse
import asyncio
import json
import os
import socket
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('HIKARI_DATA', tempfile.mkdtemp())

from hikari.bt import frames  # noqa: E402
from hikari.bt.bridge import BtClient, message_kind  # noqa: E402


def test_frames_roundtrip_and_compression():
    short = json.dumps({'t': 'action', 'a': 'ok'})
    long = json.dumps({'t': 'state', 's': {'joueurs': ['Anthémios'] * 400}}, ensure_ascii=False)
    a, b = frames.encode(short), frames.encode(long)
    assert a[0] == frames.T_JSON
    assert b[0] == frames.T_DEFLATE and len(b) < len(long.encode()) / 5
    dec = frames.Decoder()
    out = []
    data = a + b + a
    for i in range(0, len(data), 7):            # arrivée par petits morceaux
        out += dec.feed(data[i:i + 7])
    assert out == [short, long, short]


def test_message_kind():
    assert message_kind(json.dumps({'t': 'state', 's': {}})) == 'state'
    assert message_kind(json.dumps({'t': 'leds', 'd': 'AAA'})) == 'leds'
    assert message_kind(json.dumps({'t': 'events', 'ev': []})) == 'events'
    assert message_kind('{"x": 1}') == 'other'


class _Writer:
    def __init__(self):
        self.data = bytearray()

    def write(self, b):
        self.data += b

    async def drain(self):
        pass

    def close(self):
        pass


def test_queue_keeps_latest_state_and_leds():
    async def run():
        c = BtClient(None, None, _Writer())
        st = lambda n: json.dumps({'t': 'state', 's': {'n': n}})  # noqa: E731
        await c.send_str(st(1))
        await c.send_str(st(2))                  # remplace l'état encore en attente
        await c.send_str(json.dumps({'t': 'events', 'ev': [1]}))
        await c.send_str(st(3))                  # après un événement : gardé dans l'ordre
        await c.send_str(json.dumps({'t': 'leds', 'd': 'A'}))
        await c.send_str(json.dumps({'t': 'leds', 'd': 'B'}))
        kinds = [k for k, _ in c.pending]
        assert kinds == ['state', 'events', 'state', 'leds']
        assert '"n": 2' in c.pending[0][1] and '"B"' in c.pending[-1][1]
    asyncio.run(run())


def test_full_exchange_with_hub():
    from hikari.server import build_app

    async def run():
        app = build_app(argparse.Namespace(sim=True, port=None, config=None))
        hub = app['hub']
        srv_sock, phone = socket.socketpair()
        srv_sock.setblocking(False)
        reader, writer = await asyncio.open_connection(sock=srv_sock)
        client = BtClient(hub, reader, writer, 'téléphone de test')
        task = asyncio.ensure_future(client.serve())

        loop = asyncio.get_running_loop()
        phone.setblocking(False)
        dec = frames.Decoder()

        backlog = []

        async def recv_until(pred, timeout=3.0):
            end = loop.time() + timeout
            while loop.time() < end:
                while backlog:
                    m = backlog.pop(0)
                    if pred(m):
                        return m
                try:
                    data = await asyncio.wait_for(loop.sock_recv(phone, 65536), 0.2)
                except asyncio.TimeoutError:
                    continue
                backlog.extend(json.loads(text) for text in dec.feed(data))
            raise AssertionError('message attendu non reçu')

        info = await recv_until(lambda m: m['t'] == 'info')
        assert info['transport'] == 'bt'
        assert all(u.startswith('/static/') for v in info['sounds'].values() for u in v)
        await recv_until(lambda m: m['t'] == 'state')

        async def send(obj):
            await loop.sock_sendall(phone, frames.encode(json.dumps(obj)))

        await send({'t': 'hello', 'view': 'remote', 'leds': False})
        st = await recv_until(lambda m: m['t'] == 'state' and m['s'].get('clients', {}).get('remote') == 1)
        first = st['s']['screen']
        await send({'t': 'action', 'a': 'ok'})
        st = await recv_until(lambda m: m['t'] == 'state' and m['s']['screen'] != first)
        assert st['s']['screen'] == 'menu'
        await send({'t': 'ping', 'at': 42})
        pong = await recv_until(lambda m: m['t'] == 'pong')
        assert pong['at'] == 42

        phone.close()                            # le téléphone s'en va
        await asyncio.wait_for(task, 3)
        assert client not in hub.clients
    asyncio.run(run())


def test_bridge_against_fake_bluez():
    """BlueZ simulé sur un bus D-Bus privé : réglage de l'adaptateur, profil série, connexion entrante
    passée par descripteur de fichier, comme le fait bluetoothd sur le Raspberry."""
    import shutil
    import subprocess
    import pytest
    pytest.importorskip('dbus_fast')
    if not shutil.which('dbus-daemon'):
        pytest.skip('dbus-daemon absent')
    from dbus_fast import Message, MessageType, Variant
    from dbus_fast.aio import MessageBus
    from dbus_fast.service import ServiceInterface, method, dbus_property, PropertyAccess
    from hikari.bt.bridge import BluetoothBridge, PROFILE_PATH, SPP_UUID
    from hikari.server import build_app

    conf = tempfile.NamedTemporaryFile('w', suffix='.conf', delete=False)
    conf.write('''<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen>
<auth>EXTERNAL</auth>
<policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/>
<allow own="*"/></policy></busconfig>''')
    conf.close()
    daemon = subprocess.Popen(['dbus-daemon', '--config-file', conf.name, '--print-address', '--nofork'],
                              stdout=subprocess.PIPE, text=True)
    address = daemon.stdout.readline().strip()
    seen = {'agent': None, 'profile': None}

    class Adapter(ServiceInterface):
        def __init__(self):
            super().__init__('org.bluez.Adapter1')
            self.v = {'Powered': False, 'Alias': 'raspberrypi', 'Discoverable': False,
                      'DiscoverableTimeout': 180, 'Pairable': False, 'PairableTimeout': 0}

        @dbus_property()
        def Powered(self) -> 'b':
            return self.v['Powered']

        @Powered.setter
        def Powered(self, val: 'b'):
            self.v['Powered'] = val

        @dbus_property()
        def Alias(self) -> 's':
            return self.v['Alias']

        @Alias.setter
        def Alias(self, val: 's'):
            self.v['Alias'] = val

        @dbus_property()
        def Discoverable(self) -> 'b':
            return self.v['Discoverable']

        @Discoverable.setter
        def Discoverable(self, val: 'b'):
            self.v['Discoverable'] = val

        @dbus_property()
        def DiscoverableTimeout(self) -> 'u':
            return self.v['DiscoverableTimeout']

        @DiscoverableTimeout.setter
        def DiscoverableTimeout(self, val: 'u'):
            self.v['DiscoverableTimeout'] = val

        @dbus_property()
        def Pairable(self) -> 'b':
            return self.v['Pairable']

        @Pairable.setter
        def Pairable(self, val: 'b'):
            self.v['Pairable'] = val

        @dbus_property()
        def PairableTimeout(self) -> 'u':
            return self.v['PairableTimeout']

        @PairableTimeout.setter
        def PairableTimeout(self, val: 'u'):
            self.v['PairableTimeout'] = val

    class Device(ServiceInterface):
        def __init__(self):
            super().__init__('org.bluez.Device1')
            self.trusted = False

        @dbus_property(access=PropertyAccess.READ)
        def Alias(self) -> 's':
            return 'Pixel de test'

        @dbus_property()
        def Trusted(self) -> 'b':
            return self.trusted

        @Trusted.setter
        def Trusted(self, val: 'b'):
            self.trusted = val

    class Managers(ServiceInterface):
        def __init__(self, name):
            super().__init__(name)

    class AgentManager(Managers):
        def __init__(self):
            super().__init__('org.bluez.AgentManager1')

        @method()
        def RegisterAgent(self, agent: 'o', capability: 's'):
            seen['agent'] = (agent, capability)

        @method()
        def RequestDefaultAgent(self, agent: 'o'):
            pass

    class ProfileManager(Managers):
        def __init__(self):
            super().__init__('org.bluez.ProfileManager1')

        @method()
        def RegisterProfile(self, profile: 'o', uuid: 's', options: 'a{sv}'):
            seen['profile'] = (profile, uuid, {k: v.value for k, v in options.items()})

        @method()
        def UnregisterProfile(self, profile: 'o'):
            pass

    async def run():
        fake = await MessageBus(bus_address=address, negotiate_unix_fd=True).connect()
        adapter, device = Adapter(), Device()
        fake.export('/org/bluez/hci0', adapter)
        fake.export('/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF', device)
        fake.export('/org/bluez', AgentManager())
        fake.export('/org/bluez', ProfileManager())
        await fake.request_name('org.bluez')

        app = build_app(argparse.Namespace(sim=True, port=None, config=None))
        bridge = BluetoothBridge(app['hub'], name='HIKARI DARTS', channel=22, bus_address=address)
        assert await bridge.start()
        assert adapter.v['Powered'] and adapter.v['Discoverable'] and adapter.v['Alias'] == 'HIKARI DARTS'
        assert adapter.v['DiscoverableTimeout'] == 0
        assert seen['agent'][1] == 'NoInputNoOutput'
        path, uuid, opts = seen['profile']
        assert path == PROFILE_PATH and uuid == SPP_UUID and opts['Channel'] == 22 and opts['Role'] == 'server'

        # bluetoothd passe la connexion RFCOMM acceptée sous forme de descripteur de fichier
        pi_end, phone = socket.socketpair()
        reply = await fake.call(Message(destination=bridge.bus.unique_name, path=PROFILE_PATH,
                                        interface='org.bluez.Profile1', member='NewConnection',
                                        signature='oha{sv}',
                                        body=['/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF', 0, {}],
                                        unix_fds=[pi_end.fileno()]))
        assert reply.message_type == MessageType.METHOD_RETURN, reply.body
        pi_end.close()                           # bluetoothd garde sa copie fermée, la borne a la sienne
        loop = asyncio.get_running_loop()
        phone.setblocking(False)
        dec = frames.Decoder()
        got = []
        end = loop.time() + 3
        while loop.time() < end and not any(m['t'] == 'state' for m in got):
            try:
                data = await asyncio.wait_for(loop.sock_recv(phone, 65536), 0.2)
            except asyncio.TimeoutError:
                continue
            got += [json.loads(t) for t in dec.feed(data)]
        assert [m['t'] for m in got][:2] == ['info', 'state']
        await asyncio.sleep(0.1)
        assert device.trusted
        assert len(bridge.clients) == 1 and next(iter(bridge.clients.values())).name == 'Pixel de test'
        phone.close()
        await asyncio.sleep(0.3)
        assert not bridge.clients
        await bridge.stop()

        # Pi 3 : la puce Bluetooth (hciuart) arrive après le serveur. run() réessaie jusqu'à la trouver,
        # puis la remet visible si elle cesse de l'être.
        fake.unexport('/org/bluez/hci0')
        late = Adapter()
        bridge2 = BluetoothBridge(app['hub'], name='HIKARI DARTS', channel=22, bus_address=address)
        task = asyncio.ensure_future(bridge2.run(retry=0.1, check=0.1))
        await asyncio.sleep(0.4)
        assert not bridge2.ready
        fake.export('/org/bluez/hci0', late)
        for _ in range(40):
            await asyncio.sleep(0.05)
            if bridge2.ready:
                break
        assert bridge2.ready and late.v['Discoverable'] and late.v['Powered'] and late.v['Alias'] == 'HIKARI DARTS'
        late.v['Discoverable'] = False               # quelqu'un (ou bluetoothd) l'a rendue invisible
        await asyncio.sleep(0.4)
        assert late.v['Discoverable']
        task.cancel()
        await bridge2.stop()
        fake.disconnect()

    try:
        asyncio.run(run())
    finally:
        daemon.terminate()
        os.unlink(conf.name)


def test_videos_listed_and_bt_gets_embedded_only(tmp_path, monkeypatch):
    """Vidéos : celles de data/videos remplacent les fournies ; l'appli Bluetooth n'a que les fournies."""
    from hikari import server
    web_v = tmp_path / 'web' / 'videos'
    user_v = tmp_path / 'data' / 'videos'
    web_v.mkdir(parents=True)
    user_v.mkdir(parents=True)
    (web_v / 'award_ton80.mp4').write_bytes(b'x')
    (web_v / 'winner.mp4').write_bytes(b'x')
    (user_v / 'winner.mp4').write_bytes(b'x')
    (user_v / 'notes.txt').write_text('pas une vidéo')
    monkeypatch.setattr(server, 'WEB', tmp_path / 'web')
    monkeypatch.setattr(server, 'USER_VIDEOS', user_v)
    v = server.list_videos()
    assert v == {'award_ton80': '/static/videos/award_ton80.mp4', 'winner': '/user-videos/winner.mp4'}

    class Bt:
        transport = 'bt'
    hub = server.Hub.__new__(server.Hub)
    hub.session = type('S', (), {'presets': [], 'cats': []})()
    hub.port, hub.hw_status = 8080, {}
    info = hub.info(Bt())
    assert info['videos'] == {'award_ton80': '/static/videos/award_ton80.mp4', 'winner': '/static/videos/winner.mp4'}
    assert hub.info()['videos']['winner'] == '/user-videos/winner.mp4'
