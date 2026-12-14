"""
Boutons physiques reliés au GPIO (entre la broche et la masse, pull-up interne).
Les boutons d'origine de la cible qui passent par la matrice se déclarent avec « m:CODE »
dans [buttons] (voir hardware.ini) : ils sont traités par la session, pas ici.
"""
from __future__ import annotations

import logging
import time

log = logging.getLogger('hikari.buttons')


class GpioButtons:
    def __init__(self, pins: dict[str, int], on_action, chip: int | None = None, debounce_us: int = 30000):
        self.pins = pins                 # action -> GPIO
        self.on_action = on_action
        self.chip = chip
        self.debounce_us = debounce_us
        self.handle = None
        self._cbs = []
        self._last = {}

    def start(self):
        if not self.pins:
            return self
        try:
            import lgpio
            self.lg = lgpio
            for c in ([self.chip] if self.chip is not None else [0, 4]):
                try:
                    self.handle = lgpio.gpiochip_open(c)
                    break
                except Exception:
                    continue
            by_pin = {pin: action for action, pin in self.pins.items()}
            self.by_pin = by_pin
            for pin in by_pin:
                try:
                    lgpio.gpio_claim_alert(self.handle, pin, lgpio.FALLING_EDGE, lgpio.SET_PULL_UP)
                    try:
                        lgpio.gpio_set_debounce_micros(self.handle, pin, self.debounce_us)
                    except Exception:
                        pass
                    self._cbs.append(lgpio.callback(self.handle, pin, lgpio.FALLING_EDGE, self._press))
                except Exception as exc:
                    log.error('Bouton %s sur GPIO %d indisponible : %s', by_pin[pin], pin, exc)
            log.info('Boutons GPIO : %s', self.pins)
        except Exception as exc:
            log.error('Boutons GPIO indisponibles : %s', exc)
        return self

    def _press(self, chip, gpio, level, tick):
        now = time.monotonic()
        if now - self._last.get(gpio, 0) < 0.18:
            return
        self._last[gpio] = now
        action = self.by_pin.get(gpio)
        if action:
            self.on_action(action)

    def stop(self):
        for cb in self._cbs:
            try:
                cb.cancel()
            except Exception:
                pass
