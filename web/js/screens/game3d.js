// Écran de jeu « cible 3D » (tablette écran unique) : la cible en relief prend tout l'écran, la caméra
// plonge vers chaque fléchette ; scores dans une barre en bas, fléchettes du tour à droite.
import { html, cls } from '../h.js';
import { useEffect, useRef } from 'preact/hooks';
import { store, onEvents } from '../net.js';
import { PREFS, usePrefs } from '../prefs.js';
import { DartSlots, RoundBox } from './common.js';

function playerColor(game, i) {
  const p = game && game.players[i];
  return p ? p.color : '#39e6ff';
}

export function Game3D({ game }) {
  const prefs = usePrefs();
  const cv = useRef(null);
  const board = useRef(null);

  useEffect(() => {
    let alive = true;
    import('../board3d.js').then(({ Board3D }) => {
      if (!alive || !cv.current) return;
      const b = new Board3D(cv.current, { theme: PREFS.theme3d });
      board.current = b;
      window.__hikari3d = b;
      const g = store.state && store.state.game;
      if (g) (g.turn || []).forEach((h) => h.ring !== 'MISS' && b.hit(h, playerColor(g, g.current), { animate: false }));
      b.start();
    }).catch(() => { window.__hikari3d = null; });
    const off = onEvents((events) => {
      const b = board.current;
      if (!b) return;
      const g = store.state && store.state.game;
      for (const e of events) {
        if (e.type === 'hit' && !e.auto) b.hit(e.hit, playerColor(g, e.player != null ? e.player : g && g.current));
        else if (e.type === 'next_player' || e.type === 'game_start') b.clearDarts();
        else if (e.type === 'undo') b.removeLastDart();
      }
    });
    return () => {
      alive = false;
      off();
      if (board.current) board.current.dispose();
      board.current = null;
      window.__hikari3d = null;
    };
  }, []);

  useEffect(() => {
    if (board.current && board.current.themeName !== prefs.theme3d) board.current.setTheme(prefs.theme3d);
  }, [prefs.theme3d]);

  const cur = game.players[game.current];
  const panel = game.panel || {};
  const many = game.players.length > 4;
  return html`<div class="g3d">
    <canvas class="g3d-cv" ref=${cv} width="1600" height="900" />
    <div class="g3d-top">
      <span class="logo">HIKARI</span><b>${game.title}</b>${game.subtitle && html`<small>${game.subtitle}</small>`}
      <span class="grow" /><${RoundBox} round=${game.round} max=${game.max_rounds} />
    </div>
    <div class="g3d-side">
      <${DartSlots} game=${game} />
      <div class="dart panel total"><span class="n">Σ</span><span class="l">CE TOUR</span><span class="p">${game.turn_total}</span></div>
      ${game.layout === 'x01' && panel.checkout && panel.checkout.length ? html`<div class="g3d-finish">
        <small>FINISH</small>${panel.checkout.map((c) => html`<i>${c}</i>`)}</div>` : null}
    </div>
    <div class=${cls('g3d-bar', many && 'many')}>
      ${game.players.map((p) => html`<div key=${p.idx} class=${cls('g3d-pl', p.idx === game.current && 'cur', p.eliminated && 'out')}
          style=${`--c:${p.color}`}>
        <span class="line" /><span class="name">${p.name}</span><b class="score">${p.score}</b>
      </div>`)}
    </div>
    <div class="g3d-who" style=${`--c:${cur.color}`}><span>À TOI</span><b>${cur.name}</b></div>
  </div>`;
}
