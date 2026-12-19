# HIKARI DARTS

Logiciel de borne de fléchettes pour Raspberry Pi, pensé pour une cible électronique transformée
(Decathlon ED110 / ED310, matrice 7 × 10) avec des LED zone par zone derrière les segments.
L'esprit est celui des bornes japonaises DARTSLIVE et Phoenix : grands chiffres, animations à chaque
fléchette, awards (HAT TRICK, TON 80…) et des jeux où la cible elle-même s'allume pour montrer où viser.

La lecture de la matrice et le format de configuration reprennent ceux de
[RaspyDarts](https://github.com/rmdelcelier/RaspyDarts) : un `raspydarts.cfg` existant peut être importé.

---

## Ce que ça fait

- **19 jeux** dans 4 familles :
  - *Classiques* : 301, 501, 701 (entrée/sortie libre, double, master ; manches ; limite de tours),
    Cricket, Cut-Throat, Count-Up
  - *Jeux lumière* : Cricket lumière (numéros tirés au sort, montrés par la cible), Cible flash,
    Cible mobile, Territoire, Chasse aux taupes, Mémoire, Roulette
  - *Entraînement* : Half-It, Tour de l'horloge, Bull, Checkout (finish tiré au sort, chemin affiché sur la cible)
  - *Party* : Killer, Shanghai
- **LED zone par zone** : simple extérieur, triple, simple intérieur, double, anneau des numéros, bull et
  double bull, pour les 20 secteurs (102 zones). Effets : flash du segment touché, onde, balayage,
  feu d'artifice, animation par award, animations d'attente, croix directionnelle dans les menus.
- **Limiteur de courant** des LED : la luminosité baisse toute seule si l'animation demanderait plus que
  votre alimentation.
- **3 façons de jouer**, en même temps ou séparément :
  1. écran du haut (HDMI) + téléphone ou tablette comme télécommande : appli Android en Bluetooth
     (sans Wi-Fi), ou navigateur sur le même Wi-Fi ;
  2. écran du haut seul + boutons physiques (ou pavé numérique USB, ou la cible elle-même dans les menus) ;
  3. tablette seule : elle devient l'écran de jeu, en plein écran, avec les animations et les sons,
     et une barre de boutons tactiles dessous.
- **Profils joueurs** avec statistiques (PPD, MPR, awards), historique des parties.
- **Effets de touche** à chaque fléchette, à l'écran, au son et sur la cible : simple (lame de lumière),
  double (deux lames, deux ondes), triple (trois lames, éclats, l'écran tremble), **triple 20** (éclairs,
  reflet d'objectif, aberration chromatique), **bull** (rayons qui tournent, onde de choc dorée),
  **double bull** (un iris de lumière se referme sur le centre puis tout explose) et raté. Sur la cible,
  les LED reprennent le même effet (le quartier du 20 crépite, l'iris se referme…).
- **Sons** : vos fichiers enregistrés s'ils existent, sinon des sons synthétisés.
- **Outils** : calibration de la matrice à l'écran, test de la cible, assistant LED (associer les LED
  aux zones en touchant la cible virtuelle), test LED, import RaspyDarts.

## Comment c'est construit

```
 cible (matrice 7×10) ──GPIO──┐
 boutons ────────────GPIO──┐  │
                           ▼  ▼
 ┌──────────── Raspberry Pi : serveur Python (hikari/) ──────────────┐
 │  session.py   tout l'état : écran affiché, menus, partie en cours │
 │  games/       règles des 14 jeux                                  │
 │  led/         moteur LED 40 i/s ──SPI GPIO 10──► ruban WS2812B    │
 └──────────── WebSocket ────────────────────── Bluetooth (bt/) ──────┘
          ▲                     ▲                       ▲
  écran du haut :        navigateur (Wi-Fi) :     appli Android (android/) :
  Chromium plein écran   hikari.local:8080/remote  même interface, embarquée,
  http://localhost:8080/                           liaison série Bluetooth
```

Tout l'état vit sur le Raspberry. Les écrans ne font qu'afficher et envoyer des actions, c'est pour ça
que les trois configurations marchent sans réglage : on peut brancher, débrancher ou ajouter un écran
en pleine partie.

---

## 1. Essayer tout de suite sur un PC (sans cible)

Il faut Python 3.9 ou plus.

- Windows : double-cliquez sur `lancer-simulation.bat`
- Linux / macOS : `./lancer-simulation.sh`

Ouvrez <http://localhost:8080/> (écran de la borne) et, dans un autre onglet ou sur votre téléphone,
`http://<ip-du-pc>:8080/remote`. En simulation, cliquez sur la cible virtuelle pour lancer des
fléchettes ; elle affiche aussi ce que feraient les LED.

Clavier : flèches, `Entrée` = OK, `Échap` = retour, `Espace` = joueur suivant, `M` = miss,
`Retour arrière` = annuler, `P` = pause.

## 2. Câblage conseillé (Raspberry Pi 3B, cible ED110 / ED310)

Numéros GPIO (BCM). Peu importe quel fil de nappe va sur quelle broche de sa liste :
la calibration apprend les codes.

| Rôle | GPIO | Remarque |
|---|---|---|
| Nappe 10 fils (lignes, entrées) | 4, 5, 6, 12, 13, 16, 17, 22, 26, 27 | pull-down interne |
| Nappe 7 fils (colonnes, sorties) | 18, 19, 20, 21, 23, 24, 25 | |
| Données LED | 10 (SPI MOSI, broche 19) | via un 74AHCT125 (3,3 V → 5 V) et 330 Ω |
| Réservés par le SPI | 7, 8, 9, 11 | ne rien brancher |
| Boutons (vers la masse) | 2 = suivant, 3 = miss, 14 = annuler, 15 = menu | facultatifs |
| Son | prise jack du Pi 3 → petit ampli (PAM8403) → haut-parleurs de la cible | le SPI ne gêne pas le son |

Pourquoi le GPIO 10 : en SPI, le ruban n'a besoin ni de root ni de la sortie PWM, donc le son par la
prise jack continue de marcher. Avec GPIO 18 (PWM), il faut lancer le service en root et le son jack est coupé.

Si vos boutons d'origine passent par la matrice, la calibration propose de les apprendre à la fin
(ils s'écrivent alors `next = m:1723` dans `data/keys.ini`).

### Alimentation des LED

Un ruban 96 LED/m peut tirer beaucoup : 260 LED blanches à fond, c'est plus de 10 A.
Le logiciel limite le courant à la valeur de `max_current_ma` (réglable à l'écran) :

- USB-C 5 V 3 A pour tout (Pi 3 + LED) : `max_current_ma = 2000` au plus ;
- alimentation 5 V 6 A séparée pour les LED : `5000` ;
- toujours : masse commune Pi / LED, condensateur 1000 µF sur l'arrivée 5 V du ruban, injection
  du 5 V à plusieurs endroits si le ruban est long.

`ma_per_channel` règle l'estimation : 20 pour des LED 5050, environ 12 à 15 pour des LED 2020.

## 3. Installation sur le Raspberry

### Méthode automatique : tout depuis la carte SD (conseillé)

1. Avec **Raspberry Pi Imager 2** : Raspberry Pi 3, Raspberry Pi OS **avec bureau** (Trixie), puis la
   personnalisation : nom d'hôte `hikari`, utilisateur et mot de passe, Wi-Fi (le partage de connexion
   de l'iPhone, avec « Maximiser la compatibilité » activé côté iPhone), pays FR, SSH. Écrivez la carte.
2. Retirez puis remettez la carte dans le PC : le lecteur `bootfs` apparaît.
3. Dans le dossier `hikari-darts`, double-cliquez sur **`preparer-carte-sd.bat`**
   (ou `preparer-carte-sd.bat E:` si la carte est le lecteur E:). Il copie le logiciel sur la carte et
   ajoute une ligne dans `user-data` pour lancer l'installation au premier démarrage
   (copie de l'original : `user-data.avant-hikari`).
   Si la personnalisation d'Imager n'a pas été appliquée (pas d'utilisateur ni de Wi-Fi sur la carte),
   il propose de les saisir dans sa fenêtre : nom d'utilisateur, mot de passe (écrit seulement sous forme
   d'empreinte SHA-512), nom et mot de passe du Wi-Fi. Pour le partage de l'iPhone, l'apostrophe droite
   suffit : les deux variantes du nom (`'` et `’`) sont écrites.
4. Éjectez la carte, mettez-la dans le Raspberry, allumez le partage de connexion de l'iPhone, puis le Pi.
   Comptez 15 à 20 minutes : il installe tout (il lui faut internet), redémarre et ouvre la borne.
   Le journal `hikari-install.log` est écrit sur la carte ; s'il n'y avait pas internet, il réessaie au
   démarrage suivant.

### Méthode manuelle

Raspberry Pi OS **avec bureau** (Trixie ou Bookworm), écrit avec Raspberry Pi Imager.

```bash
git clone <ce dossier> ~/hikari-darts     # ou copiez le dossier par clé USB / scp
cd ~/hikari-darts
sudo bash scripts/install.sh               # options : --no-kiosk  --no-leds  --hotspot
sudo reboot
```

Le script :
- installe les paquets (`python3-aiohttp`, `python3-lgpio`, `python3-spidev`, Chromium) et `rpi_ws281x` ;
- active le SPI, fixe `core_freq=250` (Pi 3) ou `core_freq=500` (Pi 4) et `spidev.bufsiz=32768`,
  nécessaires pour la précision du signal des LED (copies de sauvegarde `*.avant-hikari`) ;
- crée `config/hardware.ini` à partir de `hardware.example.ini` ;
- crée le service `hikari` (démarre tout seul) et lance l'écran en plein écran à l'ouverture du bureau ;
- avec `--hotspot` : si aucun Wi-Fi connu n'est trouvé en 40 s, le Pi crée son propre réseau
  `HIKARI-DARTS` (mot de passe `hikaridarts`) ; la borne est alors sur `http://10.42.0.1:8080/remote`.
  Pratique pour une cible transportable.

Commandes utiles :

```bash
sudo systemctl status hikari        # état
journalctl -u hikari -f             # journal en direct
sudo systemctl restart hikari       # après une modification de hardware.ini
```

## 4. Premiers réglages (à faire une fois)

1. **Calibrer la cible** : *Système > Calibrer la cible*. L'écran demande chaque segment
   (S1… T20, bull, double bull), vous lancez une fléchette dedans (ou appuyez simplement dessus avec
   la pointe). ◀ revient en arrière, ▶ passe. À la fin : *Enregistrer*.
   En console, sans écran : `python3 -m hikari.hw.matrix --learn` puis `--test`.
2. **Associer les LED** : *Système > Assistant LED*, depuis la tablette. Le ruban allume en blanc les
   prochaines LED ; touchez la zone où elles se trouvent sur la cible virtuelle, on passe au morceau
   suivant. Réglez la taille du morceau (souvent le nombre de LED d'un bout de ruban).
   Si votre câblage est régulier, *Générer* fait tout d'un coup.
3. **Vérifier** : *Système > Test LED* (anneaux, secteurs, LED une par une) et *Tester la cible*.
4. **Régler** : *Système > Réglages* : luminosité, courant max, volume, changement de joueur
   automatique, navigation avec la cible, effets allégés.

Vous avez déjà une borne RaspyDarts câblée ?

```bash
python3 -m hikari.tools.import_raspydarts ~/.raspydarts/raspydarts.cfg --write
```

reprend les codes des segments et les LED (`[LEDTarget]`) et affiche les lignes `[matrix]` à recopier.
Un préréglage « Extendart ED110 7*10 » de RaspyDarts est aussi dans `config/presets/`.

## 5. Jouer

| Action | Boutons | Clavier / pavé numérique | Cible (menus) | Tablette |
|---|---|---|---|---|
| Choisir | ▲ ▼ ◀ ▶ | flèches / 8 2 4 6 | haut = 5-20-1, droite = 13-6-10, bas = 17-3-19, gauche = 14-11-8 | toucher |
| Valider | OK | Entrée / 5 | bull | toucher |
| Joueur suivant | suivant | Espace / + | | SUIVANT |
| Fléchette ratée | miss | M / 0 | | MISS |
| Annuler | annuler | Retour arrière / . | | ANNULER |
| Pause / retour | menu | Échap, P / − | | PAUSE |

- Après 3 fléchettes, « Retirez vos fléchettes » s'affiche : les fléchettes retirées ne comptent pas.
  OK ou SUIVANT passe au joueur suivant (ou automatiquement, voir les réglages).
- Une fléchette non détectée : *SAISIE* sur la tablette ouvre une grande cible à toucher.
- Sur la tablette, ajoutez le site à l'écran d'accueil (menu de Chrome > Ajouter à l'écran d'accueil) :
  il s'ouvre ensuite comme une application.
- Tablette seule (pas d'écran du haut) : la tablette devient l'écran de jeu, voir ci-dessous.

### Classement

Menu **Classement** : six tableaux (01, Cricket, Count-Up, Victoires, Awards, Meilleur tour), chacun avec
un podium des trois premiers puis la suite, *depuis toujours*, sur *30 jours* ou sur *7 jours*.
◀ ▶ change de tableau, ▲ ▼ de période (ou toucher les onglets). Sur l'écran d'attente, les podiums
défilent comme les meilleurs scores d'une borne d'arcade.

- Les classements sont calculés à partir de `data/history.jsonl` sur le Raspberry (une ligne par partie,
  quelques centaines d'octets : des années de jeu tiennent en quelques Mo sur la carte SD).
- Seuls les joueurs qui ont un profil sont classés (*Système > Joueurs*, ou « Nommer » en préparant la
  partie). Un joueur renommé garde ses résultats.
- 01 : moyenne de points par fléchette sur toutes ses fléchettes ; Cricket : moyenne de marques par tour ;
  Count-Up et Meilleur tour : meilleur score ; Awards : nombre d'awards (le ton 80 départage).

### Tablette seule (pas d'écran du haut)

Tant qu'aucun écran n'est branché sur la borne, l'appli (ou `/remote` dans le navigateur) affiche
l'écran de jeu en plein écran. On touche directement les jeux, les options et les lignes des menus.
Dessous, une barre de boutons change selon l'écran :

- accueil : **JOUER** ;
- menus et réglages : **RETOUR** ;
- en partie : **PAUSE**, **ANNULER**, **SAISIE**, **MISS** et **JOUEUR SUIVANT** (qui clignote quand
  le tour est fini).

Les animations (awards, début de partie, vainqueur) prennent tout l'écran, barre comprise, avec leur
son. Un toucher les passe. Le bouton **⋯** ouvre les réglages de la tablette :

- **Affichage** : *Automatique* (écran unique tant que rien n'est branché sur la borne),
  *Tablette seule* ou *Avec l'écran du haut* (la tablette redevient une télécommande).
- **Son de la tablette** : automatique, toujours actif ou coupé.
- **Cible Bluetooth** : voir la borne connectée, en choisir une autre.

Sans écran branché, la borne ne lance pas de navigateur au démarrage : le Pi 3 garde sa puissance pour
la cible, les LED et le Bluetooth (pour le forcer : `HIKARI_KIOSK=1`).

### Appli Android (Bluetooth, sans Wi-Fi)

L'appli contient la même interface que la télécommande web, mais elle parle à la borne en Bluetooth :
ni Wi-Fi ni internet ne sont nécessaires, le téléphone garde sa connexion habituelle.

1. Installez `hikari-darts.apk` sur le téléphone (autorisez l'installation depuis cette source).
2. Ouvrez l'appli et acceptez « Appareils à proximité ».
3. La première fois, elle cherche la cible : touchez **HIKARI DARTS** dans la liste.
   Ensuite elle s'y reconnecte toute seule.

- Pas besoin d'associer la borne dans les réglages Bluetooth du téléphone.
- Retour Android = touche RETOUR de la borne. Volume du téléphone = sons de l'appli.
- Changer de borne : bouton ⋯ > Changer de cible, ou écran « Connexion Bluetooth… » > CHOISIR UNE AUTRE CIBLE.
- Sur la borne, le Bluetooth se règle dans `config/hardware.ini`, section `[bluetooth]`
  (nom affiché, `enabled = non` pour le couper).
- L'APK est compilé par GitHub à chaque modification (`.github/workflows/android.yml`) et déposé sur
  la branche `apk` du dépôt. Pour le compiler soi-même : ouvrir `android/` dans Android Studio.
- Les iPhone utilisent la télécommande web (Wi-Fi) : iOS ne laisse pas les applis utiliser ce type
  de liaison Bluetooth (profil série).

### Règles des jeux lumière

- **Cible flash** : une zone s'allume, touchez-la (simple 20, double 40, triple 50, bull 50 ; même numéro
  dans une autre zone 10). Une nouvelle zone à chaque fléchette.
- **Cible mobile** : un secteur lumineux tourne autour de la cible ; touchez le secteur allumé au moment
  de l'impact (30 × le multiplicateur, voisin 10). Trois vitesses.
- **Territoire** : simple = force 1, double = 2, triple = 3. Un secteur libre est conquis ; un secteur
  adverse perd la force de votre fléchette et change de camp s'il tombe sous zéro. Le bull renforce tout
  votre territoire. Le plus de secteurs à la fin gagne. Les LED montrent les propriétaires et leur force.
- **Chasse aux taupes** : des zones s'allument quelques secondes (vertes ; dorées = double points) ;
  touchez-les avant qu'elles clignotent et s'éteignent.
- **Mémoire** : la cible montre 3 secteurs (ou zones précises) l'un après l'autre ; touchez-les dans
  l'ordre. Les 3 bons = PARFAIT.
- **Roulette** : la lumière tourne et ralentit jusqu'à un secteur ; la zone dorée vaut 50 (JACKPOT),
  le reste du secteur 20, les voisins 5, le bull 25.
- **Cricket lumière** : six numéros tirés au sort ; la cible les allume dans votre couleur, en doré là
  où vous pouvez marquer, éteints quand tout le monde les a fermés.

## 6. Vos sons

Les animations (awards, GAME ON, WINNER, changement de joueur) ont leurs sons fournis dans
`web/sounds/`, calés image par image sur chaque scène 3D : sifflements de fusées et explosions pour
TON 80, pops et carillons du chapeau de magicien, grondement et « gloups » du trou noir, rouleaux et
pluie de pièces de la machine à sous, vitre brisée de KILLER, mèche qui crépite et « pschitt » de HALF-IT,
fanfare et foule pour le gagnant… avec la voix d'un annonceur en anglais (« One hundred and eighty! »,
« We have a winner! »). La musique s'efface quand l'annonceur parle.

Ils sont fabriqués par `tools/sons/sons_v3.py` (bruitages de chaque décor) qui s'appuie sur les
instruments de `tools/sons/generer_sons.py` (tout est synthétisé, aucun échantillon extérieur), à partir
des voix de `tools/sons/voix/`. Ces voix viennent de Kokoro (voix neuronale libre, modèle Apache 2.0,
voix « am_michael »), générées par `tools/sons/voix_kokoro.py` ; pour changer de voix ou de phrase,
modifiez `LINES` dans ce script, régénérez les WAV, puis relancez
`python3 tools/sons/sons_v3.py tools/sons/voix web/sounds`.

Déposez vos propres fichiers `.mp3`, `.ogg` ou `.wav` dans `data/sounds/` : ils remplacent les sons
fournis et synthétisés (par exemple de vraies annonces enregistrées).
Plusieurs variantes possibles : `award_1.mp3`, `award_2.mp3`… (tirage au hasard).

| Fichier | Quand |
|---|---|
| `hit_S`, `hit_D`, `hit_T`, `hit_bull`, `hit_dbull` | fléchette selon la zone |
| `hit_T20`, `hit_D16`… | une zone précise (prioritaire) |

Les sons de touche fournis (`hit_s`, `hit_d`, `hit_t`, `hit_t20`, `hit_bull`, `hit_dbull`, `miss`) sont
calés sur les effets de l'écran (`web/js/hitfx.js`) et générés par
`python3 tools/sons/sons_touches.py web/sounds`.
| `miss`, `bust` | raté, bust |
| `award_hat_trick`, `award_ton80`, `award_high_ton`, `award_low_ton`, `award_three_black`, `award_three_bed`, `award_white_horse`, `award_marks5`… `award_marks9`, `award_shanghai`, `award_perfect`, `award_jackpot`, `award_killer`, `award_checkout`, `award_half` | awards |
| `award` | tout award sans fichier dédié |
| `turn_end`, `next`, `round`, `game_start`, `win` | déroulement |
| `move`, `ok`, `error`, `tick`, `mole_pop`, `mole_hit` | menus, roulette, taupes |

Les fichiers sont lus par l'écran qui joue le son (la borne, ou la tablette s'il n'y a pas de borne).

### Animations vidéo

Les grands moments s'affichent en vidéo, comme sur les bornes de bar : chaque award a sa propre
mini-scène 3D de 5 secondes, calculée dans Blender (moteur Cycles) puis finie (halo, encodage 720p) :

| Award | Scène |
|---|---|
| TON 80 | trois comètes dorées au-dessus d'une ville néon, feu d'artifice géant |
| HAT TRICK | rideau rouge, chapeau de magicien qui crache trois bulls |
| THREE IN THE BLACK | trou noir qui avale trois fléchettes puis explose |
| THREE IN A BED | trois fléchettes dans un lit, chambre néon la nuit |
| WHITE HORSE | cavalier d'échecs en marbre qui surgit d'un échiquier sous l'orage |
| HIGH TON | décollage d'une fusée, feu d'artifice en haut |
| LOW TON | compteur de vitesse dont l'aiguille passe la barre des 100 |
| 5 à 9 MARKS | tableau de cricket, chaque fléchette tamponne son symbole |
| SHANGHAI | lanternes S, D, T qui s'envolent au-dessus du fleuve |
| JACKPOT | machine à sous qui s'arrête sur trois bulls, geyser de pièces |
| CHECK OUT | ligne d'arrivée, ruban coupé, canons à confettis |
| KILLER | viseur qui verrouille la cible, vitre qui vole en éclats |
| PARFAIT | diamant géant traversé de rayons arc-en-ciel |
| HALF-IT | bombe de dessin animé qui fait « pschitt » |
| GAME ON (3 s) | l'arène s'allume, projecteurs et lasers |
| WINNER (6 s) | podium, trophée d'or, confettis et feux d'artifice |

Le Raspberry décode ces vidéos avec sa puce vidéo : elles coûtent presque rien, même sur un Pi 3. La
borne écrit par-dessus ce qui change, dans la zone que la scène laisse calme (le bas de l'image pour
les awards).

| Fichier | Quand | Texte écrit par la borne |
|---|---|---|
| `award_ton80.mp4`, `award_hat_trick.mp4`… (mêmes noms que les sons) | award | nom du joueur |
| `award.mp4` | tout award sans vidéo dédiée | nom de l'award et du joueur |
| `game_start.mp4` | début de partie | nom du jeu |
| `winner.mp4` | fin de partie | gagnant |
| `next_player.mp4` | changement de joueur | nom du joueur |

- Vos propres vidéos : déposez-les dans `data/videos/` avec ces noms, elles remplacent les fournies.
  Format conseillé : MP4 H.264, 1280 × 720, 30 images/s.
- *Réglages > Animations vidéo* : **Automatique** (plein écran pour les scènes, superposé pour le
  changement de joueur), **Superposées**, **Plein écran** ou **Non** (animations dessinées à l'écran).
- Refaire ou modifier les animations (dans `tools/blender/`, scènes dans `hk_scenes.py`, outils dans
  `hk_kit.py`) : `blender -b --python hikari_animations.py -- apercu --only award_ton80 --frames 30,60`
  pour quelques images d'essai, `-- rendu [--only …]` pour le calcul complet (image par image, avec une
  pause entre chaque pour ménager la carte graphique ; relancer reprend là où il s'était arrêté), puis
  `-- video` pour assembler les vidéos maîtres et `python3 tools/videos/finaliser.py videos web/videos`.
  Sous Windows, `rendre.ps1` enchaîne tout et empêche la mise en veille pendant le calcul.

## 7. Fichiers

```
hikari/            serveur (Python)
  board.py         segments et zones de la cible
  session.py       états de la borne, menus, calibration, assistant LED
  games/           un fichier par famille de jeux, base.py pour en écrire d'autres
  led/             moteur, effets, animations, pilotes (rpi_ws281x, spidev), correspondance
  hw/matrix.py     lecture de la matrice par fronts (lgpio)
  hw/buttons.py    boutons GPIO
  tools/           import RaspyDarts
web/               interface (Preact + htm, sans compilation), polices Saira incluses
config/            hardware.example.ini, préréglages
data/              créé à l'usage : keys.ini, ledmap.ini, settings.json, profiles.json, history.jsonl, sounds/
scripts/           install.sh, kiosk.sh, hotspot.sh, hikari-firstboot.sh, preparer-carte-sd.ps1
tests/             python3 -m pytest -q
```

### Écrire un jeu

Créez une classe qui hérite de `Game` (voir `games/countup.py`, le plus court) :

```python
class MonJeu(Game):
    id = 'monjeu'
    title = 'MON JEU'
    category = 'party'                      # classic | led | training | party
    options = [Option('rounds', 'Tours', [(5, '5'), (8, '8')], 5)]

    def setup(self, now):
        self.max_rounds = self.opts['rounds']

    def on_dart(self, hit, now):            # hit.number, hit.ring, hit.mult, hit.points()
        if hit.number == 20:
            self.player.score += 10
            self.note('BIEN', 'good')       # texte affiché à l'écran
            return 10
        return 0

    def led_scene(self, now):               # couleur de chaque zone, recalculée 40 fois par seconde
        return {z: (0, 80, 255) for z in sector_zones(20)}
```

Ajoutez-la dans `GAMES` et `PRESETS` (`games/__init__.py`). `self.led('ripple', zone='T20')`,
`self.award('jackpot')`, `self.end_turn()`, `self.win([idx])` sont disponibles.

## 8. Dépannage

- **Aucune fléchette détectée** : `python3 -m hikari.hw.matrix --test` (service arrêté :
  `sudo systemctl stop hikari`). Si rien ne s'affiche, vérifiez `[matrix] lines / columns` et la
  nappe. Si les alertes GPIO ne marchent pas, essayez `mode = poll`.
- **« Code inconnu » à l'écran** : refaites la calibration de ce segment.
- **LED qui clignotent au hasard / mauvaises couleurs** : `core_freq` (voir installation), level shifter
  3,3 V → 5 V, masse commune, `order = GRB` ou `RGB`.
- **Seules les premières LED marchent** : `spidev.bufsiz=32768` manque dans `cmdline.txt`.
- **Écran lent sur Pi 3** : *Réglages > Effets à l'écran > Allégés* (activé par défaut sur Pi 3),
  et *Cible virtuelle à l'écran > Non*.
- **La tablette ne se connecte pas** : même Wi-Fi que le Pi, ou mode `--hotspot`. Le QR code de l'écran
  d'accueil donne l'adresse.
- **L'appli Android ne trouve pas la borne** : `journalctl -u hikari | grep -i bluetooth` doit afficher
  « Bluetooth prêt ». Sinon : `sudo rfkill unblock bluetooth` puis `sudo systemctl restart hikari`.
  La borne réessaie toute seule toutes les 5 s tant que la puce Bluetooth n'est pas prête (cas fréquent
  sur le Pi 3 au démarrage), puis se remet visible si elle cesse de l'être.
- **Plus de son sur la tablette une fois connectée en Bluetooth** : la tablette envoie son son au
  Raspberry comme à une enceinte. Sur la tablette : Bluetooth > roue dentée de HIKARI DARTS > coupez
  « Audio » et « Appels ». Depuis la version du 19/12/2026, l'installation retire ce rôle d'enceinte
  au Raspberry.
  Sur Android 11 et avant, la localisation du téléphone doit être allumée pour la recherche.
- **Le Pi plante au démarrage (« Undefined instruction », « emergency.service »)** : alimentation trop
  faible. Utilisez l'alimentation officielle 5,1 V / 2,5 A (micro-USB pour le Pi 3). En attendant,
  `arm_freq=600` dans `config.txt` limite la consommation.

## Annonceur et animations de jeu

- **Voix d'annonceur** (Kokoro, voix « am_michael ») : doubles, triples et bull (« Triple twenty! »), total de
  chaque tour en 01 et Count-Up (« Ninety-nine! », « No score! »), « Bust! », « Game shot, and the match! »,
  rounds, dernier round, manches, joueur suivant, et « You require 32 » quand le score se finit en 3 fléchettes.
  424 fichiers `web/sounds/v_*.mp3`, générés par `tools/sons/voix_annonces.py` (sur le PC, avec Kokoro) puis
  traités par `tools/sons/sons_voix.py`. Les scores et « you require » sont chargés à la demande.
- **Animations** : total du tour au centre à chaque tour (compteur, or et rayons dès 60), BUST (écran qui se
  fissure et saute), GAME SHOT, YOU REQUIRE avec le chemin conseillé, ON FIRE (trois tours à 60 et plus
  d'affilée), 2 TRIPLES / 2 BULLS dans le même tour ; simples et doubles plus vivants. Sons dans
  `tools/sons/sons_jeu.py`.
- **Démo filmée** : `tools/videos/filmer_partie.py` filme une partie image par image (horloge figée), puis
  `tools/videos/mixer_sons.py` pose chaque son à son instant et assemble le MP4.

## Carte directe ED310 (PCB de la cible)

Avec la carte directe, les nappes de la membrane arrivent sur d'autres GPIO que le plan de câblage
de `hardware.example.ini`, et les LED sur GPIO 12. Utilisez le préréglage
`config/presets/ed310-carte-directe.ini` : copiez-le à la racine de la carte SD sous le nom
`hikari-reglages.ini`, puis lancez `preparer-carte-sd.bat`. Au démarrage suivant, le Raspberry
l'installe comme `config/hardware.ini`, coupe le SPI (GPIO 7 à 11 servent à la matrice) et met de côté
l'ancienne calibration. Recalibrez ensuite la cible (Système > Calibrer la cible).

## Mettre à jour

Sans clavier : éteignez le Raspberry, mettez la carte SD dans le PC et lancez `preparer-carte-sd.bat`
depuis le dossier de la nouvelle version. Sur une carte déjà installée, il copie la nouvelle version et
prépare une mise à jour automatique : remettez la carte dans le Raspberry, il l'installe et redémarre
tout seul (1 à 3 minutes, journal dans `hikari-install.log` sur la carte).

À la main : copiez la nouvelle version dans le dossier `hikari-darts` de la carte SD, puis sur le
Raspberry `sudo bash /boot/firmware/hikari-darts/scripts/mettre-a-jour.sh`.

Vos réglages (`config/hardware.ini`) et données (`data/` : calibration, LED, profils, sons) sont gardés.
Internet n'est nécessaire que si la nouvelle version demande un nouveau paquet.

## Démarrage rapide de la borne

L'installation règle le Raspberry pour qu'il démarre vite : la borne n'attend plus le réseau,
cloud-init ne tourne qu'au premier démarrage, l'écran affiche tout de suite un écran d'attente
pendant que le serveur se lance, et les tâches de maintenance d'apt sont coupées.
Le plus gros gain reste une bonne alimentation, qui permet de retirer la limite `arm_freq=600`.

## Licence et crédits

GPL v3 (voir `LICENSE`), comme RaspyDarts dont ce projet reprend la méthode de lecture de matrice,
le format de configuration et le préréglage ED110. Polices Saira et Saira Condensed : SIL Open Font
License. Preact, htm, qrcode-generator : licence MIT. DARTSLIVE et PHOENIX sont des marques de leurs
propriétaires ; ce projet s'inspire de leur style sans en reprendre les éléments.
