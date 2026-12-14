"""
Lecture de la matrice de la cible sur le GPIO du Raspberry Pi (même principe que RaspyDarts).

Une fléchette ne ferme son contact que 1 à 4 ms. Au lieu de balayer la matrice en boucle, on
attend un front montant :
  repos    toutes les colonnes (sorties) sont à 1, les lignes (entrées) en pull-down.
  impact   le noyau signale un front sur une ligne ; on cherche la colonne par moitiés
           (3 essais pour 7 colonnes) puis on la confirme seule. Le code est envoyé tout de suite.
  relâche  on attend que le contact soit ouvert depuis RELEASE secondes (rebonds ignorés).

Le code d'un segment est « ligne + colonne » collés, comme dans [SectionKeys] de RaspyDarts
(ligne GPIO 26, colonne GPIO 10 -> "2610").

Test sans le jeu :   python3 -m hikari.hw.matrix --test
Calibration console : python3 -m hikari.hw.matrix --learn   (la calibration se fait aussi à l'écran)
"""
from __future__ import annotations

import argparse
import logging
import queue
import threading
import time

log = logging.getLogger('hikari.matrix')


class GpioMatrix:
    def __init__(self, lines: list[int], columns: list[int], on_code, release: float = 0.020,
                 hold_max: float = 0.400, chip: int | None = None, mode: str = 'edge'):
        self.lines = list(lines)
        self.columns = list(columns)
        self.on_code = on_code
        self.release = release
        self.hold_max = hold_max
        self.chip = chip
        self.mode = mode
        self.events: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self.handle = None
        self._cbs = []
        self.thread = threading.Thread(target=self._run, name='matrix', daemon=True)

    # ------------------------------------------------------------------ GPIO
    def _open(self):
        import lgpio                                    # sudo apt install python3-lgpio
        self.lg = lgpio
        chips = [self.chip] if self.chip is not None else [0, 4]
        last = None
        for c in chips:
            try:
                self.handle = lgpio.gpiochip_open(c)
                break
            except Exception as exc:
                last = exc
        if self.handle is None:
            raise RuntimeError(f'gpiochip introuvable : {last}')
        lg = lgpio
        lg.group_claim_output(self.handle, self.columns, [1] * len(self.columns))
        self.all_high = (1 << len(self.columns)) - 1
        if self.mode == 'edge':
            for line in self.lines:
                lg.gpio_claim_alert(self.handle, line, lg.RISING_EDGE, lg.SET_PULL_DOWN)
                self._cbs.append(lg.callback(self.handle, line, lg.RISING_EDGE, self._edge))
        else:
            for line in self.lines:
                lg.gpio_claim_input(self.handle, line, lg.SET_PULL_DOWN)

    def _edge(self, chip, gpio, level, tick):
        self.events.put((gpio, time.monotonic()))

    def _write(self, bits: int):
        self.lg.group_write(self.handle, self.columns[0], bits, self.all_high)

    def _read(self, line: int) -> bool:
        return self.lg.gpio_read(self.handle, line) == 1

    def lit_by(self, line: int, bits: int) -> bool:
        self._write(bits)
        return self._read(line)

    def column_of(self, line: int):
        """Colonne fermée avec cette ligne, None si le contact s'est rouvert pendant la recherche."""
        cand = list(range(len(self.columns)))
        while len(cand) > 1:
            half = cand[:len(cand) // 2]
            if self.lit_by(line, sum(1 << i for i in half)):
                cand = half
            else:
                cand = cand[len(half):]
        found = self.columns[cand[0]] if self.lit_by(line, 1 << cand[0]) else None
        self._write(self.all_high)
        return found

    # ------------------------------------------------------------------ boucle
    def _wait_line(self):
        if self.mode == 'edge':
            try:
                line, t = self.events.get(timeout=0.5)
            except queue.Empty:
                return None
            return line, t
        # mode « poll » : balayage simple, si les alertes ne marchent pas
        while not self._stop.is_set():
            for line in self.lines:
                if self._read(line):
                    return line, time.monotonic()
            time.sleep(0.0004)
        return None

    def _flush(self):
        while True:
            try:
                self.events.get_nowait()
            except queue.Empty:
                return

    def _run(self):
        try:
            self._open()
        except Exception as exc:
            log.error('Matrice GPIO indisponible : %s', exc)
            return
        log.info('Matrice prête : lignes %s, colonnes %s (%s)', self.lines, self.columns, self.mode)
        while not self._stop.is_set():
            got = self._wait_line()
            if not got:
                continue
            line, t_edge = got
            column = self.column_of(line)
            if column is not None:
                self.on_code(f'{line}{column}', t_edge)
            opened = None
            while time.monotonic() - t_edge < self.hold_max:
                if self._read(line):
                    opened = None
                    if column is None:
                        column = self.column_of(line)
                        if column is not None:
                            self.on_code(f'{line}{column}', t_edge)
                elif opened is None:
                    opened = time.monotonic()
                elif time.monotonic() - opened >= self.release:
                    break
                time.sleep(0.0005)
            self._flush()

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        self._stop.set()
        try:
            for cb in self._cbs:
                cb.cancel()
            if self.handle is not None:
                self._write(0)
                self.lg.gpiochip_close(self.handle)
        except Exception:
            pass


def _main():
    from ..config import load_hardware
    ap = argparse.ArgumentParser(description='Test de la matrice de la cible')
    ap.add_argument('--test', action='store_true', help='affiche chaque fléchette')
    ap.add_argument('--learn', action='store_true', help='calibration dans la console')
    ap.add_argument('--config', default=None)
    args = ap.parse_args()
    hw = load_hardware(args.config)
    codes = {v: k for k, v in hw['keys'].items()}
    q = queue.Queue()
    m = GpioMatrix(hw['matrix']['lines'], hw['matrix']['columns'], lambda c, t: q.put(c),
                   mode=hw['matrix']['mode']).start()
    if args.learn:
        from ..board import ALL_SEGMENTS
        learned = {}
        print('Lancez une fléchette dans le segment demandé (Ctrl+C pour arrêter).')
        for seg in ALL_SEGMENTS:
            print(f'  -> {seg} ? ', end='', flush=True)
            code = q.get()
            learned[seg] = code
            print(code)
        print('\n[keys]')
        for k, v in learned.items():
            print(f'{k} = {v}')
        return
    print('Lancez des fléchettes (Ctrl+C pour arrêter)')
    try:
        while True:
            c = q.get()
            print(f'{c:>6}  ->  {codes.get(c, "?")}')
    except KeyboardInterrupt:
        m.stop()


if __name__ == '__main__':
    _main()
