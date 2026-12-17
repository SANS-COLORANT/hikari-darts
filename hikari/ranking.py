"""
Classements des joueurs, calculés à partir des parties enregistrées sur la borne (data/history.jsonl).

Seuls les joueurs qui ont un profil sont classés (les invités « JOUEUR 1 » n'ont pas d'identifiant).
Les noms et couleurs viennent des profils actuels : un joueur renommé garde ses résultats.
Le fichier est relu seulement quand il a changé (une ligne par partie : quelques Mo pour des années de jeu).
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta

from .config import DATA_DIR
from .games.base import AWARDS

BOARDS = [
    {'id': 'x01', 'title': '01', 'subtitle': 'Moyenne de points par fléchette'},
    {'id': 'cricket', 'title': 'CRICKET', 'subtitle': 'Moyenne de marques par tour'},
    {'id': 'countup', 'title': 'COUNT-UP', 'subtitle': 'Meilleur score'},
    {'id': 'wins', 'title': 'VICTOIRES', 'subtitle': 'Parties gagnées, tous jeux'},
    {'id': 'awards', 'title': 'AWARDS', 'subtitle': 'Ton 80, hat tricks, high tons…'},
    {'id': 'turn', 'title': 'MEILLEUR TOUR', 'subtitle': 'Plus gros total en 3 fléchettes'},
]
PERIODS = [('all', 'Depuis toujours', None), ('month', '30 derniers jours', 30), ('week', '7 derniers jours', 7)]

# poids pour départager le tableau des awards : un ton 80 vaut plus qu'un low ton
AWARD_WEIGHT = {'ton80': 10, 'three_black': 8, 'white_horse': 6, 'marks9': 6, 'hat_trick': 5, 'three_bed': 4,
                'marks8': 4, 'high_ton': 3, 'marks7': 3, 'marks6': 2, 'low_ton': 1, 'marks5': 1}


def _date(d):
    return f'{d[8:10]}/{d[5:7]}/{d[:4]}' if len(d) >= 10 else d


def _num(v, nd=2):
    return f'{v:.{nd}f}'.replace('.', ',')


class Rankings:
    def __init__(self, path=None):
        self.path = path or DATA_DIR / 'history.jsonl'
        self._sig = None
        self._games: list[dict] = []
        self._memo: dict = {}

    # ------------------------------------------------------------------ lecture
    def games(self) -> list[dict]:
        try:
            st = self.path.stat()
            sig = (st.st_mtime_ns, st.st_size)
        except OSError:
            return []
        if sig != self._sig:
            games = []
            with open(self.path, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        games.append(json.loads(line))
                    except ValueError:
                        continue          # ligne abîmée (coupure de courant) : on l'ignore
            self._games, self._sig = games, sig
        return self._games

    def _period_games(self, days):
        games = self.games()
        if not days:
            return games
        limit = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d %H:%M')
        return [g for g in games if g.get('date', '') >= limit]

    # ------------------------------------------------------------------ calcul
    def board(self, board_id: str, period: str, profiles: list[dict], limit: int = 12) -> dict:
        self.games()                                       # relit le fichier s'il a changé
        key = (board_id, period, limit, self._sig, time.strftime('%Y-%m-%d %H'),
               tuple((p['id'], p['name'], p['color']) for p in profiles))
        if key not in self._memo:
            if len(self._memo) > 64:
                self._memo.clear()
            self._memo[key] = self._board(board_id, period, profiles, limit)
        return self._memo[key]

    def _board(self, board_id, period, profiles, limit):
        days = next((d for k, _, d in PERIODS if k == period), None)
        known = {p['id']: p for p in profiles}
        acc: dict[str, dict] = {}

        def slot(pid):
            return acc.setdefault(pid, {'games': 0, 'wins': 0, 'darts': 0, 'points': 0.0, 'marks': 0.0, 'best': 0.0,
                                        'sum': 0.0, 'awards': {}, 'best_game': ''})

        total = 0
        for g in self._period_games(days):
            gid = g.get('game')
            counted = False
            for p in g.get('players') or []:
                pid = p.get('pid')
                if not pid or pid not in known:
                    continue
                darts = p.get('darts') or 0
                a = slot(pid)
                if board_id == 'x01' and gid == 'x01' and darts:
                    a['games'] += 1
                    a['darts'] += darts
                    a['points'] += (p.get('ppd') or 0) * darts
                    a['best'] = max(a['best'], p.get('ppd') or 0)
                elif board_id == 'cricket' and gid == 'cricket' and darts:
                    a['games'] += 1
                    a['darts'] += darts
                    a['marks'] += (p.get('mpr') or 0) * darts / 3
                    a['best'] = max(a['best'], p.get('mpr') or 0)
                elif board_id == 'countup' and gid == 'countup' and darts:
                    a['games'] += 1
                    a['sum'] += p.get('score') or 0
                    if (p.get('score') or 0) > a['best']:
                        a['best'], a['best_game'] = p.get('score') or 0, _date(g.get('date', ''))
                elif board_id == 'wins':
                    a['games'] += 1
                    a['wins'] += 1 if p.get('winner') else 0
                elif board_id == 'awards':
                    a['games'] += 1
                    for k, v in (p.get('awards') or {}).items():
                        a['awards'][k] = a['awards'].get(k, 0) + v
                elif board_id == 'turn' and gid in ('x01', 'countup') and darts:
                    a['games'] += 1
                    if (p.get('best_turn') or 0) > a['best']:
                        a['best'], a['best_game'] = p.get('best_turn') or 0, f"{g.get('title', '')}, le {_date(g.get('date', ''))}"
                else:
                    continue
                counted = True
            total += 1 if counted else 0

        rows = []
        for pid, a in acc.items():
            if not a['games']:
                continue
            prof = known[pid]
            r = {'pid': pid, 'name': prof['name'], 'color': prof['color'], 'games': a['games']}
            if board_id == 'x01':
                v = a['points'] / a['darts']
                r.update(key=(v, a['best']), value=_num(v), unit='PPD',
                         detail=[('Record', _num(a['best'])), ('Parties', a['games'])])
            elif board_id == 'cricket':
                v = a['marks'] / (a['darts'] / 3)
                r.update(key=(v, a['best']), value=_num(v), unit='MPR',
                         detail=[('Record', _num(a['best'])), ('Parties', a['games'])])
            elif board_id == 'countup':
                r.update(key=(a['best'], a['sum'] / a['games']), value=str(int(a['best'])), unit='PTS',
                         detail=[('Moyenne', str(round(a['sum'] / a['games']))), ('Parties', a['games'])])
            elif board_id == 'wins':
                pct = 100 * a['wins'] / a['games']
                r.update(key=(a['wins'], pct), value=str(a['wins']), unit='VICT.',
                         detail=[('Réussite', f'{round(pct)} %'), ('Parties', a['games'])])
            elif board_id == 'awards':
                n = sum(a['awards'].values())
                if not n:
                    continue
                score = sum(AWARD_WEIGHT.get(k, 2) * v for k, v in a['awards'].items())
                top = sorted(a['awards'].items(), key=lambda kv: (-AWARD_WEIGHT.get(kv[0], 2), -kv[1]))[:2]
                r.update(key=(n, score), value=str(n), unit='AWARDS',
                         detail=[(AWARDS.get(k, k.upper()), v) for k, v in top])
            elif board_id == 'turn':
                if not a['best']:
                    continue
                r.update(key=(a['best'], 0), value=str(int(a['best'])), unit='PTS',
                         detail=[('Partie', a['best_game'])])
            rows.append(r)
        rows.sort(key=lambda r: r['key'], reverse=True)
        out = []
        for i, r in enumerate(rows[:limit]):
            r.pop('key')
            r['rank'] = i + 1
            r['detail'] = [[k, v] for k, v in r['detail']]
            out.append(r)
        return {'rows': out, 'players': len(rows), 'games': total}

    def summary(self, profiles: list[dict], period: str = 'all', top: int = 3) -> list[dict]:
        """Podiums de chaque tableau (écran d'attente de la borne)."""
        res = []
        for b in BOARDS:
            r = self.board(b['id'], period, profiles, limit=top)
            if r['rows']:
                res.append({'id': b['id'], 'title': b['title'], 'subtitle': b['subtitle'], 'rows': r['rows']})
        return res


def demo_history(path, profiles, n=60, seed=7):
    """Historique fictif pour essayer l'écran (simulation)."""
    import random
    rnd = random.Random(seed)
    now = time.time()
    with open(path, 'a', encoding='utf-8') as f:
        for i in range(n):
            gid = rnd.choice(['x01', 'x01', 'cricket', 'countup'])
            players = []
            for p in rnd.sample(profiles, k=min(len(profiles), rnd.randint(2, 3))):
                skill = (sum(map(ord, p['id'])) % 10) / 10
                darts = rnd.randint(30, 60)
                ppd = round(rnd.uniform(12, 22) + 10 * skill, 2)
                aw = {}
                if rnd.random() < 0.15 + 0.2 * skill:
                    aw[rnd.choice(['ton80', 'hat_trick', 'high_ton', 'low_ton', 'low_ton', 'three_bed'])] = 1
                players.append({'name': p['name'], 'pid': p['id'], 'score': int(ppd * 24) if gid == 'countup' else 0,
                                'darts': darts, 'ppd': ppd, 'mpr': round(rnd.uniform(1.2, 2.4) + skill, 2),
                                'best_turn': rnd.choice([60, 81, 95, 100, 121, 140, 180 if skill > .6 else 100]),
                                'awards': aw, 'winner': False})
            rnd.choice(players)['winner'] = True
            date = time.strftime('%Y-%m-%d %H:%M', time.localtime(now - (n - i) * 3600 * 9))
            f.write(json.dumps({'date': date, 'game': gid, 'title': gid.upper(), 'opts': {}, 'players': players},
                               ensure_ascii=False) + '\n')
