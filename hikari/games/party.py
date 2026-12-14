"""Jeux d'ambiance : Shanghai et Killer."""
from __future__ import annotations

import math

from ..board import ZONES, sector_zones
from ..colors import rgb, scale, mix, FAMILY, GOLD, WHITE, RED
from .base import Game, Option


class Shanghai(Game):
    id = 'shanghai'
    title = 'SHANGHAI'
    category = 'party'
    layout = 'score'
    description = "Tour 1 : visez le 1, tour 2 : le 2… Simple + double + triple du numéro dans le même tour = SHANGHAI, victoire immédiate."
    options = [
        Option('rounds', 'Tours', [(7, '7 (1 à 7)'), (10, '10'), (20, '20 (1 à 20)')], 7),
        Option('instant', 'Shanghai = victoire', [(True, 'Oui'), (False, 'Non (+100 points)')], True),
    ]
    fat_bull = False

    def setup(self, now):
        self.max_rounds = self.opts['rounds']

    @property
    def target(self):
        return min(self.round, self.max_rounds)

    def on_turn_start(self, now):
        self.player.data['rings'] = []

    def on_dart(self, hit, now):
        p = self.player
        if hit.is_miss or hit.is_bull or hit.number != self.target:
            return 0
        pts = hit.number * hit.mult
        p.score += pts
        p.points += pts
        p.data['rings'].append(hit.family)
        self._quality = 'good'
        if {'S', 'D', 'T'} <= set(p.data['rings']):
            self.award('shanghai')
            self.note('SHANGHAI', 'good')
            if self.opts['instant']:
                self.win([p.idx], 'shanghai')
            else:
                p.score += 100
                pts += 100
        return pts

    def panel(self, now):
        got = self.player.data.get('rings', [])
        return {'target': str(self.target), 'parts': {'S': 'S' in got, 'D': 'D' in got, 'T': 'T' in got}}

    def led_scene(self, now):
        scene = {z: (0.0, 0.0, 0.0) for z in ZONES}
        t = self.target
        got = self.player.data.get('rings', [])
        k = 1.0 if self.phase == 'throw' else 0.3
        pulse = 0.6 + 0.4 * math.sin(now * 5.0)
        for z, fam in ((f'SO{t}', 'S'), (f'SI{t}', 'S'), (f'D{t}', 'D'), (f'T{t}', 'T')):
            c = scale(GOLD, 0.9) if fam in got else scale(FAMILY[fam], 0.35 + 0.35 * pulse)
            scene[z] = scale(c, k)
        scene[f'E{t}'] = scale(WHITE, 0.6 * k)
        return scene


class Killer(Game):
    id = 'killer'
    title = 'KILLER'
    category = 'party'
    layout = 'score'
    min_players = 2
    description = "Chacun reçoit un numéro. Touchez votre double pour devenir KILLER, puis éliminez les autres en touchant le leur."
    options = [
        Option('lives', 'Vies', [(3, '3'), (5, '5')], 3),
        Option('arm', 'Devenir killer', [('double', 'Son double'), ('any', 'Son numéro')], 'double'),
        Option('kill', 'Pour toucher un adversaire', [('double', 'Son double'), ('any', 'Tout son secteur')],
               'double'),
        Option('selfhit', 'Un killer qui touche son double', [(True, 'Perd une vie'), (False, 'Rien')], True),
        Option('rounds', 'Limite de tours', [(0, 'Aucune'), (10, '10'), (15, '15')], 0),
    ]
    fat_bull = False

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        nums = self.rng.sample(range(1, 21), len(self.players))
        for p, n in zip(self.players, nums):
            p.data['number'] = n
            p.data['lives'] = self.opts['lives']
            p.data['killer'] = False
            p.score = p.data['lives']

    def _arms(self, hit, p):
        if hit.number != p.data['number'] or hit.is_bull:
            return False
        return hit.ring == 'D' if self.opts['arm'] == 'double' else True

    def _kills(self, hit):
        if self.opts['kill'] == 'double':
            return hit.ring == 'D'
        return not hit.is_bull

    def on_dart(self, hit, now):
        p = self.player
        if hit.is_miss or hit.is_bull:
            return 0
        if not p.data['killer']:
            if self._arms(hit, p):
                p.data['killer'] = True
                self.award('killer')
                self.note('KILLER', 'good')
                return 0
            return 0
        victims = [o for o in self.players if not o.eliminated and o.data['number'] == hit.number]
        if not victims or not self._kills(hit):
            return 0
        o = victims[0]
        if o is p:
            if not (self.opts['selfhit'] and hit.ring == 'D'):
                return 0
            self.note('AÏE', 'bad')
        else:
            self.note(f'{o.name} -1', 'good')
        dmg = hit.mult if self.opts['kill'] == 'any' else 1
        o.data['lives'] = max(0, o.data['lives'] - dmg)
        o.score = o.data['lives']
        self.emit('life_lost', player=o.idx, lives=o.data['lives'], by=p.idx)
        self.led('flash', zones=sector_zones(o.data['number']), color=RED, duration=0.9)
        if o.data['lives'] <= 0:
            o.eliminated = True
            self.emit('eliminated', player=o.idx, by=p.idx)
            if o is p:
                self.end_turn()
        alive = self.active_players
        if len(alive) == 1:
            self.win([alive[0].idx], 'last')
        elif not alive:
            self.win([p.idx], 'last')
        return 0

    def on_round_limit(self, now):
        self.finish(self.best_by(lambda p: p.data['lives']), now, 'rounds')

    def ranking(self):
        return sorted(range(len(self.players)),
                      key=lambda i: (self.players[i].eliminated, -self.players[i].data['lives']))

    def panel(self, now):
        p = self.player
        if p.data['killer']:
            hint = 'VISEZ LES DOUBLES ADVERSES' if self.opts['kill'] == 'double' else 'VISEZ LES NUMÉROS ADVERSES'
        else:
            hint = f"TOUCHEZ {'LE DOUBLE ' if self.opts['arm'] == 'double' else 'LE '}{p.data['number']}"
        return {'target': ('D' if self.opts['arm'] == 'double' and not p.data['killer'] else '') + str(p.data['number']),
                'hint': hint, 'killer': p.data['killer']}

    def player_extra(self, p):
        return {'number': p.data['number'], 'lives': p.data['lives'], 'max_lives': self.opts['lives'],
                'badge': 'KILLER' if p.data['killer'] else None,
                'sub': f"N° {p.data['number']}"}

    def led_scene(self, now):
        scene = {z: (0.0, 0.0, 0.0) for z in ZONES}
        cur = self.player
        pulse = 0.5 + 0.5 * math.sin(now * 7.0)
        for o in self.players:
            if o.eliminated:
                continue
            n = o.data['number']
            ratio = o.data['lives'] / self.opts['lives']
            base = scale(rgb(o.color), 0.12 + 0.35 * ratio)
            if o.data['killer']:
                base = scale(rgb(o.color), (0.25 + 0.5 * ratio) * (0.6 + 0.4 * pulse))
            for z in sector_zones(n):
                scene[z] = base
            scene[f'E{n}'] = scale(rgb(o.color), 0.6)
            if cur.data['killer'] and o is not cur and self.phase == 'throw':
                scene[f'D{n}'] = mix(RED, WHITE, 0.2 * pulse)
        n = cur.data['number']
        if not cur.data['killer'] and self.phase == 'throw':
            scene[f'D{n}' if self.opts['arm'] == 'double' else f'E{n}'] = scale(WHITE, 0.4 + 0.6 * pulse)
        return scene
