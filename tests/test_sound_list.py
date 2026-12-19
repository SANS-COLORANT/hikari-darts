import json

from hikari.server import WEB, embedded_sounds


def test_liste_sons_a_jour():
    """web/sounds/liste.json (embarquée dans l'APK) doit lister exactement les sons de web/sounds.
    Sinon : python3 tools/sons/liste_sons.py"""
    with open(WEB / 'sounds' / 'liste.json', encoding='utf-8') as f:
        assert json.load(f) == embedded_sounds()


def test_annonces_presentes():
    s = embedded_sounds()
    for key in ('v_t20', 'v_d16', 'v_bull', 'v_dbull', 'v_score0', 'v_score180', 'v_require170', 'v_bust',
                'v_gameshot_match', 'v_next', 'v_round20', 'v_last_round', 'score_high', 'bust', 'gameshot'):
        assert key in s, key
    assert len(s['v_bust']) == 2 and len(s['v_next']) == 3
