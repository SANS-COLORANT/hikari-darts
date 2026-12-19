// Effets à l'écran : fléchette, awards, changement de joueur, fin de partie, particules.
import { html, cls, FAM_LABEL } from './h.js';
import { use3d } from './prefs.js';
import { useEffect, useRef, useState } from 'preact/hooks';
import { onEvents, store } from './net.js';
import { play, hitSound, say, hitVoice } from './sound.js';
import { HitFx, HIT_DUR, register, later } from './hitfx.js';
import { Fx3D } from './fx3d.js';

// touches qui ont leur effet 3D (vidéo Blender par-dessus le jeu) : genre d'effet -> clé de fx3d.js
const FX3D_FOR = { BULL: 'BULL' };

let seq = 0;

// séries suivies d'un tour à l'autre : tours à 60 et plus par joueur (ON FIRE), triples et bulls du tour
const streak = new Map();
const turnCount = { T: 0, BULL: 0 };

// total du tour -> palier d'effet : 0 rien, 1 petit, 2 moyen, 3 beau tour (60+), 4 gros tour (100+)
function scoreTier(total) {
  if (total <= 0) return 0;
  if (total < 40) return 1;
  if (total < 60) return 2;
  if (total < 100) return 3;
  return 4;
}
const TIER_SOUND = ['score_none', 'score_low', 'score_mid', 'score_high', 'score_high'];
const TIER_LABEL = ['', 'CE TOUR', 'CE TOUR', 'BELLE VOLÉE', 'GROS TOUR'];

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

// image d'attente transparente : sinon Android affiche une icône de vidéo avant la première image
const NO_POSTER = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';

function VideoFx({ cur, onDone, skippable = false }) {
  const ref = useRef(null);
  const sounded = useRef(0);
  // le son part à la première image affichée (le décodeur du Pi met un instant à démarrer)
  const onPlaying = () => {
    if (ref.current) ref.current.classList.add('on');          // la vidéo n'apparaît qu'à sa première image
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
    const guard = later(cur.max || 8000, () => onDone(cur.id));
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
    <video ref=${ref} src=${cur.url} poster=${NO_POSTER} muted playsinline disablepictureinpicture preload="auto"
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
  const fx3dCanvas = useRef(null);
  const fx3d = useRef(null);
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
    fx3d.current = !low && fx3dCanvas.current ? new Fx3D(fx3dCanvas.current) : null;
    if (fx3d.current) {
      fx3d.current.load();
      // film image par image (tools/videos) : la vidéo 3D avance avec l'horloge des effets
      if (window.__hikariFx) {
        window.__hikariFx.after = async () => {
          if (fx3d.current) await fx3d.current.stepManual();
          if (window.__hikari3d) window.__hikari3d.frame();          // cible 3D : une image par pas
        };
      }
    }
    const unreg = hitfx.current ? register(hitfx.current) : null;
    // l'écran de jeu tremble sous les gros coups (le texte de l'effet, lui, reste stable)
    const shakeTarget = () => {
      const st = overlay.current && overlay.current.closest('.stage');
      return st ? st.querySelector('.gamewrap') : null;
    };
    const add = (kind, data, ttl) => {
      const id = ++seq;
      setItems((list) => [...list.filter((x) => !(x.kind === kind && kind !== 'note')), { id, kind, ...data }]);
      later(ttl, () => setItems((list) => list.filter((x) => x.id !== id)));
    };
    const drop = (...kinds) => setItems((list) => list.filter((x) => !kinds.includes(x.kind)));
    const fxAt = (kind, x, y) => { if (hitfx.current) hitfx.current.play(kind, x, y, shakeTarget()); };
    // l'écran « saute » comme une image vidéo abîmée (BUST)
    const glitch = () => {
      const el = shakeTarget();
      if (!el) return;
      el.classList.remove('glitch');
      void el.offsetWidth;
      el.classList.add('glitch');
      later(650, () => el.classList.remove('glitch'));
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

    // écran « cible 3D » : la fléchette se plante et la caméra plonge d'abord ; le reste du lot
    // (award, BUST, GAME SHOT, score du tour, vainqueur) suit une seconde après
    const DEFER3D = new Set(['award', 'bust', 'checkout', 'turn_end', 'game_over']);
    const off = onEvents((events) => {
      const live3d = window.__hikari3d && events.some((e) => e.type === 'hit' && !e.auto);
      if (live3d && events.some((e) => DEFER3D.has(e.type))) {
        const now = events.filter((e) => !DEFER3D.has(e.type));
        handle(now, events);
        later(1000, () => handle(events.filter((e) => DEFER3D.has(e.type)), events));
      } else {
        handle(events, events);
      }
    });
    function handle(events, all) {
      const layout = store.state && store.state.game && store.state.game.layout;
      const hasAward = all.some((e) => e.type === 'award');
      const hasCheckout = all.some((e) => e.type === 'checkout');
      const hasBust = all.some((e) => e.type === 'bust');
      for (const e of events) {
        switch (e.type) {
          case 'hit': {
            if (e.dart === 0) { turnCount.T = 0; turnCount.BULL = 0; }
            if (e.auto) break;
            const h = e.hit;
            const fam = h.family;
            const miss = h.ring === 'MISS';
            // effet : S, D, T, T20, BULL (simple bull), DBULL (double bull), MISS
            const kind = miss ? 'MISS' : h.code === 'T20' ? 'T20' : h.ring === 'DB' ? 'DBULL' : fam === 'BULL' ? 'BULL' : fam;
            // écran « cible 3D » : l'effet naît dans la scène (board3d.js) ; ici seulement le son et la voix
            if (window.__hikari3d) {
              hitSound(h);
              if (!hasBust) hitVoice(h);
              break;
            }
            // effet 3D disponible : il remplace l'effet dessiné (même voix, son calé sur la vidéo)
            const key3d = !low && !hasBust && !hasCheckout && FX3D_FOR[kind];
            const in3d = key3d && fx3d.current && fx3d.current.play(key3d);
            if (in3d) {
              play([`fx_${key3d.toLowerCase()}`, `hit_${kind.toLowerCase()}`]);
              drop('hit', 'veil');
              add('veil', { fx: 'SCORE' }, 1400);
              if (hitfx.current) hitfx.current.play(`FX3D_${key3d}`, 960, 470, shakeTarget());
            } else {
              hitSound(h);
            }
            if (!hasBust) hitVoice(h);                     // BUST : l'annonceur ne lit pas la fléchette de trop
            // deux triples (ou deux bulls) dans le même tour : petit éclair de série
            if (e.hit.family === 'T' || e.hit.family === 'BULL') {
              const n = ++turnCount[e.hit.family];
              if (n >= 2 && !hasAward && !hasCheckout) {
                const label = `${n} ${e.hit.family === 'T' ? 'TRIPLES' : 'BULLS'}`;
                later(380, () => {
                  add('combo', { label }, 1300);
                  fxAt('COMBO', 1500, 250);
                  play('combo');
                });
              }
            }
            if (in3d) {
              if (!hasBust && !hasCheckout && e.note && e.quality !== 'neutral') add('note', { text: e.note, tone: e.quality }, 1400);
              break;
            }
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
            // BUST et GAME SHOT ont leur grande animation : pas d'étiquette en double
            if (!hasBust && !hasCheckout && (e.note && e.quality !== 'neutral' || (e.note && layout === 'board'))) {
              add('note', { text: e.note, tone: e.quality }, 1400);
            }
            break;
          }
          case 'award': {
            if (hasCheckout) break;                 // la sortie a son GAME SHOT puis le vainqueur
            const color = e.player != null ? playerColor(e.player) : '#ffcc3d';
            const g = store.state && store.state.game;
            const name = g && e.player != null ? g.players[e.player].name : '';
            if (window.__hikari3d) {                 // cible 3D : l'award se joue dans la scène, titre en or
              window.__hikari3d.award(e.label, name);
              play([`award_${e.name}`, 'award']);
              break;
            }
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
            streak.set(e.player, 0);
            if (window.__hikari3d) {
              const b3 = window.__hikari3d;
              later(60, () => { b3.bust(); play('bust'); });
              say(['v_bust'], 200);
              break;
            }
            later(120, () => {
              drop('hit', 'veil', 'combo');
              if (!low) add('veil', { fx: 'BIG' }, 2200);
              add('bust', {}, 1500);
              fxAt('BUST', 960, 500);
              glitch();
              play('bust');
            });
            say(['v_bust'], 200);
            break;
          case 'checkout': {
            const g = store.state && store.state.game;
            const name = g && g.players[e.player] ? g.players[e.player].name : '';
            if (window.__hikari3d) {
              const b3 = window.__hikari3d;
              const fin = e.final !== undefined ? e.final : all.some((x) => x.type === 'game_over');
              later(80, () => { b3.gameshot(playerColor(e.player), fin); play('gameshot'); });
              say(fin ? ['v_gameshot_match', 'v_gameshot'] : ['v_gameshot'], 300);
              break;
            }
            later(260, () => {
              drop('hit', 'veil', 'combo');
              if (!low) add('veil', { fx: 'BIG' }, 2200);
              add('gameshot', { final, name, value: e.value }, 2300);
              fxAt('GAMESHOT', 960, 470);
              play('gameshot');
            });
            const final = e.final !== undefined ? e.final : all.some((x) => x.type === 'game_over');
            say(final ? ['v_gameshot_match', 'v_gameshot'] : ['v_gameshot'], 300);
            break;
          }
          case 'turn_end': {
            const gm = store.state && store.state.game;
            // Raspberry pas encore à jour : on déduit du jeu en cours (01 et Count-Up lisent le total)
            const scoring = e.scoring !== undefined ? e.scoring : !!(gm && (gm.id === 'x01' || gm.id === 'countup'));
            if (!scoring) {
              later(350, () => play('turn_end'));
              break;
            }
            if (e.bust || hasBust || hasCheckout) break;
            const total = e.total || 0;
            const run = total >= 60 ? (streak.get(e.player) || 0) + 1 : 0;
            streak.set(e.player, run);
            if (hasAward) break;                    // 100 et plus, séries… : la vidéo de l'award prend le relais
            const tier = scoreTier(total);
            const b3 = window.__hikari3d;
            if (b3) {                                 // total du tour en relief
              later(650, () => { b3.score(total, tier); play(TIER_SOUND[tier]); });
              say(`v_score${total}`, 650);
              if (run >= 3 && run % 3 === 0) {
                later(2000, () => { b3.onFire(); play('onfire'); });
                say('v_onfire', 2050);
              }
              break;
            }
            later(650, () => {
              if (!low && tier > 0) add('veil', { fx: 'SCORE' }, 1750);
              add('score', { value: total, tier, label: TIER_LABEL[tier] }, tier >= 3 ? 1700 : 1300);
              fxAt('SC' + tier, 960, 520);
              play(TIER_SOUND[tier]);
            });
            say(`v_score${total}`, 650);
            if (run >= 3 && run % 3 === 0) {           // trois beaux tours d'affilée
              const g = store.state && store.state.game;
              const p = g && g.players[e.player];
              later(2000, () => {
                if (!low) add('veil', { fx: 'BIG' }, 2100);
                add('onfire', { name: p ? p.name : '', color: p ? p.color : '#ff7a1e' }, 2100);
                fxAt('ONFIRE', 960, 560);
                play('onfire');
              });
              say('v_onfire', 2050);
            }
            break;
          }
          case 'next_player': {
            const g = store.state && store.state.game;
            const p = g && g.players[e.player];
            if (!p) break;
            const gm = store.state && store.state.game;
            const lastRound = e.last_round !== undefined ? e.last_round : !!(gm && gm.max_rounds && e.round >= gm.max_rounds);
            const sub = e.new_leg ? `MANCHE ${e.new_leg}` : lastRound ? 'DERNIER ROUND' : e.new_round ? `ROUND ${e.round}` : '';
            const banner = () => add('banner', { name: p.name, color: p.color, sub }, 1300);
            const snd = e.new_round ? ['round', 'next'] : 'next';
            const b3 = window.__hikari3d;
            if (b3) {
              play(snd);                               // cible 3D : la scène et la carte du joueur font le changement
            } else {
              const key = showVideo(['next_player'],
                { kind: 'next', prio: 1, color: p.color, big: p.name, small: sub, fallback: banner, max: 4000, sound: snd });
              if (!key) { play(snd); banner(); }
            }
            drop('score', 'onfire', 'combo', 'require');
            if (e.new_leg) say([`v_leg${e.new_leg}`, 'v_next'], 350);
            else if (lastRound) say(['v_last_round', 'v_next'], 350);
            else if (e.new_round && e.round > 1) say([`v_round${e.round}`, 'v_next'], 350);
            else say('v_next', 350);
            // 01 : score finissable -> « You require 32 », et le chemin conseillé.
            // Raspberry pas encore à jour : le score du joueur et le chemin viennent de l'état de la partie.
            let require = e.require;
            if (require === undefined && gm && gm.id === 'x01' && gm.panel && (gm.panel.checkout || []).length) {
              const pl = gm.players[e.player];
              require = pl ? pl.score : undefined;
            }
            if (require && b3) {
              say(`v_require${require}`, 400);
              later(1300, () => {
                b3.addTitle([String(require), 'YOU REQUIRE'], { style: 'neon', color: p.color, dur: 2.2, enter: 'rise', cap: 0.24 });
                play('require');
              });
            } else if (require) {
              say(`v_require${require}`, 400);
              later(1100, () => {
                const gg = store.state && store.state.game;
                const path = (gg && gg.panel && gg.panel.checkout) || [];
                if (!low) add('veil', { fx: 'BIG' }, 2400);
                add('require', { value: require, path, color: p.color }, 2600);
                fxAt('REQUIRE', 960, 470);
                play('require');
              });
            }
            break;
          }
          case 'game_start': {
            streak.clear();
            if (use3d(store.state && store.state.game)) {   // cible 3D : l'intro se joue dans la scène
              play('game_start');
              break;
            }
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
            later(hasCheckout ? (window.__hikari3d ? 3500 : 2300) : 900, () => {        // le GAME SHOT se joue d'abord
              if (!showVideo(['winner'], { kind: 'winner', prio: 3, color, big: names || 'FIN', small: sub,
                fallback: cssWin, max: 9000, sound: 'win' })) {
                play('win');
                cssWin();
              }
            });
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
    }
    return () => { off(); if (unreg) unreg(); };
  }, [low]);

  return html`<${VideoFx} cur=${video} onDone=${videoDone} skippable=${skippable} /><div class="overlay" ref=${overlay}>
    ${items.filter((it) => it.kind === 'veil').map((it) => html`<div key=${it.id} class=${cls('hitveil', 'v-' + it.fx)} />`)}
    ${!low && html`<canvas class="hitfx" ref=${hitCanvas} width="1920" height="1080" />`}
    ${!low && html`<canvas class="fx3d" ref=${fx3dCanvas} width="1280" height="720" />`}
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
      if (it.kind === 'score') {
        return html`<div key=${it.id} class=${cls('scorepop', 't' + it.tier)} style=${`--total:${it.value}`}>
          ${it.label && html`<small>${it.label}</small>`}
          ${it.tier === 0 ? html`<b class="none">NO SCORE</b>` : html`<b class="count" />`}</div>`;
      }
      if (it.kind === 'bust') {
        return html`<div key=${it.id} class="bustpop"><b data-t="BUST">BUST</b><small>LE TOUR NE COMPTE PAS</small></div>`;
      }
      if (it.kind === 'gameshot') {
        return html`<div key=${it.id} class="gameshot">
          <small>${it.name}</small><b>GAME SHOT</b><em>${it.final ? 'AND THE MATCH' : 'MANCHE GAGNÉE'}</em></div>`;
      }
      if (it.kind === 'require') {
        return html`<div key=${it.id} class="requirepop" style=${`--c:${it.color}`}>
          <small>YOU REQUIRE</small><b>${it.value}</b>
          ${it.path && it.path.length ? html`<span class="path">${it.path.map((c) => html`<i>${c}</i>`)}</span>` : null}</div>`;
      }
      if (it.kind === 'onfire') {
        return html`<div key=${it.id} class="onfirepop"><b>ON FIRE</b><small>${it.name}</small></div>`;
      }
      if (it.kind === 'combo') return html`<div key=${it.id} class="combopop">${it.label}</div>`;
      return null;
    })}
  </div>`;
}
