"""Suggestions de finish pour les jeux 01 (double out, master out, open out)."""
from __future__ import annotations

from functools import lru_cache

from .board import Hit

DOUBLE_PREF = [20, 16, 8, 18, 12, 10, 4, 14, 6, 2, 19, 17, 15, 13, 11, 9, 7, 5, 3, 1]


def _all_hits(fat_bull: bool):
    hits = []
    for n in range(1, 21):
        hits.append(Hit('S', n))
        hits.append(Hit('D', n))
        hits.append(Hit('T', n))
    hits.append(Hit('SB', 25))
    hits.append(Hit('DB', 25))
    return [(h, h.points(fat_bull)) for h in hits]


def _finish_ok(h: Hit, out: str) -> bool:
    if out == 'double':
        return h.is_double
    if out == 'master':
        return h.is_double or h.is_triple
    return True


def _setup_cost(h: Hit) -> float:
    if h.ring == 'T':
        return 1.0 + (20 - h.number) * 0.18
    if h.ring == 'S':
        return 0.6 + (20 - h.number) * 0.03
    if h.ring == 'SB':
        return 3.0
    if h.ring == 'DB':
        return 4.0
    return 4.5 + (20 - h.number) * 0.05     # double en préparation : à éviter


def _finish_cost(h: Hit, out: str) -> float:
    if h.ring == 'DB':
        return 7.0
    if h.ring == 'D':
        return DOUBLE_PREF.index(h.number) * 0.35
    if h.ring == 'T':
        return 2.0 + (20 - h.number) * 0.1
    if h.ring == 'SB':
        return 3.0
    return 0.2 + (20 - h.number) * 0.02


@lru_cache(maxsize=4096)
def suggest(remaining: int, darts_left: int = 3, out: str = 'double', fat_bull: bool = True) -> tuple:
    """Meilleur chemin de finish (tuple de Hit) ou () s'il n'y en a pas."""
    if remaining <= 0 or darts_left <= 0 or remaining > 180:
        return ()
    hits = _all_hits(fat_bull)
    finishers = {}
    for h, pts in hits:
        if _finish_ok(h, out):
            c = _finish_cost(h, out)
            if pts not in finishers or c < finishers[pts][1]:
                finishers[pts] = (h, c)
    best = None
    # 1 fléchette
    if remaining in finishers:
        h, c = finishers[remaining]
        best = ((h,), c)
    if best is None and darts_left >= 2:
        for h1, p1 in hits:
            rest = remaining - p1
            if rest in finishers:
                h2, c2 = finishers[rest]
                c = _setup_cost(h1) + c2
                if best is None or c < best[1]:
                    best = ((h1, h2), c)
    if best is None and darts_left >= 3:
        setups = sorted(hits, key=lambda x: _setup_cost(x[0]))
        for h1, p1 in setups:
            for h2, p2 in setups:
                rest = remaining - p1 - p2
                if rest in finishers:
                    h3, c3 = finishers[rest]
                    c = _setup_cost(h1) + _setup_cost(h2) + c3
                    if best is None or c < best[1]:
                        best = ((h1, h2, h3), c)
    if not best:
        return ()
    path = list(best[0])
    # les fléchettes de préparation : la plus grosse d'abord (T19 S10 D16 plutôt que S10 T19 D16)
    setup = sorted(path[:-1], key=lambda h: -h.points(fat_bull))
    return tuple(setup + [path[-1]])


def suggest_codes(remaining: int, darts_left: int = 3, out: str = 'double', fat_bull: bool = True) -> list:
    return [h.code for h in suggest(remaining, darts_left, out, fat_bull)]
