// Écran de jeu « cible 3D » (tablette écran unique) : la cible en relief prend tout l'écran, la caméra
// plonge vers chaque fléchette ; scores dans une barre en bas, fléchettes du tour à droite.
// Les grands moments (BUST, GAME SHOT, awards, score du tour) sont lancés par fx.js ; ici : l'intro,
// le changement de joueur et le chemin de finish allumé sur la cible.
import { html, cls } from '../h.js';
import { useEffect, useRef } from 'preact/hooks';
import { store, onEvents } from '../net.js';
import { PREFS, usePrefs } from '../prefs.js';
import { DartSlots, RoundBox } from './common.js';

function playerColor(game, i) {
  const p = game && game.players[i];
  return p ? p.color : '#39e6ff';
}

/** Partie qui commence : personne n'a encore lancé. */
function fresh(g) {
  return g && g.round <= 1 && g.current === 0 && !(g.turn || []).length && g.players.every((p) => !p.darts);
}

export function Game3D({ game }) {
  const prefs = usePrefs();
  const cv = useRef(null);
  const board = useRef(null);

  useEffect(() => {
    let alive = true;
    import('../board3d.js').then(({ Board3D }) => {
      if (!alive || !cv.current) return;
      const b = new Board3D(cv.current, { theme: PREFS.theme3d, quality: PREFS.qualite3d });
      board.current = b;
      window.__hikari3d = b;
      const g = store.state && store.state.game;
      if (g) {
        b.playerColor = null;
        b.leds.base.set(playerColor(g, g.current));
        b.accent.material.color.set(playerColor(g, g.current));
        (g.turn || []).forEach((h) => b.hit(h, playerColor(g, g.current), { animate: false }));
        if (fresh(g)) b.intro([g.title, g.subtitle].filter(Boolean).join(' '));
        if (g.layout === 'x01' && g.panel) b.setTargets(g.panel.checkout, playerColor(g, g.current));
      }
      b.start();
    }).catch((err) => { console.error(err); window.__hikari3d = null; });
    const off = onEvents((events) => {
      const b = board.current;
      if (!b) return;
      const g = store.state && store.state.game;
      for (const e of events) {
        if (e.type === 'hit' && !e.auto) b.hit(e.hit, playerColor(g, e.player != null ? e.player : g && g.current));
        else if (e.type === 'next_player') b.playerChange(playerColor(g, e.player));
        else if (e.type === 'game_start') {
          b.clearDarts();
          if (g) b.intro([g.title, g.subtitle].filter(Boolean).join(' '));
        } else if (e.type === 'undo') b.removeLastDart();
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

  useEffect(() => {
    const b = board.current;
    if (!b) return;
    b.qualityPref = prefs.qualite3d;
    const q = prefs.qualite3d === 'eco' ? 'eco' : 'haute';
    if (b.quality !== q) b.setQuality(q);
  }, [prefs.qualite3d]);

  // chemin de finish conseillé : les cases à viser battent doucement sur la cible
  const panel = game.panel || {};
  const path = game.layout === 'x01' && game.phase === 'throw' ? (panel.checkout || []) : [];
  const cur = game.players[game.current];
  useEffect(() => {
    if (board.current) board.current.setTargets(path, cur.color);
  }, [path.join(','), cur.color]);

  const many = game.players.length > 4;
  const sub = game.round > 1 && game.max_rounds && game.round >= game.max_rounds ? 'DERNIER ROUND' : `ROUND ${game.round}`;
  return html`<div class="g3d">
    <canvas class="g3d-cv" ref=${cv} width="1600" height="900" />
    <div class="g3d-top">
      <span class="logo">HIKARI</span><b>${game.title}</b>${game.subtitle && html`<small>${game.subtitle}</small>`}
      <span class="grow" /><${RoundBox} round=${game.round} max=${game.max_rounds} />
    </div>
    <div class="g3d-side">
      <${DartSlots} game=${game} />
      <div class="dart panel total"><span class="n">Σ</span><span class="l">CE TOUR</span><span class="p">${game.turn_total}</span></div>
      ${path.length ? html`<div class="g3d-finish">
        <small>FINISH</small>${path.map((c) => html`<i>${c}</i>`)}</div>` : null}
    </div>
    <div class=${cls('g3d-bar', many && 'many')}>
      ${game.players.map((p) => html`<div key=${p.idx} class=${cls('g3d-pl', p.idx === game.current && 'cur', p.eliminated && 'out')}
          style=${`--c:${p.color}`}>
        <span class="line" /><span class="name">${p.name}</span><b class="score">${p.score}</b>
      </div>`)}
    </div>
    <div class="g3d-who" key=${`${game.current}-${game.round}`} style=${`--c:${cur.color}`}><span>À TOI</span><b>${cur.name}</b></div>
    ${game.players.length > 1 || game.round > 1 ? html`<div class="g3d-card" key=${`card-${game.current}-${game.round}`} style=${`--c:${cur.color}`}>
      <i class="bar" /><small>${sub}</small><b>${cur.name}</b>
    </div>` : null}
  </div>`;
}
