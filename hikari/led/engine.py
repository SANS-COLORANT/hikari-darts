"""
Moteur LED : compose à chaque image la scène de fond (jeu, menus…) et les effets temporaires,
applique luminosité, correction gamma et limite de courant, puis envoie au ruban.
"""
from __future__ import annotations

import asyncio
import base64
import logging
import time

from ..board import NB_ZONES, ZONE_INDEX
from .drivers import ThreadedOutput, NullDriver
from .effects import black_frame
from .mapping import LedMap

log = logging.getLogger('hikari.leds')


def _b(v: float) -> int:
    return 255 if v >= 255 else (0 if v <= 0 else int(v))


class LedEngine:
    def __init__(self, driver=None, ledmap: LedMap | None = None, fps: int = 40, brightness: float = 0.6,
                 max_ma: int = 3000, ma_per_channel: float = 20.0, gamma: float = 2.2):
        self.driver = driver or NullDriver()
        self.output = ThreadedOutput(self.driver)
        self.ledmap = ledmap or LedMap()
        self.fps = fps
        self.max_ma = max_ma
        self.ma_per_channel = ma_per_channel
        self.gamma = gamma
        self.set_brightness(brightness)
        self.effects = []
        self.scene_fn = None            # now -> dict zone->couleur, ou liste par zone
        self.raw_fn = None              # now -> tampon brut (assistant de correspondance, tests)
        self.frame = black_frame()      # dernière image (pour l'aperçu à l'écran)
        self.current_ma = 0.0
        self.limited = False
        self.frame_ms = 0.0
        self._task = None

    def set_brightness(self, b: float):
        self.brightness = max(0.0, min(1.0, float(b)))
        g = self.gamma
        self.lut = bytes(int(round(255 * ((v / 255.0) ** g) * self.brightness)) for v in range(256))

    def set_map(self, ledmap: LedMap):
        self.ledmap = ledmap

    def add(self, effects):
        self.effects.extend(effects)
        if len(self.effects) > 40:
            self.effects = self.effects[-40:]

    def clear_effects(self):
        self.effects = []

    # ------------------------------------------------------------------ calcul d'une image
    def compose(self, now: float) -> list:
        scene = self.scene_fn(now) if self.scene_fn else None
        if isinstance(scene, dict):
            frame = black_frame()
            for z, c in scene.items():
                i = ZONE_INDEX.get(z)
                if i is not None:
                    frame[i] = [float(c[0]), float(c[1]), float(c[2])]
        elif scene is None:
            frame = black_frame()
        else:
            frame = scene
        alive = []
        for fx in self.effects:
            try:
                fx.apply(frame, now)
            except Exception as exc:
                log.debug('effet %s : %s', fx, exc)
                continue
            if not fx.done(now):
                alive.append(fx)
        self.effects = alive
        return frame

    def limit(self, buf: bytearray) -> bytearray:
        n = len(buf) // 3
        total = sum(buf) / 255.0 * self.ma_per_channel
        idle = n * 1.0
        self.current_ma = total + idle
        if self.max_ma and self.current_ma > self.max_ma and total > 0:
            k = max(0.0, (self.max_ma - idle) / total)
            table = bytes(int(v * k) for v in range(256))
            buf = bytearray(buf.translate(table))
            self.limited = True
            self.current_ma = self.max_ma
        else:
            self.limited = False
        return buf

    def render(self, now: float) -> bytes:
        t0 = time.perf_counter()
        if self.raw_fn is not None:
            raw = bytearray(self.raw_fn(now))
            buf = bytearray(raw.translate(self.lut))
            self.frame = black_frame()
        else:
            frame = self.compose(now)
            self.frame = frame
            lut = self.lut
            zone_bytes = [(lut[_b(c[0])], lut[_b(c[1])], lut[_b(c[2])]) for c in frame]
            buf = self.ledmap.render(zone_bytes)
        buf = self.limit(buf)
        self.frame_ms = (time.perf_counter() - t0) * 1000
        return bytes(buf)

    def preview(self) -> str:
        """Image courante par zone (avant luminosité), en base64, pour la cible virtuelle."""
        out = bytearray(3 * NB_ZONES)
        for i, c in enumerate(self.frame):
            out[3 * i] = min(255, max(0, int(c[0])))
            out[3 * i + 1] = min(255, max(0, int(c[1])))
            out[3 * i + 2] = min(255, max(0, int(c[2])))
        return base64.b64encode(bytes(out)).decode()

    # ------------------------------------------------------------------ boucle
    async def run(self):
        period = 1.0 / max(5, self.fps)
        next_t = time.monotonic()
        while True:
            now = time.monotonic()
            try:
                self.output.submit(self.render(now))
            except Exception as exc:
                log.exception('image LED : %s', exc)
            next_t += period
            delay = next_t - time.monotonic()
            if delay < 0:
                next_t = time.monotonic()
                delay = 0
            await asyncio.sleep(delay)

    def start(self):
        self._task = asyncio.get_event_loop().create_task(self.run())

    def close(self):
        if self._task:
            self._task.cancel()
        self.output.close()
