"""Lecteur de matrice testé avec un faux lgpio (pas besoin de Raspberry)."""
import os
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class FakeLgpio(types.ModuleType):
    RISING_EDGE = 1
    FALLING_EDGE = 2
    SET_PULL_DOWN = 4
    SET_PULL_UP = 8

    def __init__(self):
        super().__init__('lgpio')
        self.cols = []
        self.levels = {}
        self.closed = None          # (ligne, colonne) fermé
        self.cbs = {}

    def gpiochip_open(self, c):
        return 1

    def gpiochip_close(self, h):
        pass

    def group_claim_output(self, h, gpios, levels):
        self.cols = list(gpios)
        for g, l in zip(gpios, levels):
            self.levels[g] = l

    def group_write(self, h, leader, bits, mask):
        for i, g in enumerate(self.cols):
            self.levels[g] = (bits >> i) & 1

    def gpio_claim_alert(self, h, g, e, f=0):
        pass

    def gpio_claim_input(self, h, g, f=0):
        pass

    def callback(self, h, g, e, fn):
        self.cbs[g] = fn
        return types.SimpleNamespace(cancel=lambda: None)

    def gpio_read(self, h, g):
        c = self.closed
        return 1 if c and c[0] == g and self.levels.get(c[1]) else 0

    def dart(self, line, col, ms=2.0):
        self.closed = (line, col)
        self.cbs[line](0, line, 1, 0)
        time.sleep(ms / 1000)
        self.closed = None


def test_matrix_finds_every_column():
    fake = FakeLgpio()
    sys.modules['lgpio'] = fake
    from hikari.hw.matrix import GpioMatrix
    got = []
    lines = [4, 5, 6, 12, 13, 16, 17, 22, 26, 27]
    cols = [18, 19, 20, 21, 23, 24, 25]
    m = GpioMatrix(lines, cols, lambda code, t: got.append(code), release=0.01).start()
    time.sleep(0.1)
    expected = []
    for line in (4, 27, 13):
        for col in cols:
            fake.dart(line, col)
            expected.append(f'{line}{col}')
            time.sleep(0.03)
    time.sleep(0.1)
    m.stop()
    assert got == expected


def test_preset_carte_directe_ed310():
    """Carte directe ED310 : 20 GPIO distincts, aucun conflit avec les LED (GPIO 12), codes sans ambiguïté."""
    from pathlib import Path
    from hikari.config import load_hardware
    hw = load_hardware(Path(__file__).resolve().parent.parent / 'config' / 'presets' / 'ed310-carte-directe.ini')
    lines, cols = hw['matrix']['lines'], hw['matrix']['columns']
    assert sorted(lines + cols) == sorted({2, 3, 4, 17, 27, 22, 23, 24, 10, 9, 25, 11, 8, 7, 5, 6, 13, 16, 26, 20})
    assert hw['leds']['gpio'] == 12 and 12 not in lines + cols
    assert not any(v.isdigit() for v in hw['buttons'].values())     # aucun bouton GPIO sur les pins de la matrice
    codes = [f'{l}{c}' for l in lines for c in cols]
    assert len(set(codes)) == len(codes) == 100
