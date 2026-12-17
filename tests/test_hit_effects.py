"""Effets LED de touche : chaque famille allume la cible puis s'éteint vite (on en voit 60 par partie)."""
from hikari.board import parse_hit
from hikari.led import effects as fx


def lit(effects, t):
    frame = fx.black_frame()
    for e in effects:
        e.apply(frame, t)
    return sum(1 for c in frame if max(c) > 30)


def test_every_hit_lights_then_fades():
    for code in ('S20', 'SI3', 'D16', 'T5', 'T20', 'SB', 'DB', 'MISS'):
        eff = fx.hit_effects(parse_hit(code).to_dict(), (57, 230, 255), 0.0)
        assert eff
        assert max(lit(eff, t) for t in (0.05, 0.15, 0.3)) > 0, code
        assert all(e.done(2.0) for e in eff), code


def test_double_bull_iris_then_burst():
    eff = fx.hit_effects(parse_hit('DB').to_dict(), (255, 255, 255), 0.0)
    # l'iris se referme : peu de zones au bord avant 0,18 s, puis toute la cible s'allume
    assert lit(eff, 0.1) < lit(eff, 0.3)
    assert lit(eff, 0.3) > 60


def test_t20_is_bigger_than_other_triples():
    t20 = fx.hit_effects(parse_hit('T20').to_dict(), (57, 230, 255), 0.0)
    t5 = fx.hit_effects(parse_hit('T5').to_dict(), (57, 230, 255), 0.0)
    assert max(lit(t20, t) for t in (0.1, 0.2, 0.3)) > max(lit(t5, t) for t in (0.1, 0.2, 0.3))
