"""Jeux 01 : 301, 501, 701… avec entrée/sortie open, double ou master."""
from __future__ import annotations

from ..board import Hit
from ..checkout import suggest
from ..colors import scale, GOLD, WHITE
from .base import Game, Option, scoring_award


class X01(Game):
    id = 'x01'
    title = '01'
    category = 'classic'
    layout = 'x01'
    calls_score = True
    description = "Partez de 501 (ou 301, 701…) et descendez exactement à zéro."
    options = [
        Option('start', 'Score de départ', [(301, '301'), (501, '501'), (701, '701'), (901, '901'),
                                            (1101, '1101'), (1501, '1501')], 501),
        Option('in', 'Entrée', [('open', 'Libre'), ('double', 'Double'), ('master', 'Master')], 'open',
               'Master : double ou triple pour commencer à compter'),
        Option('out', 'Sortie', [('open', 'Libre'), ('double', 'Double'), ('master', 'Master')], 'open'),
        Option('bull', 'Bull', [('fat', '50 / 50 (fat bull)'), ('split', '25 / 50')], 'fat'),
        Option('rounds', 'Limite de tours', [(0, 'Aucune'), (10, '10'), (15, '15'), (20, '20'), (25, '25')], 15),
        Option('legs', 'Manches gagnantes', [(1, '1'), (2, '2'), (3, '3')], 1),
    ]

    def setup(self, now):
        self.fat_bull = self.opts['bull'] == 'fat'
        self.max_rounds = self.opts['rounds']
        self.leg = 1
        self.leg_starter = 0
        self.leg_over = False
        for p in self.players:
            p.data['legs'] = 0
            self._reset_player(p)

    def _reset_player(self, p):
        p.score = self.opts['start']
        p.data['opened'] = self.opts['in'] == 'open'

    def subtitle(self):
        parts = []
        if self.opts['in'] != 'open':
            parts.append(f"{self.opts['in'].upper()} IN")
        parts.append(f"{self.opts['out'].upper()} OUT" if self.opts['out'] != 'open' else 'SORTIE LIBRE')
        if self.opts['bull'] == 'split':
            parts.append('BULL 25/50')
        if self.opts['legs'] > 1:
            parts.append(f"MANCHE {self.leg}")
        return ' · '.join(parts)

    def _opens(self, hit: Hit) -> bool:
        rule = self.opts['in']
        if rule == 'double':
            return hit.is_double
        if rule == 'master':
            return hit.is_double or hit.is_triple
        return not hit.is_miss

    def _valid_out(self, hit: Hit) -> bool:
        rule = self.opts['out']
        if rule == 'double':
            return hit.is_double
        if rule == 'master':
            return hit.is_double or hit.is_triple
        return True

    def on_dart(self, hit, now):
        p = self.player
        if hit.is_miss:
            return 0
        if not p.data['opened']:
            if not self._opens(hit):
                self.note('PAS OUVERT', 'bad')
                return 0
            p.data['opened'] = True
        pts = hit.points(self.fat_bull)
        new = p.score - pts
        out = self.opts['out']
        bust = new < 0 or (new == 1 and out != 'open') or (new == 0 and not self._valid_out(hit))
        if bust:
            # retour au score du début du tour, les points du tour ne comptent pas
            p.points -= sum(self.turn_points)
            p.score = self.turn_start_score
            self.message = 'BUST'
            self.note('BUST', 'bad')
            self.turn_points = [0] * len(self.turn_points)
            self.emit('bust', player=p.idx)
            self.led('bust')
            self.end_turn()
            return 0
        p.score = new
        p.points += pts
        if new == 0:
            self.note('GAME SHOT', 'good')
            self.message = 'GAME SHOT'
            p.data['legs'] += 1
            final = p.data['legs'] >= self.opts['legs']
            self.emit('checkout', player=p.idx, value=self.turn_start_score, final=final)
            if final:
                self.win([p.idx], 'checkout')
            else:
                self.leg_over = True
                self.end_turn()
            return pts
        self._quality = 'good' if hit.mult >= 2 or hit.is_bull else 'neutral'
        return pts

    def on_turn_end(self, now):
        if self.message == 'BUST':
            return
        total = sum(self.turn_points)
        name = scoring_award(self.turn, total)
        if name:
            self.award(name)

    def on_round_limit(self, now):
        # limite de tours atteinte : le plus petit reste gagne la manche
        best = self.best_by(lambda p: p.score, reverse=True)
        if self.opts['legs'] <= 1 or len(best) > 1:
            self.finish(best, now, 'rounds')
            return
        w = self.players[best[0]]
        w.data['legs'] += 1
        if w.data['legs'] >= self.opts['legs']:
            self.finish([w.idx], now, 'rounds')
        else:
            self.leg_over = True
            self.flow_break = True

    def advance(self, now):
        if not self.leg_over:
            super().advance(now)
            if not self.leg_over or self.phase == 'over':
                return
        if self.leg_over:
            self.leg_over = False
            self.flow_break = False
            self.leg += 1
            self.leg_starter = (self.leg_starter + 1) % len(self.players)
            for p in self.players:
                self._reset_player(p)
            self.round = 1
            self.current = self.leg_starter
            self.start_turn(now)
            self.emit('next_player', player=self.current, round=1, new_round=True, new_leg=self.leg,
                      last_round=False, **self.turn_info())

    def turn_info(self):
        # début de tour : score finissable en 3 fléchettes -> « You require … »
        return {'require': self.player.score} if self.checkout_path() else {}

    def checkout_path(self):
        p = self.player
        if self.phase != 'throw' or not p.data.get('opened'):
            return ()
        left = self.darts_per_turn - len(self.turn)
        return suggest(p.score, left, self.opts['out'], self.fat_bull)

    def panel(self, now):
        path = self.checkout_path()
        return {'checkout': [h.label for h in path], 'opened': self.player.data.get('opened', True),
                'leg': self.leg, 'legs_to_win': self.opts['legs']}

    def player_extra(self, p):
        return {'legs': p.data.get('legs', 0), 'opened': p.data.get('opened', True),
                'sub': f"PPD {p.ppd:.2f}" if p.darts else 'PPD —'}

    def ranking(self):
        return sorted(range(len(self.players)),
                      key=lambda i: (-self.players[i].data.get('legs', 0), self.players[i].score))

    def led_scene(self, now):
        base = super().led_scene(now)
        path = self.checkout_path()
        if path:
            import math
            pulse = 0.55 + 0.45 * math.sin(now * 6.0)
            for i, h in enumerate(path):
                c = scale(GOLD, pulse) if i == 0 else scale(WHITE, 0.25)
                for z in h.zones():
                    base[z] = c
        return base
