// HIKARI DARTS — application web : écran de la borne (/) et télécommande (/remote).
import { html, render, cls } from './h.js';
import { useEffect, useLayoutEffect, useRef, useState } from 'preact/hooks';
import { connect, store, useStore, action, hit, NATIVE } from './net.js';
import { setVolume, setEnabled, unlock, isEnabled } from './sound.js';
import { FxLayer } from './fx.js';
import { Board, zoneToSegment } from './board.js';
import { Attract, Menu, Setup } from './screens/menus.js';
import { Game } from './screens/game.js';
import { Results, Settings, Profiles, Calibrate, BoardTest, LedMap, LedTest, Power } from './screens/system.js';

const path = location.pathname.replace(/\/+$/, '');
const VIEW = path.endsWith('/remote') ? 'remote' : 'borne';
const params = new URLSearchParams(location.search);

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

function Manual({ onClose }) {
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
  if (NATIVE) {
    const name = NATIVE.deviceName() || '';
    return html`<div class="offline">Connexion Bluetooth à la cible…
      <small>${name ? `Cible : ${name}. ` : ''}Allumez la borne et restez à quelques mètres.</small>
      <button class="pbtn ghost" onClick=${() => NATIVE.chooseDevice()}>CHOISIR UNE AUTRE CIBLE</button>
    </div>`;
  }
  return html`<div class="offline">Connexion à la borne…<small>Vérifiez que la tablette est sur le même Wi-Fi que le Raspberry.</small></div>`;
}

// ------------------------------------------------------------------ manette de la télécommande
function Pad({ onManual }) {
  const st = store.state || {};
  const inGame = st.screen === 'game';
  const [snd, setSnd] = useState(isEnabled());
  const b = (a, label, c = '') => html`<button class=${cls('pbtn', c)} onClick=${() => action(a)}>${label}</button>`;
  const toggleSound = () => { const v = !isEnabled(); setEnabled(v); setSnd(v); unlock(); };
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
      <button class="pbtn ghost" onClick=${toggleSound}>SON ${snd ? 'OUI' : 'NON'}</button>
    </div>
  </div>`;
}

function useSoundPolicy() {
  const st = store.state;
  const vol = st && st.settings_public ? st.settings_public.volume : 0.8;
  const bornes = st && st.clients ? st.clients.borne : 1;
  const decided = useRef(false);
  useEffect(() => { setVolume(vol ?? 0.8); }, [vol]);
  useEffect(() => {
    if (VIEW === 'borne') { setEnabled(true); return; }
    // télécommande : le son sort de la borne ; sans écran du haut, la tablette joue les sons
    if (!decided.current || bornes === 0) setEnabled(bornes === 0);
    decided.current = true;
  }, [bornes]);
}

function App() {
  useStore();
  useKeyboard();
  useSoundPolicy();
  const [manual, setManual] = useState(false);
  const st = store.state;
  const low = st && st.settings_public && st.settings_public.quality === 'low';
  const pc = st && st.game ? st.game.players[st.game.current].color : '#39e6ff';
  const touch = params.has('controls') || (VIEW === 'borne' && params.get('touch') === '1');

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
      <${Pad} onManual=${() => setManual(true)} />
      ${manual && html`<${Manual} onClose=${() => setManual(false)} />`}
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
