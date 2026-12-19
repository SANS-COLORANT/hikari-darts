"""Tests des règles et de la session : python3 -m pytest -q"""
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('HIKARI_DATA', tempfile.mkdtemp())

from hikari.board import parse_hit, ZONES, NB_ZONES  # noqa: E402
from hikari.checkout import suggest_codes  # noqa: E402
from hikari.games import GAMES, preset_list  # noqa: E402

P2 = [{'name': 'A'}, {'name': 'B'}]


def play(g, codes, t=0.0):
    for c in codes:
        assert g.throw(parse_hit(c), t), c


def test_board():
    assert NB_ZONES == 102 and len(ZONES) == 102
    assert parse_hit('T20').points() == 60
    assert parse_hit('SB').points() == 25 and parse_hit('SB').points(True) == 50
    assert parse_hit('s5').ring == 'SI'
    assert parse_hit('D25').ring == 'DB'
    assert parse_hit('S7').zones() == ['SO7', 'SI7']
    assert parse_hit('S7').matches_zone('SI7') and not parse_hit('T7').matches_zone('SI7')


def test_checkout():
    assert suggest_codes(170) == ['T20', 'T20', 'DB']
    assert suggest_codes(100) == ['T20', 'D20']
    assert suggest_codes(169) == []
    assert suggest_codes(32, 1) == ['D16']
    assert suggest_codes(3, 1) == []
    assert suggest_codes(3, 1, 'open') == ['S3']


def test_x01_bust_and_double_out():
    g = GAMES['x01'](P2, {'start': 301, 'out': 'double', 'rounds': 0})
    play(g, ['T20', 'T20', 'T20'])
    assert g.players[0].score == 121
    g.next_turn(0)
    play(g, ['S1', 'S1', 'S1'])
    g.next_turn(0)
    play(g, ['T20', 'T20'])             # 121 - 120 = 1 -> bust en double out
    assert g.message == 'BUST' and g.players[0].score == 121 and g.phase == 'turn_over'
    g.next_turn(0)
    play(g, ['S1', 'S1', 'S1'])
    g.next_turn(0)
    play(g, ['T20', 'T11', 'D14'])
    assert g.phase == 'over' and g.winners == [0]


def test_x01_double_in():
    g = GAMES['x01']([{'name': 'A'}], {'start': 301, 'in': 'double'})
    play(g, ['T20', 'D10', 'S5'])
    assert g.players[0].score == 301 - 20 - 5


def test_x01_awards():
    g = GAMES['x01'](P2, {'start': 501})
    play(g, ['T20', 'T20', 'T20'])
    assert any(e['type'] == 'award' and e['name'] == 'ton80' for e in g.take_events())
    g.next_turn(0)
    play(g, ['SB', 'DB', 'SB'])
    assert any(e['type'] == 'award' and e['name'] == 'hat_trick' for e in g.take_events())


def test_round_limit_ends_without_button():
    g = GAMES['countup'](P2, {'rounds': 8})
    for _ in range(8):
        for _ in range(2):
            play(g, ['S20', 'S20', 'S20'])
            if g.phase != 'over':
                g.next_turn(0)
    assert g.phase == 'over'


def test_cricket_standard_and_cutthroat():
    g = GAMES['cricket'](P2, {'mode': 'standard'})
    play(g, ['T20', 'T20', 'S20'])
    assert g.players[0].score == 80 and g.players[0].marks == 7
    g = GAMES['cricket'](P2, {'mode': 'cutthroat'})
    play(g, ['T20', 'T20'])
    assert g.players[1].score == 60 and g.players[0].score == 0


def test_cricket_white_horse_and_win():
    g = GAMES['cricket'](P2, {'mode': 'noscore'})
    play(g, ['T20', 'T19', 'T18'])
    assert any(e.get('name') == 'white_horse' for e in g.take_events())
    g.next_turn(0)
    play(g, ['S1', 'S1', 'S1'])
    g.next_turn(0)
    play(g, ['T17', 'T16', 'T15'])
    g.next_turn(0)
    play(g, ['S1', 'S1', 'S1'])
    g.next_turn(0)
    play(g, ['DB', 'SB'])
    assert g.phase == 'over' and g.winners == [0]


def test_halfit():
    g = GAMES['halfit']([{'name': 'A'}], {'start': 40})
    play(g, ['S1', 'S2', 'S3'])            # cible 15 ratée
    assert g.players[0].score == 20


def test_clock_skip():
    g = GAMES['clock']([{'name': 'A'}], {'skip': True})
    play(g, ['T1', 'D4', 'S6'])
    assert g.players[0].data['pos'] == 6


def test_shanghai():
    g = GAMES['shanghai'](P2, {})
    play(g, ['S1', 'D1', 'T1'])
    assert g.phase == 'over' and g.winners == [0]


def test_killer():
    g = GAMES['killer'](P2, {'lives': 3})
    a, b = g.players
    na, nb = a.data['number'], b.data['number']
    play(g, [f'D{na}', f'D{nb}', f'D{nb}'])
    assert a.data['killer'] and b.data['lives'] == 1
    g.next_turn(0)
    play(g, ['S1', 'S1', 'S1'])
    g.next_turn(0)
    play(g, [f'D{nb}'])
    assert g.phase == 'over' and g.winners == [0]


def test_territory():
    g = GAMES['territory'](P2, {})
    play(g, ['D20', 'S1', 'S1'])
    assert g.owner[20] == 0 and g.power[20] == 2 and g.power[1] == 2
    g.next_turn(0)
    play(g, ['T20'])
    assert g.owner[20] == 1 and g.power[20] == 1


def test_flash_mobile_timing():
    g = GAMES['flash'](P2, {'mode': 'mobile', 'speed': 'normal'}, seed=4, now=0.0)
    t = g.t0 + 0.6 * 3 + 0.1
    n = g.sector_at(t)
    assert g.throw(parse_hit(f'T{n}'), t)
    assert g.players[0].score == 90


def test_moles_and_memory_and_roulette():
    g = GAMES['moles'](P2, {}, seed=1, now=0.0)
    t = 0.0
    while not g.moles:
        t += 0.05
        g.tick(t)
    z = g.moles[0]['zone']
    code = 'SB' if z == 'SB' else ('S' + z[2:] if z[:2] in ('SO', 'SI') else z)
    play(g, [code], t + 0.1)
    assert g.players[0].score > 0

    m = GAMES['memory'](P2, {}, seed=2, now=0.0)
    assert not m.throw(parse_hit('S1'), 0.5)          # séquence en cours
    t = m.show_end + 0.1
    play(m, ['S' + s for s in m.seq], t)
    assert m.players[0].score == 30 + 20

    r = GAMES['roulette'](P2, {}, seed=3, now=0.0)
    t = r.spin_end + 0.1
    r.tick(t)
    kind = {'S': 'S', 'D': 'D', 'T': 'T'}[r.kind]
    play(r, [f'{kind}{r.number}'], t)
    assert r.players[0].score == 50


def test_all_games_random_play():
    segs = ['T20', 'D20', 'S20', 'SB', 'DB', 'S1', 'T19', 'D16', 'MISS', 'S5', 'T5', 'S18', 'SI3', 'SO3', 'D3']
    for gid, G in GAMES.items():
        for n in (1, 2, 4):
            if n < G.min_players:
                continue
            g = G([{'name': f'P{i}'} for i in range(n)], {}, seed=n)
            r = random.Random(n)
            t = 0.0
            for _ in range(600):
                if g.phase == 'over':
                    break
                t += 0.4
                g.tick(t)
                if g.phase == 'throw':
                    g.throw(parse_hit(r.choice(segs)), t)
                else:
                    g.next_turn(t)
                g.view(t)
                g.led_scene(t)
                g.take_events()


def test_presets_are_valid():
    for p in preset_list():
        g = GAMES[p['game']]
        keys = {o.key for o in g.options}
        assert set(p['opts']) <= keys, p['id']


def test_announcer_events_x01():
    """Annonceur : total du tour, score à finir au début du tour, bust, game shot final."""
    g = GAMES['x01']([{'name': 'A'}], {'start': 301, 'out': 'double'}, now=0)
    g.take_events()
    play(g, ['T20', 'S19', 'S20'])
    ev = g.take_events()
    te = [e for e in ev if e['type'] == 'turn_end'][0]
    assert te['total'] == 99 and te['scoring'] and not te['bust']
    g.next_turn(1)
    nxt = [e for e in g.take_events() if e['type'] == 'next_player'][0]
    assert nxt['new_round'] and 'require' not in nxt and nxt['last_round'] is False     # 202 : pas finissable
    play(g, ['T19', 'T14', 'MISS'])
    g.next_turn(2)
    nxt = [e for e in g.take_events() if e['type'] == 'next_player'][0]
    assert nxt['require'] == 103
    play(g, ['T20', 'S3', 'S20'])
    g.next_turn(3)
    assert [e for e in g.take_events() if e['type'] == 'next_player'][0]['require'] == 20
    play(g, ['T20'])                                     # 60 > 20 : bust
    ev = g.take_events()
    assert any(e['type'] == 'bust' for e in ev)
    assert [e for e in ev if e['type'] == 'turn_end'][0]['bust']
    g.next_turn(4)
    g.take_events()
    play(g, ['D10'])
    ev = g.take_events()
    co = [e for e in ev if e['type'] == 'checkout'][0]
    assert co['final'] and co['value'] == 20 and any(e['type'] == 'game_over' for e in ev)


def test_cricket_does_not_call_score():
    g = GAMES['cricket'](P2, {}, now=0)
    g.take_events()
    play(g, ['T20', 'T19', 'S18'])
    assert not [e for e in g.take_events() if e['type'] == 'turn_end'][0]['scoring']
