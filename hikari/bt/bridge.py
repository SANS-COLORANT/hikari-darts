"""Pont Bluetooth entre la borne et l'appli Android HIKARI.

Le Raspberry s'annonce en Bluetooth classique sous le nom « HIKARI DARTS » avec un profil série
(SPP, RFCOMM). L'appli s'y connecte sans appairage ni Wi-Fi, puis échange les mêmes messages JSON
que la télécommande web (voir frames.py). Tout passe par BlueZ via D-Bus (module dbus-fast).

Pas de « from __future__ import annotations » ici : dbus-fast lit les signatures D-Bus
dans les annotations ('o', 'h', 's'…).
"""
import asyncio
import logging
import socket
from collections import deque

from . import frames

log = logging.getLogger('hikari.bt')

SPP_UUID = '00001101-0000-1000-8000-00805f9b34fb'
PROFILE_PATH = '/fr/hikari/bt/profile'
AGENT_PATH = '/fr/hikari/bt/agent'
MAX_PENDING = 400

try:                                    # dbus-fast (recommandé) ou dbus-next (même interface)
    from dbus_fast import BusType, Message, MessageType, Variant
    from dbus_fast.aio import MessageBus
    from dbus_fast.service import ServiceInterface, method
    HAVE_DBUS = True
except ImportError:                     # pragma: no cover - dépend de la machine
    try:
        from dbus_next import BusType, Message, MessageType, Variant
        from dbus_next.aio import MessageBus
        from dbus_next.service import ServiceInterface, method
        HAVE_DBUS = True
    except ImportError:
        HAVE_DBUS = False


def message_kind(text: str) -> str:
    """Type d'un message JSON sortant sans le décoder ({"t": "state", ...} -> 'state')."""
    head = text[:24]
    for kind in ('state', 'leds', 'events', 'info', 'pong'):
        if f'"t": "{kind}"' in head or f'"t":"{kind}"' in head:
            return kind
    return 'other'


class BtClient:
    """Un téléphone connecté. Le Hub l'utilise comme un WebSocket (send_str), sans jamais attendre :
    les messages partent dans une file vidée par une tâche d'écriture. Un nouvel état remplace
    l'état encore en attente, et l'aperçu des LED ne garde que la dernière image."""

    transport = 'bt'

    def __init__(self, hub, reader, writer, name='téléphone'):
        self.hub = hub
        self.reader = reader
        self.writer = writer
        self.name = name
        self.pending: deque = deque()
        self.wake = asyncio.Event()
        self.closed = False

    async def send_str(self, text: str):
        if self.closed:
            raise ConnectionError('client Bluetooth fermé')
        kind = message_kind(text)
        if kind == 'leds':
            self.pending = deque(p for p in self.pending if p[0] != 'leds')
        elif kind == 'state' and self.pending and self.pending[-1][0] == 'state':
            self.pending.pop()
        self.pending.append((kind, text))
        if len(self.pending) > MAX_PENDING:
            self.abort()
            raise ConnectionError('client Bluetooth bloqué')
        self.wake.set()

    def abort(self):
        if not self.closed:
            self.closed = True
            self.wake.set()
            try:
                self.writer.close()
            except Exception:
                pass

    async def _write_loop(self):
        while not self.closed:
            await self.wake.wait()
            self.wake.clear()
            while self.pending and not self.closed:
                _, text = self.pending.popleft()
                self.writer.write(frames.encode(text))
                await self.writer.drain()

    async def _read_loop(self):
        while not self.closed:
            head = await self.reader.readexactly(frames.HEADER.size)
            kind, n = frames.HEADER.unpack(head)
            if n > frames.MAX_FRAME:
                raise ValueError('trame trop grande')
            payload = await self.reader.readexactly(n)
            self.hub.receive(self, frames.decode(kind, payload))

    async def serve(self):
        self.hub.attach(self, view='remote')
        writer_task = asyncio.ensure_future(self._write_loop())
        reader_task = None
        try:
            await self.hub.greet(self)
            reader_task = asyncio.ensure_future(self._read_loop())
            done, _ = await asyncio.wait({reader_task, writer_task}, return_when=asyncio.FIRST_COMPLETED)
            for t in done:
                if not t.cancelled() and t.exception() is not None:
                    raise t.exception()
        except (asyncio.IncompleteReadError, ConnectionError, OSError) as e:
            log.info('Bluetooth : %s déconnecté (%s)', self.name, e.__class__.__name__)
        except Exception:
            log.exception('Bluetooth : erreur avec %s', self.name)
        finally:
            self.abort()
            for t in (writer_task, reader_task):
                if t is not None:
                    t.cancel()
            self.hub.detach(self)


def _interfaces(bridge):
    """Objets D-Bus appelés par BlueZ : profil série (connexions entrantes) et agent d'appairage."""

    class Profile(ServiceInterface):
        def __init__(self):
            super().__init__('org.bluez.Profile1')

        @method()
        def Release(self):
            pass

        @method()
        def NewConnection(self, device: 'o', fd: 'h', properties: 'a{sv}'):
            bridge.on_connection(device, fd)

        @method()
        def RequestDisconnection(self, device: 'o'):
            bridge.drop(device)

    class Agent(ServiceInterface):
        """Accepte tout appairage sans code (la borne n'a ni clavier ni écran de saisie)."""

        def __init__(self):
            super().__init__('org.bluez.Agent1')

        @method()
        def Release(self):
            pass

        @method()
        def RequestPinCode(self, device: 'o') -> 's':
            bridge.trust_later(device)
            return '0000'

        @method()
        def DisplayPinCode(self, device: 'o', pincode: 's'):
            pass

        @method()
        def RequestPasskey(self, device: 'o') -> 'u':
            bridge.trust_later(device)
            return 0

        @method()
        def DisplayPasskey(self, device: 'o', passkey: 'u', entered: 'q'):
            pass

        @method()
        def RequestConfirmation(self, device: 'o', passkey: 'u'):
            bridge.trust_later(device)

        @method()
        def RequestAuthorization(self, device: 'o'):
            bridge.trust_later(device)

        @method()
        def AuthorizeService(self, device: 'o', uuid: 's'):
            pass

        @method()
        def Cancel(self):
            pass

    return Profile(), Agent()


class BluetoothBridge:
    def __init__(self, hub, name='HIKARI DARTS', channel=22, uuid=SPP_UUID, bus_address=None):
        self.hub = hub
        self.bus_address = bus_address          # tests : faux BlueZ sur un bus de session
        self.name = name
        self.channel = channel
        self.uuid = uuid
        self.bus = None
        self.adapter = None
        self.clients: dict[str, BtClient] = {}
        self.ready = False

    # ------------------------------------------------------------------ BlueZ (appels D-Bus directs)
    async def _call(self, path, iface, member, signature='', body=()):
        reply = await self.bus.call(Message(destination='org.bluez', path=path, interface=iface,
                                            member=member, signature=signature, body=list(body)))
        if reply.message_type == MessageType.ERROR:
            raise RuntimeError(f'{member} : {reply.error_name} {reply.body[0] if reply.body else ""}'.strip())
        return reply.body

    async def _set(self, path, iface, prop, sig, value):
        await self._call(path, 'org.freedesktop.DBus.Properties', 'Set', 'ssv', [iface, prop, Variant(sig, value)])

    async def _get(self, path, iface, prop):
        body = await self._call(path, 'org.freedesktop.DBus.Properties', 'Get', 'ss', [iface, prop])
        return body[0].value

    async def _find_adapter(self):
        objects = (await self._call('/', 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects'))[0]
        for path in sorted(objects):
            if 'org.bluez.Adapter1' in objects[path]:
                return path
        return None

    async def run(self, retry=5.0, check=20.0):
        """Démarre le Bluetooth puis le garde visible. Sur un Pi 3, l'adaptateur (hciuart) apparaît souvent
        quelques secondes après le serveur, et bluetoothd peut redémarrer : on réessaie sans fin."""
        if not HAVE_DBUS:
            log.warning('Bluetooth désactivé : installez dbus-fast (sudo apt install python3-dbus-fast)')
            return
        waiting = False
        while True:
            if not self.ready:
                if await self.start(quiet=waiting):
                    waiting = False
                elif not waiting:
                    log.warning('Bluetooth pas encore prêt : nouvel essai toutes les %g s', retry)
                    waiting = True
            else:
                A = 'org.bluez.Adapter1'
                try:
                    if not await self._get(self.adapter, A, 'Powered'):
                        await self._set(self.adapter, A, 'Powered', 'b', True)
                    if not await self._get(self.adapter, A, 'Discoverable'):
                        await self._set(self.adapter, A, 'Discoverable', 'b', True)
                        log.info('Bluetooth : de nouveau visible')
                except Exception as e:
                    log.warning('Bluetooth perdu (%s) : on le relance', e)
                    self._drop_bus()
            await asyncio.sleep(check if self.ready else retry)

    def _drop_bus(self):
        self.ready = False
        if self.bus is not None:
            try:
                self.bus.disconnect()
            except Exception:
                pass
            self.bus = None

    async def start(self, quiet=False):
        if not HAVE_DBUS:
            log.warning('Bluetooth désactivé : installez dbus-fast (sudo apt install python3-dbus-fast)')
            return False
        warn = log.debug if quiet else log.warning
        self._drop_bus()                         # nouvel essai : connexion D-Bus neuve
        try:
            if self.bus_address:
                self.bus = await MessageBus(bus_address=self.bus_address, negotiate_unix_fd=True).connect()
            else:
                self.bus = await MessageBus(bus_type=BusType.SYSTEM, negotiate_unix_fd=True).connect()
            self.adapter = await self._find_adapter()
            if not self.adapter:
                warn('Bluetooth : aucun adaptateur trouvé (service bluetooth arrêté, ou puce pas encore prête)')
                self._drop_bus()
                return False
            A = 'org.bluez.Adapter1'
            try:
                await self._set(self.adapter, A, 'Powered', 'b', True)
            except Exception as e:
                warn('Bluetooth : impossible d\'allumer l\'adaptateur (%s). Essayez : sudo rfkill unblock bluetooth', e)
                self._drop_bus()
                return False
            await self._set(self.adapter, A, 'Alias', 's', self.name)
            for prop, sig, val in (('DiscoverableTimeout', 'u', 0), ('PairableTimeout', 'u', 0),
                                   ('Pairable', 'b', True), ('Discoverable', 'b', True)):
                try:
                    await self._set(self.adapter, A, prop, sig, val)
                except Exception as e:
                    log.warning('Bluetooth : %s non réglé (%s)', prop, e)

            profile, agent = _interfaces(self)
            self.bus.export(PROFILE_PATH, profile)
            self.bus.export(AGENT_PATH, agent)
            AM = 'org.bluez.AgentManager1'
            try:
                await self._call('/org/bluez', AM, 'RegisterAgent', 'os', [AGENT_PATH, 'NoInputNoOutput'])
                await self._call('/org/bluez', AM, 'RequestDefaultAgent', 'o', [AGENT_PATH])
            except Exception as e:      # un autre agent (bureau) peut déjà être là : pas bloquant
                log.info('Bluetooth : agent d\'appairage non enregistré (%s)', e)
            await self._call('/org/bluez', 'org.bluez.ProfileManager1', 'RegisterProfile', 'osa{sv}', [
                PROFILE_PATH, self.uuid, {
                    'Name': Variant('s', self.name),
                    'Role': Variant('s', 'server'),
                    'Channel': Variant('q', int(self.channel)),
                    'RequireAuthentication': Variant('b', False),
                    'RequireAuthorization': Variant('b', False),
                }])
            self.ready = True
            log.info('Bluetooth prêt : « %s », profil série canal %s', self.name, self.channel)
            return True
        except Exception:
            if quiet:
                log.debug('Bluetooth indisponible', exc_info=True)
            else:
                log.exception('Bluetooth indisponible')
            self._drop_bus()
            return False

    async def stop(self):
        for c in list(self.clients.values()):
            c.abort()
        if self.bus is not None:
            try:
                if self.ready:
                    await self._call('/org/bluez', 'org.bluez.ProfileManager1', 'UnregisterProfile', 'o',
                                     [PROFILE_PATH])
            except Exception:
                pass
            self.bus.disconnect()
            self.bus = None

    # ------------------------------------------------------------------ connexions
    def on_connection(self, device_path: str, fd: int):
        try:
            sock = socket.socket(fileno=fd)
            sock.setblocking(False)
        except OSError:
            log.exception('Bluetooth : connexion entrante illisible')
            return
        asyncio.ensure_future(self._serve(device_path, sock))

    def drop(self, device_path: str):
        c = self.clients.get(device_path)
        if c:
            c.abort()

    def trust_later(self, device_path: str):
        asyncio.ensure_future(self._trust(device_path))

    async def _trust(self, device_path):
        try:
            await self._set(device_path, 'org.bluez.Device1', 'Trusted', 'b', True)
        except Exception:
            pass

    async def _device_name(self, device_path):
        try:
            return await self._get(device_path, 'org.bluez.Device1', 'Alias')
        except Exception:
            return device_path.rsplit('/', 1)[-1]

    async def _serve(self, device_path, sock):
        old = self.clients.pop(device_path, None)
        if old:
            old.abort()
        try:
            reader, writer = await asyncio.open_connection(sock=sock)
        except Exception:
            log.exception('Bluetooth : ouverture de la connexion')
            sock.close()
            return
        name = await self._device_name(device_path)
        await self._trust(device_path)
        client = BtClient(self.hub, reader, writer, name)
        self.clients[device_path] = client
        log.info('Bluetooth : %s connecté', name)
        try:
            await client.serve()
        finally:
            if self.clients.get(device_path) is client:
                del self.clients[device_path]
