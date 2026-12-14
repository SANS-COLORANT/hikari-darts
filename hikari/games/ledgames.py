"""
Jeux pensés pour les LED de la cible : la cible elle-même montre où viser.

Cible flash, Territoire, Chasse aux taupes, Mémoire, Roulette.
Ces jeux utilisent le temps (now, en secondes) : les fléchettes sont jugées au moment de l'impact.
"""
from __future__ import annotations

import math

from ..board import BOARD_ORDER, SECTOR_OF, ZONES, neighbours, sector_zones, zone_kind, zone_number
from ..colors import rgb, scale, mix, GOLD, WHITE, RED, GREEN
from .base import Game, Option

MOLE_GREEN = (60.0, 255.0, 140.0)


def dark():
    return {z: (0.0, 0.0, 0.0) for z in ZONES}


def zone_label(z: str) -> str:
    k = zone_kind(z)
    if k in ('SB', 'DB'):
        return 'BULL'
    n = zone_number(z)
    return {'SO': f'S{n} EXT', 'SI': f'S{n} INT', 'D': f'D{n}', 'T': f'T{n}', 'E': str(n)}[k]


def zone_points(z: str) -> int:
    return {'SO': 20, 'SI': 20, 'D': 40, 'T': 50, 'SB': 50, 'DB': 50}[zone_kind(z)]


class Flash(Game):
    id = 'flash'
    title = 'CIBLE FLASH'
    category = 'led'
    layout = 'board'
    led_game = True
    description = "Une zone s'allume : touchez-la. En mode mobile, la lumière tourne et il faut viser où elle sera."
    options = [
        Option('mode', 'Cible', [('fixe', 'Fixe (une zone par fléchette)'), ('mobile', 'Mobile (secteur qui tourne)')],
               'fixe'),
        Option('speed', 'Vitesse (mobile)', [('lent', 'Lente'), ('normal', 'Normale'), ('rapide', 'Rapide')], 'normal'),
        Option('rounds', 'Tours', [(5, '5'), (8, '8'), (10, '10')], 8),
    ]
    STEP = {'lent': 0.9, 'normal': 0.6, 'rapide': 0.38}
    GRACE = 0.15

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        self.target = None
        if self.opts['mode'] == 'mobile':
            self.title = 'CIBLE MOBILE'

    def _random_zone(self):
        r = self.rng.random()
        if r < 0.05:
            return 'SB'
        n = self.rng.randint(1, 20)
        kind = self.rng.choices(['SO', 'SI', 'D', 'T'], weights=[30, 25, 22, 23])[0]
        return f'{kind}{n}'

    def on_turn_start(self, now):
        if self.opts['mode'] == 'fixe':
            self.target = self._random_zone()
        else:
            self.t0 = now + 0.6
            self.s0 = self.rng.randrange(20)
            self.dir = self.rng.choice((1, -1))

    def sector_at(self, t):
        step = self.STEP[self.opts['speed']]
        k = max(0, int((t - self.t0) / step))
        return BOARD_ORDER[(self.s0 + self.dir * k) % 20]

    def on_dart(self, hit, now):
        if self.opts['mode'] == 'fixe':
            z = self.target
            self.target = self._random_zone()
            if hit.is_miss:
                return 0
            exact = hit.is_bull if z in ('SB', 'DB') else hit.matches_zone(z)
            if exact:
                self.note('EN PLEIN', 'good')
                pts = zone_points(z)
                self.led('ripple', zone=z, color=GOLD)
            elif not hit.is_bull and z not in ('SB', 'DB') and hit.number == zone_number(z):
                self.note('PRESQUE', 'neutral')
                pts = 10
            else:
                return 0
        else:
            if hit.is_miss or hit.is_bull:
                return 0
            lit = {self.sector_at(now), self.sector_at(now - self.GRACE)}
            if hit.number in lit:
                pts = 30 * hit.mult
                self.note('EN PLEIN', 'good')
                self.led('ripple', zone=f'T{hit.number}', color=GOLD)
            elif any(hit.number in neighbours(n) for n in lit):
                pts = 10
                self.note('PRESQUE', 'neutral')
            else:
                return 0
        self.player.score += pts
        self.player.points += pts
        return pts

    def panel(self, now):
        if self.opts['mode'] == 'fixe':
            return {'target': zone_label(self.target) if self.target else '', 'hint': 'TOUCHEZ LA ZONE ALLUMÉE'}
        return {'target': '', 'hint': 'VISEZ LE SECTEUR LUMINEUX'}

    def led_scene(self, now):
        scene = dark()
        if self.phase != 'throw':
            return scene
        col = rgb(self.player.color)
        if self.opts['mode'] == 'fixe' and self.target:
            pulse = 0.6 + 0.4 * math.sin(now * 8.0)
            zs = ['SB', 'DB'] if self.target in ('SB', 'DB') else [self.target]
            for z in zs:
                scene[z] = scale(WHITE, pulse) if zone_kind(z) != 'T' else scale(col, 0.5 + 0.5 * pulse)
                scene[z] = mix(scale(col, pulse), scale(WHITE, pulse), 0.35)
            if self.target not in ('SB', 'DB'):
                scene[f'E{zone_number(self.target)}'] = scale(col, 0.5)
            return scene
        if now < self.t0:
            return scene
        n = self.sector_at(now)
        i = SECTOR_OF[n]
        for trail, k in ((0, 1.0), (1, 0.28), (2, 0.08)):
            m = BOARD_ORDER[(i - self.dir * trail) % 20]
            for z in sector_zones(m) + [f'E{m}']:
                scene[z] = scale(mix(col, WHITE, 0.25 if trail == 0 else 0.0), k)
        return scene


class Territory(Game):
    id = 'territory'
    title = 'TERRITOIRE'
    category = 'led'
    layout = 'board'
    led_game = True
    min_players = 2
    description = "Conquérez les secteurs : simple = 1, double = 2, triple = 3 de force. Attaquez ceux des autres. Le bull renforce tout votre territoire."
    options = [
        Option('rounds', 'Tours', [(6, '6'), (8, '8'), (10, '10')], 8),
    ]
    LEVEL = [0.0, 0.22, 0.5, 1.0]

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        self.owner = {n: None for n in range(1, 21)}
        self.power = {n: 0 for n in range(1, 21)}

    def _rescore(self):
        for p in self.players:
            p.score = sum(1 for n in self.owner if self.owner[n] == p.idx)
            p.data['power'] = sum(self.power[n] for n in self.owner if self.owner[n] == p.idx)

    def on_dart(self, hit, now):
        p = self.player
        if hit.is_miss:
            return 0
        col = rgb(p.color)
        if hit.is_bull:
            gain = hit.mult
            mine = [n for n in self.owner if self.owner[n] == p.idx]
            if not mine:
                self.note('RIEN À RENFORCER')
                return 0
            for n in mine:
                self.power[n] = min(3, self.power[n] + gain)
            self.note('BOUCLIER', 'good')
            self.led('ripple', zone='DB', color=col)
            self._rescore()
            return gain * len(mine)
        n, m = hit.number, hit.mult
        owner = self.owner[n]
        if owner is None:
            self.owner[n], self.power[n] = p.idx, min(3, m)
            self.note('CONQUIS', 'good')
            self.led('wipe', zones=sector_zones(n) + [f'E{n}'], color=col)
        elif owner == p.idx:
            self.power[n] = min(3, self.power[n] + m)
            self.note('RENFORCÉ', 'neutral')
        else:
            left = self.power[n] - m
            victim = self.players[owner]
            if left < 0:
                self.owner[n], self.power[n] = p.idx, min(3, -left)
                self.note(f'VOLÉ À {victim.name}', 'good')
                self.led('ripple', zone=f'T{n}', color=col)
                self.emit('stolen', player=p.idx, victim=owner, number=n)
            elif left == 0:
                self.owner[n], self.power[n] = None, 0
                self.note('NEUTRALISÉ', 'good')
                self.led('flash', zones=sector_zones(n), color=WHITE, duration=0.6)
            else:
                self.power[n] = left
                self.note('ATTAQUE', 'neutral')
        before = p.score
        self._rescore()
        return max(0, p.score - before)

    def on_round_limit(self, now):
        self.finish(self.best_by(lambda p: (p.score, p.data.get('power', 0))), now, 'rounds')

    def ranking(self):
        return sorted(range(len(self.players)),
                      key=lambda i: (-self.players[i].score, -self.players[i].data.get('power', 0)))

    def panel(self, now):
        sectors = [{'number': n, 'owner': self.owner[n], 'power': self.power[n]} for n in BOARD_ORDER]
        free = sum(1 for n in self.owner if self.owner[n] is None)
        return {'sectors': sectors, 'hint': f'{free} SECTEURS LIBRES'}

    def player_extra(self, p):
        return {'sub': f"FORCE {p.data.get('power', 0)}"}

    def led_scene(self, now):
        scene = dark()
        cur = self.player.idx
        for n in range(1, 21):
            o = self.owner[n]
            zs = sector_zones(n)
            if o is None:
                c = scale(WHITE, 0.025)
            else:
                k = self.LEVEL[self.power[n]]
                if self.power[n] == 3:
                    k *= 0.85 + 0.15 * math.sin(now * 3.0 + n)
                c = scale(rgb(self.players[o].color), k)
            for z in zs:
                scene[z] = c
            scene[f'E{n}'] = scale(c, 0.8) if o is not None else (0, 0, 0)
        scene['SB'] = scale(rgb(self.players[cur].color), 0.15 + 0.1 * math.sin(now * 4))
        scene['DB'] = scene['SB']
        return scene


class Moles(Game):
    id = 'moles'
    title = 'CHASSE AUX TAUPES'
    category = 'led'
    layout = 'board'
    led_game = True
    description = "Des zones s'allument quelques secondes : touchez-les avant qu'elles ne s'éteignent. Les dorées valent double."
    options = [
        Option('speed', 'Vitesse', [('lent', 'Lente'), ('normal', 'Normale'), ('rapide', 'Rapide')], 'normal'),
        Option('max', 'Taupes en même temps', [(2, '2'), (3, '3'), (4, '4')], 3),
        Option('rounds', 'Tours', [(5, '5'), (8, '8')], 5),
    ]
    LIFE = {'lent': 3.4, 'normal': 2.4, 'rapide': 1.6}

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        self.moles = []
        self.next_spawn = now + 1.0

    def on_turn_start(self, now):
        self.moles = []
        self.next_spawn = now + 0.9

    def _spawn(self, now):
        used = {zone_number(m['zone']) for m in self.moles}
        for _ in range(20):
            if self.rng.random() < 0.06:
                z = 'SB'
            else:
                n = self.rng.randint(1, 20)
                if n in used:
                    continue
                z = self.rng.choice(['SO', 'SI', 'D', 'T']) + str(n)
            if z == 'SB' and 25 in used:
                continue
            gold = self.rng.random() < 0.12
            life = self.LIFE[self.opts['speed']] * (0.7 if gold else 1.0)
            self.moles.append({'zone': z, 'born': now, 'life': life, 'gold': gold})
            self.sfx('mole_pop')
            return

    def tick(self, now):
        if self.phase != 'throw':
            self.moles = []
            return
        self.moles = [m for m in self.moles if now < m['born'] + m['life']]
        if now >= self.next_spawn and len(self.moles) < self.opts['max']:
            self._spawn(now)
            f = {'lent': 1.3, 'normal': 1.0, 'rapide': 0.75}[self.opts['speed']]
            self.next_spawn = now + self.rng.uniform(0.45, 1.1) * f

    def _match(self, hit, m):
        if m['zone'] == 'SB':
            return hit.is_bull
        return hit.matches_zone(m['zone'])

    def on_dart(self, hit, now):
        if hit.is_miss:
            return 0
        for m in self.moles:
            if now < m['born'] + m['life'] + 0.1 and self._match(hit, m):
                self.moles.remove(m)
                pts = {'SO': 10, 'SI': 10, 'D': 20, 'T': 30, 'SB': 25}[zone_kind(m['zone'])]
                if m['gold']:
                    pts *= 2
                self.player.score += pts
                self.player.points += pts
                self.note('TAUPE DORÉE' if m['gold'] else 'TAPÉE', 'good')
                self.led('ripple', zone=m['zone'], color=GOLD if m['gold'] else MOLE_GREEN)
                self.sfx('mole_hit')
                return pts
        return 0

    def panel(self, now):
        return {'hint': 'TOUCHEZ LES ZONES ALLUMÉES', 'moles': len(self.moles)}

    def led_scene(self, now):
        scene = dark()
        bg = scale(rgb(self.player.color), 0.03)
        for z in ZONES:
            if zone_kind(z) != 'E':
                scene[z] = bg
        for m in self.moles:
            age = now - m['born']
            frac = age / m['life']
            k = min(1.0, age / 0.15)
            if frac > 0.7:
                k *= 1.0 if int(age * 12) % 2 == 0 else 0.15
            c = scale(GOLD if m['gold'] else MOLE_GREEN, k)
            for z in (['SB', 'DB'] if m['zone'] == 'SB' else [m['zone']]):
                scene[z] = c
        return scene


class Memory(Game):
    id = 'memory'
    title = 'MÉMOIRE'
    category = 'led'
    layout = 'board'
    led_game = True
    description = "La cible montre 3 cibles l'une après l'autre. Retenez-les, puis touchez-les dans le même ordre."
    options = [
        Option('level', 'Difficulté', [('sectors', 'Secteurs'), ('zones', 'Zones précises')], 'sectors'),
        Option('speed', 'Vitesse', [('lent', 'Lente'), ('normal', 'Normale')], 'normal'),
        Option('rounds', 'Tours', [(5, '5'), (8, '8')], 5),
    ]

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        self.seq = []
        self.show_start = self.show_end = now

    def _timing(self):
        return (1.15, 0.4) if self.opts['speed'] == 'lent' else (0.85, 0.3)

    def on_turn_start(self, now):
        nums = self.rng.sample(range(1, 21), 3)
        if self.opts['level'] == 'zones':
            self.seq = [self.rng.choice(['SO', 'SI', 'D', 'T']) + str(n) for n in nums]
        else:
            self.seq = [str(n) for n in nums]
        on, gap = self._timing()
        self.show_start = now + 1.2
        self.show_end = self.show_start + 3 * (on + gap)
        self.results = []

    def accepts_darts(self, now):
        return now >= self.show_end

    def _zones(self, item):
        if item.isdigit():
            n = int(item)
            return sector_zones(n) + [f'E{n}']
        return [item]

    def on_dart(self, hit, now):
        i = len(self.turn) - 1
        item = self.seq[i]
        ok = (not hit.is_bull and hit.number == int(item)) if item.isdigit() else hit.matches_zone(item)
        self.results.append(ok)
        if ok:
            self.note('BON', 'good')
            self.led('flash', zones=self._zones(item), color=GREEN, duration=0.7)
            pts = 10 if item.isdigit() else 20
            self.player.score += pts
            self.player.points += pts
            return pts
        self.note('RATÉ', 'bad')
        self.led('flash', zones=self._zones(item), color=WHITE, duration=1.0)
        if not hit.is_miss:
            self.led('flash', zones=hit.zones(), color=RED, duration=0.6)
        return 0

    def on_turn_end(self, now):
        if len(self.results) == 3 and all(self.results):
            bonus = 20 if self.opts['level'] == 'sectors' else 40
            self.player.score += bonus
            self.award('perfect')

    def panel(self, now):
        if now < self.show_start:
            stage, hint = 'ready', 'REGARDEZ LA CIBLE'
        elif now < self.show_end:
            stage, hint = 'show', 'MÉMORISEZ…'
        else:
            stage, hint = 'throw', 'À VOUS : DANS L\'ORDRE'
        return {'stage': stage, 'hint': hint, 'results': list(getattr(self, 'results', [])),
                'show_end': self.show_end, 'reveal': [self._label(s) for s in self.seq] if self.phase != 'throw' else []}

    def _label(self, item):
        return item if item.isdigit() else zone_label(item)

    def led_scene(self, now):
        scene = dark()
        col = rgb(self.player.color)
        if self.phase != 'throw':
            return scene
        on, gap = self._timing()
        if now < self.show_start:
            k = 0.06 * (0.5 + 0.5 * math.sin(now * 10))
            for z in ZONES:
                scene[z] = scale(WHITE, k)
            return scene
        if now < self.show_end:
            i = int((now - self.show_start) / (on + gap))
            t = (now - self.show_start) - i * (on + gap)
            if i < 3 and t < on:
                k = min(1.0, t / 0.08) * min(1.0, (on - t) / 0.12)
                for z in self._zones(self.seq[i]):
                    scene[z] = scale(mix(col, WHITE, 0.3), k)
            return scene
        for i, ok in enumerate(getattr(self, 'results', [])):
            for z in self._zones(self.seq[i]):
                scene[z] = scale(GREEN if ok else RED, 0.25)
        return scene


class Roulette(Game):
    id = 'roulette'
    title = 'ROULETTE'
    category = 'led'
    layout = 'board'
    led_game = True
    description = "La lumière tourne puis s'arrête sur un secteur. Zone dorée = jackpot (50), secteur = 20, voisins = 5, bull = 25."
    options = [
        Option('rounds', 'Tours', [(5, '5'), (8, '8'), (10, '10')], 8),
    ]

    def setup(self, now):
        self.max_rounds = self.opts['rounds']
        self.steps = []
        self.spin_end = now

    def on_turn_start(self, now):
        self.final = self.rng.randrange(20)
        self.kind = self.rng.choices(['S', 'D', 'T'], weights=[30, 35, 35])[0]
        s0 = self.rng.randrange(20)
        n_steps = 40 + (self.final - s0) % 20
        t = now + 0.5
        self.steps = []
        for k in range(n_steps + 1):
            self.steps.append((t, (s0 + k) % 20))
            t += 0.035 + 0.33 * (k / n_steps) ** 3
        self.spin_end = self.steps[-1][0] + 0.45
        self.last_step = -1
        self.stopped = False
        self.jackpots = 0

    @property
    def number(self):
        return BOARD_ORDER[self.final]

    def jackpot_zones(self):
        n = self.number
        return [f'SO{n}', f'SI{n}'] if self.kind == 'S' else [f'{self.kind}{n}']

    def accepts_darts(self, now):
        return now >= self.spin_end

    def tick(self, now):
        if self.phase != 'throw' or not self.steps:
            return
        k = self.last_step
        while k + 1 < len(self.steps) and self.steps[k + 1][0] <= now:
            k += 1
        if k != self.last_step:
            self.last_step = k
            self.sfx('tick')
        if not self.stopped and now >= self.spin_end:
            self.stopped = True
            self.emit('roulette_stop', number=self.number, kind=self.kind)
            self.led('flash', zones=self.jackpot_zones(), color=GOLD, duration=0.8)

    def on_dart(self, hit, now):
        if hit.is_miss:
            return 0
        n = self.number
        if hit.is_bull:
            pts, label, q = 25, 'ZÉRO', 'good'
        elif hit.number == n and (hit.family == self.kind):
            pts, label, q = 50, 'JACKPOT', 'good'
            self.jackpots += 1
            self.led('ripple', zone=f'T{n}', color=GOLD)
        elif hit.number == n:
            pts, label, q = 20, 'SECTEUR', 'good'
        elif hit.number in neighbours(n):
            pts, label, q = 5, 'VOISIN', 'neutral'
        else:
            return 0
        self.note(label, q)
        self.player.score += pts
        self.player.points += pts
        return pts

    def on_turn_end(self, now):
        if self.jackpots:
            self.award('jackpot')

    def panel(self, now):
        spinning = now < self.spin_end
        label = {'S': 'SIMPLE', 'D': 'DOUBLE', 'T': 'TRIPLE'}[self.kind]
        return {'spinning': spinning, 'target': '' if spinning else f'{self.kind}{self.number}',
                'hint': 'LA ROULETTE TOURNE…' if spinning else f'JACKPOT : {label} {self.number}'}

    def led_scene(self, now):
        scene = dark()
        col = rgb(self.player.color)
        if self.phase != 'throw' or not self.steps:
            return scene
        if now < self.spin_end and self.last_step >= 0:
            i = self.steps[self.last_step][1]
            for trail, k in ((0, 1.0), (1, 0.3), (2, 0.1)):
                m = BOARD_ORDER[(i - trail) % 20]
                for z in [f'D{m}', f'E{m}', f'SO{m}']:
                    scene[z] = scale(mix(GOLD, WHITE, 0.3), k)
            return scene
        n = self.number
        pulse = 0.55 + 0.45 * math.sin(now * 6.0)
        for z in sector_zones(n):
            scene[z] = scale(col, 0.35)
        for z in self.jackpot_zones():
            scene[z] = scale(GOLD, pulse)
        scene[f'E{n}'] = scale(WHITE, 0.6)
        for m in neighbours(n):
            for z in sector_zones(m):
                scene[z] = scale(col, 0.07)
        scene['SB'] = scene['DB'] = scale(GREEN, 0.25)
        return scene
