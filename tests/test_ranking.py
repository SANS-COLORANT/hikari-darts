import json

from hikari.ranking import Rankings, demo_history

PROFILES = [{'id': 'a', 'name': 'ANNA', 'color': '#39E6FF'}, {'id': 'b', 'name': 'BOB', 'color': '#FF3E8A'}]


def write(path, entries):
    with open(path, 'w', encoding='utf-8') as f:
        for e in entries:
            f.write(json.dumps(e) + '\n')


def game(gid, players, date='2026-12-01 20:00'):
    return {'date': date, 'game': gid, 'title': gid, 'opts': {}, 'players': players}


def pl(pid, **kw):
    base = {'name': pid, 'pid': pid, 'score': 0, 'darts': 30, 'ppd': 20.0, 'mpr': 2.0, 'best_turn': 60, 'awards': {},
            'winner': False}
    base.update(kw)
    return base


def test_moyenne_ponderee_par_flechettes(tmp_path):
    h = tmp_path / 'history.jsonl'
    # ANNA : 30 fl. à 30 PPD + 90 fl. à 10 PPD = 15 PPD ; BOB : 20 PPD
    write(h, [game('x01', [pl('a', ppd=30.0, darts=30), pl('b', ppd=20.0)]),
              game('x01', [pl('a', ppd=10.0, darts=90), pl('b', ppd=20.0)])])
    rows = Rankings(h).board('x01', 'all', PROFILES)['rows']
    assert [r['name'] for r in rows] == ['BOB', 'ANNA']
    assert rows[1]['value'] == '15,00' and rows[1]['detail'][0] == ['Record', '30,00']


def test_invites_et_profils_supprimes_ignores(tmp_path):
    h = tmp_path / 'history.jsonl'
    write(h, [game('x01', [pl('a'), {**pl('zz'), 'pid': None}, pl('supprime')])])
    rows = Rankings(h).board('x01', 'all', PROFILES)['rows']
    assert [r['name'] for r in rows] == ['ANNA']


def test_periode_et_relecture(tmp_path):
    h = tmp_path / 'history.jsonl'
    write(h, [game('x01', [pl('a', winner=True)], date='2020-01-01 10:00')])
    r = Rankings(h)
    assert r.board('wins', 'week', PROFILES)['rows'] == []
    assert r.board('wins', 'all', PROFILES)['rows'][0]['value'] == '1'
    with open(h, 'a', encoding='utf-8') as f:          # une nouvelle partie : le classement suit
        f.write(json.dumps(game('x01', [pl('b', winner=True)], date='2099-01-01 10:00')) + '\n')
    assert len(r.board('wins', 'all', PROFILES)['rows']) == 2


def test_ligne_abimee_et_fichier_absent(tmp_path):
    h = tmp_path / 'history.jsonl'
    h.write_text('{"date": "2026-12-01 20:00", "game": "x01", "players": [' + '\n' +
                 json.dumps(game('x01', [pl('a')])) + '\n', encoding='utf-8')
    assert len(Rankings(h).board('x01', 'all', PROFILES)['rows']) == 1
    assert Rankings(tmp_path / 'absent.jsonl').summary(PROFILES) == []


def test_tous_les_tableaux(tmp_path):
    h = tmp_path / 'history.jsonl'
    demo_history(h, PROFILES, n=40)
    summary = Rankings(h).summary(PROFILES)
    assert {b['id'] for b in summary} >= {'x01', 'wins', 'turn'}
    for b in summary:
        assert 1 <= len(b['rows']) <= 3 and b['rows'][0]['rank'] == 1
