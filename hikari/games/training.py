"""Entraînement : Half-It, Tour de l'horloge, Checkout."""
from __future__ import annotations

import math

from ..board import ZONES, ring_zones, sector_zones
from ..checkout import suggest
from ..colors import rgb, scale, GOLD, WHITE
from .base import Game, Option


def _dim_all():
    return {z: (0.0, 0.0, 0.0) for z in ZONES}


class HalfIt(Game):
    id = 'halfit'
    title = 'HALF-IT'
    category = 'training'
    layout = 'score'
    description = "Une cible par tour. Si aucune fléchette ne la touche, votre score est divisé par deux."
    options = [
        Option('start', 'Score de départ', [(0, '0'), (40, '40')], 40),
    ]
    fat_bull = False
    TARGETS = [15, 16, 'D', 17, 18, 'T', 19, 20, 'B']

    def setup(self, now):
        self.max_rounds = len(self.TARGETS)
        for p in self.players:
            p.score = self.opts['start']

    @property
    def target(self):
        return self.TARGETS[min(self.round, self.max_rounds) - 1]

    def target_label(self, t=None):
        t = self.target if t is None else t
        return {'D': 'DOUBLE', 'T': 'TRIPLE', 'B': 'BULL'}.get(t, str(t))

    def matches(self, hit):
        t = self.target
        if hit.is_miss:
            return False
        if t == 'D':
            return hit.ring == 'D'
        if t == 'T':
            return hit.ring == 'T'
        if t == 'B':
            return hit.is_bull
        return hit.number == t and not hit.is_bull

    def on_dart(self, hit, now):
        if not self.matches(hit):
            return 0
        pts = hit.points(False)
        self.player.score += pts
        self.player.points += pts
        self.note('CIBLE', 'good')
        return pts

    def on_turn_end(self, now):
        if not any(self.matches(h) for h in self.turn):
            p = self.player
            before = p.score
            p.score = p.score // 2
            self.message = 'HALF-IT'
            self.award('half')
            self.emit('halved', player=p.idx, before=before, after=p.score)

    def panel(self, now):
        nxt = self.TARGETS[self.round] if self.round < self.max_rounds else None
        return {'target': self.target_label(), 'next': self.target_label(nxt) if nxt is not None else None,
                'sequence': [self.target_label(t) for t in self.TARGETS], 'step': self.round - 1}

    def target_zones(self):
        t = self.target
        if t == 'D':
            return ring_zones('D')
        if t == 'T':
            return ring_zones('T')
        if t == 'B':
            return ['SB', 'DB']
        return sector_zones(t) + [f'E{t}']

    def led_scene(self, now):
        scene = _dim_all()
        pulse = 0.55 + 0.45 * math.sin(now * 5.0)
        c = scale(rgb(self.player.color), pulse if self.phase == 'throw' else 0.25)
        for z in self.target_zones():
            scene[z] = c
        return scene


class Clock(Game):
    id = 'clock'
    title = "TOUR DE L'HORLOGE"
    category = 'training'
    layout = 'score'
    description = "Touchez 1, 2, 3… jusqu'à 20 puis le bull, dans l'ordre. Le premier au bout gagne."
    options = [
        Option('mode', 'Zone à toucher', [('any', 'Tout le secteur'), ('double', 'Doubles'), ('triple', 'Triples')],
               'any'),
        Option('skip', 'Double / triple font sauter', [(False, 'Non'), (True, 'Oui (+2 / +3)')], False),
        Option('bull', 'Finir par le bull', [(True, 'Oui'), (False, 'Non')], True),
        Option('rounds', 'Limite de tours', [(0, 'Aucune'), (10, '10'), (15, '15'), (20, '20')], 0),
    ]

    def setup(self, now):
        self.targets = list(range(1, 21)) + ([25] if self.opts['bull'] else [])
        self.max_rounds = self.opts['rounds']
        for p in self.players:
            p.data['pos'] = 0

    def target_of(self, p):
        pos = p.data['pos']
        return self.targets[pos] if pos < len(self.targets) else None

    def matches(self, hit, t):
        if t is None or hit.is_miss:
            return False
        if t == 25:
            return hit.is_bull if self.opts['mode'] != 'double' else hit.ring == 'DB'
        if hit.number != t or hit.is_bull:
            return False
        mode = self.opts['mode']
        if mode == 'double':
            return hit.ring == 'D'
        if mode == 'triple':
            return hit.ring == 'T'
        return True

    def on_dart(self, hit, now):
        p = self.player
        t = self.target_of(p)
        if not self.matches(hit, t):
            return 0
        step = 1
        if self.opts['skip'] and self.opts['mode'] == 'any' and t != 25:
            step = hit.mult
        p.data['pos'] = min(len(self.targets), p.data['pos'] + step)
        p.score = p.data['pos']
        p.points += step
        self.note('+%d' % step, 'good')
        if p.data['pos'] >= len(self.targets):
            self.win([p.idx], 'finished')
        return step

    def on_round_limit(self, now):
        self.finish(self.best_by(lambda p: p.data['pos']), now, 'rounds')

    def target_label(self, t):
        if t is None:
            return 'FINI'
        if t == 25:
            return 'BULL'
        prefix = {'double': 'D', 'triple': 'T'}.get(self.opts['mode'], '')
        return f'{prefix}{t}'

    def panel(self, now):
        p = self.player
        t = self.target_of(p)
        pos = p.data['pos']
        nxt = self.targets[pos + 1] if pos + 1 < len(self.targets) else None
        return {'target': self.target_label(t), 'next': self.target_label(nxt) if nxt else None,
                'progress': pos, 'total': len(self.targets)}

    def player_extra(self, p):
        t = self.target_of(p)
        return {'sub': f"CIBLE {self.target_label(t)}", 'progress': p.data['pos'], 'total': len(self.targets)}

    def zones_for(self, t):
        if t is None:
            return []
        if t == 25:
            return ['SB', 'DB'] if self.opts['mode'] != 'double' else ['DB']
        mode = self.opts['mode']
        if mode == 'double':
            return [f'D{t}']
        if mode == 'triple':
            return [f'T{t}']
        return sector_zones(t)

    def led_scene(self, now):
        scene = _dim_all()
        for o in self.players:                  # où en sont les autres : sur l'anneau des numéros
            t = self.target_of(o)
            if t and t != 25 and o is not self.player:
                scene[f'E{t}'] = scale(rgb(o.color), 0.25)
        p = self.player
        t = self.target_of(p)
        pulse = 0.55 + 0.45 * math.sin(now * 5.0)
        k = pulse if self.phase == 'throw' else 0.25
        for z in self.zones_for(t):
            scene[z] = scale(rgb(p.color), k)
        if t and t != 25:
            scene[f'E{t}'] = scale(WHITE, 0.5 * k)
        pos = p.data['pos']
        if pos + 1 < len(self.targets):
            for z in self.zones_for(self.targets[pos + 1]):
                scene[z] = scale(WHITE, 0.07)
        return scene


BOGEY_DOUBLE = {159, 162, 163, 165, 166, 168, 169}


class CheckoutTrainer(Game):
    id = 'checkout'
    title = 'CHECKOUT'
    category = 'training'
    layout = 'score'
    description = "Un finish tiré au sort à chaque tour : terminez-le en 3 fléchettes. La cible vous montre le chemin."
    options = [
        Option('range', 'Finishs', [('2-40', '2 à 40'), ('41-80', '41 à 80'), ('81-120', '81 à 120'),
                                    ('121-170', '121 à 170'), ('2-170', '2 à 170')], '41-80'),
        Option('out', 'Sortie', [('double', 'Double'), ('master', 'Master'), ('open', 'Libre')], 'double'),
        Option('rounds', 'Tours', [(10, '10'), (15, '15'), (20, '20')], 10),
        Option('hints', 'Afficher le chemin', [(True, 'Oui'), (False, 'Non')], True),
    ]
    fat_bull = False

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        for p in self.players:
            p.data['total'] = 0
            p.data['tries'] = 0
        self._new_target()

    def _new_target(self):
        lo, hi = (int(x) for x in self.opts['range'].split('-'))
        out = self.opts['out']
        for _ in range(200):
            t = self.rng.randint(lo, hi)
            if out == 'double' and t in BOGEY_DOUBLE:
                continue
            if suggest(t, 3, out, False):
                self.target = t
                return
        self.target = lo

    def on_round_start(self, now):
        self._new_target()

    def on_turn_start(self, now):
        self.player.data['remaining'] = self.target
        self.player.data['tries'] += 1

    def on_dart(self, hit, now):
        p = self.player
        rem = p.data['remaining']
        pts = hit.points(False)
        new = rem - pts
        out = self.opts['out']
        ok_out = {'double': hit.is_double, 'master': hit.is_double or hit.is_triple, 'open': True}[out]
        if hit.is_miss:
            return 0
        if new < 0 or (new == 1 and out != 'open') or (new == 0 and not ok_out):
            self.message = 'BUST'
            self.note('BUST', 'bad')
            self.emit('bust', player=p.idx)
            self.led('bust')
            self.end_turn()
            return 0
        p.data['remaining'] = new
        p.points += pts
        if new == 0:
            p.score += 1
            p.data['total'] += self.target
            self.message = 'CHECK OUT'
            self.note('CHECK OUT', 'good')
            self.award('checkout')
            self.end_turn()
        return pts

    def on_round_limit(self, now):
        self.finish(self.best_by(lambda p: (p.score, p.data['total'])), now, 'rounds')

    def ranking(self):
        return sorted(range(len(self.players)),
                      key=lambda i: (-self.players[i].score, -self.players[i].data['total']))

    def path(self):
        p = self.player
        if self.phase != 'throw' or not self.opts['hints']:
            return ()
        return suggest(p.data.get('remaining', self.target), 3 - len(self.turn), self.opts['out'], False)

    def panel(self, now):
        return {'target': str(self.target), 'remaining': self.player.data.get('remaining', self.target),
                'checkout': [h.label for h in self.path()]}

    def player_extra(self, p):
        return {'sub': f"{p.score} / {p.data['tries']} RÉUSSIS"}

    def led_scene(self, now):
        scene = _dim_all()
        pulse = 0.55 + 0.45 * math.sin(now * 6.0)
        for i, h in enumerate(self.path()):
            c = scale(GOLD, pulse) if i == 0 else scale(WHITE, 0.22)
            for z in h.zones():
                scene[z] = c
        return scene
