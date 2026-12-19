"""Count-Up et Bull : les jeux à points les plus simples (bon modèle pour écrire un jeu)."""
from __future__ import annotations

import math

from ..board import ZONES, zone_kind, ZONE_GEO, ZONE_INDEX
from ..colors import rgb, scale, GOLD
from .base import Game, Option, scoring_award


class CountUp(Game):
    id = 'countup'
    calls_score = True
    title = 'COUNT-UP'
    category = 'classic'
    layout = 'score'
    description = "Marquez le plus de points possible en 8 tours."
    options = [
        Option('rounds', 'Tours', [(8, '8'), (10, '10'), (12, '12')], 8),
        Option('bull', 'Bull', [('fat', '50 / 50 (fat bull)'), ('split', '25 / 50')], 'fat'),
    ]

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        self.fat_bull = self.opts['bull'] == 'fat'

    def on_dart(self, hit, now):
        pts = hit.points(self.fat_bull)
        self.player.score += pts
        self.player.points += pts
        if hit.mult >= 2 or hit.is_bull:
            self._quality = 'good'
        return pts

    def on_turn_end(self, now):
        name = scoring_award(self.turn, sum(self.turn_points))
        if name:
            self.award(name)

    def panel(self, now):
        left = self.max_rounds - self.round
        return {'hint': 'DERNIER TOUR' if left == 0 else f'{left + 1} TOURS RESTANTS'}

    def player_extra(self, p):
        return {'sub': f"PPD {p.ppd:.2f}" if p.darts else 'PPD —'}

    def led_scene(self, now):
        # vague lente aux couleurs du joueur, plus vive au dernier tour
        col = rgb(self.player.color)
        final = self.round == self.max_rounds
        scene = {}
        for z in ZONES:
            if zone_kind(z) == 'E':
                continue
            x, y, a, r = ZONE_GEO[ZONE_INDEX[z]]
            w = 0.5 + 0.5 * math.sin(now * (3.0 if final else 1.4) - r * 6.0)
            scene[z] = scale(col, (0.04 + 0.12 * w) * (1.6 if final else 1.0))
        return scene


class Bulls(Game):
    id = 'bulls'
    title = 'BULL'
    category = 'training'
    layout = 'score'
    description = "Seul le bull compte : 25 le simple, 50 le double. Idéal pour travailler le centre."
    options = [
        Option('rounds', 'Tours', [(8, '8'), (10, '10'), (15, '15')], 10),
        Option('bull', 'Valeur du simple bull', [('split', '25'), ('fat', '50')], 'split'),
    ]

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        self.fat_bull = self.opts['bull'] == 'fat'

    def on_dart(self, hit, now):
        if not hit.is_bull:
            return 0
        pts = hit.points(self.fat_bull)
        self.player.score += pts
        self.player.points += pts
        self._quality = 'good'
        return pts

    def on_turn_end(self, now):
        hits = self.turn
        if len(hits) == 3 and all(h.ring == 'DB' for h in hits):
            self.award('three_black')
        elif len(hits) == 3 and all(h.is_bull for h in hits):
            self.award('hat_trick')

    def panel(self, now):
        bulls = sum(1 for h in self.turn if h.is_bull)
        return {'target': 'BULL', 'hint': f'{bulls} / 3 CE TOUR'}

    def player_extra(self, p):
        rate = sum(1 for t in p.history for d in t['darts'] if 'BULL' in d)
        return {'sub': f"{(100 * rate / p.darts) if p.darts else 0:.0f} % AU CENTRE"}

    def led_scene(self, now):
        pulse = 0.5 + 0.5 * math.sin(now * 4.0)
        dim = 1.0 if self.phase == 'throw' else 0.3
        scene = {z: (0, 0, 0) for z in ZONES}
        scene['DB'] = scale(GOLD, (0.6 + 0.4 * pulse) * dim)
        scene['SB'] = scale(rgb(self.player.color), (0.35 + 0.3 * (1 - pulse)) * dim)
        # rayons qui convergent vers le centre
        for z in ZONES:
            k = zone_kind(z)
            if k in ('SB', 'DB', 'E'):
                continue
            x, y, a, r = ZONE_GEO[ZONE_INDEX[z]]
            w = (math.sin(now * 3.0 + r * 9.0) + 1) / 2
            scene[z] = scale(rgb(self.player.color), 0.05 * w * dim)
        return scene
