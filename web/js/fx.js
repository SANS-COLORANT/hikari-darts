// Effets à l'écran : fléchette, awards, changement de joueur, fin de partie, particules.
import { html, cls, FAM_LABEL } from './h.js';
import { useEffect, useRef, useState } from 'preact/hooks';
import { onEvents, store } from './net.js';
import { play, hitSound } from './sound.js';
import { HitFx, HIT_DUR, register } from './hitfx.js';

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

// ---------------------------------------------------------------- animations vidéo (faites dans Blender)
// Fichiers web/videos ou data/videos nommés d'après le moment : award_hat_trick.mp4, award.mp4 (tous les
// awards, nom écrit par-dessus), game_start.mp4, winner.mp4, next_player.mp4. Sans vidéo : animations CSS.
function videoFor(...keys) {
  const v = store.info && store.info.videos;
  if (!v) return null;
  for (const k of keys) if (v[k]) return { key: k, url: v[k] };
  return null;
}

function videoMode(low, kind) {
  const st = store.state;
  const m = (st && st.settings_public && st.settings_public.videos) || 'auto';
  if (m === 'off') return null;
  // Les awards, le début de partie et le vainqueur sont des scènes 3D plein écran (décor complet) ;
  // le changement de joueur est sur fond noir et se superpose au jeu (le noir devient transparent).
  if (m === 'auto') {
    if (kind !== 'next') return 'full';
    return store.view === 'borne' && low ? 'full' : 'over';
  }
  return m;
}

function VideoFx({ cur, onDone, skippable = false }) {
  const ref = useRef(null);
  const sounded = useRef(0);
  // le son part à la première image affichée (le décodeur du Pi met un instant à démarrer)
  const onPlaying = () => {
    if (cur && cur.sound && sounded.current !== cur.id) {
      sounded.current = cur.id;
      play(cur.sound);
    }
  };
  useEffect(() => {
    const v = ref.current;
    if (!v || !cur) return undefined;
    v.muted = true;
    const p = v.play();
    if (p && p.catch) p.catch(() => onDone(cur.id, true));
    const guard = setTimeout(() => onDone(cur.id), cur.max || 8000);
    return () => clearTimeout(guard);
  }, [cur && cur.id]);
  if (!cur) return null;
  const generic = cur.kind === 'award' && cur.big;      // vidéo d'award générique : le nom de l'award est écrit dessus
  // superposée : un voile assombrit le jeu dessous pour que l'animation reste lisible
  // tablette : toucher l'animation la termine (seulement les plein écran : la superposée est courte)
  const skip = skippable && cur.mode === 'full';
  return html`${cur.mode === 'over' && html`<div key=${'v' + cur.id} class=${cls('vfx-veil', 'vk-' + cur.kind)} />`}
  <div key=${cur.id} class=${cls('vfx', cur.mode, 'vk-' + cur.kind, generic && 'gen', skip && 'skip')}
    style=${`--c:${cur.color || '#39e6ff'}`} onPointerDown=${skip ? (e) => { e.stopPropagation(); onDone(cur.id); } : null}>
    <video ref=${ref} src=${cur.url} muted playsinline disablepictureinpicture preload="auto"
      onPlaying=${onPlaying} onEnded=${() => onDone(cur.id)} onError=${() => onDone(cur.id, true)} />
    ${(cur.big || cur.small) && html`<div class="vfx-text">${cur.big && html`<b>${cur.big}</b>`}${cur.small && html`<small>${cur.small}</small>`}</div>`}
    ${skip && html`<div class="vfx-skip">Toucher pour passer</div>`}
  </div>`;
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

export function FxLayer({ low = false, onVideo = null, skippable = false }) {
  const [items, setItems] = useState([]);
  const [video, setVideo] = useState(null);
  const videoRef = useRef(null);
  const canvas = useRef(null);
  const parts = useRef(null);
  const hitCanvas = useRef(null);
  const hitfx = useRef(null);
  const overlay = useRef(null);

  // fin (ou échec) d'une vidéo : en cas d'échec avant lecture, on rejoue l'animation CSS prévue
  const videoDone = (id, failed) => {
    const cur = videoRef.current;
    if (!cur || cur.id !== id) return;
    videoRef.current = null;
    setVideo(null);
    if (onVideo) onVideo(null);
    if (failed && cur.sound) play(cur.sound);
    if (failed && cur.fallback) cur.fallback();
  };

  useEffect(() => {
    if (canvas.current) parts.current = new Particles(canvas.current);
    hitfx.current = !low && hitCanvas.current ? new HitFx(hitCanvas.current) : null;
    const unreg = hitfx.current ? register(hitfx.current) : null;
    // l'écran de jeu tremble sous les gros coups (le texte de l'effet, lui, reste stable)
    const shakeTarget = () => {
      const st = overlay.current && overlay.current.closest('.stage');
      return st ? st.querySelector('.gamewrap') : null;
    };
    const add = (kind, data, ttl) => {
      const id = ++seq;
      setItems((list) => [...list.filter((x) => !(x.kind === kind && kind !== 'note')), { id, kind, ...data }]);
      setTimeout(() => setItems((list) => list.filter((x) => x.id !== id)), ttl);
    };
    const burst = (x, y, color, n, speed) => { if (!low && parts.current) parts.current.burst(x, y, color, n, speed); };
    // lance une vidéo si elle existe ; une vidéo plus importante en cours n'est pas interrompue
    const showVideo = (keys, req) => {
      const mode = videoMode(low, req.kind);
      const found = mode && videoFor(...keys);
      if (!found) return null;
      const cur = videoRef.current;
      if (cur && (cur.prio || 0) > (req.prio || 0)) return 'busy';
      const v = { id: ++seq, mode, url: found.url, key: found.key, ...req };
      videoRef.current = v;
      setVideo(v);
      if (onVideo) onVideo(v);
      setItems((list) => list.filter((x) => x.kind !== 'hit' && x.kind !== 'banner' && x.kind !== 'veil'));
      if (hitfx.current) hitfx.current.clear();
      return found.key;
    };

    const off = onEvents((events) => {
      const layout = store.state && store.state.game && store.state.game.layout;
      for (const e of events) {
        switch (e.type) {
          case 'hit': {
            if (e.auto) break;
            hitSound(e.hit);
            const h = e.hit;
            const fam = h.family;
            const miss = h.ring === 'MISS';
            // effet : S, D, T, T20, BULL (simple bull), DBULL (double bull), MISS
            const kind = miss ? 'MISS' : h.code === 'T20' ? 'T20' : h.ring === 'DB' ? 'DBULL' : fam === 'BULL' ? 'BULL' : fam;
            const center = kind === 'T20' || kind === 'BULL' || kind === 'DBULL';
            const big = miss ? 'MISS' : kind === 'T20' ? 'T20' : fam === 'BULL' ? 'BULL' : String(h.number);
            const small = { T20: 'TRIPLE 20', BULL: 'SIMPLE BULL', DBULL: 'DOUBLE BULL', MISS: '' }[kind] ?? FAM_LABEL[fam];
            const board = layout === 'board';
            const ms = HIT_DUR[kind] * 1000;
            add('hit', { fam, fx: kind, big, small, points: e.points, board, center }, ms + 80);
            if (!low && (center || miss)) add('veil', { fx: kind }, ms);
            if (hitfx.current) {
              const [x, y] = center ? [960, 470] : board ? [1230, 560] : [1110, 470];
              hitfx.current.play(kind, x, y, shakeTarget());
            }
            if (e.note && e.quality !== 'neutral' || (e.note && layout === 'board')) {
              add('note', { text: e.note, tone: e.quality }, 1400);
            }
            break;
          }
          case 'award': {
            const color = e.player != null ? playerColor(e.player) : '#ffcc3d';
            const g = store.state && store.state.game;
            const name = g && e.player != null ? g.players[e.player].name : '';
            const cssAward = () => {
              setItems((list) => list.filter((x) => x.kind !== 'hit'));
              add('award', { label: e.label, color, sub: name }, 2800);
              burst(960, 520, color, 90, 20);
              setTimeout(() => burst(500, 600, '#ffffff', 50, 16), 350);
              setTimeout(() => burst(1420, 600, color, 50, 16), 600);
            };
            const snd = [`award_${e.name}`, 'award'];
            // vidéo propre à l'award (nom déjà dans l'image) ou vidéo générique avec le nom écrit dessus
            const own = videoFor(`award_${e.name}`);
            const key = showVideo([`award_${e.name}`, 'award'],
              { kind: 'award', prio: 2, color, big: own ? null : e.label, small: name, fallback: cssAward, max: 7000, sound: snd });
            if (!key) { play(snd); cssAward(); }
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
            const banner = () => add('banner', { name: p.name, color: p.color, sub }, 1300);
            const snd = e.new_round ? ['round', 'next'] : 'next';
            const key = showVideo(['next_player'],
              { kind: 'next', prio: 1, color: p.color, big: p.name, small: sub, fallback: banner, max: 4000, sound: snd });
            if (!key) { play(snd); banner(); }
            break;
          }
          case 'game_start': {
            const banner = () => add('banner', { name: 'GAME ON', color: '#39e6ff', sub: e.title }, 1300);
            if (!showVideo(['game_start'], { kind: 'start', prio: 2, small: e.title, fallback: banner, max: 6000, sound: 'game_start' })) {
              play('game_start');
              banner();
            }
            break;
          }
          case 'game_over': {
            const names = (e.names || []).join(' & ');
            const color = e.winners && e.winners.length ? playerColor(e.winners[0]) : '#ffcc3d';
            const sub = e.reason === 'checkout' ? 'GAME SHOT' : 'VAINQUEUR';
            const cssWin = () => {
              add('award', { label: names || 'FIN', color, sub }, 3600);
              burst(960, 500, color, 120, 22);
              setTimeout(() => burst(400, 400, '#ffcc3d', 70, 18), 500);
              setTimeout(() => burst(1500, 400, '#39e6ff', 70, 18), 900);
            };
            setTimeout(() => {
              if (!showVideo(['winner'], { kind: 'winner', prio: 3, color, big: names || 'FIN', small: sub,
                fallback: cssWin, max: 9000, sound: 'win' })) {
                play('win');
                cssWin();
              }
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
    return () => { off(); if (unreg) unreg(); };
  }, [low]);

  return html`<${VideoFx} cur=${video} onDone=${videoDone} skippable=${skippable} /><div class="overlay" ref=${overlay}>
    ${items.filter((it) => it.kind === 'veil').map((it) => html`<div key=${it.id} class=${cls('hitveil', 'v-' + it.fx)} />`)}
    ${!low && html`<canvas class="hitfx" ref=${hitCanvas} width="1920" height="1080" />`}
    <canvas class="particles" ref=${canvas} width="1920" height="1080" />
    ${items.map((it) => {
      if (it.kind === 'hit') {
        return html`<div key=${it.id} class=${cls('hitpop', 'fam-' + it.fam, 'k-' + it.fx, it.board && 'board', it.center && 'center')}>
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
