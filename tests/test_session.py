"""Session complète sans matériel : menus, partie, annulation, calibration, LED."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['HIKARI_DATA'] = tempfile.mkdtemp()

from hikari.config import load_hardware, load_settings  # noqa: E402
from hikari.led.engine import LedEngine  # noqa: E402
from hikari.led.mapping import generate_layout, LedMap  # noqa: E402
from hikari.session import Session  # noqa: E402


class Recorder:
    def __init__(self):
        self.events = []
        self.states = 0

    def __call__(self, kind, payload):
        if kind == 'events':
            self.events.extend(payload)
        else:
            self.states += 1


def make():
    hw = load_hardware()
    hw['matrix']['driver'] = 'none'
    rec = Recorder()
    eng = LedEngine(None, generate_layout({'D': 3, 'SO': 4, 'T': 2, 'SI': 4}))
    s = Session(hw, load_settings(), eng, rec)
    return s, eng, rec


def test_full_game_flow_and_undo():
    s, eng, rec = make()
    s.action({'a': 'ok'})                       # accueil -> menu
    assert s.screen == 'menu'
    s.action({'a': 'ok', 'cat': 0, 'item': 0})  # 301
    assert s.screen == 'setup'
    s.action({'a': 'ok'})                       # le curseur est sur Commencer
    assert s.screen == 'game' and s.game.title == '301'
    s.on_segment('T20', 0)
    s.on_segment('T20', 0)
    assert s.game.players[0].score == 181
    s.action({'a': 'undo'})
    assert s.game.players[0].score == 241
    s.action({'a': 'miss'})
    s.action({'a': 'miss'})
    assert s.game.phase == 'turn_over'
    s.on_segment('T20', 0)                      # fléchette retirée de la cible : ignorée
    assert s.game.players[0].score == 241
    s.action({'a': 'next'})
    assert s.game.current == 1
    st = s.state()
    assert st['game']['players'][1]['score'] == 301
    for _ in range(40):
        eng.render(1.0)


def test_board_navigation_in_menus():
    s, eng, rec = make()
    s.on_segment('S3', 0)                       # accueil : n'importe quelle fléchette ouvre le menu
    assert s.screen == 'menu'
    s.last_hit_at = -10
    s.on_segment('S6', 10)                      # 6 = droite
    assert s.cursor['item'] == 1
    s.last_hit_at = -10
    s.on_segment('DB', 20)                      # bull = OK
    assert s.screen == 'setup'


def test_calibration_saves_codes():
    s, eng, rec = make()
    s.open_system('calibrate')
    s.on_code('2610')
    s.on_code('2611')
    s.action({'a': 'right'})
    assert s.calib['learned'] == {'S1': '2610', 'S2': '2611'}
    s.calib['index'] = len(s.calib['order'])
    s.calib['done'] = True
    s.cursor['row'] = 0
    s.action({'a': 'ok'})
    assert s.code_to_seg['2610'] == 'S1'


def test_unknown_code_and_known_code():
    s, eng, rec = make()
    s.code_to_seg = {'99': 'T20'}
    s.screen = 'menu'
    s.open_setup(s.presets[1])
    s.start_game()
    s.on_code('99')
    assert s.game.players[0].score == 441
    s.on_code('12345')
    assert any(e['type'] == 'unknown_code' for e in rec.events)


def test_led_engine_power_limit_and_map():
    m = LedMap.from_section({'S20': '0-6', 'D20': '7,8', 'SB': '9'})
    assert m.zone_leds['SO20'] == m.zone_leds['SI20'] == list(range(7))
    e = LedEngine(None, m, max_ma=50, ma_per_channel=20, brightness=1.0)
    e.scene_fn = lambda now: {'SO20': (255, 255, 255), 'D20': (255, 255, 255)}
    buf = e.render(0)
    assert e.limited and len(buf) == 30
    assert e.current_ma <= 50


def test_ledmap_wizard():
    s, eng, rec = make()
    s.open_system('ledmap')
    s.ledmap_op({'op': 'clear'})
    s.ledmap_op({'op': 'assign', 'zone': 'D20'})
    s.ledmap_op({'op': 'size', 'delta': 1})
    s.ledmap_op({'op': 'assign', 'zone': 'SO20'})
    assert s.lm['zones'] == {'D20': [0, 1, 2], 'SO20': [3, 4, 5, 6]}
    s.ledmap_op({'op': 'undo'})
    assert 'SO20' not in s.lm['zones'] and s.lm['cursor'] == 3
    s.ledmap_op({'op': 'save'})
    assert eng.ledmap.count == 3
    eng.render(0)


def test_led_games_through_session():
    """Chaque jeu lumière, piloté par la session : les événements LED des jeux ne doivent rien casser."""
    import random
    import hikari.session as hs

    def boom(*a, **k):
        raise AssertionError(a)
    hs.log.exception = boom
    s, eng, rec = make()
    r = random.Random(1)
    for p in s.presets:
        s.screen = 'menu'
        s.open_setup(p)
        s._set_count(max(2, len(s.setup_players)))
        s.start_game()
        t = s.now()
        for _ in range(60):
            if s.game.phase == 'over':
                break
            t += 0.5
            s.game.tick(t)
            if s.game.phase == 'throw':
                for seg in ('T20', 'D1', 'S5', 'SB'):
                    s.on_segment(r.choice([seg, f'T{r.randint(1, 20)}', f'S{r.randint(1, 20)}']), t)
            s.action({'a': 'next'})
            eng.render(t)
        assert s.game is not None
