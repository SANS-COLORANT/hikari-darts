// HIKARI DARTS — application web : écran de la borne (/) et télécommande (/remote).
import { html, render, cls } from './h.js';
import { useEffect, useLayoutEffect, useRef, useState } from 'preact/hooks';
import { connect, store, useStore, action, hit, NATIVE } from './net.js';
import { setVolume, setEnabled, unlock, preloadAll } from './sound.js';
import { FxLayer } from './fx.js';
import { Board, zoneToSegment } from './board.js';
import { Attract, Menu, Setup } from './screens/menus.js';
import { Game } from './screens/game.js';
import { Results, Settings, Profiles, Calibrate, BoardTest, LedMap, LedTest, Power } from './screens/system.js';
import { Ranking } from './screens/ranking.js';
import { PREFS, setPref, usePrefs, display } from './prefs.js';

const path = location.pathname.replace(/\/+$/, '');
const VIEW = path.endsWith('/remote') ? 'remote' : 'borne';
const params = new URLSearchParams(location.search);

/** La tablette est-elle l'écran de jeu (et pas une télécommande à côté d'un écran) ? */
function isSolo() {
  if (VIEW !== 'remote') return false;
  if (PREFS.affichage === 'solo') return true;
  if (PREFS.affichage === 'duo') return false;
  const c = store.state && store.state.clients;
  return !c || !c.borne;
}

// ------------------------------------------------------------------ clavier / pavé numérique / télécommande Bluetooth
const KEYS = {
  ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', Enter: 'ok', NumpadEnter: 'ok',
  Escape: 'back', Backspace: 'undo', ' ': 'next', m: 'miss', M: 'miss', u: 'undo', U: 'undo', p: 'menu', P: 'menu',
  Numpad8: 'up', Numpad2: 'down', Numpad4: 'left', Numpad6: 'right', Numpad5: 'ok', Numpad0: 'miss',
  NumpadDecimal: 'undo', NumpadAdd: 'next', NumpadSubtract: 'menu', NumpadMultiply: 'back',
  MediaPlayPause: 'next', MediaTrackNext: 'right', MediaTrackPrevious: 'left', AudioVolumeUp: 'up', AudioVolumeDown: 'down',
};

function useKeyboard() {
  useEffect(() => {
    const onKey = (e) => {
      if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA')) return;
      unlock();
      const a = KEYS[e.code && e.code.startsWith('Numpad') ? e.code : e.key];
      if (a) {
        e.preventDefault();
        action(a);
      }
    };
    window.addEventListener('keydown', onKey);
    const first = () => unlock();
    window.addEventListener('pointerdown', first);
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('pointerdown', first); };
  }, []);
}

// ------------------------------------------------------------------ scène 1920×1080 mise à l'échelle
function Stage({ children, low }) {
  const box = useRef(null);
  const [fit, setFit] = useState({ k: 1, x: 0, y: 0 });
  useLayoutEffect(() => {
    const el = box.current;
    const update = () => {
      const w = el.clientWidth;
      const h = el.clientHeight;
      const k = Math.min(w / 1920, h / 1080);
      setFit({ k, x: (w - 1920 * k) / 2, y: (h - 1080 * k) / 2 });
    };
    update();
    const ro = new ResizeObserver(update);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return html`<div class="viewport" ref=${box}>
    <div class=${cls('stage', low && 'lowfx')} style=${`transform:translate(${fit.x}px,${fit.y}px) scale(${fit.k})`}>${children}</div>
  </div>`;
}

function Screen() {
  const st = store.state;
  if (!st || !store.info) return html`<div class="attract"><div class="logo"><h1>HIKARI</h1><div class="tag">DARTS</div></div></div>`;
  switch (st.screen) {
    case 'attract': return html`<${Attract} />`;
    case 'menu': return html`<${Menu} />`;
    case 'setup': return html`<${Setup} />`;
    case 'game': return html`<${Game} />`;
    case 'results': return html`<${Results} />`;
    case 'settings': return html`<${Settings} />`;
    case 'profiles': return html`<${Profiles} />`;
    case 'ranking': return html`<${Ranking} />`;
    case 'calibrate': return html`<${Calibrate} />`;
    case 'boardtest': return html`<${BoardTest} />`;
    case 'ledmap': return html`<${LedMap} />`;
    case 'ledtest': return html`<${LedTest} />`;
    case 'power': return html`<${Power} />`;
    default: return null;
  }
}

function Toast() {
  const t = store.state && store.state.toast;
  const [shown, setShown] = useState(null);
  const last = useRef(null);
  useEffect(() => {
    if (t && t.at !== last.current) {
      last.current = t.at;
      setShown(t);
      const id = setTimeout(() => setShown(null), 3300);
      return () => clearTimeout(id);
    }
    return undefined;
  }, [t && t.at]);
  if (!shown) return null;
  return html`<div class=${cls('toast', 'panel', shown.tone)}>${shown.text}</div>`;
}

/** Retour Android (ou Échap) ferme le panneau ouvert au lieu de revenir en arrière dans le jeu. */
function useBackCloses(fn) {
  useEffect(() => {
    const onKey = (e) => {
      if (e.key !== 'Escape') return;
      e.preventDefault();
      e.stopImmediatePropagation();
      fn();
    };
    window.addEventListener('keydown', onKey, true);
    return () => window.removeEventListener('keydown', onKey, true);
  }, []);
}

function Manual({ onClose }) {
  useBackCloses(onClose);
  const tap = (z) => hit(zoneToSegment(z));
  return html`<div class="manual" onClick=${onClose}>
    <div onClick=${(e) => e.stopPropagation()}><${Board} onZone=${tap} /></div>
    <div class="side2" onClick=${(e) => e.stopPropagation()}>
      <button class="pbtn miss" onClick=${() => action('miss')}>MISS</button>
      <button class="pbtn" onClick=${() => action('undo')}>ANNULER</button>
      <button class="pbtn ok" onClick=${onClose}>FERMER</button>
    </div>
  </div>`;
}

function Offline() {
  if (store.connected) return null;
  const name = NATIVE ? NATIVE.deviceName() || '' : '';
  return html`<div class="offline">
    <div class="offlogo"><b>HIKARI</b><span>DARTS</span></div>
    <div class="spin" />
    <div>${NATIVE ? 'Connexion Bluetooth à la borne…' : 'Connexion à la borne…'}</div>
    <small>${NATIVE ? `${name ? `Cible : ${name}. ` : ''}Allumez la borne et restez à quelques mètres.`
      : 'Vérifiez que la tablette est sur le même Wi-Fi que le Raspberry.'}</small>
    ${NATIVE && html`<button class="pbtn ghost" onClick=${() => NATIVE.chooseDevice()}>CHOISIR UNE AUTRE CIBLE</button>`}
  </div>`;
}

// ------------------------------------------------------------------ tablette écran unique : barre de commandes et réglages
const DOTS = html`<svg viewBox="0 0 24 24" width="1em" height="1em" aria-hidden="true">
  <circle cx="5" cy="12" r="2.4" fill="currentColor" /><circle cx="12" cy="12" r="2.4" fill="currentColor" />
  <circle cx="19" cy="12" r="2.4" fill="currentColor" /></svg>`;

/** Commandes selon l'écran : en partie (pause, annuler, saisie, miss, joueur suivant), sinon retour / jouer. */
function SoloBar({ onManual, onSheet }) {
  const st = store.state || {};
  const scr = st.screen;
  const g = st.game;
  const inGame = scr === 'game' && g && g.phase !== 'over';
  const waiting = inGame && g.phase === 'turn_over';
  const go = (a) => () => { unlock(); action(a); };
  let main;
  if (inGame) {
    main = html`
      <button class="sbtn" onClick=${go('menu')}>${st.paused ? 'REPRENDRE' : 'PAUSE'}</button>
      <button class="sbtn" onClick=${go('undo')}>ANNULER</button>
      <button class="sbtn ghost" onClick=${onManual}>SAISIE</button>
      <button class="sbtn miss" onClick=${go('miss')}>MISS</button>
      <button class=${cls('sbtn', 'next', 'wide', waiting && 'hot')} onClick=${go('next')}>JOUEUR SUIVANT</button>`;
  } else if (!scr || scr === 'attract') {
    main = html`<span class="grow" /><button class="sbtn next wide" onClick=${go('ok')}>JOUER</button><span class="grow" />`;
  } else {
    main = html`<button class="sbtn" onClick=${go('back')}>RETOUR</button><span class="grow" />`;
  }
  return html`<div class="solobar">${main}
    <button class="sbtn icon" onClick=${onSheet} aria-label="Réglages de la tablette">${DOTS}</button>
  </div>`;
}

function Sheet({ onClose }) {
  usePrefs();
  useStore();
  useBackCloses(onClose);
  const opt = (k, v, label, sub = '') => html`<button class=${cls('opt', PREFS[k] === v && 'on')} onClick=${() => setPref(k, v)}>
    <b>${label}</b>${sub && html`<small>${sub}</small>`}</button>`;
  const c = store.state && store.state.clients;
  const top = c && c.borne ? 'Un écran est branché sur la borne : télécommande' : 'Aucun écran sur la borne : plein écran';
  const fs = !NATIVE && document.fullscreenEnabled;
  return html`<div class="sheet" onClick=${onClose}><div class="sheetbox" onClick=${(e) => e.stopPropagation()}>
    <h2>Réglages de la tablette</h2>
    <div class="sgroup"><h3>Affichage</h3><div class="opts">
      ${opt('affichage', 'auto', 'Automatique', top)}
      ${opt('affichage', 'solo', 'Tablette seule', 'Le jeu en plein écran ici')}
      ${opt('affichage', 'duo', 'Avec l’écran du haut', 'La tablette sert de télécommande')}
    </div></div>
    <div class="sgroup"><h3>Écran de jeu</h3><div class="opts">
      ${opt('cible', '3d', 'Cible 3D', 'La cible en relief, la caméra suit chaque fléchette')}
      ${opt('cible', '2d', 'Classique', 'Scores en grand (plus léger pour la tablette)')}
    </div></div>
    ${PREFS.cible === '3d' && html`<div class="sgroup"><h3>Effets de la cible 3D</h3><div class="opts">
      ${opt('theme3d', 'cyber', 'Cyber', 'Disque holographique, pluie de code')}
      ${opt('theme3d', 'neon', 'Néon HIKARI', 'Anneaux cyan et magenta, étincelles')}
    </div></div>`}
    ${PREFS.cible === '3d' && html`<div class="sgroup"><h3>Qualité de la 3D</h3><div class="opts">
      ${opt('qualite3d', 'auto', 'Auto', 'Le maximum que la tablette tient de façon fluide')}
      ${opt('qualite3d', 'haute', 'Haute', 'Halo lumineux et ombres, toujours')}
      ${opt('qualite3d', 'eco', 'Éco', 'Plus léger : moins de chauffe et de batterie')}
    </div></div>`}
    <div class="sgroup"><h3>Son de la tablette</h3><div class="opts">
      ${opt('son', 'auto', 'Automatique', 'Actif quand la tablette est l’écran de jeu')}
      ${opt('son', 'on', 'Toujours actif')}
      ${opt('son', 'off', 'Coupé')}
    </div></div>
    ${NATIVE && html`<div class="sgroup"><h3>Cible Bluetooth</h3><div class="opts">
      <div class="opt info"><b>${NATIVE.deviceName() || 'Aucune'}</b><small>${store.connected ? 'Connectée' : 'Non connectée'}</small></div>
      <button class="opt" onClick=${() => NATIVE.chooseDevice()}><b>Changer de cible</b><small>Rechercher une autre borne</small></button>
    </div></div>`}
    <div class="sfoot">
      ${fs && html`<button class="sbtn ghost" onClick=${() => document.documentElement.requestFullscreen().catch(() => {})}>PLEIN ÉCRAN</button>`}
      <span class="grow" />
      <button class="sbtn next" onClick=${onClose}>FERMER</button>
    </div>
  </div></div>`;
}

// ------------------------------------------------------------------ manette de la télécommande
function Pad({ onManual, onSheet }) {
  const st = store.state || {};
  const inGame = st.screen === 'game';
  const b = (a, label, c = '') => html`<button class=${cls('pbtn', c)} onClick=${() => action(a)}>${label}</button>`;
  return html`<div class="pad">
    <div class="row2">${b('menu', inGame ? 'PAUSE' : 'RETOUR')}${b('undo', 'ANNULER')}</div>
    ${inGame && html`<div class="row2 grow">${b('miss', 'MISS', 'miss')}${b('next', 'JOUEUR SUIVANT', 'next')}</div>`}
    <div class=${cls('dpad', !inGame && 'grow')}>
      <span />${b('up', '▲')}<span />
      ${b('left', '◀')}${b('ok', 'OK', 'ok')}${b('right', '▶')}
      <span />${b('down', '▼')}<span />
    </div>
    ${!inGame && html`<div class="row2">${b('miss', 'MISS', 'miss')}${b('next', 'SUIVANT', 'next')}</div>`}
    <div class="row2">
      <button class="pbtn ghost" onClick=${onManual}>SAISIE</button>
      <button class="pbtn ghost" onClick=${onSheet}>RÉGLAGES</button>
    </div>
  </div>`;
}

function useSoundPolicy(solo) {
  const st = store.state;
  const vol = st && st.settings_public ? st.settings_public.volume : 0.8;
  useEffect(() => { setVolume(vol ?? 0.8); }, [vol]);
  // borne : toujours ; tablette : réglage de l'appli, sinon le son sort de l'écran qui montre le jeu
  const on = VIEW === 'borne' || (PREFS.son === 'auto' ? solo : PREFS.son === 'on');
  useEffect(() => { setEnabled(on); }, [on]);
  // tablette écran unique : sons décodés d'avance pour partir en même temps que les animations
  const ready = !!(store.info && store.info.sounds);
  useEffect(() => { if (on && ready && VIEW === 'remote') preloadAll(); }, [on, ready]);
}

function App() {
  useStore();
  usePrefs();
  useKeyboard();
  const solo = isSolo();
  useSoundPolicy(solo);
  const [manual, setManual] = useState(false);
  const [sheet, setSheet] = useState(false);
  const [playing, setPlaying] = useState(null);
  const st = store.state;
  const low = !solo && st && st.settings_public && st.settings_public.quality === 'low';
  const pc = st && st.game ? st.game.players[st.game.current].color : '#39e6ff';
  const touch = params.has('controls') || (VIEW === 'borne' && params.get('touch') === '1');

  display.solo = !!solo;
  if (solo) {
    // tablette = écran de jeu : la scène prend tout l'écran, les commandes tactiles sont dans une barre dessous
    const full = playing && playing.mode === 'full';
    return html`<div class=${cls('solo', full && 'playing')} style=${`--pc:${pc}`}>
      <div class="solo-screen"><${Stage} low=${false}>
        <${Screen} /><${FxLayer} low=${false} skippable=${true} onVideo=${setPlaying} /><${Toast} />
      </${Stage}></div>
      <${SoloBar} onManual=${() => setManual(true)} onSheet=${() => setSheet(true)} />
      ${manual && html`<${Manual} onClose=${() => setManual(false)} />`}
      ${sheet && html`<${Sheet} onClose=${() => setSheet(false)} />`}
      <${Offline} />
    </div>`;
  }

  const inner = html`<${Screen} /><${FxLayer} low=${low} /><${Toast} />
    ${touch && st && st.screen === 'game' && html`<div class="bornebar">
      <button class="pbtn miss" onClick=${() => action('miss')}>MISS</button>
      <button class="pbtn" onClick=${() => action('undo')}>ANNULER</button>
      <button class="pbtn ghost" onClick=${() => setManual(true)}>SAISIE</button>
      <button class="pbtn" onClick=${() => action('menu')}>PAUSE</button>
      <button class="pbtn next" onClick=${() => action('next')}>JOUEUR SUIVANT</button>
    </div>`}`;

  if (VIEW === 'remote') {
    return html`<div class="remote" style=${`--pc:${pc}`}>
      <div class="screen"><${Stage} low=${true}>${inner}</${Stage}></div>
      <${Pad} onManual=${() => setManual(true)} onSheet=${() => setSheet(true)} />
      ${manual && html`<${Manual} onClose=${() => setManual(false)} />`}
      ${sheet && html`<${Sheet} onClose=${() => setSheet(false)} />`}
      <${Offline} />
    </div>`;
  }
  return html`<div style=${`--pc:${pc}`}>
    <${Stage} low=${low}>${inner}</${Stage}>
    ${manual && html`<${Manual} onClose=${() => setManual(false)} />`}
    <${Offline} />
  </div>`;
}

if (params.has('kiosk')) document.documentElement.classList.add('kiosk');
connect(VIEW);
render(html`<${App} />`, document.getElementById('app'));
