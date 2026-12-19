"""
La session : tout l'état de la borne (écran affiché, menus, partie en cours, calibration…).

Les écrans (borne, tablette) ne font qu'afficher cet état et envoyer des actions :
    up / down / left / right / ok / back      navigation
    next   joueur suivant        miss   fléchette ratée
    undo   annuler               menu   pause / retour
Les mêmes actions viennent des boutons physiques, du clavier ou d'un pavé numérique USB,
et de la cible elle-même dans les menus (haut / bas / gauche / droite, bull = OK).
"""
from __future__ import annotations

import copy
import logging
import math
import os
import subprocess
import time
import uuid

from .board import ALL_SEGMENTS, ZONES, BOARD_ORDER, MISS, parse_hit, sector_zones, zone_kind, ZONE_INDEX
from .colors import rgb, scale, WHITE, hsv
from .config import (JsonStore, append_history, save_keys, save_ledmap, save_settings, load_hardware,
                     read_history)
from .games import CATEGORIES, GAMES, preset_list
from .games.base import PLAYER_COLORS
from .led import effects as fx
from .led import scenes
from .led.mapping import LedMap, format_indices
from .ranking import BOARDS as RANK_BOARDS, PERIODS as RANK_PERIODS, Rankings

# fin de partie -> écran des résultats (les démos filmées image par image l'allongent : HIKARI_OVER_DELAY)
OVER_DELAY = float(os.environ.get('HIKARI_OVER_DELAY', 7.0))
log = logging.getLogger('hikari.session')

SYSTEM_ITEMS = [
    {'id': 'settings', 'title': 'RÉGLAGES', 'subtitle': 'Luminosité, son, changement de joueur'},
    {'id': 'profiles', 'title': 'JOUEURS', 'subtitle': 'Profils et statistiques'},
    {'id': 'calibrate', 'title': 'CALIBRER LA CIBLE', 'subtitle': 'Apprendre les codes de la matrice'},
    {'id': 'boardtest', 'title': 'TESTER LA CIBLE', 'subtitle': 'Voir chaque fléchette détectée'},
    {'id': 'ledmap', 'title': 'ASSISTANT LED', 'subtitle': 'Associer les LED aux zones (tablette)'},
    {'id': 'ledtest', 'title': 'TEST LED', 'subtitle': 'Anneaux, secteurs, LED une par une'},
    {'id': 'power', 'title': 'ARRÊT', 'subtitle': 'Redémarrer ou éteindre'},
]

SETTINGS_ROWS = [
    ('brightness', 'Luminosité des LED', [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0], 'pct'),
    ('max_current_ma', 'Courant max des LED', [1000, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 8000, 10000], 'amp'),
    ('volume', 'Volume', [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0], 'pct'),
    ('auto_next', 'Joueur suivant', [0, 2, 3, 5, 8], 'auto'),
    ('nav_board', 'Naviguer avec la cible', [True, False], 'bool'),
    ('quality', 'Effets à l\'écran', ['high', 'low'], 'quality'),
    ('videos', 'Animations vidéo', ['auto', 'over', 'full', 'off'], 'videos'),
    ('led_preview', 'Cible virtuelle à l\'écran', [True, False], 'bool'),
    ('attract_leds', 'Animation LED en attente', [True, False], 'bool'),
    ('idle_minutes', 'Extinction LED en attente', [0, 5, 10, 20, 30], 'minutes'),
]

PAUSE_ROWS = [('resume', 'Reprendre'), ('undo', 'Annuler la dernière fléchette'), ('restart', 'Recommencer'),
              ('quit', 'Quitter la partie')]
RESULT_ROWS = [('again', 'Rejouer'), ('setup', 'Changer les réglages'), ('menu', 'Autre jeu')]
POWER_ROWS = [('back', 'Retour'), ('restart_app', 'Redémarrer le logiciel'), ('reboot', 'Redémarrer le Raspberry'),
              ('shutdown', 'Éteindre le Raspberry')]
CALIB_BUTTONS = ['btn:next', 'btn:miss', 'btn:undo', 'btn:menu']
LEDTEST_MODES = [('rings', 'Anneaux'), ('sectors', 'Secteurs'), ('walk', 'LED une par une'), ('white', 'Blanc 30 %'),
                 ('rainbow', 'Arc-en-ciel')]
KIND_COLORS = {'E': (255, 200, 0), 'D': (255, 0, 60), 'SO': (255, 255, 255), 'T': (0, 255, 80),
               'SI': (40, 90, 255), 'SB': (255, 140, 0), 'DB': (255, 0, 0)}


def _fmt(kind, v):
    if kind == 'pct':
        return f'{int(round(v * 100))} %'
    if kind == 'amp':
        return f'{v / 1000:.1f} A'.replace('.', ',')
    if kind == 'auto':
        return 'Bouton' if not v else f'Auto {v} s'
    if kind == 'bool':
        return 'Oui' if v else 'Non'
    if kind == 'quality':
        return {'high': 'Complets', 'low': 'Allégés (Pi 3)'}.get(v, v)
    if kind == 'videos':
        return {'auto': 'Automatique', 'over': 'Superposées', 'full': 'Plein écran (léger)',
                'off': 'Non'}.get(v, v)
    if kind == 'minutes':
        return 'Jamais' if not v else f'{v} min'
    return str(v)


class Session:
    def __init__(self, hw: dict, settings: dict, leds, notify):
        self.hw = hw
        self.settings = settings
        self.leds = leds
        self.notify = notify                   # notify(kind, payload) : 'state' ou 'events'
        self.presets = preset_list()
        self.cats = CATEGORIES + [{'id': 'ranking', 'label': 'Classement'}, {'id': 'system', 'label': 'Système'}]
        self.ranking = Rankings()
        self.rank = {'board': 0, 'period': 0}
        self.screen = 'attract'
        self.cursor = {'cat': 0, 'item': 0, 'row': 0}
        self.game = None
        self.undo_stack = []
        self.paused = False
        self.pause_row = 0
        self.preset = self.presets[1]
        self.setup_opts = {}
        self.setup_players = []
        self.random_order = False
        self.result = None
        self.result_row = 0
        self.over_at = None
        self.turn_over_at = None
        self.profiles_store = JsonStore('profiles.json', [])
        self.profiles = self.profiles_store.load()
        self.calib = None
        self.board_log = []
        self.lm = None
        self.lt = None
        self.power_row = 0
        self.last_activity = time.monotonic()
        self.last_hit_at = 0.0
        self.toast = None
        self.reload_hardware(hw)
        self._init_players()
        self.leds.scene_fn = self.led_scene

    # ------------------------------------------------------------------ matériel
    def reload_hardware(self, hw):
        self.hw = hw
        self.code_to_seg = {code: seg for seg, code in hw['keys'].items()}
        self.code_to_button = {}
        for action, spec in hw['buttons'].items():
            if spec.lower().startswith('m:'):
                self.code_to_button[spec[2:].strip()] = action

    # ------------------------------------------------------------------ utilitaires
    def emit(self, events):
        if events:
            self.notify('events', events)

    def changed(self):
        self.notify('state', None)

    def now(self):
        return time.monotonic()

    def set_toast(self, text, tone='info'):
        self.toast = {'text': text, 'tone': tone, 'at': time.time()}

    def menu_items(self, cat_index=None):
        ci = self.cursor['cat'] if cat_index is None else cat_index
        cat = self.cats[ci]['id']
        if cat == 'system':
            return SYSTEM_ITEMS
        if cat == 'ranking':
            return RANK_BOARDS
        return [p for p in self.presets if p['category'] == cat]

    # ------------------------------------------------------------------ joueurs
    def _init_players(self):
        last = self.settings.get('last_players') or []
        self.setup_players = []
        for i, slot in enumerate(last[:8]):
            prof = self.profile(slot.get('profile')) if slot.get('profile') else None
            if prof:
                self.setup_players.append({'profile': prof['id'], 'name': prof['name'], 'color': prof['color']})
            else:
                self.setup_players.append(self._guest(len(self.setup_players)))
        if not self.setup_players:
            self.setup_players = [self._guest(0), self._guest(1)]

    def _guest(self, i):
        return {'profile': None, 'name': f'JOUEUR {i + 1}', 'color': PLAYER_COLORS[i % len(PLAYER_COLORS)]}

    def profile(self, pid):
        return next((p for p in self.profiles if p['id'] == pid), None)

    def _cycle_player(self, slot, delta):
        used = {s['profile'] for j, s in enumerate(self.setup_players) if j != slot and s['profile']}
        choices = [None] + [p['id'] for p in self.profiles if p['id'] not in used]
        cur = self.setup_players[slot]['profile']
        i = choices.index(cur) if cur in choices else 0
        pid = choices[(i + delta) % len(choices)]
        self._set_player(slot, pid)

    def _set_player(self, slot, pid):
        prof = self.profile(pid) if pid else None
        if prof:
            self.setup_players[slot] = {'profile': prof['id'], 'name': prof['name'], 'color': prof['color']}
        else:
            self.setup_players[slot] = self._guest(slot)
        self._fix_colors()

    def _fix_colors(self):
        seen = set()
        for i, s in enumerate(self.setup_players):
            if s['color'] in seen:
                for c in PLAYER_COLORS:
                    if c not in seen:
                        s['color'] = c
                        break
            seen.add(s['color'])

    def _set_count(self, n):
        g = GAMES[self.preset['game']]
        n = max(g.min_players, min(g.max_players, n))
        while len(self.setup_players) < n:
            self.setup_players.append(self._guest(len(self.setup_players)))
        del self.setup_players[n:]
        self._fix_colors()

    # ------------------------------------------------------------------ écran de préparation
    def setup_rows(self):
        g = GAMES[self.preset['game']]
        rows = []
        for o in g.options:
            if o.key in self.preset['opts']:
                continue
            rows.append({'kind': 'opt', 'key': o.key})
        rows.append({'kind': 'count'})
        for i in range(len(self.setup_players)):
            rows.append({'kind': 'player', 'slot': i})
        if len(self.setup_players) > 1:
            rows.append({'kind': 'order'})
        rows.append({'kind': 'start'})
        return rows

    def open_setup(self, preset):
        self.preset = preset
        g = GAMES[preset['game']]
        saved = (self.settings.get('last_opts') or {}).get(preset['id'], {})
        self.setup_opts = {o.key: saved.get(o.key, o.default) for o in g.options}
        self.setup_opts.update(preset['opts'])
        self._set_count(len(self.setup_players))
        self.screen = 'setup'
        rows = self.setup_rows()
        self.cursor['row'] = len(rows) - 1      # curseur directement sur « Commencer »

    def _adjust_opt(self, key, delta):
        g = GAMES[self.preset['game']]
        o = next(o for o in g.options if o.key == key)
        vals = [v for v, _ in o.choices]
        cur = self.setup_opts.get(key, o.default)
        i = vals.index(cur) if cur in vals else 0
        self.setup_opts[key] = vals[(i + delta) % len(vals)]

    def setup_action(self, a, msg):
        rows = self.setup_rows()
        if 'row' in msg and isinstance(msg['row'], int):
            self.cursor['row'] = max(0, min(len(rows) - 1, msg['row']))
        r = self.cursor['row'] = max(0, min(len(rows) - 1, self.cursor['row']))
        row = rows[r]
        if a == 'up':
            self.cursor['row'] = (r - 1) % len(rows)
        elif a == 'down':
            self.cursor['row'] = (r + 1) % len(rows)
        elif a in ('left', 'right', 'ok'):
            d = -1 if a == 'left' else 1
            if row['kind'] == 'opt':
                self._adjust_opt(row['key'], d)
            elif row['kind'] == 'count':
                self._set_count(len(self.setup_players) + d)
            elif row['kind'] == 'player':
                self._cycle_player(row['slot'], d)
            elif row['kind'] == 'order':
                self.random_order = not self.random_order
            elif row['kind'] == 'start' and a == 'ok':
                self.start_game()
                return
            if a == 'ok' and row['kind'] != 'start':
                pass
        elif a in ('back', 'menu'):
            self.screen = 'menu'

    # ------------------------------------------------------------------ partie
    def start_game(self, now=None):
        now = now or self.now()
        g = GAMES[self.preset['game']]
        players = [dict(p) for p in self.setup_players]
        if self.random_order:
            import random
            random.shuffle(players)
        self.game = g([{'name': p['name'], 'color': p['color'], 'id': p['profile']} for p in players],
                      self.setup_opts, seed=None, now=now)
        self.game.title = self.preset['title']
        self.game_players = players
        self.undo_stack = []
        self.paused = False
        self.over_at = None
        self.turn_over_at = None
        self.result = None
        self.screen = 'game'
        self.settings['last_players'] = [{'profile': p['profile']} for p in self.setup_players]
        lo = self.settings.setdefault('last_opts', {})
        lo[self.preset['id']] = dict(self.setup_opts)
        save_settings(self.settings)
        ev = [{'type': 'game_start', 'title': self.game.title, 'players': [p.name for p in self.game.players]}]
        ev += self.game.take_events()
        self.leds.clear_effects()
        self.leds.add([fx.Sweep(now, rgb(self.game.player.color), 1.2, 1.0), fx.Ripple(now + 0.4, WHITE, (0, 0), 1.0)])
        self.emit(ev)
        self.changed()

    def _snapshot(self):
        self.undo_stack.append(copy.deepcopy(self.game))
        if len(self.undo_stack) > 300:
            self.undo_stack.pop(0)

    def throw(self, hit, now):
        g = self.game
        if g is None or self.paused or g.phase != 'throw':
            return
        snap = copy.deepcopy(g)
        if not g.throw(hit, now):
            if not g.accepts_darts(now):
                self.emit([{'type': 'rejected', 'text': 'Attendez la fin de l\'animation'}])
            return
        self.undo_stack.append(snap)
        if len(self.undo_stack) > 300:
            self.undo_stack.pop(0)
        self._after_game_events(g.take_events(), now)

    def next_player(self, now):
        g = self.game
        if g is None or g.phase == 'over':
            if g is not None and g.phase == 'over':
                self.show_results()
            return
        self._snapshot()
        g.next_turn(now)
        self._after_game_events(g.take_events(), now)

    def undo(self):
        if not self.undo_stack:
            self.set_toast('Rien à annuler')
            self.changed()
            return
        self.game = self.undo_stack.pop()
        self.over_at = None
        self.turn_over_at = None
        self.leds.clear_effects()
        self.emit([{'type': 'undo'}])
        self.changed()

    def _after_game_events(self, events, now):
        g = self.game
        for e in events:
            try:
                self._led_for_event(g, e, now)
            except Exception:                  # un effet LED ne doit jamais bloquer la partie
                log.exception('effet LED pour %s', e.get('type'))
            if e['type'] == 'game_over':
                self.over_at = now
                self._record_result()
        if g.phase == 'turn_over' and self.turn_over_at is None:
            self.turn_over_at = now
        elif g.phase != 'turn_over':
            self.turn_over_at = None
        self.emit(events)
        self.changed()

    def _led_for_event(self, g, e, now):
        t = e['type']
        pcol = rgb(g.players[e['player']].color) if isinstance(e.get('player'), int) else rgb(g.player.color)
        if t == 'hit' and not e.get('auto'):
            self.leds.add(fx.hit_effects(e['hit'], pcol, now))
        elif t == 'led':
            args = {k: v for k, v in e.items() if k not in ('type', 'fx', 'color')}
            color = rgb(e['color']) if e.get('color') is not None else pcol
            self.leds.add(fx.named_effects(e['fx'], now, color=color, **args))
        elif t == 'award':
            zones = [z for h in g.turn for z in h.zones()] if e['name'] == 'three_bed' else None
            self.leds.add(fx.named_effects(e['name'], now + 0.15, color=pcol, zones=zones))
        elif t == 'next_player':
            self.leds.add(fx.named_effects('next', now, color=rgb(g.players[e['player']].color)))
        elif t == 'game_over':
            self.leds.add(fx.named_effects('win', now + 0.3))

    def _record_result(self):
        g = self.game
        summary = g.stats_summary()
        entry = {'date': time.strftime('%Y-%m-%d %H:%M'), 'game': g.id, 'title': g.title, 'opts': g.opts,
                 'players': summary}
        try:
            append_history(entry)
        except OSError as exc:
            log.error('historique : %s', exc)
        changed = False
        for s in summary:
            prof = self.profile(s['pid']) if s['pid'] else None
            if not prof:
                continue
            st = prof.setdefault('stats', {})
            st['games'] = st.get('games', 0) + 1
            st['wins'] = st.get('wins', 0) + (1 if s['winner'] else 0)
            if g.id in ('x01', 'countup') and s['darts']:
                key = f'ppd_{g.id}'
                st[key] = round(max(st.get(key, 0), s['ppd']), 2)
                hist = st.setdefault(f'{key}_last', [])
                hist.append(s['ppd'])
                del hist[:-20]
            if g.id == 'cricket' and s['mpr']:
                st['mpr_best'] = round(max(st.get('mpr_best', 0), s['mpr']), 2)
                hist = st.setdefault('mpr_last', [])
                hist.append(s['mpr'])
                del hist[:-20]
            if g.id == 'countup':
                st['countup_best'] = max(st.get('countup_best', 0), s['score'])
            for k, v in s['awards'].items():
                aw = st.setdefault('awards', {})
                aw[k] = aw.get(k, 0) + v
            changed = True
        if changed:
            self.profiles_store.save(self.profiles)
        self.result = {'summary': summary, 'ranking': g.ranking(), 'winners': g.winners, 'title': g.title,
                       'subtitle': g.subtitle()}

    def show_results(self):
        if self.game is None:
            return
        if self.result is None:
            self._record_result()
        self.screen = 'results'
        self.result_row = 0
        self.over_at = None
        self.changed()

    def game_action(self, a, msg, now):
        g = self.game
        if self.paused:
            if 'row' in msg and isinstance(msg['row'], int):
                self.pause_row = msg['row'] % len(PAUSE_ROWS)
            if a == 'up':
                self.pause_row = (self.pause_row - 1) % len(PAUSE_ROWS)
            elif a == 'down':
                self.pause_row = (self.pause_row + 1) % len(PAUSE_ROWS)
            elif a in ('back', 'menu'):
                self.paused = False
            elif a == 'ok':
                key = PAUSE_ROWS[self.pause_row][0]
                self.paused = False
                if key == 'undo':
                    self.undo()
                elif key == 'restart':
                    self.start_game(now)
                elif key == 'quit':
                    self.game = None
                    self.screen = 'menu'
            return
        if a == 'miss':
            self.throw(MISS, now)
        elif a == 'next':
            self.next_player(now)
        elif a == 'ok':
            if g.phase in ('turn_over', 'over'):
                self.next_player(now)
        elif a == 'undo':
            self.undo()
        elif a in ('menu', 'back'):
            if g.phase == 'over':
                self.show_results()
            else:
                self.paused = True
                self.pause_row = 0

    def results_action(self, a, msg, now):
        if 'row' in msg and isinstance(msg['row'], int):
            self.result_row = msg['row'] % len(RESULT_ROWS)
        if a == 'up':
            self.result_row = (self.result_row - 1) % len(RESULT_ROWS)
        elif a == 'down':
            self.result_row = (self.result_row + 1) % len(RESULT_ROWS)
        elif a in ('ok', 'next'):
            key = RESULT_ROWS[self.result_row][0]
            if key == 'again':
                self.start_game(now)
            elif key == 'setup':
                self.open_setup(self.preset)
            else:
                self.screen = 'menu'
        elif a in ('back', 'menu'):
            self.screen = 'menu'

    # ------------------------------------------------------------------ menus
    def menu_action(self, a, msg, now):
        if 'cat' in msg and isinstance(msg['cat'], int):
            self.cursor['cat'] = msg['cat'] % len(self.cats)
            self.cursor['item'] = 0
        if 'item' in msg and isinstance(msg['item'], int):
            self.cursor['item'] = msg['item']
        items = self.menu_items()
        n = len(items)
        cols = 3
        i = min(self.cursor['item'], n - 1)
        if a == 'left':
            if i % cols == 0:
                self.cursor['cat'] = (self.cursor['cat'] - 1) % len(self.cats)
                self.cursor['item'] = 0
            else:
                self.cursor['item'] = i - 1
        elif a == 'right':
            if i % cols == cols - 1 or i == n - 1:
                self.cursor['cat'] = (self.cursor['cat'] + 1) % len(self.cats)
                self.cursor['item'] = 0
            else:
                self.cursor['item'] = i + 1
        elif a == 'up':
            if i - cols >= 0:
                self.cursor['item'] = i - cols
            else:
                self.cursor['cat'] = (self.cursor['cat'] - 1) % len(self.cats)
                self.cursor['item'] = 0
        elif a == 'down':
            if i + cols < n:
                self.cursor['item'] = i + cols
            elif i // cols < (n - 1) // cols:
                self.cursor['item'] = n - 1
            else:
                self.cursor['cat'] = (self.cursor['cat'] + 1) % len(self.cats)
                self.cursor['item'] = 0
        elif a in ('ok', 'next'):
            item = items[i]
            if self.cats[self.cursor['cat']]['id'] == 'system':
                self.open_system(item['id'])
            elif self.cats[self.cursor['cat']]['id'] == 'ranking':
                self.rank['board'] = i
                self.screen = 'ranking'
            else:
                self.open_setup(item)
        elif a in ('back', 'menu'):
            self.screen = 'attract'

    def open_system(self, key):
        self.cursor['row'] = 0
        if key == 'settings':
            self.screen = 'settings'
        elif key == 'profiles':
            self.screen = 'profiles'
        elif key == 'calibrate':
            self.calib = {'index': 0, 'learned': {}, 'order': ALL_SEGMENTS + CALIB_BUTTONS, 'dup': None,
                          'last': None, 'done': False}
            self.screen = 'calibrate'
        elif key == 'boardtest':
            self.board_log = []
            self.screen = 'boardtest'
        elif key == 'ledmap':
            cur = self.leds.ledmap
            self.lm = {'size': 3, 'cursor': cur.count, 'zones': {z: list(v) for z, v in cur.zone_leds.items()},
                       'history': [], 'total': max(self.hw['leds']['count'], cur.count, 60)}
            self.screen = 'ledmap'
            self.leds.raw_fn = self.ledmap_raw
        elif key == 'ledtest':
            self.lt = {'mode': 0, 'index': 0, 'started': self.now()}
            self.screen = 'ledtest'
            self.leds.raw_fn = self.ledtest_raw
        elif key == 'power':
            self.power_row = 0
            self.screen = 'power'

    def leave_system(self):
        self.leds.raw_fn = None
        self.screen = 'menu'

    def settings_action(self, a, msg):
        n = len(SETTINGS_ROWS)
        if 'row' in msg and isinstance(msg['row'], int):
            self.cursor['row'] = msg['row'] % n
        r = self.cursor['row'] % n
        if a == 'up':
            self.cursor['row'] = (r - 1) % n
        elif a == 'down':
            self.cursor['row'] = (r + 1) % n
        elif a in ('left', 'right', 'ok'):
            key, _, values, _ = SETTINGS_ROWS[r]
            cur = self.settings.get(key)
            if key == 'max_current_ma' and cur is None:
                cur = self.hw['leds']['max_current_ma']
            i = min(range(len(values)), key=lambda j: abs(values[j] - cur) if isinstance(cur, (int, float))
                    and not isinstance(cur, bool) else (0 if values[j] == cur else 1))
            i = (i + (-1 if a == 'left' else 1)) % len(values)
            self.settings[key] = values[i]
            self.apply_settings()
            save_settings(self.settings)
        elif a in ('back', 'menu'):
            self.screen = 'menu'

    def apply_settings(self):
        self.leds.set_brightness(self.settings.get('brightness', 0.6))
        mx = self.settings.get('max_current_ma')
        self.leds.max_ma = mx if mx else self.hw['leds']['max_current_ma']

    # ------------------------------------------------------------------ calibration
    def calib_code(self, code):
        c = self.calib
        if c['done']:
            return
        seg = c['order'][c['index']]
        dup = next((s for s, v in c['learned'].items() if v == code and s != seg), None)
        c['learned'][seg] = code
        c['dup'] = {'segment': dup, 'code': code} if dup else None
        c['last'] = {'segment': seg, 'code': code}
        self._calib_step(1)
        self.emit([{'type': 'calib', 'segment': seg, 'code': code, 'dup': dup}])

    def _calib_step(self, d):
        c = self.calib
        c['index'] = max(0, min(len(c['order']), c['index'] + d))
        c['done'] = c['index'] >= len(c['order'])
        self.changed()

    def calib_action(self, a, msg):
        c = self.calib
        if c['done']:
            rows = ['save', 'restart', 'cancel']
            if 'row' in msg and isinstance(msg['row'], int):
                self.cursor['row'] = msg['row'] % 3
            if a == 'up':
                self.cursor['row'] = (self.cursor['row'] - 1) % 3
            elif a == 'down':
                self.cursor['row'] = (self.cursor['row'] + 1) % 3
            elif a == 'left':
                self._calib_step(-1)
            elif a in ('ok', 'next'):
                key = rows[self.cursor['row'] % 3]
                if key == 'save':
                    self.save_calibration()
                    self.screen = 'menu'
                elif key == 'restart':
                    self.open_system('calibrate')
                else:
                    self.screen = 'menu'
            elif a in ('back', 'menu'):
                self.screen = 'menu'
            return
        if a in ('right', 'ok', 'next'):
            self._calib_step(1)          # passer ce segment
        elif a in ('left', 'undo'):
            self._calib_step(-1)
        elif a in ('back', 'menu'):
            self.screen = 'menu'

    def save_calibration(self):
        learned = self.calib['learned']
        keys = dict(self.hw['keys'])
        buttons = {k: v for k, v in self.hw['buttons'].items()}
        for seg, code in learned.items():
            if seg.startswith('btn:'):
                buttons[seg[4:]] = 'm:' + code
            else:
                keys[seg] = code
        save_keys(keys, {k: v for k, v in buttons.items() if v.lower().startswith('m:')})
        hw = load_hardware()
        self.reload_hardware(hw)
        self.set_toast(f'Calibration enregistrée ({len(learned)} codes)', 'good')

    # ------------------------------------------------------------------ assistant LED
    def ledmap_raw(self, now):
        lm = self.lm
        total = lm['total']
        buf = bytearray(3 * total)
        for z, leds in lm['zones'].items():
            c = KIND_COLORS.get(zone_kind(z), (255, 255, 255))
            for l in leds:
                if l < total:
                    buf[3 * l:3 * l + 3] = bytes(int(v * 0.12) for v in c)
        blink = 255 if int(now * 4) % 2 == 0 else 90
        for l in range(lm['cursor'], min(total, lm['cursor'] + lm['size'])):
            buf[3 * l:3 * l + 3] = bytes((blink, blink, blink))
        return buf

    def ledmap_op(self, msg):
        lm = self.lm
        if lm is None:
            return
        op = msg.get('op')
        if op == 'assign' and msg.get('zone') in ZONE_INDEX:
            z = msg['zone']
            leds = list(range(lm['cursor'], lm['cursor'] + lm['size']))
            lm['zones'].setdefault(z, []).extend(leds)
            lm['history'].append((z, leds))
            lm['cursor'] += lm['size']
            lm['total'] = max(lm['total'], lm['cursor'] + 30)
        elif op == 'size':
            lm['size'] = max(1, min(30, lm['size'] + int(msg.get('delta', 0))))
        elif op == 'cursor':
            lm['cursor'] = max(0, int(msg.get('value', lm['cursor'])))
        elif op == 'skip':
            lm['cursor'] += lm['size']
        elif op == 'undo' and lm['history']:
            z, leds = lm['history'].pop()
            lm['zones'][z] = [l for l in lm['zones'].get(z, []) if l not in leds]
            if not lm['zones'][z]:
                del lm['zones'][z]
            lm['cursor'] = leds[0]
        elif op == 'clear_zone' and msg.get('zone') in lm['zones']:
            del lm['zones'][msg['zone']]
        elif op == 'clear':
            lm['zones'] = {}
            lm['history'] = []
            lm['cursor'] = 0
        elif op == 'generate':
            from .led.mapping import generate_layout
            per = {k: int(msg.get('per', {}).get(k, 0)) for k in ('E', 'D', 'SO', 'T', 'SI')}
            m = generate_layout(per, serpentine=bool(msg.get('serpentine', True)),
                                bull=(int(msg.get('sb', 2)), int(msg.get('db', 1))))
            lm['zones'] = {z: list(v) for z, v in m.zone_leds.items()}
            lm['history'] = []
            lm['cursor'] = m.count
            lm['total'] = max(lm['total'], m.count)
        elif op == 'save':
            m = LedMap(lm['zones'])
            save_ledmap(m.to_section(), m.count)
            self.leds.set_map(m)
            self.set_toast(f'Correspondance LED enregistrée ({m.count} LED)', 'good')
        elif op == 'quit':
            self.leave_system()
        self.changed()

    # ------------------------------------------------------------------ test LED
    def ledtest_raw(self, now):
        lt = self.lt
        mode = LEDTEST_MODES[lt['mode']][0]
        count = max(self.leds.ledmap.count, self.hw['leds']['count'], 1)
        if mode == 'walk':
            buf = bytearray(3 * count)
            i = lt['index'] % count
            buf[3 * i:3 * i + 3] = b'\xff\xff\xff'
            return buf
        if mode == 'white':
            return bytearray(b'\x4d' * (3 * count))
        # modes par zone : on passe par la correspondance
        frame = fx.black_frame()
        t = now - lt['started']
        if mode == 'rings':
            kinds = ['D', 'SO', 'T', 'SI', 'E', 'SB', 'DB']
            k = kinds[int(t / 1.5) % len(kinds)]
            lt['label'] = {'D': 'Doubles', 'SO': 'Simples extérieurs', 'T': 'Triples', 'SI': 'Simples intérieurs',
                           'E': 'Anneau des numéros', 'SB': 'Bull', 'DB': 'Double bull'}[k]
            for i, z in enumerate(ZONES):
                if zone_kind(z) == k:
                    frame[i] = list(KIND_COLORS[k])
        elif mode == 'sectors':
            n = BOARD_ORDER[int(t / 0.6) % 20]
            lt['label'] = f'Secteur {n}'
            for z in sector_zones(n) + [f'E{n}']:
                frame[ZONE_INDEX[z]] = [255.0, 255.0, 255.0]
        else:
            lt['label'] = ''
            for i, z in enumerate(ZONES):
                frame[i] = list(hsv(fx.AS[i] / 6.283 + t * 0.2))
        zone_bytes = [(int(c[0]), int(c[1]), int(c[2])) for c in frame]
        self.leds.frame = frame
        return self.leds.ledmap.render(zone_bytes)

    def ledtest_action(self, a, msg):
        lt = self.lt
        if 'mode' in msg and isinstance(msg['mode'], int):
            lt['mode'] = msg['mode'] % len(LEDTEST_MODES)
            lt['started'] = self.now()
        if a in ('left', 'right'):
            lt['mode'] = (lt['mode'] + (1 if a == 'right' else -1)) % len(LEDTEST_MODES)
            lt['started'] = self.now()
        elif a in ('up', 'down', 'ok'):
            lt['index'] = max(0, lt['index'] + (-1 if a == 'down' else 1))
        elif a in ('back', 'menu'):
            self.leave_system()

    # ------------------------------------------------------------------ classement
    def ranking_action(self, a, msg):
        nb, nper = len(RANK_BOARDS), len(RANK_PERIODS)
        if isinstance(msg.get('board'), int):
            self.rank['board'] = msg['board'] % nb
        if isinstance(msg.get('period'), int):
            self.rank['period'] = msg['period'] % nper
        if a == 'left':
            self.rank['board'] = (self.rank['board'] - 1) % nb
        elif a in ('right', 'ok', 'next'):
            self.rank['board'] = (self.rank['board'] + 1) % nb
        elif a == 'up':
            self.rank['period'] = (self.rank['period'] - 1) % nper
        elif a == 'down':
            self.rank['period'] = (self.rank['period'] + 1) % nper
        elif a in ('back', 'menu'):
            self.screen = 'menu'

    def ranking_state(self):
        b = RANK_BOARDS[self.rank['board']]
        r = self.ranking.board(b['id'], RANK_PERIODS[self.rank['period']][0], self.profiles)
        return {'board': self.rank['board'], 'period': self.rank['period'], **r}

    # ------------------------------------------------------------------ profils
    def profile_op(self, msg):
        op = msg.get('op')
        name = (msg.get('name') or '').strip().upper()[:16]
        if op == 'add' and name:
            used = {p['color'] for p in self.profiles}
            color = next((c for c in PLAYER_COLORS if c not in used), PLAYER_COLORS[len(self.profiles) % 8])
            pid = uuid.uuid4().hex[:8]
            self.profiles.append({'id': pid, 'name': name, 'color': color, 'stats': {}})
            slot = msg.get('slot')
            if isinstance(slot, int) and 0 <= slot < len(self.setup_players):
                self._set_player(slot, pid)
        elif op == 'rename' and name:
            p = self.profile(msg.get('id'))
            if p:
                p['name'] = name
        elif op == 'color':
            p = self.profile(msg.get('id'))
            if p and msg.get('color') in PLAYER_COLORS:
                p['color'] = msg['color']
        elif op == 'delete':
            self.profiles = [p for p in self.profiles if p['id'] != msg.get('id')]
            for i, s in enumerate(self.setup_players):
                if s['profile'] == msg.get('id'):
                    self.setup_players[i] = self._guest(i)
        self.profiles_store.save(self.profiles)
        for i, s in enumerate(self.setup_players):
            if s['profile']:
                p = self.profile(s['profile'])
                if p:
                    s['name'], s['color'] = p['name'], p['color']
        self.changed()

    def power_action(self, a, msg):
        if 'row' in msg and isinstance(msg['row'], int):
            self.power_row = msg['row'] % len(POWER_ROWS)
        if a == 'up':
            self.power_row = (self.power_row - 1) % len(POWER_ROWS)
        elif a == 'down':
            self.power_row = (self.power_row + 1) % len(POWER_ROWS)
        elif a in ('back', 'menu'):
            self.screen = 'menu'
        elif a == 'ok':
            key = POWER_ROWS[self.power_row][0]
            if key == 'back':
                self.screen = 'menu'
                return
            self.set_toast({'restart_app': 'Redémarrage du logiciel…', 'reboot': 'Redémarrage…',
                            'shutdown': 'Arrêt… attendez que la LED verte du Pi s\'éteigne'}[key])
            self.changed()
            cmd = {'restart_app': ['sudo', '-n', 'systemctl', 'restart', 'hikari'],
                   'reboot': ['sudo', '-n', 'reboot'], 'shutdown': ['sudo', '-n', 'shutdown', '-h', 'now']}[key]
            try:
                subprocess.Popen(cmd)
            except OSError as exc:
                self.set_toast(f'Impossible : {exc}', 'bad')

    # ------------------------------------------------------------------ entrées
    def on_code(self, code: str, t: float | None = None):
        """Code brut venu de la matrice (fil du lecteur -> boucle asyncio)."""
        now = self.now()
        self.last_activity = now
        if self.screen == 'calibrate' and self.calib:
            self.calib_code(code)
            return
        if code in self.code_to_button:
            if self.screen == 'boardtest':
                self._board_log(code, 'bouton ' + self.code_to_button[code])
            self.action({'a': self.code_to_button[code]})
            return
        seg = self.code_to_seg.get(code)
        if self.screen == 'boardtest':
            self._board_log(code, seg)
            return
        if seg is None:
            log.warning('code inconnu : %s (calibrez la cible)', code)
            self.emit([{'type': 'unknown_code', 'code': code}])
            return
        self.on_segment(seg, t or now)

    def _board_log(self, code, seg):
        self.board_log.insert(0, {'code': code, 'segment': seg, 'time': time.strftime('%H:%M:%S')})
        del self.board_log[12:]
        if seg and not str(seg).startswith('bouton'):
            try:
                h = parse_hit(seg)
                self.leds.add(fx.hit_effects(h.to_dict(), (255, 255, 255), self.now()))
                self.emit([{'type': 'hit', 'hit': h.to_dict(), 'points': h.points(), 'player': None,
                            'test': True}])
            except ValueError:
                pass
        self.changed()

    def on_segment(self, seg: str, t: float):
        try:
            hit = parse_hit(seg)
        except ValueError:
            return
        now = self.now()
        self.last_activity = now
        if self.screen == 'boardtest':
            self._board_log('virtuel', seg)
            return
        if self.screen == 'calibrate' and self.calib:
            self.calib_code('SIM:' + seg)
            return
        if self.screen == 'game':
            if self.paused:
                return
            # heure de l'impact (lecteur de matrice) : compte pour les cibles mobiles
            self.throw(hit, t if t and abs(now - t) < 1.0 else now)
            return
        # menus : la cible sert de croix directionnelle
        if self.screen == 'attract':
            self.action({'a': 'ok'})
            return
        if not self.settings.get('nav_board', True):
            return
        if now - self.last_hit_at < 0.25:
            return
        self.last_hit_at = now
        if hit.is_bull:
            self.action({'a': 'ok', 'via': 'board'})
        elif not hit.is_miss:
            d = scenes.dpad_direction(hit.number)
            if d:
                self.action({'a': d, 'via': 'board'})

    def action(self, msg: dict):
        a = msg.get('a')
        now = self.now()
        self.last_activity = now
        before = (self.screen, self.cursor.get('cat'), self.cursor.get('item'), self.cursor.get('row'),
                  self.rank['board'], self.rank['period'])
        s = self.screen
        if s == 'attract':
            if a in ('ok', 'next', 'menu', 'up', 'down', 'left', 'right'):
                self.screen = 'menu'
        elif s == 'menu':
            self.menu_action(a, msg, now)
        elif s == 'setup':
            self.setup_action(a, msg)
        elif s == 'game':
            paused = self.paused
            self.game_action(a, msg, now)
            if paused or self.paused:
                self.emit([{'type': 'ui', 'sound': 'move'}])
            self.changed()
            return
        elif s == 'results':
            self.results_action(a, msg, now)
        elif s == 'settings':
            self.settings_action(a, msg)
        elif s == 'profiles':
            if a in ('back', 'menu', 'ok'):
                self.screen = 'menu'
        elif s == 'ranking':
            self.ranking_action(a, msg)
        elif s == 'calibrate':
            self.calib_action(a, msg)
        elif s == 'boardtest':
            if a in ('back', 'menu', 'ok'):
                self.screen = 'menu'
        elif s == 'ledmap':
            if a in ('back', 'menu'):
                self.leave_system()
        elif s == 'ledtest':
            self.ledtest_action(a, msg)
        elif s == 'power':
            self.power_action(a, msg)
        after = (self.screen, self.cursor.get('cat'), self.cursor.get('item'), self.cursor.get('row'),
                 self.rank['board'], self.rank['period'])
        if self.screen != 'ledmap' and self.screen != 'ledtest' and self.leds.raw_fn is not None:
            self.leds.raw_fn = None
        if after != before:
            kind = 'menu_ok' if a == 'ok' or after[0] != before[0] else 'menu_move'
            self.leds.add(fx.named_effects(kind, now, color=(120, 220, 255)))
            self.emit([{'type': 'ui', 'sound': 'ok' if kind == 'menu_ok' else 'move'}])
        self.changed()

    # ------------------------------------------------------------------ temps
    def tick(self):
        now = self.now()
        g = self.game
        if self.screen == 'game' and g is not None and not self.paused:
            g.tick(now)
            ev = g.take_events()
            if ev:
                self._after_game_events(ev, now)
            auto = self.settings.get('auto_next') or 0
            if auto and g.phase == 'turn_over' and self.turn_over_at and now - self.turn_over_at >= auto:
                self.next_player(now)
            if g.phase == 'over' and self.over_at and now - self.over_at >= OVER_DELAY:
                self.show_results()
        if self.screen in ('menu', 'setup', 'settings', 'profiles', 'results', 'ranking') and \
                now - self.last_activity > 300:
            self.screen = 'attract'
            self.changed()

    # ------------------------------------------------------------------ LED de fond
    def led_scene(self, now):
        s = self.screen
        if s == 'attract':
            idle = self.settings.get('idle_minutes') or 0
            if not self.settings.get('attract_leds', True) or (idle and now - self.last_activity > idle * 60):
                return None
            return scenes.attract(now)
        if s == 'game' and self.game is not None:
            scene = self.game.led_scene(now)
            if self.paused:
                return {z: scale(c, 0.25) for z, c in scene.items()}
            return scene
        if s == 'calibrate' and self.calib and not self.calib['done']:
            seg = self.calib['order'][self.calib['index']]
            if seg.startswith('btn:'):
                return None
            pulse = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(now * 6))
            return {z: scale(WHITE, pulse) for z in parse_hit(seg).zones()}
        if s == 'boardtest':
            return None
        return scenes.menu(now, self.settings.get('nav_board', True))

    # ------------------------------------------------------------------ état pour les écrans
    def state(self) -> dict:
        now = self.now()
        st = {'screen': self.screen, 'cursor': dict(self.cursor), 'toast': self.toast,
              'settings_public': {k: self.settings.get(k) for k in ('volume', 'quality', 'led_preview', 'nav_board',
                                                                    'auto_next', 'videos')}}
        s = self.screen
        if s in ('setup', 'game', 'results'):
            st['setup'] = self.setup_state()
        if s == 'game' and self.game is not None:
            st['game'] = self.game.view(now)
            st['paused'] = self.paused
            st['pause'] = {'rows': [l for _, l in PAUSE_ROWS], 'row': self.pause_row}
            st['undo'] = len(self.undo_stack)
            st['auto_next'] = self.settings.get('auto_next') or 0
        if s == 'results' and self.result:
            st['results'] = dict(self.result, rows=[l for _, l in RESULT_ROWS], row=self.result_row,
                                 players=self.game.view(now)['players'] if self.game else [])
        if s == 'settings':
            rows = []
            for key, label, values, kind in SETTINGS_ROWS:
                v = self.settings.get(key)
                if key == 'max_current_ma' and v is None:
                    v = self.hw['leds']['max_current_ma']
                rows.append({'key': key, 'label': label, 'value': _fmt(kind, v)})
            st['settings'] = {'rows': rows, 'leds': self.led_status()}
        if s in ('profiles', 'setup'):
            st['profiles'] = self.profiles
        if s == 'calibrate' and self.calib:
            c = self.calib
            seg = c['order'][c['index']] if not c['done'] else None
            st['calib'] = {'index': c['index'], 'total': len(c['order']), 'segment': seg,
                           'label': self._seg_label(seg) if seg else None, 'last': c['last'], 'dup': c['dup'],
                           'done': c['done'], 'learned': len(c['learned']),
                           'matrix': self.hw['matrix']['driver']}
        if s == 'boardtest':
            st['boardtest'] = {'log': self.board_log, 'known': len(self.code_to_seg),
                               'matrix': self.hw['matrix']['driver']}
        if s == 'ledmap' and self.lm:
            lm = self.lm
            st['ledmap'] = {'size': lm['size'], 'cursor': lm['cursor'],
                            'zones': {z: format_indices(v) for z, v in lm['zones'].items()},
                            'count': max([max(v) + 1 for v in lm['zones'].values()] or [0]),
                            'history': len(lm['history'])}
        if s == 'ledtest' and self.lt:
            st['ledtest'] = {'modes': [l for _, l in LEDTEST_MODES], 'mode': self.lt['mode'],
                             'index': self.lt['index'], 'label': self.lt.get('label', ''),
                             'leds': self.led_status()}
        if s == 'power':
            st['power'] = {'rows': [l for _, l in POWER_ROWS], 'row': self.power_row}
        if s == 'menu':
            st['history'] = read_history(6)[::-1]
        if s == 'ranking':
            st['ranking'] = self.ranking_state()
        if s == 'attract' and self.profiles:
            st['hall'] = self.ranking.summary(self.profiles)       # podiums qui défilent sur l'écran d'attente
        return st

    def setup_state(self):
        g = GAMES[self.preset['game']]
        rows = []
        for r in self.setup_rows():
            if r['kind'] == 'opt':
                o = next(o for o in g.options if o.key == r['key'])
                v = self.setup_opts.get(o.key, o.default)
                label = next((l for val, l in o.choices if val == v), str(v))
                rows.append({'kind': 'opt', 'key': o.key, 'label': o.label, 'value': label, 'help': o.help,
                             'choices': [l for _, l in o.choices]})
            elif r['kind'] == 'count':
                rows.append({'kind': 'count', 'label': 'Joueurs', 'value': str(len(self.setup_players))})
            elif r['kind'] == 'player':
                p = self.setup_players[r['slot']]
                rows.append({'kind': 'player', 'slot': r['slot'], 'label': f"Joueur {r['slot'] + 1}",
                             'value': p['name'], 'color': p['color'], 'profile': p['profile']})
            elif r['kind'] == 'order':
                rows.append({'kind': 'order', 'label': 'Ordre de passage',
                             'value': 'Tiré au sort' if self.random_order else 'Dans l\'ordre'})
            else:
                rows.append({'kind': 'start', 'label': 'Commencer', 'value': ''})
        return {'preset': self.preset, 'rows': rows, 'row': self.cursor['row'], 'players': self.setup_players,
                'description': g.description, 'min_players': g.min_players, 'max_players': g.max_players}

    @staticmethod
    def _seg_label(seg):
        if seg.startswith('btn:'):
            return {'next': 'Bouton JOUEUR SUIVANT', 'miss': 'Bouton MISS', 'undo': 'Bouton ANNULER',
                    'menu': 'Bouton MENU'}[seg[4:]]
        names = {'S': 'SIMPLE', 'D': 'DOUBLE', 'T': 'TRIPLE'}
        if seg == 'SB':
            return 'BULL'
        if seg == 'DB':
            return 'DOUBLE BULL'
        return f'{names[seg[0]]} {seg[1:]}'

    def led_status(self):
        e = self.leds
        return {'driver': getattr(e.driver, 'name', '?'), 'count': e.ledmap.count, 'current_ma': int(e.current_ma),
                'limited': e.limited, 'frame_ms': round(e.frame_ms, 2), 'brightness': e.brightness,
                'max_ma': e.max_ma}
