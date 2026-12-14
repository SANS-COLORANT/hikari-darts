import { html, cls, pad2 } from '../h.js';
import { useEffect, useRef } from 'preact/hooks';
import { action, store } from '../net.js';

export function TopBar({ title, sub, right = null }) {
  const st = store.state || {};
  return html`<div class="topbar">
    <div class="brand"><b>HIKARI</b><span>DARTS</span></div>
    ${title && html`<div style="margin-left:40px"><div class="title">${title}</div>${sub && html`<div class="sub">${sub}</div>`}</div>`}
    <div class="grow" />
    ${right}
    ${!store.connected && html`<div class="net off">HORS LIGNE</div>`}
  </div>`;
}

export function RoundBox({ round, max }) {
  return html`<div class="round"><small>ROUND</small><b>${pad2(round)}${max ? html`<i> / ${pad2(max)}</i>` : null}</b></div>`;
}

export function Hints({ items }) {
  return html`<div class="hints">
    ${items.map(([k, t]) => html`<span><kbd>${k}</kbd>${t}</span>`)}
  </div>`;
}

export const MENU_HINTS = [['▲▼◀▶', 'Choisir'], ['OK', 'Valider'], ['RETOUR', 'Revenir'],
  ['CIBLE', 'Visez haut / bas / gauche / droite, bull = OK']];

/** Liste de lignes navigables (réglages, options, pause…). Toucher une ligne = OK ; flèches = gauche / droite. */
export function Rows({ rows, cursor, onRow = null, startLabel = null }) {
  const box = useRef(null);
  useEffect(() => {
    const el = box.current && box.current.querySelector('.row.on');
    if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }, [cursor]);
  const send = (i, a) => (e) => {
    e.stopPropagation();
    if (onRow) onRow(i, a);
    else action(a, { row: i });
  };
  return html`<div class="rows scroll" ref=${box}>
    ${rows.map((r, i) => {
      if (r.kind === 'start') {
        return html`<button class=${cls('row', 'start', 'panel', i === cursor && 'on')} onClick=${send(i, 'ok')}>${startLabel || r.label}</button>`;
      }
      const hasArrows = r.value !== undefined && r.value !== '' && r.kind !== 'action';
      return html`<div class=${cls('row', 'panel', i === cursor && 'on')} onClick=${send(i, 'ok')}>
        <span>${r.color && html`<i class="dot" style=${`--c:${r.color};margin-right:16px`} />`}${r.label}</span>
        ${hasArrows ? html`<span class="v">
          <button class="arr" onClick=${send(i, 'left')}>◀</button>
          <span>${r.value}</span>
          <button class="arr" onClick=${send(i, 'right')}>▶</button></span>` : html`<span class="v">${r.value || ''}</span>`}
        ${i === cursor && r.help ? html`<div class="help">${r.help}</div>` : null}
      </div>`;
    })}
  </div>`;
}

export function DartSlots({ game, compact = false }) {
  const slots = [];
  for (let i = 0; i < game.darts_per_turn; i++) {
    const d = game.turn[i];
    const last = i === game.turn.length - 1;
    slots.push(d
      ? html`<div class=${cls('dart', 'panel', 'fam-' + d.family, last && 'last')} key=${'d' + i + d.code}>
          <span class="n">${i + 1}</span><span class="l">${d.label}</span><span class="p">${d.points || ''}</span>
          ${d.note && !compact ? html`<span class="note">${d.note}</span>` : null}</div>`
      : html`<div class="dart panel empty" key=${'e' + i}><span class="n">${i + 1}</span><span class="l" /><span class="p" /></div>`);
  }
  return compact ? html`<div class="dartrow">${slots}</div>` : slots;
}

export function nextPlayer(game) {
  const n = game.players.length;
  for (let s = 1; s <= n; s++) {
    const j = (game.current + s) % n;
    if (!game.players[j].eliminated) return game.players[j];
  }
  return null;
}

export function Hearts({ n, max }) {
  return html`<span class="hearts">${Array.from({ length: max }, (_, i) => html`<i class=${i < n ? '' : 'off'} />`)}</span>`;
}

export function PlayerCards({ game, showLegs = false }) {
  const many = game.players.length > 5;
  return html`<div class="players">
    ${game.players.map((p, i) => html`<div key=${i} class=${cls('pcard', 'panel', 'edge', i === game.current && 'on',
      p.eliminated && 'out', many && 'compact')} style=${`--c:${p.color}`}>
      <div class="nm"><span>${p.name}</span><span>${showLegs && game.opts.legs > 1 ? `${p.legs} / ${game.opts.legs}` : p.badge || ''}</span></div>
      <div class="sc">${p.score}</div>
      <div class="ft"><span>${p.sub || ''}</span>
        ${p.lives != null ? html`<${Hearts} n=${p.lives} max=${p.max_lives} />`
          : html`<span>${p.last ? `DERNIER ${p.last.total}` : ''}</span>`}</div>
    </div>`)}
  </div>`;
}
