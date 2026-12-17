import { html, cls } from '../h.js';
import { useMemo } from 'preact/hooks';
import { action, send, store } from '../net.js';
import { Board } from '../board.js';
import qrcode from '/static/vendor/qrcode.mjs';
import { TopBar, Hints, Rows, MENU_HINTS } from './common.js';
import { HallOfFame } from './ranking.js';

function qrData(url) {
  try {
    const qr = qrcode(0, 'M');
    qr.addData(url);
    qr.make();
    return qr.createDataURL(5, 0);
  } catch {
    return null;
  }
}

export function Attract() {
  const info = store.info || {};
  const url = (info.urls || [])[0] || '';
  const img = useMemo(() => (url ? qrData(url) : null), [url]);
  const hw = info.hw || {};
  return html`<div class="attract" onClick=${() => action('ok')}>
    <div class="boardbg"><${Board} numbers=${false} /></div>
    <div class="logo">
      <h1>HIKARI</h1>
      <div class="tag">DARTS</div>
      <div class="press">Lancez une fléchette ou ${store.view === 'remote' ? 'touchez l’écran' : 'appuyez sur OK'} pour jouer</div>
    </div>
    ${img && html`<div class="qrcard panel">
      <img src=${img} alt="" />
      <div><div class="t">Tablette ou téléphone</div><div class="u">Scannez pour piloter la borne : ${url}</div></div>
    </div>`}
    <${HallOfFame} />
    <div class="status">
      ${hw.sim ? html`<div>MODE SIMULATION · touchez la cible virtuelle pour lancer</div>` : html`
        <div>CIBLE ${hw.matrix === 'gpio' ? `GPIO · ${hw.keys} SEGMENTS CALIBRÉS` : 'NON BRANCHÉE'}</div>
        <div>LED ${hw.leds !== 'aucun' ? `${hw.leds} · ${hw.led_count} LED` : 'DÉSACTIVÉES'}</div>`}
    </div>
  </div>`;
}

export function Menu() {
  const st = store.state;
  const info = store.info;
  if (!info) return null;
  const cats = info.categories;
  const ci = st.cursor.cat;
  const cat = cats[ci];
  const items = cat.id === 'system' ? info.system : cat.id === 'ranking' ? (info.ranking || [])
    : info.presets.filter((p) => p.category === cat.id);
  const item = Math.min(st.cursor.item, items.length - 1);
  const history = st.history || [];
  return html`<div>
    <${TopBar} title="Choisissez un jeu" />
    <div class="menu">
      <div class="cats">
        ${cats.map((c, i) => html`<button class=${cls('cat', i === ci && 'on')} onClick=${() => action('noop', { cat: i })}>
          ${c.label}<small>${c.id === 'system' ? 'RÉGLAGES · TESTS' : c.id === 'ranking' ? 'MEILLEURS JOUEURS'
            : `${info.presets.filter((p) => p.category === c.id).length} JEUX`}</small></button>`)}
      </div>
      <div class="cards">
        ${items.map((p, i) => html`<button key=${p.id} class=${cls('card', 'panel', i === item && 'on')}
            onClick=${() => action('ok', { cat: ci, item: i })}>
          <h3>${p.title}</h3>
          <p>${p.subtitle}</p>
          ${cat.id !== 'system' && cat.id !== 'ranking' && html`<div class="tags">
            ${p.led && html`<span class="chip led">LUMIÈRE</span>`}
            <span class="chip">${p.min_players === p.max_players ? p.min_players : `${p.min_players}–${p.max_players}`} JOUEURS</span>
          </div>`}
        </button>`)}
      </div>
    </div>
    ${history.length > 0 && html`<div class="history">
      ${history.slice(0, 4).map((h) => {
        const w = (h.players || []).filter((p) => p.winner).map((p) => p.name).join(' & ');
        return html`<div>${h.date.slice(11)} · ${h.title} · ${w || '—'}</div>`;
      })}
    </div>`}
    <${Hints} items=${MENU_HINTS} />
  </div>`;
}

export function Setup() {
  const st = store.state;
  const s = st.setup;
  if (!s) return null;
  const optRows = [];
  const otherRows = [];
  s.rows.forEach((r, i) => (r.kind === 'opt' ? optRows : otherRows).push([r, i]));
  const pick = (i, a) => action(a, { row: i });
  const remote = store.view === 'remote';
  const newPlayer = (slot) => {
    const name = window.prompt('Nom du joueur');
    if (name && name.trim()) send({ t: 'profile', op: 'add', name, slot });
  };
  return html`<div>
    <${TopBar} title=${s.preset.title} sub=${s.preset.led ? 'JEU LUMIÈRE' : ''} />
    <div class="setup">
      <div>
        <div class="intro"><h2>${s.preset.title}</h2><p>${s.description}</p></div>
        <div style="margin-top:36px">
          <${SubRows} list=${optRows} cursor=${s.row} pick=${pick} />
        </div>
      </div>
      <div style="display:flex;flex-direction:column;max-height:880px">
        <${SubRows} list=${otherRows} cursor=${s.row} pick=${pick} onName=${remote ? newPlayer : null} />
      </div>
    </div>
    <${Hints} items=${[['▲▼', 'Ligne'], ['◀▶', 'Changer'], ['OK', 'Valider / Commencer'], ['RETOUR', 'Menu']]} />
  </div>`;
}

function SubRows({ list, cursor, pick, onName = null }) {
  const rows = list.map(([r]) => r);
  const idx = list.findIndex(([, i]) => i === cursor);
  return html`<div>
    <${Rows} rows=${rows} cursor=${idx} onRow=${(j, a) => pick(list[j][1], a)} startLabel="COMMENCER" />
    ${onName && html`<div class="btns">
      ${rows.filter((r) => r.kind === 'player').map((r) => html`<button class="btn" onClick=${() => onName(r.slot)}>
        Nommer joueur ${r.slot + 1}</button>`)}
    </div>`}
  </div>`;
}
