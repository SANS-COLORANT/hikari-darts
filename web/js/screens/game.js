import { html, cls } from '../h.js';
import { useRef } from 'preact/hooks';
import { action, hit, store } from '../net.js';
import { Board, zoneToSegment } from '../board.js';
import { TopBar, RoundBox, DartSlots, PlayerCards, Rows, nextPlayer, Hearts } from './common.js';
import { usePrefs, display, hasWebGL } from '../prefs.js';
import { Game3D } from './game3d.js';

function canClickBoard() {
  return !!(store.info && store.info.hw && store.info.hw.sim);
}

function MiniBoard({ game, big = false }) {
  const st = store.state;
  const live = big || (st.settings_public && st.settings_public.led_preview);
  const marks = game.turn.map((d, i) => ({ code: d.code, fresh: i === game.turn.length - 1 }));
  const onZone = canClickBoard() ? (z) => hit(zoneToSegment(z)) : null;
  return html`<${Board} live=${live} marks=${marks} onZone=${onZone} />`;
}

function Who({ game, extra = null }) {
  const p = game.players[game.current];
  return html`<div class="who">
    <span class="bar" />
    <span class="name">${p.name}</span>
    ${p.badge && html`<span class="badge">${p.badge}</span>`}
    ${p.sub && html`<span class="stat">${p.sub}</span>`}
    ${extra}
  </div>`;
}

function useScorePop(game) {
  const ref = useRef({ key: null, score: null });
  const p = game.players[game.current];
  const key = `${game.current}`;
  let pop = false;
  if (ref.current.key === key && ref.current.score !== p.score) pop = true;
  ref.current = { key, score: p.score };
  return pop;
}

function BigScore({ value, small = false, pop = false }) {
  const v = String(value);
  return html`<div key=${pop ? 'p' + v : 's'} class=${cls('bigscore', (v.length >= 4 || small) && 'mid', pop && 'pop')}>${v}</div>`;
}

// ------------------------------------------------------------------ 01
function X01({ game }) {
  const p = game.players[game.current];
  const pop = useScorePop(game);
  const panel = game.panel || {};
  return html`<div class="game">
    <div class="cur">
      <${Who} game=${game} />
      <${BigScore} value=${p.score} pop=${pop} />
      ${panel.checkout && panel.checkout.length ? html`<div class="finish"><span class="label">FINISH</span>
        ${panel.checkout.map((c) => html`<span class="fchip">${c}</span>`)}</div>` : null}
      ${!panel.opened && html`<div class="notopen">${game.opts.in === 'double' ? 'DOUBLE' : 'DOUBLE OU TRIPLE'} POUR OUVRIR</div>`}
    </div>
    <div class="side">
      <${DartSlots} game=${game} />
      <div class="total panel"><span class="label">CE TOUR</span><b>${game.turn_total}</b></div>
      <div class="miniboard"><${MiniBoard} game=${game} /></div>
    </div>
    <${PlayerCards} game=${game} showLegs=${true} />
  </div>`;
}

// ------------------------------------------------------------------ Cricket
function Marks({ n, color, fresh }) {
  const lines = [];
  if (n >= 1) lines.push(html`<line class=${cls('m', fresh >= 1 && 'new')} x1="10" y1="64" x2="64" y2="10" />`);
  if (n >= 2) lines.push(html`<line class=${cls('m', fresh >= 2 && 'new')} x1="10" y1="10" x2="64" y2="64" />`);
  if (n >= 3) lines.push(html`<circle class=${cls('m', fresh >= 3 && 'new')} cx="37" cy="37" r="35" />`);
  return html`<svg viewBox="0 0 74 74" style=${`--c:${color}`}>${lines}</svg>`;
}

function Cricket({ game }) {
  const rows = game.panel.rows || [];
  const players = game.players;
  const prev = useRef({});
  const two = players.length === 2;
  const cols = two ? '1fr 200px 1fr' : `200px repeat(${players.length}, 1fr)`;
  const cells = [];
  const head = (p, i) => html`<div class=${cls('chead', 'panel', i === game.current && 'on')} style=${`--c:${p.color}`}>
    <div class="nm">${p.name}</div><div class="sc">${p.score}</div></div>`;
  if (two) cells.push(head(players[0], 0), html`<div />`, head(players[1], 1));
  else { cells.push(html`<div />`); players.forEach((p, i) => cells.push(head(p, i))); }
  const nowMarks = {};
  rows.forEach((r) => {
    const markCell = (i) => {
      const key = `${r.number}-${i}`;
      const n = r.marks[i];
      const before = prev.current[key] ?? n;
      nowMarks[key] = n;
      const fresh = n > before ? before + 1 : 0;
      return html`<div class=${cls('cmark', i === game.current && 'on')} key=${key}>
        <${Marks} n=${n} color=${players[i].color} fresh=${fresh ? (fresh <= 1 ? 1 : fresh) : 0} /></div>`;
    };
    const num = html`<div class=${cls('cnum', r.closed_all && 'closed')}>${r.label}</div>`;
    if (two) cells.push(markCell(0), num, markCell(1));
    else { cells.push(num); players.forEach((_, i) => cells.push(markCell(i))); }
  });
  prev.current = nowMarks;
  const p = players[game.current];
  return html`<div class="game">
    <div class="cricket">
      <div class="ctable" style=${`grid-template-columns:${cols}`}>${cells}</div>
    </div>
    <div class="side">
      <${DartSlots} game=${game} />
      <div class="total panel"><span class="label">MARQUES CE TOUR</span><b>${game.panel.turn_marks}</b></div>
      <div class="total panel" style="padding:16px 30px"><span class="label">${p.name}</span><span class="label" style="color:var(--text)">${p.sub}</span></div>
      <div class="miniboard" style="height:250px"><${MiniBoard} game=${game} /></div>
    </div>
  </div>`;
}

// ------------------------------------------------------------------ jeux à score (Count-Up, Half-It, Shanghai…)
function TargetPanel({ game }) {
  const panel = game.panel || {};
  const parts = [];
  if (panel.sequence) {
    parts.push(html`<div class="seq">${panel.sequence.map((t, i) => html`<span class=${cls(i === panel.step && 'now', i < panel.step && 'done')}>${t}</span>`)}</div>`);
  }
  if (panel.parts) {
    parts.push(html`<div class="seq">${['S', 'D', 'T'].map((k) => html`<span class=${panel.parts[k] ? 'now' : ''}>${{ S: 'SIMPLE', D: 'DOUBLE', T: 'TRIPLE' }[k]}</span>`)}</div>`);
  }
  if (panel.checkout && panel.checkout.length) {
    parts.push(html`<div class="finish" style="margin-top:6px"><span class="label">CHEMIN</span>${panel.checkout.map((c) => html`<span class="fchip" style="font-size:40px">${c}</span>`)}</div>`);
  }
  if (panel.total) {
    parts.push(html`<div class="progress" style="margin:8px 0 0"><i style=${`width:${(100 * panel.progress) / panel.total}%`} /></div>`);
  }
  if (!panel.target && !panel.hint && !parts.length) return null;
  if (!panel.target && panel.remaining == null && !parts.length) {
    return html`<div class="target panel"><span class="hint" style="font-size:40px">${panel.hint}</span></div>`;
  }
  return html`<div class="target panel" style="flex-direction:column;align-items:stretch">
    <div style="display:flex;align-items:baseline;justify-content:space-between;gap:20px">
      ${panel.target ? html`<span><span class="label">CIBLE</span><br /><b>${panel.target}</b></span>` : html`<span />`}
      ${panel.remaining != null ? html`<span style="text-align:right"><span class="label">RESTE</span><br /><b style="color:var(--text)">${panel.remaining}</b></span>` : null}
      ${panel.hint && html`<span class="hint">${panel.hint}</span>`}
    </div>
    ${parts}
  </div>`;
}

function ScoreGame({ game }) {
  const p = game.players[game.current];
  const pop = useScorePop(game);
  return html`<div class="game">
    <div class="cur">
      <${Who} game=${game} extra=${p.lives != null ? html`<${Hearts} n=${p.lives} max=${p.max_lives} />` : null} />
      <${BigScore} value=${p.score} pop=${pop} small=${true} />
      <div style="width:900px;margin-top:10px"><${TargetPanel} game=${game} /></div>
    </div>
    <div class="side">
      <${DartSlots} game=${game} />
      <div class="total panel"><span class="label">CE TOUR</span><b>${game.turn_total}</b></div>
      <div class="miniboard" style="height:250px"><${MiniBoard} game=${game} /></div>
    </div>
    <${PlayerCards} game=${game} />
  </div>`;
}

// ------------------------------------------------------------------ jeux lumière : la cible au centre
function BoardGame({ game }) {
  const p = game.players[game.current];
  const pop = useScorePop(game);
  const order = game.ranking || game.players.map((_, i) => i);
  return html`<div class="game">
    <div class="boardzone"><${MiniBoard} game=${game} big=${true} /></div>
    <div class="boardside">
      <${Who} game=${game} />
      <${BigScore} value=${p.score} pop=${pop} />
      <${TargetPanel} game=${game} />
      <${DartSlots} game=${game} compact=${true} />
      <div class="ranklist">
        ${order.slice(0, 6).map((i, k) => {
          const q = game.players[i];
          return html`<div key=${i} class=${cls('rk', 'panel', i === game.current && 'on')} style=${`--c:${q.color}`}>
            <span class="i">${k + 1}</span><span>${q.name}</span><b>${q.score}</b></div>`;
        })}
      </div>
    </div>
  </div>`;
}

// ------------------------------------------------------------------ superpositions de partie
function TurnOver({ game, auto }) {
  if (game.phase !== 'turn_over') return null;
  const nxt = nextPlayer(game);
  const bust = game.message === 'BUST';
  return html`<div class=${cls('turnover', 'panel', bust && 'bust')} style=${`--c:${nxt ? nxt.color : '#39e6ff'}`}
      onClick=${() => action('next')}>
    <div>
      <h2>${bust ? 'BUST' : game.message === 'HALF-IT' ? 'HALF-IT' : 'RETIREZ VOS FLÉCHETTES'}</h2>
      <p>${nxt && html`Joueur suivant : <b>${nxt.name}</b> · `}${auto ? 'changement automatique' : store.view === 'remote' ? 'touchez ici pour continuer' : 'appuyez sur OK'}</p>
    </div>
    <div class="tt"><span class="label">CE TOUR</span><b>${game.turn_total}</b></div>
    ${auto ? html`<div class="bar"><i key=${game.current + '-' + game.round} style=${`animation-duration:${auto}s`} /></div>` : null}
  </div>`;
}

function Pause({ st }) {
  if (!st.paused) return null;
  const rows = st.pause.rows.map((l) => ({ label: l }));
  return html`<div class="pause"><div class="box">
    <h2>PAUSE</h2>
    <${Rows} rows=${rows} cursor=${st.pause.row} />
  </div></div>`;
}

export function Game() {
  const st = store.state;
  const game = st.game;
  if (!game) return null;
  const prefs = usePrefs();
  const color = game.players[game.current].color;
  // tablette écran unique : la cible 3D (jeux à points ; le cricket et les jeux sur la cible gardent leur tableau)
  if (display.solo && prefs.cible === '3d' && hasWebGL() && (game.layout === 'x01' || game.layout === 'score')) {
    return html`<div style=${`--pc:${color}`} class="gamewrap g3dwrap">
      <${Game3D} game=${game} />
      ${game.phase !== 'over' && html`<${TurnOver} game=${game} auto=${st.auto_next} />`}
      <${Pause} st=${st} />
    </div>`;
  }
  const View = { x01: X01, cricket: Cricket, board: BoardGame }[game.layout] || ScoreGame;
  return html`<div style=${`--pc:${color}`} class="gamewrap">
    <div class="rail" />
    <${TopBar} title=${game.title} sub=${game.subtitle} right=${html`<${RoundBox} round=${game.round} max=${game.max_rounds} />`} />
    <${View} game=${game} />
    ${game.phase !== 'over' && html`<${TurnOver} game=${game} auto=${st.auto_next} />`}
    <${Pause} st=${st} />
  </div>`;
}
