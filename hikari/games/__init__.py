"""Catalogue des jeux et des préréglages affichés dans le menu."""
from .x01 import X01
from .cricket import Cricket
from .countup import CountUp, Bulls
from .training import HalfIt, Clock, CheckoutTrainer
from .party import Shanghai, Killer
from .ledgames import Flash, Territory, Moles, Memory, Roulette

GAMES = {g.id: g for g in (X01, Cricket, CountUp, Bulls, HalfIt, Clock, CheckoutTrainer, Shanghai, Killer,
                           Flash, Territory, Moles, Memory, Roulette)}

CATEGORIES = [
    {'id': 'classic', 'label': 'Classiques'},
    {'id': 'led', 'label': 'Jeux lumière'},
    {'id': 'training', 'label': 'Entraînement'},
    {'id': 'party', 'label': 'Party'},
]

# (id du préréglage, jeu, titre, sous-titre, options imposées)
PRESETS = [
    ('301', 'x01', '301', 'Le format court', {'start': 301}),
    ('501', 'x01', '501', 'Le grand classique', {'start': 501}),
    ('701', 'x01', '701', 'Pour les longues parties', {'start': 701, 'rounds': 20}),
    ('cricket', 'cricket', 'CRICKET', 'Fermez 15 à 20 et le bull', {'mode': 'standard'}),
    ('cutthroat', 'cricket', 'CUT-THROAT', 'Vos points vont aux autres', {'mode': 'cutthroat'}),
    ('cricket_random', 'cricket', 'CRICKET LUMIÈRE', 'Numéros tirés au sort, montrés par la cible',
     {'numbers': 'random'}),
    ('countup', 'countup', 'COUNT-UP', '8 tours, un maximum de points', {}),
    ('flash', 'flash', 'CIBLE FLASH', 'Touchez la zone qui s\'allume', {'mode': 'fixe'}),
    ('mobile', 'flash', 'CIBLE MOBILE', 'La lumière tourne autour de la cible', {'mode': 'mobile'}),
    ('territory', 'territory', 'TERRITOIRE', 'Conquérez les secteurs aux couleurs de votre joueur', {}),
    ('moles', 'moles', 'CHASSE AUX TAUPES', 'Touchez les zones avant qu\'elles s\'éteignent', {}),
    ('memory', 'memory', 'MÉMOIRE', 'Retenez la séquence lumineuse', {}),
    ('roulette', 'roulette', 'ROULETTE', 'Jackpot sur la zone dorée', {}),
    ('halfit', 'halfit', 'HALF-IT', 'Ratez la cible, perdez la moitié', {}),
    ('clock', 'clock', "TOUR DE L'HORLOGE", 'De 1 à 20 puis le bull', {}),
    ('bulls', 'bulls', 'BULL', 'Rien que le centre', {}),
    ('checkout', 'checkout', 'CHECKOUT', 'Finishs tirés au sort, chemin affiché', {}),
    ('killer', 'killer', 'KILLER', 'Devenez killer, éliminez les autres', {}),
    ('shanghai', 'shanghai', 'SHANGHAI', 'Simple, double, triple : victoire', {}),
]


CATEGORY_OVERRIDE = {'cricket_random': 'led'}


def preset_list():
    out = []
    for pid, gid, title, sub, opts in PRESETS:
        g = GAMES[gid]
        out.append({'id': pid, 'game': gid, 'title': title, 'subtitle': sub, 'opts': opts,
                    'category': CATEGORY_OVERRIDE.get(pid, g.category), 'led': g.led_game or pid in CATEGORY_OVERRIDE, 'description': g.description,
                    'min_players': g.min_players, 'max_players': g.max_players})
    return out
