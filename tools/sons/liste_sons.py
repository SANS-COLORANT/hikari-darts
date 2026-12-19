"""Écrit web/sounds/liste.json (sons fournis, par clé) : à relancer après avoir ajouté un son dans web/sounds.

    python3 tools/sons/liste_sons.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
from hikari.server import WEB, embedded_sounds  # noqa: E402

data = embedded_sounds()
with open(WEB / 'sounds' / 'liste.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, separators=(',', ':'), sort_keys=True)
print(len(data), 'clés')
