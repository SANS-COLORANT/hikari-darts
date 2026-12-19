"""
Base commune à tous les jeux.

Un jeu ne touche ni au réseau, ni aux LED physiques : il reçoit des fléchettes (Hit), met à jour
son état et émet des événements (hit, award, bust, turn_end, next_player, game_over, led, sfx…).
La session s'occupe du reste (annulation, écrans, LED, sons).

Pour écrire un nouveau jeu : hériter de Game, définir id/title/options, puis on_dart() et,
si besoin, on_turn_end(), on_round_limit(), panel(), led_scene(). Voir countup.py, le plus simple.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from ..board import Hit, MISS, ZONES, zone_kind
from ..colors import rgb, scale

PLAYER_COLORS = ['#39E6FF', '#FF3E8A', '#FFCC3D', '#7DFF6A', '#FF8A3D', '#B18CFF', '#FF4D4D', '#3DFFC5']

AWARDS = {
    'ton80': 'TON 80',
    'three_black': 'THREE IN THE BLACK',
    'hat_trick': 'HAT TRICK',
    'high_ton': 'HIGH TON',
    'low_ton': 'LOW TON',
    'three_bed': 'THREE IN A BED',
    'white_horse': 'WHITE HORSE',
    'marks9': '9 MARKS',
    'marks8': '8 MARKS',
    'marks7': '7 MARKS',
    'marks6': '6 MARKS',
    'marks5': '5 MARKS',
    'shanghai': 'SHANGHAI',
    'half': 'HALF-IT',
    'perfect': 'PARFAIT',
    'killer': 'KILLER',
    'jackpot': 'JACKPOT',
    'checkout': 'CHECK OUT',
}


@dataclass
class Option:
    key: str
    label: str
    choices: list            # [(valeur, libellé), ...]
    default: object
    help: str = ''

    def to_dict(self):
        return {'key': self.key, 'label': self.label, 'help': self.help,
                'choices': [{'value': v, 'label': l} for v, l in self.choices]}


@dataclass
class PlayerState:
    idx: int
    name: str
    color: str
    pid: str | None = None
    score: int = 0
    darts: int = 0
    points: int = 0          # points marqués (pour la moyenne par fléchette)
    rounds: int = 0
    marks: int = 0           # marques effectives au cricket
    best_turn: int = 0
    eliminated: bool = False
    history: list = field(default_factory=list)
    awards: dict = field(default_factory=dict)
    data: dict = field(default_factory=dict)

    @property
    def ppd(self) -> float:
        return self.points / self.darts if self.darts else 0.0

    @property
    def mpr(self) -> float:
        return self.marks / self.rounds if self.rounds else 0.0


def scoring_award(hits: list[Hit], total: int) -> str | None:
    """Awards des jeux à points (01, Count-Up, Bull)."""
    if len(hits) < 3:
        return None
    h = hits[:3]
    if all(x.ring == 'T' and x.number == 20 for x in h):
        return 'ton80'
    if all(x.ring == 'DB' for x in h):
        return 'three_black'
    if all(x.is_bull for x in h):
        return 'hat_trick'
    if total >= 151:
        return 'high_ton'
    if total >= 100:
        return 'low_ton'
    if not h[0].is_miss and h[0].code == h[1].code == h[2].code:
        return 'three_bed'
    return None


class Game:
    id = 'base'
    title = 'Jeu'
    category = 'classic'
    description = ''
    layout = 'score'          # x01 | cricket | score | board
    calls_score = False       # l'annonceur lit le total du tour (jeux à points : 01, Count-Up)
    min_players = 1
    max_players = 8
    darts_per_turn = 3
    options: list[Option] = []
    led_game = False
    fat_bull = True

    def __init__(self, players: list[dict], opts: dict | None = None, seed=None, now: float = 0.0):
        self.rng = random.Random(seed)
        self.opts = {o.key: o.default for o in self.options}
        for o in self.options:
            if opts and o.key in opts:
                valid = [v for v, _ in o.choices]
                value = opts[o.key]
                if value not in valid:
                    # tolère les nombres envoyés en texte par l'interface
                    for v in valid:
                        if str(v) == str(value):
                            value = v
                            break
                    else:
                        value = o.default
                self.opts[o.key] = value
        self.players = [PlayerState(i, p.get('name') or f'JOUEUR {i + 1}',
                                    p.get('color') or PLAYER_COLORS[i % len(PLAYER_COLORS)], p.get('id'))
                        for i, p in enumerate(players)]
        self.current = 0
        self.round = 1
        self.max_rounds = 0
        self.turn: list[Hit] = []
        self.turn_points: list[int] = []
        self.turn_notes: list[str] = []
        self.turn_start_score = 0
        self.phase = 'throw'      # throw | turn_over | over
        self.turn_complete = False
        self.winners: list[int] = []
        self.events: list[dict] = []
        self.message: str | None = None
        self.started_at = now
        self.flow_break = False      # un jeu peut interrompre advance() (nouvelle manche…)
        self._win = None
        self._end = False
        self.setup(now)
        self.start_turn(now)

    # ------------------------------------------------------------------ événements
    def emit(self, type_: str, **data):
        self.events.append({'type': type_, **data})

    def take_events(self) -> list[dict]:
        ev, self.events = self.events, []
        return ev

    def led(self, fx: str, **args):
        self.emit('led', fx=fx, **args)

    def sfx(self, name: str):
        self.emit('sfx', name=name)

    def award(self, name: str, player: PlayerState | None = None):
        p = player or self.player
        p.awards[name] = p.awards.get(name, 0) + 1
        self.emit('award', name=name, label=AWARDS.get(name, name.upper()), player=p.idx)

    @property
    def player(self) -> PlayerState:
        return self.players[self.current]

    @property
    def active_players(self) -> list[PlayerState]:
        return [p for p in self.players if not p.eliminated]

    # ------------------------------------------------------------------ hooks à surcharger
    def setup(self, now: float):
        pass

    def on_turn_start(self, now: float):
        pass

    def accepts_darts(self, now: float) -> bool:
        return True

    def on_dart(self, hit: Hit, now: float) -> int:
        """Traite la fléchette, renvoie les points affichés pour cette fléchette."""
        return 0

    def on_turn_end(self, now: float):
        pass

    def on_round_start(self, now: float):
        pass

    def on_round_limit(self, now: float):
        self.finish(self.best_by(lambda p: p.score), now)

    def tick(self, now: float):
        pass

    def subtitle(self) -> str:
        return ''

    def panel(self, now: float) -> dict:
        """Informations centrales pour l'écran (cible du tour, consigne…)."""
        return {}

    def player_extra(self, p: PlayerState) -> dict:
        return {}

    def turn_info(self) -> dict:
        """Ajouts à l'événement « joueur suivant » (ex. 01 : score à finir, pour l'annonceur)."""
        return {}

    def ranking(self) -> list[int]:
        return sorted(range(len(self.players)), key=lambda i: -self.players[i].score)

    def led_scene(self, now: float) -> dict:
        """Couleur de base de chaque zone (dict zone -> (r, g, b)). Par défaut : lueur du joueur."""
        c = scale(rgb(self.player.color), 0.10 if self.phase == 'throw' else 0.04)
        return {z: c for z in ZONES if zone_kind(z) != 'E'}

    # ------------------------------------------------------------------ déroulement
    def start_turn(self, now: float):
        self.turn = []
        self.turn_points = []
        self.turn_notes = []
        self.turn_complete = False
        self.message = None
        self.phase = 'throw'
        self.turn_start_score = self.player.score
        self.on_turn_start(now)

    def throw(self, hit: Hit, now: float, auto: bool = False) -> bool:
        if self.phase != 'throw' or not self.accepts_darts(now):
            return False
        self._note = ''
        self._quality = 'neutral'      # good | neutral | bad (pour les effets)
        self._end = False
        self._win = None
        self.turn.append(hit)
        p = self.player
        p.darts += 1
        mark = len(self.events)
        pts = int(self.on_dart(hit, now) or 0)
        self.turn_points.append(pts)
        self.turn_notes.append(self._note)
        # l'événement « hit » passe avant ceux émis pendant on_dart (bust, award…)
        self.events.insert(mark, {'type': 'hit', 'player': p.idx, 'dart': len(self.turn) - 1,
                                  'hit': hit.to_dict(self.fat_bull), 'points': pts, 'note': self._note,
                                  'quality': self._quality, 'auto': auto})
        if self.phase == 'throw' and (self._end or self._win is not None
                                      or len(self.turn) >= self.darts_per_turn):
            self.complete_turn(now)
        if self._win is not None and self.phase != 'over':
            self.finish(self._win[0], now, self._win[1])
        self._win = None
        return True

    def end_turn(self):
        """À appeler dans on_dart : le tour s'arrête après cette fléchette."""
        self._end = True

    def win(self, winners: list[int], reason: str = ''):
        """À appeler dans on_dart : la partie se termine après cette fléchette."""
        self._win = (list(winners), reason)

    def note(self, text: str, quality: str = 'neutral'):
        self._note = text
        self._quality = quality

    def complete_turn(self, now: float):
        if self.turn_complete:
            return
        self.turn_complete = True
        p = self.player
        p.rounds += 1
        total = sum(self.turn_points)
        p.best_turn = max(p.best_turn, total)
        p.history.append({'round': self.round, 'darts': [h.label for h in self.turn],
                          'points': list(self.turn_points), 'total': total, 'note': self.message or ''})
        self.on_turn_end(now)
        # dernier joueur du dernier tour : la partie s'arrête sans attendre le bouton
        if self.phase != 'over' and getattr(self, '_win', None) is None and self.max_rounds \
                and self.round >= self.max_rounds:
            nxt = self.peek_next()
            if nxt is None or nxt <= self.current:
                self._limit_round = self.round
                self.on_round_limit(now)
        if self.phase != 'over' and getattr(self, '_win', None) is None:
            self.phase = 'turn_over'
            self.emit('turn_end', player=p.idx, total=total, next=self.peek_next(),
                      scoring=self.calls_score, bust=self.message == 'BUST')

    def peek_next(self) -> int | None:
        n = len(self.players)
        for step in range(1, n + 1):
            j = (self.current + step) % n
            if not self.players[j].eliminated:
                return j
        return None

    def next_turn(self, now: float) -> bool:
        """Bouton « joueur suivant ». Les fléchettes non lancées comptent comme ratées."""
        if self.phase == 'over':
            return False
        while self.phase == 'throw' and len(self.turn) < self.darts_per_turn:
            if not self.throw(MISS, now, auto=True):
                break
        if self.phase == 'throw':          # le jeu refuse les fléchettes (séquence en cours…)
            self.complete_turn(now)
        if self.phase == 'over':
            return True
        self.advance(now)
        return True

    def advance(self, now: float):
        nxt = self.peek_next()
        if nxt is None:
            self.finish([], now)
            return
        wrapped = nxt <= self.current
        if wrapped:
            if self.max_rounds and self.round >= self.max_rounds:
                if getattr(self, '_limit_round', None) != self.round:
                    self.on_round_limit(now)
                if self.phase == 'over' or self.flow_break:
                    return
            self.round += 1
            self.on_round_start(now)
            if self.phase == 'over':
                return
        self.current = nxt
        self.start_turn(now)
        self.emit('next_player', player=self.current, round=self.round, new_round=wrapped,
                  last_round=bool(self.max_rounds and self.round >= self.max_rounds), **self.turn_info())

    def finish(self, winners: list[int], now: float, reason: str = ''):
        self.phase = 'over'
        self.winners = list(winners)
        self.emit('game_over', winners=self.winners, names=[self.players[i].name for i in self.winners],
                  reason=reason)

    def best_by(self, key, reverse=False) -> list[int]:
        """Indices des joueurs ayant la meilleure valeur (max, ou min si reverse)."""
        cand = [p for p in self.players if not p.eliminated] or self.players
        vals = [key(p) for p in cand]
        best = min(vals) if reverse else max(vals)
        return [p.idx for p in cand if key(p) == best]

    # ------------------------------------------------------------------ vue pour l'écran
    def view(self, now: float) -> dict:
        players = []
        for p in self.players:
            d = {'idx': p.idx, 'name': p.name, 'color': p.color, 'score': p.score, 'darts': p.darts,
                 'ppd': round(p.ppd, 2), 'mpr': round(p.mpr, 2), 'eliminated': p.eliminated,
                 'best_turn': p.best_turn, 'awards': p.awards,
                 'last': p.history[-1] if p.history else None}
            d.update(self.player_extra(p))
            players.append(d)
        turn = []
        for i, h in enumerate(self.turn):
            d = h.to_dict(self.fat_bull)
            d['points'] = self.turn_points[i] if i < len(self.turn_points) else 0
            d['note'] = self.turn_notes[i] if i < len(self.turn_notes) else ''
            turn.append(d)
        return {
            'id': self.id, 'title': self.title, 'layout': self.layout, 'category': self.category,
            'subtitle': self.subtitle(), 'round': self.round, 'max_rounds': self.max_rounds,
            'current': self.current, 'phase': self.phase, 'darts_per_turn': self.darts_per_turn,
            'turn': turn, 'turn_total': sum(self.turn_points), 'players': players,
            'panel': self.panel(now), 'winners': self.winners, 'message': self.message,
            'ranking': self.ranking(), 'led_game': self.led_game, 'opts': self.opts,
        }

    def stats_summary(self) -> list[dict]:
        """Résumé pour l'historique et l'écran de résultats."""
        return [{'name': p.name, 'pid': p.pid, 'score': p.score, 'darts': p.darts, 'ppd': round(p.ppd, 2),
                 'mpr': round(p.mpr, 2), 'best_turn': p.best_turn, 'awards': p.awards,
                 'winner': p.idx in self.winners} for p in self.players]
