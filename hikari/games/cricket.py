"""Cricket : standard, cut-throat, sans points, numéros classiques ou tirés au sort (affichés en LED)."""
from __future__ import annotations

import math

from ..board import sector_zones
from ..colors import rgb, scale, GOLD, WHITE
from .base import Game, Option


class Cricket(Game):
    id = 'cricket'
    title = 'CRICKET'
    category = 'classic'
    layout = 'cricket'
    description = "Fermez 20 à 15 et le bull (3 marques), puis marquez sur les numéros encore ouverts chez l'adversaire."
    options = [
        Option('mode', 'Règle', [('standard', 'Standard'), ('cutthroat', 'Cut-throat'), ('noscore', 'Sans points')],
               'standard', 'Cut-throat : vos points vont aux adversaires, le plus bas gagne'),
        Option('numbers', 'Numéros', [('classic', '15 à 20 + bull'), ('random', 'Tirés au sort (LED)')], 'classic'),
        Option('rounds', 'Limite de tours', [(0, 'Aucune'), (15, '15'), (20, '20'), (25, '25')], 20),
    ]
    fat_bull = False

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        if self.opts['numbers'] == 'random':
            nums = sorted(self.rng.sample(range(1, 21), 6), reverse=True)
        else:
            nums = [20, 19, 18, 17, 16, 15]
        self.numbers = nums + [25]
        for p in self.players:
            p.data['marks'] = {n: 0 for n in self.numbers}
            p.data['turn_marks'] = 0
        self.title = {'standard': 'CRICKET', 'cutthroat': 'CUT-THROAT', 'noscore': 'CRICKET'}[self.opts['mode']]

    def subtitle(self):
        parts = []
        if self.opts['mode'] == 'noscore':
            parts.append('SANS POINTS')
        if self.opts['numbers'] == 'random':
            parts.append('NUMÉROS ALÉATOIRES')
        return ' · '.join(parts)

    def on_turn_start(self, now):
        self.player.data['turn_marks'] = 0
        self.player.data['turn_start_marks'] = dict(self.player.data['marks'])

    def closed_by_all(self, n) -> bool:
        return all(p.data['marks'][n] >= 3 for p in self.players if not p.eliminated)

    def value(self, n) -> int:
        return 25 if n == 25 else n

    def on_dart(self, hit, now):
        p = self.player
        n = hit.number
        if hit.is_miss or n not in self.numbers:
            return 0
        m = hit.mult
        own = p.data['marks'][n]
        closing = min(m, max(0, 3 - own))
        extra = m - closing
        p.data['marks'][n] = own + closing
        effective = closing
        pts = 0
        mode = self.opts['mode']
        if extra > 0:
            if mode == 'standard':
                if any(o.data['marks'][n] < 3 for o in self.players if o is not p):
                    pts = extra * self.value(n)
                    p.score += pts
                    effective += extra
            elif mode == 'cutthroat':
                victims = [o for o in self.players if o is not p and o.data['marks'][n] < 3]
                if victims:
                    give = extra * self.value(n)
                    for o in victims:
                        o.score += give
                    effective += extra
                    pts = give
        p.marks += effective
        p.data['turn_marks'] += effective
        if effective:
            self._quality = 'good'
            if own < 3 <= p.data['marks'][n]:
                self.note('FERMÉ', 'good')
                self.emit('closed', player=p.idx, number=n, all=self.closed_by_all(n))
            self.emit('mark', player=p.idx, number=n, marks=min(3, p.data['marks'][n]), added=closing)
        else:
            self.note('', 'neutral')
        self._check_win(now)
        return pts

    def _all_closed(self, p) -> bool:
        return all(p.data['marks'][n] >= 3 for n in self.numbers)

    def _check_win(self, now):
        p = self.player
        if not self._all_closed(p):
            return
        others = [o.score for o in self.players if o is not p]
        mode = self.opts['mode']
        if mode == 'noscore' or not others:
            ok = True
        elif mode == 'standard':
            ok = p.score >= max(others)
        else:
            ok = p.score <= min(others)
        if ok:
            self.win([p.idx], 'closed')

    def on_turn_end(self, now):
        p = self.player
        hits = self.turn
        start = p.data.get('turn_start_marks', {})
        if len(hits) == 3 and all(h.ring == 'T' and h.number in self.numbers and h.number != 25 for h in hits) \
                and len({h.number for h in hits}) == 3 and all(start.get(h.number, 0) == 0 for h in hits):
            self.award('white_horse')
            return
        if len(hits) == 3 and all(h.is_bull for h in hits):
            self.award('hat_trick')
            return
        tm = p.data['turn_marks']
        if tm >= 5:
            self.award(f'marks{min(9, tm)}')

    def on_round_limit(self, now):
        mode = self.opts['mode']
        if mode == 'cutthroat':
            self.finish(self.best_by(lambda p: (p.score, -p.marks), reverse=True), now, 'rounds')
        elif mode == 'noscore':
            self.finish(self.best_by(lambda p: p.marks), now, 'rounds')
        else:
            self.finish(self.best_by(lambda p: (p.score, p.marks)), now, 'rounds')

    def ranking(self):
        if self.opts['mode'] == 'cutthroat':
            return sorted(range(len(self.players)), key=lambda i: (self.players[i].score, -self.players[i].marks))
        return sorted(range(len(self.players)), key=lambda i: (-self.players[i].score, -self.players[i].marks))

    def panel(self, now):
        rows = []
        for n in self.numbers:
            rows.append({'number': n, 'label': 'BULL' if n == 25 else str(n),
                         'closed_all': self.closed_by_all(n),
                         'marks': [min(3, p.data['marks'][n]) for p in self.players]})
        return {'rows': rows, 'turn_marks': self.player.data.get('turn_marks', 0)}

    def player_extra(self, p):
        return {'sub': f"MPR {p.mpr:.2f}" if p.rounds else 'MPR —'}

    def led_scene(self, now):
        p = self.player
        col = rgb(p.color)
        scene = {}
        pulse = 0.5 + 0.5 * math.sin(now * 5.0)
        for n in self.numbers:
            zones = sector_zones(n)
            mine = p.data['marks'][n]
            if self.closed_by_all(n):
                c = (0, 0, 0)
            elif mine >= 3:
                # fermé chez moi, ouvert chez un autre : là où l'on marque
                c = scale(GOLD, 0.35 + 0.5 * pulse) if self.opts['mode'] != 'noscore' else scale(WHITE, 0.06)
            else:
                c = scale(col, 0.25 + 0.25 * (3 - mine))
            if self.phase != 'throw':
                c = scale(c, 0.4)
            for z in zones:
                scene[z] = c
            if n != 25:
                scene[f'E{n}'] = scale(c, 0.8)
        return scene
