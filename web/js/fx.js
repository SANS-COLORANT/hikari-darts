// Effets à l'écran : fléchette, awards, changement de joueur, fin de partie, particules.
import { html, cls, FAM_LABEL } from './h.js';
import { useEffect, useRef, useState } from 'preact/hooks';
import { onEvents, store } from './net.js';
import { play, hitSound } from './sound.js';

const FAM_COLOR = { S: '#ffd6a0', D: '#ff3e8a', T: '#39e6ff', BULL: '#ffcc3d', MISS: '#5a6496' };
let seq = 0;

function playerColor(i) {
  const g = store.state && store.state.game;
  return (g && g.players[i] && g.players[i].color) || '#39e6ff';
}

// ---------------------------------------------------------------- particules (canvas)
class Particles {
  constructor(canvas) {
    this.c = canvas;
    this.ctx = canvas.getContext('2d');
    this.p = [];
    this.running = false;
  }
  burst(x, y, color, n = 40, speed = 14, size = 6) {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2;
      const v = speed * (0.35 + Math.random());
      this.p.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 3, life: 1, decay: 0.012 + Math.random() * 0.02,
        color, size: size * (0.5 + Math.random()) });
    }
    if (this.p.length > 400) this.p.splice(0, this.p.length - 400);
    if (!this.running) this.loop();
  }
  loop() {
    this.running = true;
    const ctx = this.ctx;
    ctx.clearRect(0, 0, 1920, 1080);
    ctx.globalCompositeOperation = 'lighter';
    for (const q of this.p) {
      q.x += q.vx; q.y += q.vy; q.vy += 0.35; q.vx *= 0.985; q.life -= q.decay;
      ctx.globalAlpha = Math.max(0, q.life);
      ctx.fillStyle = q.color;
      ctx.fillRect(q.x, q.y, q.size, q.size * 2.2);
    }
    this.p = this.p.filter((q) => q.life > 0 && q.y < 1200);
    if (this.p.length) requestAnimationFrame(() => this.loop());
    else { ctx.clearRect(0, 0, 1920, 1080); this.running = false; }
  }
}

function Award({ item }) {
  const text = item.label;
  const words = text.split(' ');
  let k = 0;
  return html`<div class="award" style=${`--c:${item.color}`}>
    <div class="streaks">${[0, 1, 2, 3, 4, 5].map((i) => html`<i style=${`top:${12 + i * 15}%;animation-delay:${i * 0.07}s`} />`)}</div>
    <h1>${words.map((w, wi) => html`<span style="display:inline-block;white-space:nowrap">${[...w].map((ch) =>
      html`<span style=${`animation-delay:${0.15 + (k++) * 0.04}s`}>${ch}</span>`)}</span>${wi < words.length - 1 ? ' ' : ''}`)}</h1>
    ${item.sub && html`<p>${item.sub}</p>`}
  </div>`;
}

export function FxLayer({ low = false }) {
  const [items, setItems] = useState([]);
  const canvas = useRef(null);
  const parts = useRef(null);

  useEffect(() => {
    if (canvas.current) parts.current = new Particles(canvas.current);
    const add = (kind, data, ttl) => {
      const id = ++seq;
      setItems((list) => [...list.filter((x) => !(x.kind === kind && kind !== 'note')), { id, kind, ...data }]);
      setTimeout(() => setItems((list) => list.filter((x) => x.id !== id)), ttl);
    };
    const burst = (x, y, color, n, speed) => { if (!low && parts.current) parts.current.burst(x, y, color, n, speed); };

    return onEvents((events) => {
      const layout = store.state && store.state.game && store.state.game.layout;
      for (const e of events) {
        switch (e.type) {
          case 'hit': {
            if (e.auto) break;
            hitSound(e.hit);
            const fam = e.hit.family;
            const big = e.hit.ring === 'MISS' ? 'MISS' : e.hit.family === 'BULL' ? 'BULL' : String(e.hit.number);
            const small = e.hit.ring === 'MISS' ? '' : e.hit.ring === 'DB' ? 'DOUBLE' : FAM_LABEL[fam];
            add('hit', { fam, big, small, points: e.points, board: layout === 'board' }, 1000);
            if (e.note && e.quality !== 'neutral' || (e.note && layout === 'board')) {
              add('note', { text: e.note, tone: e.quality }, 1400);
            }
            if (fam === 'T' || fam === 'D' || fam === 'BULL') {
              burst(layout === 'board' ? 1300 : 1250, 460, FAM_COLOR[fam], fam === 'BULL' ? 70 : 40, fam === 'BULL' ? 18 : 13);
            }
            break;
          }
          case 'award': {
            const color = e.player != null ? playerColor(e.player) : '#ffcc3d';
            const g = store.state && store.state.game;
            const name = g && e.player != null ? g.players[e.player].name : '';
            setItems((list) => list.filter((x) => x.kind !== 'hit'));
            add('award', { label: e.label, color, sub: name }, 2800);
            play([`award_${e.name}`, 'award']);
            burst(960, 520, color, 90, 20);
            setTimeout(() => burst(500, 600, '#ffffff', 50, 16), 350);
            setTimeout(() => burst(1420, 600, color, 50, 16), 600);
            break;
          }
          case 'bust':
            play('bust');
            break;
          case 'turn_end':
            setTimeout(() => play('turn_end'), 350);
            break;
          case 'next_player': {
            const g = store.state && store.state.game;
            const p = g && g.players[e.player];
            if (!p) break;
            const sub = e.new_leg ? `MANCHE ${e.new_leg}` : e.new_round ? `ROUND ${e.round}` : '';
            add('banner', { name: p.name, color: p.color, sub }, 1300);
            play(e.new_round ? ['round', 'next'] : 'next');
            break;
          }
          case 'game_start':
            add('banner', { name: 'GAME ON', color: '#39e6ff', sub: e.title }, 1300);
            play('game_start');
            break;
          case 'game_over': {
            const names = (e.names || []).join(' & ');
            const color = e.winners && e.winners.length ? playerColor(e.winners[0]) : '#ffcc3d';
            setTimeout(() => {
              add('award', { label: names || 'FIN', color, sub: e.reason === 'checkout' ? 'GAME SHOT' : 'VAINQUEUR' }, 3600);
              play('win');
              burst(960, 500, color, 120, 22);
              setTimeout(() => burst(400, 400, '#ffcc3d', 70, 18), 500);
              setTimeout(() => burst(1500, 400, '#39e6ff', 70, 18), 900);
            }, 900);
            break;
          }
          case 'rejected':
            add('note', { text: 'PATIENCE…', tone: 'neutral' }, 1200);
            play('error');
            break;
          case 'ui':
            play(e.sound === 'ok' ? 'ok' : 'move');
            break;
          case 'sfx':
            play(e.name);
            break;
          case 'roulette_stop':
            play('ok');
            break;
          case 'life_lost':
            add('note', { text: `${store.state.game.players[e.player].name} −1`, tone: 'bad' }, 1400);
            break;
          case 'eliminated':
            add('note', { text: `${store.state.game.players[e.player].name} ÉLIMINÉ`, tone: 'bad' }, 1800);
            break;
          case 'undo':
            add('note', { text: 'ANNULÉ', tone: 'neutral' }, 1000);
            play('move');
            break;
          case 'calib':
            play(e.dup ? 'error' : 'ok');
            break;
          case 'unknown_code':
            add('note', { text: `CODE ${e.code} INCONNU`, tone: 'bad' }, 1600);
            play('error');
            break;
          default:
            break;
        }
      }
    });
  }, [low]);

  return html`<div class="overlay">
    <canvas class="particles" ref=${canvas} width="1920" height="1080" />
    ${items.map((it) => {
      if (it.kind === 'hit') {
        return html`<div key=${it.id} class=${cls('hitpop', 'fam-' + it.fam, it.board && 'board')}>
          ${it.small && html`<small>${it.small}</small>`}<b>${it.big}</b>${it.points ? html`<em>+${it.points}</em>` : null}</div>`;
      }
      if (it.kind === 'note') return html`<div key=${it.id} class=${cls('notepop', it.tone || 'neutral')}>${it.text}</div>`;
      if (it.kind === 'banner') {
        return html`<div key=${it.id} class="banner" style=${`--c:${it.color}`}>${it.sub && html`<small>${it.sub}</small>`}<b>${it.name}</b></div>`;
      }
      if (it.kind === 'award') return html`<${Award} key=${it.id} item=${it} />`;
      return null;
    })}
  </div>`;
}
