"""
Configuration :
  config/hardware.ini  câblage, LED, serveur (à éditer à la main, voir hardware.example.ini)
  data/keys.ini        codes de la matrice appris par la calibration (écrit par l'interface)
  data/ledmap.ini      correspondance zones -> LED (écrite par l'assistant LED)
  data/settings.json   réglages modifiables à l'écran (luminosité, son…)
  data/profiles.json   joueurs enregistrés
  data/history.jsonl   parties jouées
"""
from __future__ import annotations

import configparser
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = Path(os.environ.get('HIKARI_CONFIG', ROOT / 'config'))
DATA_DIR = Path(os.environ.get('HIKARI_DATA', ROOT / 'data'))

DEFAULT_SETTINGS = {
    'brightness': 0.6,          # luminosité LED 0..1
    'max_current_ma': None,     # None = valeur de hardware.ini
    'volume': 0.8,
    'auto_next': 0,             # secondes avant joueur suivant automatique (0 = bouton)
    'nav_board': True,          # viser la cible pour naviguer dans les menus
    'quality': 'high',          # high | low (Pi 3 : moins d'effets à l'écran)
    'videos': 'auto',           # animations vidéo : auto | over (superposées) | full (plein écran) | off
    'led_preview': True,        # montrer la cible virtuelle avec l'état des LED
    'attract_leds': True,       # animation LED en attente
    'idle_minutes': 10,         # extinction des LED après inactivité sur l'accueil (0 = jamais)
    'last_players': [],
    'last_opts': {},
}


def _ini(path: Path) -> configparser.ConfigParser:
    cp = configparser.ConfigParser(inline_comment_prefixes=('#', ';'), interpolation=None)
    cp.optionxform = str
    if path and path.exists():
        cp.read(path, encoding='utf-8')
    return cp


def _ints(text) -> list[int]:
    return [int(x) for x in str(text or '').replace(';', ',').split(',') if x.strip().isdigit()]


def hardware_path(path=None) -> Path:
    if path:
        return Path(path)
    p = CONFIG_DIR / 'hardware.ini'
    return p if p.exists() else CONFIG_DIR / 'hardware.example.ini'


def load_hardware(path=None) -> dict:
    cp = _ini(hardware_path(path))

    def get(sec, key, default=None):
        return cp.get(sec, key, fallback=default) if cp.has_section(sec) else default

    hw = {
        'matrix': {
            'driver': (get('matrix', 'driver', 'none') or 'none').strip().lower(),
            'mode': (get('matrix', 'mode', 'edge') or 'edge').strip().lower(),
            'lines': _ints(get('matrix', 'lines', '')),
            'columns': _ints(get('matrix', 'columns', '')),
            'chip': int(get('matrix', 'chip')) if (get('matrix', 'chip') or '').strip().isdigit() else None,
            'release': float(get('matrix', 'release_ms', 20)) / 1000.0,
            'hold_max': float(get('matrix', 'hold_max_ms', 400)) / 1000.0,
        },
        'keys': {},
        'buttons': {},
        'leds': {
            'driver': (get('leds', 'driver', 'none') or 'none').strip().lower(),
            'gpio': int(get('leds', 'gpio', 10)),
            'count': int(get('leds', 'count', 0) or 0),
            'order': (get('leds', 'order', 'GRB') or 'GRB').strip().upper(),
            'brightness': float(get('leds', 'brightness', 0.6)),
            'max_current_ma': int(get('leds', 'max_current_ma', 3000)),
            'ma_per_channel': float(get('leds', 'ma_per_channel', 20)),
            'fps': int(get('leds', 'fps', 40)),
            'dma': int(get('leds', 'dma', 10)),
            'spi_bus': int(get('leds', 'spi_bus', 0)),
            'spi_device': int(get('leds', 'spi_device', 0)),
            'gamma': float(get('leds', 'gamma', 2.2)),
        },
        'ledmap': dict(cp['ledmap']) if cp.has_section('ledmap') else {},
        'ledgen': dict(cp['ledgen']) if cp.has_section('ledgen') else {},
        'server': {
            'host': get('server', 'host', '0.0.0.0'),
            'port': int(get('server', 'port', 8080)),
        },
        'bluetooth': {
            'enabled': (get('bluetooth', 'enabled', 'oui') or 'oui').strip().lower() in ('1', 'oui', 'yes', 'true', 'on'),
            'name': (get('bluetooth', 'name', 'HIKARI DARTS') or 'HIKARI DARTS').strip(),
            'channel': int(get('bluetooth', 'channel', 22) or 22),
        },
        'path': str(hardware_path(path)),
    }
    if cp.has_section('keys'):
        hw['keys'] = {k.strip(): v.strip() for k, v in cp['keys'].items() if v.strip()}
    if cp.has_section('buttons'):
        hw['buttons'] = {k.strip().lower(): v.strip() for k, v in cp['buttons'].items() if v.strip()}
    # calibration faite à l'écran : prioritaire
    learned = _ini(DATA_DIR / 'keys.ini')
    if learned.has_section('keys'):
        hw['keys'].update({k: v.strip() for k, v in learned['keys'].items() if v.strip()})
    if learned.has_section('buttons'):
        hw['buttons'].update({k.lower(): v.strip() for k, v in learned['buttons'].items() if v.strip()})
    lm = _ini(DATA_DIR / 'ledmap.ini')
    if lm.has_section('ledmap'):
        hw['ledmap'] = dict(lm['ledmap'])
        if lm.has_option('leds', 'count'):
            hw['leds']['count'] = max(hw['leds']['count'], int(lm.get('leds', 'count')))
    return hw


def save_keys(keys: dict, buttons: dict | None = None):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    cp['keys'] = {k: v for k, v in keys.items() if v}
    if buttons:
        cp['buttons'] = {k: v for k, v in buttons.items() if v}
    with open(DATA_DIR / 'keys.ini', 'w', encoding='utf-8') as f:
        f.write('# Écrit par la calibration de HIKARI DARTS : segment = code ligne+colonne\n')
        cp.write(f)


def save_ledmap(section: dict, count: int):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    cp['leds'] = {'count': str(count)}
    cp['ledmap'] = section
    with open(DATA_DIR / 'ledmap.ini', 'w', encoding='utf-8') as f:
        f.write("# Écrit par l'assistant LED de HIKARI DARTS : zone = numéros de LED\n")
        cp.write(f)


class JsonStore:
    def __init__(self, name: str, default):
        self.path = DATA_DIR / name
        self.default = default

    def load(self):
        try:
            with open(self.path, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return json.loads(json.dumps(self.default))

    def save(self, value):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix('.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(value, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


def pi_model() -> str:
    try:
        with open('/proc/device-tree/model', encoding='utf-8', errors='ignore') as f:
            return f.read().strip('\x00 \n')
    except OSError:
        return ''


def load_settings() -> dict:
    s = dict(DEFAULT_SETTINGS)
    saved = JsonStore('settings.json', {}).load()
    if 'quality' not in saved and any(m in pi_model() for m in ('Pi 3', 'Pi Zero', 'Pi 2')):
        s['quality'] = 'low'            # écran plus léger par défaut sur les petits Raspberry
    s.update(saved)
    return s


def save_settings(s: dict):
    JsonStore('settings.json', {}).save(s)


def append_history(entry: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(DATA_DIR / 'history.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')


def read_history(limit: int = 200) -> list:
    try:
        with open(DATA_DIR / 'history.jsonl', encoding='utf-8') as f:
            lines = f.readlines()[-limit:]
        return [json.loads(l) for l in lines if l.strip()]
    except OSError:
        return []
