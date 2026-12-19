// Sons : vos fichiers enregistrés (data/sounds/) s'ils existent, sinon des sons synthétisés.
// Noms de fichiers reconnus (mp3, ogg, wav) — voir README :
//   hit_T20, hit_S, hit_D, hit_T, hit_bull, hit_dbull, miss, bust, next, round, turn_end,
//   award_hat_trick, award_ton80, award, win, game_start, move, ok, tick, mole_pop, mole_hit, error
//   Plusieurs variantes : award_1.mp3, award_2.mp3… (tirage au hasard)
import { store } from './net.js';
import { fxClock, later } from './hitfx.js';

// Pour filmer une démo (horloge manuelle) : chaque son lancé est noté avec son instant, puis mixé à part.
function logSound(url, t) {
  if (!fxClock.manual) return;
  (window.__sndLog = window.__sndLog || []).push({ url, t });
}

let ctx = null;
let master = null;
const buffers = new Map();
let enabled = true;
let volume = 0.8;

function ac() {
  if (!ctx) {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    ctx = new AC();
    master = ctx.createGain();
    master.gain.value = volume;
    master.connect(ctx.destination);
  }
  if (ctx.state === 'suspended') ctx.resume();
  return ctx;
}

export function unlock() {
  ac();
}

export function setVolume(v) {
  volume = v;
  if (master) master.gain.value = v;
}

export function setEnabled(on) {
  enabled = on;
}

export function isEnabled() {
  return enabled;
}

// Annonces chargées à la demande (scores, « you require », rounds : plus de 400 fichiers) : on n'en
// garde que les dernières en mémoire. Les autres sons sont décodés au démarrage.
const LAZY = /^v_(score|require|round|leg)\d/;
const lazyOrder = [];
const LAZY_KEEP = 40;

async function loadBuffer(url, lazy = false) {
  if (buffers.has(url)) return buffers.get(url);
  const p = fetch(url).then((r) => r.arrayBuffer()).then((b) => ac().decodeAudioData(b)).catch(() => null);
  buffers.set(url, p);
  if (lazy) {
    lazyOrder.push(url);
    while (lazyOrder.length > LAZY_KEEP) buffers.delete(lazyOrder.shift());
  }
  return p;
}

// Sons fournis avec l'appli (web/sounds/liste.json) : l'APK trouve ses voix et ses sons même si le
// Raspberry a une version plus ancienne. Ceux que le Raspberry annonce (et vos sons perso) passent avant.
let embedded = null;
const embeddedReady = fetch('/static/sounds/liste.json')
  .then((r) => (r.ok ? r.json() : null)).then((j) => { embedded = j; }).catch(() => {});

function soundMap() {
  const s = store.info && store.info.sounds;
  if (!embedded) return s || null;
  return s ? { ...embedded, ...s } : embedded;
}

/** Charge et décode à l'avance les sons fournis (tablette : le son d'un award part avec sa vidéo). */
let preloaded = false;
export function preloadAll() {
  if (preloaded || !(store.info && store.info.sounds) || !ac()) return;
  preloaded = true;
  embeddedReady.then(() => {
    const s = soundMap() || {};
    const urls = Object.entries(s).filter(([k]) => !LAZY.test(k)).map(([, v]) => v).flat();
    let i = 0;
    const step = () => {                       // un par un, sans bloquer l'affichage
      if (i >= urls.length) return;
      loadBuffer(urls[i++]).then(() => setTimeout(step, 30));
    };
    step();
  });
}

function fileFor(key) {
  const s = soundMap();
  if (!s) return null;
  const list = s[key.toLowerCase()];
  if (!list || !list.length) return null;
  return list[Math.floor(Math.random() * list.length)];
}

// --------------------------------------------------------------- synthèse
function tone(freq, start, dur, type = 'triangle', gain = 0.25, slideTo = null) {
  const c = ctx;
  const o = c.createOscillator();
  const g = c.createGain();
  o.type = type;
  o.frequency.setValueAtTime(freq, start);
  if (slideTo) o.frequency.exponentialRampToValueAtTime(slideTo, start + dur);
  g.gain.setValueAtTime(0.0001, start);
  g.gain.exponentialRampToValueAtTime(gain, start + 0.008);
  g.gain.exponentialRampToValueAtTime(0.0001, start + dur);
  o.connect(g).connect(master);
  o.start(start);
  o.stop(start + dur + 0.02);
}

function noise(start, dur, gain = 0.3, from = 4000, to = 300, q = 1) {
  const c = ctx;
  const len = Math.floor(c.sampleRate * dur);
  const buf = c.createBuffer(1, len, c.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
  const src = c.createBufferSource();
  src.buffer = buf;
  const f = c.createBiquadFilter();
  f.type = 'bandpass';
  f.Q.value = q;
  f.frequency.setValueAtTime(from, start);
  f.frequency.exponentialRampToValueAtTime(to, start + dur);
  const g = c.createGain();
  g.gain.setValueAtTime(gain, start);
  g.gain.exponentialRampToValueAtTime(0.0001, start + dur);
  src.connect(f).connect(g).connect(master);
  src.start(start);
}

const SYNTH = {
  hit_S: (t) => { tone(880, t, 0.09, 'square', 0.12); tone(1320, t + 0.03, 0.12, 'triangle', 0.15); },
  hit_D: (t) => { tone(660, t, 0.1, 'square', 0.13); tone(990, t + 0.08, 0.16, 'square', 0.13); },
  hit_T: (t) => { [660, 990, 1480].forEach((f, i) => tone(f, t + i * 0.06, 0.16, 'square', 0.12)); },
  hit_bull: (t) => { tone(110, t, 0.45, 'sine', 0.6, 45); tone(1760, t + 0.02, 0.5, 'sine', 0.12); tone(2640, t + 0.05, 0.45, 'sine', 0.08); },
  hit_dbull: (t) => { SYNTH.hit_bull(t); tone(2093, t + 0.18, 0.5, 'triangle', 0.15); },
  miss: (t) => { noise(t, 0.18, 0.35, 900, 120, 0.8); },
  bust: (t) => { tone(420, t, 0.6, 'sawtooth', 0.18, 90); tone(415, t + 0.02, 0.6, 'sawtooth', 0.12, 85); },
  next: (t) => { noise(t, 0.45, 0.25, 300, 5000, 2); tone(523, t + 0.25, 0.2, 'triangle', 0.1); },
  turn_end: (t) => { tone(784, t, 0.12, 'triangle', 0.15); tone(523, t + 0.12, 0.2, 'triangle', 0.15); },
  round: (t) => { [392, 523, 659].forEach((f, i) => tone(f, t + i * 0.07, 0.2, 'triangle', 0.14)); },
  award: (t) => {
    [523, 659, 784, 1047, 1319].forEach((f, i) => tone(f, t + i * 0.085, 0.3, 'square', 0.1));
    tone(1047, t + 0.5, 0.9, 'triangle', 0.18); noise(t + 0.45, 0.6, 0.12, 6000, 2000, 0.6);
  },
  win: (t) => {
    [523, 659, 784, 1047].forEach((f, i) => tone(f, t + i * 0.12, 0.35, 'square', 0.1));
    [784, 988, 1175, 1568].forEach((f, i) => tone(f, t + 0.6 + i * 0.12, 0.5, 'square', 0.1));
    tone(1568, t + 1.15, 1.4, 'triangle', 0.2);
  },
  game_start: (t) => { [392, 523, 659, 784].forEach((f, i) => tone(f, t + i * 0.08, 0.25, 'square', 0.1)); },
  move: (t) => { tone(1500, t, 0.03, 'square', 0.06); },
  ok: (t) => { tone(880, t, 0.07, 'square', 0.1); tone(1320, t + 0.06, 0.12, 'square', 0.1); },
  tick: (t) => { tone(2400, t, 0.015, 'square', 0.08); },
  mole_pop: (t) => { tone(300, t, 0.09, 'sine', 0.3, 900); },
  mole_hit: (t) => { tone(1200, t, 0.08, 'square', 0.12, 300); SYNTH.hit_T(t + 0.05); },
  error: (t) => { tone(200, t, 0.25, 'square', 0.12); },
  checkout: (t) => SYNTH.award(t),
  half: (t) => { tone(600, t, 0.35, 'sawtooth', 0.15, 300); tone(300, t + 0.35, 0.45, 'sawtooth', 0.15, 150); },
};

export function play(keys) {
  if (!enabled) return;
  const c = ac();
  if (!c) return;
  const list = Array.isArray(keys) ? keys : [keys];
  for (const k of list) {
    const url = fileFor(k);
    if (url) {
      logSound(url, fxClock.now());
      loadBuffer(url).then((buf) => {
        if (!buf || fxClock.manual) return;
        const src = c.createBufferSource();
        src.buffer = buf;
        src.connect(master);
        src.start();
      });
      return;
    }
  }
  for (const k of list) {
    const fn = SYNTH[k];
    if (fn) {
      fn(c.currentTime + 0.01);
      return;
    }
  }
}

export function hitSound(hit) {
  if (hit.ring === 'MISS') return play('miss');
  const fam = { S: 'S', D: 'D', T: 'T', BULL: hit.ring === 'DB' ? 'dbull' : 'bull' }[hit.family];
  play([`hit_${hit.code}`, `hit_${fam}`]);
}

// --------------------------------------------------------------- annonceur
// Les annonces se suivent sans se couvrir : chacune attend la fin de la précédente (la réverbération,
// les 0,4 dernières secondes du fichier, peut chevaucher la suivante).
const VOICE_TAIL = 0.4;
let voiceFree = 0;
let voiceOn = true;
export function setVoice(on) {
  voiceOn = on;
}

function voiceNow() {
  return fxClock.manual ? fxClock.now() : (ctx ? ctx.currentTime : 0);
}

/** Annonce : première clé qui a un fichier (pas de voix synthétisée de secours). delay en ms. */
export function say(keys, delay = 0) {
  if (!enabled || !voiceOn || !ac()) return;
  const list = (Array.isArray(keys) ? keys : [keys]).filter(Boolean);
  let url = null;
  let key = null;
  for (const k of list) {
    url = fileFor(k);
    if (url) { key = k; break; }
  }
  if (!url) return;
  const ready = loadBuffer(url, LAZY.test(key));
  later(delay, () => {
    ready.then((buf) => {
      if (!buf) return;
      const now = voiceNow();
      const start = Math.max(now + 0.01, voiceFree);
      voiceFree = start + Math.max(0.2, buf.duration - VOICE_TAIL);
      if (fxClock.manual) { logSound(url, start); return; }
      const src = ctx.createBufferSource();
      src.buffer = buf;
      src.connect(master);
      src.start(start);
    });
  });
}

/** Annonce d'une fléchette : doubles, triples et bull (les simples restent muets). */
export function hitVoice(hit, delay = 280) {
  if (!hit || hit.ring === 'MISS') return;
  if (hit.ring === 'DB') return say('v_dbull', delay);
  if (hit.family === 'BULL') return say('v_bull', delay);
  if (hit.family === 'T') return say(`v_t${hit.number}`, delay);
  if (hit.family === 'D') return say(`v_d${hit.number}`, delay);
  return undefined;
}
