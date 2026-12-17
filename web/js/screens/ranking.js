import { html, cls } from '../h.js';
import { useEffect, useState } from 'preact/hooks';
import { action, store } from '../net.js';
import { TopBar, Hints } from './common.js';

const MEDALS = ['#ffcc3d', '#cfd8ff', '#ff9d5c'];
const HINTS = [['◀ ▶', 'Tableau'], ['▲ ▼', 'Période'], ['RETOUR', 'Menu']];

function Detail({ d }) {
  return html`<div class="rkdet">${d.map(([k, v]) => html`<span><i>${k}</i> ${v}</span>`)}</div>`;
}

function Step({ r, place }) {
  if (!r) return html`<div class=${cls('pod', 'p' + place, 'empty')}><div class="pod-n">${place}</div><div class="pod-base" /></div>`;
  return html`<div class=${cls('pod', 'p' + place)} style=${`--c:${r.color};--m:${MEDALS[place - 1]}`}>
    <div class="pod-name">${r.name}</div>
    <div class="pod-val"><b>${r.value}</b><small>${r.unit}</small></div>
    <${Detail} d=${r.detail} />
    <div class="pod-base"><div class="pod-n">${place}</div></div>
  </div>`;
}

/** Classement des joueurs enregistrés : podium des 3 premiers, puis la suite. */
export function Ranking() {
  const st = store.state;
  const info = store.info || {};
  const boards = info.ranking || [];
  const periods = info.periods || [];
  const rk = st.ranking || { rows: [], board: 0, period: 0 };
  const b = boards[rk.board] || {};
  const rows = rk.rows || [];
  const key = `${rk.board}-${rk.period}`;
  return html`<div>
    <${TopBar} title="Classement" sub=${b.subtitle} />
    <div class="rank">
      <div class="rktabs">
        ${boards.map((x, i) => html`<button class=${cls('rktab', i === rk.board && 'on')}
          onClick=${() => action('noop', { board: i })}>${x.title}</button>`)}
        <span class="grow" />
        <div class="rkper">${periods.map((p, i) => html`<button class=${cls(i === rk.period && 'on')}
          onClick=${() => action('noop', { period: i })}>${p}</button>`)}</div>
      </div>
      ${rows.length === 0 ? html`<div class="rkempty panel">
          <h2>Pas encore de classement ${rk.period ? 'sur cette période' : ''}</h2>
          <p>Seuls les joueurs qui ont un profil sont classés. Créez-le dans <b>Système › Joueurs</b>, ou avec
            « Nommer » en préparant la partie, puis jouez : chaque partie est enregistrée sur la borne.</p>
        </div>`
      : html`<div class="rkbody" key=${key}>
        <div class="podium">
          <${Step} r=${rows[1]} place=${2} />
          <${Step} r=${rows[0]} place=${1} />
          <${Step} r=${rows[2]} place=${3} />
        </div>
        <div class="rkside">
          <div class="rkcount">${rk.players} joueur${rk.players > 1 ? 's' : ''} classé${rk.players > 1 ? 's' : ''}
            · ${rk.games} partie${rk.games > 1 ? 's' : ''}</div>
          ${rows.slice(3).map((r) => html`<div class="rkrow panel" style=${`--c:${r.color}`}>
            <span class="i">${r.rank}</span>
            <span class="n">${r.name}<${Detail} d=${r.detail} /></span>
            <b>${r.value}<small>${r.unit}</small></b>
          </div>`)}
          ${rows.length <= 3 && html`<div class="rkhint">Les places suivantes apparaîtront ici.</div>`}
        </div>
      </div>`}
    </div>
    <${Hints} items=${HINTS} />
  </div>`;
}

/** Écran d'attente : les podiums défilent, comme les meilleurs scores d'une borne d'arcade. */
export function HallOfFame() {
  const hall = (store.state && store.state.hall) || [];
  const [i, setI] = useState(0);
  useEffect(() => {
    if (hall.length < 2) return undefined;
    const t = setInterval(() => setI((x) => x + 1), 6000);
    return () => clearInterval(t);
  }, [hall.length]);
  if (!hall.length) return null;
  const h = hall[i % hall.length];
  return html`<div class="hall panel" key=${h.id}>
    <small>Classement</small>
    <h3>${h.title}</h3>
    <p>${h.subtitle}</p>
    ${h.rows.map((r, k) => html`<div class="hrow" style=${`--c:${r.color};--m:${MEDALS[k]}`}>
      <span class="i">${k + 1}</span><span class="n">${r.name}</span><b>${r.value}<small>${r.unit}</small></b>
    </div>`)}
  </div>`;
}
