"""
Pilotes du ruban LED (WS2812B / WS2811 / SK6812, protocole WS281x).

  ws281x : bibliothèque rpi_ws281x (Pi 1 à 4). GPIO 10 (SPI, conseillé : pas besoin de root et
           ne gêne pas la sortie son jack), GPIO 18/12 (PWM : root, coupe le son jack) ou 21 (PCM).
  spi    : encodage maison sur /dev/spidev0.0 (GPIO 10). Marche aussi sur le Pi 5.
  none   : pas de LED (simulation : la cible virtuelle de l'écran les montre).

Tous reçoivent un tampon RGB (3 octets par LED) et réordonnent les couleurs eux-mêmes.
"""
from __future__ import annotations

import logging
import threading

log = logging.getLogger('hikari.leds')


class NullDriver:
    name = 'aucun'

    def __init__(self, count: int = 0, **_):
        self.count = count

    def show(self, buf: bytes):
        pass

    def close(self):
        pass


class Ws281xDriver:
    name = 'ws281x'

    def __init__(self, count: int, gpio: int = 10, order: str = 'GRB', freq: int = 800000, dma: int = 10,
                 invert: bool = False, **_):
        from rpi_ws281x import PixelStrip, ws      # pip install rpi_ws281x
        self.count = count
        channel = 1 if gpio in (13, 19, 41, 45, 53) else 0
        strip_type = getattr(ws, f'WS2811_STRIP_{order.upper()}', None)
        if strip_type is None:
            strip_type = getattr(ws, f'SK6812_STRIP_{order.upper()}', ws.WS2811_STRIP_GRB)
        self.strip = PixelStrip(count, gpio, freq, dma, invert, 255, channel, strip_type)
        self.strip.begin()
        log.info('rpi_ws281x : %d LED sur GPIO %d (%s)', count, gpio, order)

    def show(self, buf: bytes):
        s = self.strip
        set_rgb = s.setPixelColorRGB
        for i in range(self.count):
            j = 3 * i
            set_rgb(i, buf[j], buf[j + 1], buf[j + 2])
        s.show()

    def close(self):
        try:
            self.show(bytes(3 * self.count))
        except Exception:
            pass


def _ws_lut():
    """Chaque bit WS281x devient 3 bits SPI (1 -> 110, 0 -> 100) à 2,4 MHz."""
    lut = []
    for b in range(256):
        bits = 0
        for k in range(7, -1, -1):
            bits = (bits << 3) | (0b110 if (b >> k) & 1 else 0b100)
        lut.append(bits.to_bytes(3, 'big'))
    return lut


class SpiDriver:
    name = 'spi'

    def __init__(self, count: int, bus: int = 0, device: int = 0, order: str = 'GRB', speed: int = 2400000, **_):
        import spidev                              # pip install spidev
        self.count = count
        self.spi = spidev.SpiDev()
        self.spi.open(bus, device)
        self.spi.max_speed_hz = speed
        self.spi.mode = 0
        self.lut = _ws_lut()
        order = order.upper()
        self.perm = ['RGB'.index(ch) for ch in order if ch in 'RGB']
        self.white = 'W' in order
        log.info('SPI %d.%d : %d LED (%s)', bus, device, count, order)

    def show(self, buf: bytes):
        lut = self.lut
        out = bytearray(b'\x00')
        perm = self.perm
        for i in range(self.count):
            j = 3 * i
            px = buf[j:j + 3]
            for ch in perm:
                out += lut[px[ch]]
            if self.white:
                out += lut[0]
        out += bytes(48)                           # > 80 µs à zéro : les LED affichent
        self.spi.writebytes2(out)

    def close(self):
        try:
            self.show(bytes(3 * self.count))
            self.spi.close()
        except Exception:
            pass


def make_driver(kind: str, count: int, **opts):
    kind = (kind or 'none').lower()
    try:
        if kind == 'ws281x':
            return Ws281xDriver(count, **opts)
        if kind == 'spi':
            return SpiDriver(count, **opts)
    except Exception as exc:                       # pas sur un Pi, bibliothèque absente, droits…
        log.error('Pilote LED %s indisponible (%s) : LED désactivées', kind, exc)
    return NullDriver(count)


class ThreadedOutput:
    """Envoie les images au ruban dans un fil séparé : show() bloque quelques ms."""

    def __init__(self, driver):
        self.driver = driver
        self._buf = None
        self._cv = threading.Condition()
        self._stop = False
        self.thread = threading.Thread(target=self._run, name='leds', daemon=True)
        self.thread.start()

    def submit(self, buf: bytes):
        with self._cv:
            self._buf = buf
            self._cv.notify()

    def _run(self):
        while True:
            with self._cv:
                while self._buf is None and not self._stop:
                    self._cv.wait()
                if self._stop:
                    return
                buf, self._buf = self._buf, None
            try:
                self.driver.show(buf)
            except Exception as exc:
                log.error('Erreur LED : %s', exc)

    def close(self):
        with self._cv:
            self._stop = True
            self._cv.notify()
        self.driver.close()
