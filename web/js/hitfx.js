// Effets de touche : lumière additive dessinée au canvas (halos, anneaux, lames, rayons, éclairs,
// étincelles, éclats) et secousse de l'écran. Le texte qui claque est en CSS (.hitpop, voir fx.js).
// Familles : S, D, T, T20, BULL, DBULL, MISS. Effets courts (0,6 à 1,5 s) : on en voit 60 par partie.

const TAU = Math.PI * 2;
export const HIT_COLOR = {
  S: [255, 184, 92], D: [255, 62, 138], T: [57, 230, 255], T20: [120, 240, 255],
  BULL: [255, 204, 61], DBULL: [255, 214, 110], MISS: [124, 134, 184],
  SC0: [124, 134, 184], SC1: [220, 232, 255], SC2: [57, 230, 255], SC3: [255, 196, 64], SC4: [255, 150, 40],
  BUST: [255, 46, 70], GAMESHOT: [255, 206, 84], REQUIRE: [57, 230, 255], ONFIRE: [255, 120, 30], COMBO: [120, 240, 255],
};
const WHITE = [255, 255, 255];

const rgba = (c, a) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a < 0 ? 0 : a > 1 ? 1 : a})`;
const mixc = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
const out3 = (p) => 1 - (1 - p) ** 3;
const out5 = (p) => 1 - (1 - p) ** 5;
const in2 = (p) => p * p;
const rand = (a, b) => a + Math.random() * (b - a);

// Horloge : réglable pour filmer image par image (tools/videos).
export const fxClock = { now: () => performance.now() / 1000, manual: false };

// Minuterie des effets : setTimeout en temps normal ; quand on filme (horloge manuelle), elle suit l'horloge.
const pending = [];
export function later(ms, fn) {
  if (!fxClock.manual) return setTimeout(fn, ms);
  pending.push({ at: fxClock.now() + ms / 1000, fn });
  return 0;
}
function runPending() {
  const now = fxClock.now();
  pending.sort((p, q) => p.at - q.at);
  while (pending.length && pending[0].at <= now + 1e-6) pending.shift().fn();
}

// Halo : dégradé radial dessiné une fois par couleur puis étiré (rond, ou en trait pour les reflets).
const sprites = new Map();
function glowSprite(c) {
  const key = c.join(',');
  let s = sprites.get(key);
  if (!s) {
    s = document.createElement('canvas');
    s.width = s.height = 128;
    const g = s.getContext('2d');
    const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    gr.addColorStop(0, 'rgba(255,255,255,1)');
    gr.addColorStop(0.1, rgba(c, 0.95));
    gr.addColorStop(0.38, rgba(c, 0.32));
    gr.addColorStop(1, rgba(c, 0));
    g.fillStyle = gr;
    g.fillRect(0, 0, 128, 128);
    sprites.set(key, s);
  }
  return s;
}

// petit générateur pseudo-aléatoire : un éclair garde la même forme pendant une « image » d'éclair
function seeded(seed) {
  let x = (seed * 2654435761) >>> 0 || 1;
  return () => {
    x ^= x << 13; x >>>= 0; x ^= x >>> 17; x ^= x << 5; x >>>= 0;
    return x / 4294967296;
  };
}

// ---------------------------------------------------------------- briques (t en s depuis le début, p = t / durée)
function glow(x, y, o) {
  const { c, r, rise = 0.06, sx = 1, sy = 1, angle = 0, a = 1 } = o;
  return { ...o, draw(ctx, t, p) {
    const env = (t < rise ? t / rise : (1 - p) ** 1.6) * a;
    const s = glowSprite(c);
    ctx.globalAlpha = env;
    if (angle) {
      ctx.save(); ctx.translate(x, y); ctx.rotate(angle);
      ctx.drawImage(s, -r * sx, -r * sy, 2 * r * sx, 2 * r * sy);
      ctx.restore();
    } else ctx.drawImage(s, x - r * sx, y - r * sy, 2 * r * sx, 2 * r * sy);
    ctx.globalAlpha = 1;
  } };
}

function ring(x, y, o) {
  const { c, r0, r1, w, squash = 1, collapse = false } = o;
  return { ...o, draw(ctx, t, p) {
    const k = collapse ? in2(p) : out5(p);
    const r = r0 + (r1 - r0) * k;
    const a = collapse ? 0.25 + 0.75 * p : (1 - p) ** 1.4;
    const lw = w * (collapse ? 1 : 1 - 0.55 * p);
    ctx.beginPath();
    if (squash !== 1) ctx.ellipse(x, y, r, r * squash, 0, 0, TAU);
    else ctx.arc(x, y, Math.max(1, r), 0, TAU);
    ctx.lineWidth = lw * 3.2; ctx.strokeStyle = rgba(c, a * 0.16); ctx.stroke();
    ctx.lineWidth = lw; ctx.strokeStyle = rgba(c, a * 0.85); ctx.stroke();
    ctx.lineWidth = Math.max(1, lw * 0.3); ctx.strokeStyle = rgba(WHITE, a * 0.75); ctx.stroke();
  } };
}

// lame de lumière : une estafilade qui traverse d'un coup puis s'efface
function slash(x, y, o) {
  const { c, angle, len, w } = o;
  return { ...o, draw(ctx, t, p) {
    const head = out5(Math.min(1, p / 0.45));
    const tail = out3(Math.min(1, Math.max(0, (p - 0.08) / 0.6)));
    const a = p < 0.5 ? 1 : (1 - p) / 0.5;
    const h = -len / 2 + len * head;
    const tl = -len / 2 + len * tail;
    if (h - tl < 2) return;
    const m = (h + tl) / 2;
    const ww = w * (1 - 0.5 * p);
    ctx.save(); ctx.translate(x, y); ctx.rotate(angle);
    const gr = ctx.createLinearGradient(tl, 0, h, 0);
    gr.addColorStop(0, rgba(c, 0));
    gr.addColorStop(0.7, rgba(c, 0.9 * a));
    gr.addColorStop(1, rgba(WHITE, a));
    for (const [k, al] of [[2.6, 0.22], [1, 1]]) {
      ctx.beginPath();
      ctx.moveTo(tl, 0); ctx.lineTo(m, -ww * k / 2); ctx.lineTo(h, 0); ctx.lineTo(m, ww * k / 2); ctx.closePath();
      ctx.globalAlpha = al; ctx.fillStyle = gr; ctx.fill();
    }
    ctx.globalAlpha = 1;
    ctx.restore();
  } };
}

function rays(x, y, o) {
  const { c, n, len, spread, rot = 0.3, rot0 = Math.random() * TAU } = o;
  // rayons irréguliers (longueur, largeur, angle) : plus naturel qu'un soleil de dessin animé
  const jit = Array.from({ length: n }, () => (Math.random() - 0.5) * (TAU / n) * 0.6);
  const wid = Array.from({ length: n }, () => rand(0.35, 1.3));
  const len2 = Array.from({ length: n }, () => rand(0.55, 1.05));
  return { ...o, draw(ctx, t, p) {
    const L = len * (0.35 + 0.65 * out3(Math.min(1, p / 0.35)));
    const a = (p < 0.15 ? p / 0.15 : (1 - p) / 0.85) ** 1.2;
    const gr = ctx.createRadialGradient(x, y, 0, x, y, L);
    gr.addColorStop(0, rgba(WHITE, 0.85 * a));
    gr.addColorStop(0.12, rgba(c, 0.5 * a));
    gr.addColorStop(0.55, rgba(c, 0.16 * a));
    gr.addColorStop(1, rgba(c, 0));
    ctx.beginPath();
    for (let i = 0; i < n; i++) {
      const ang = rot0 + rot * p + (i / n) * TAU + jit[i];
      const sp = spread * wid[i];
      const l = L * len2[i];
      ctx.moveTo(x, y);
      ctx.lineTo(x + Math.cos(ang - sp) * l, y + Math.sin(ang - sp) * l);
      ctx.lineTo(x + Math.cos(ang + sp) * l, y + Math.sin(ang + sp) * l);
      ctx.closePath();
    }
    ctx.fillStyle = gr; ctx.fill();
  } };
}

function sparks(x, y, o) {
  const { c, n, speed, grav = 900, drag = 3.2, len = 0.035, size = 3, life = [0.35, 0.8], dir = null, cone = TAU } = o;
  const ps = [];
  for (let i = 0; i < n; i++) {
    const ang = dir == null ? Math.random() * TAU : dir + (Math.random() - 0.5) * cone;
    const v = speed * rand(0.3, 1);
    ps.push({ vx: Math.cos(ang) * v, vy: Math.sin(ang) * v, life: rand(life[0], life[1]), s: size * rand(0.5, 1.3) });
  }
  const at = (q, t) => {
    const f = (1 - Math.exp(-drag * t)) / drag;
    return [x + q.vx * f, y + q.vy * f + 0.5 * grav * t * t];
  };
  return { ...o, draw(ctx, t) {
    ctx.lineCap = 'round';
    for (const q of ps) {
      if (t > q.life) continue;
      const k = t / q.life;
      const [ax, ay] = at(q, t);
      const [bx, by] = at(q, Math.max(0, t - len));
      ctx.lineWidth = q.s * (1 - 0.6 * k);
      ctx.strokeStyle = rgba(mixc(WHITE, c, Math.min(1, k * 2.5)), (1 - k) ** 1.2);
      ctx.beginPath(); ctx.moveTo(bx, by); ctx.lineTo(ax, ay); ctx.stroke();
    }
  } };
}

function shards(x, y, o) {
  const { c, n, speed, size, sides = 3, grav = 600, drag = 2.6 } = o;
  const ps = [];
  for (let i = 0; i < n; i++) {
    const ang = Math.random() * TAU;
    const v = speed * rand(0.35, 1);
    ps.push({ vx: Math.cos(ang) * v, vy: Math.sin(ang) * v, r0: Math.random() * TAU, vr: rand(-14, 14),
      s: size * rand(0.5, 1.2), life: rand(0.45, 0.9), str: rand(0.5, 1) });
  }
  return { ...o, draw(ctx, t) {
    for (const q of ps) {
      if (t > q.life) continue;
      const k = t / q.life;
      const f = (1 - Math.exp(-drag * t)) / drag;
      const px = x + q.vx * f;
      const py = y + q.vy * f + 0.5 * grav * t * t;
      const rr = q.r0 + q.vr * t;
      const s = q.s * (1 - 0.4 * k);
      ctx.beginPath();
      for (let j = 0; j < sides; j++) {
        const aa = rr + (j / sides) * TAU;
        const sj = j === 0 ? s * 1.7 : s * (sides === 4 && j === 2 ? 1.7 : 1);   // éclats effilés
        const X = px + Math.cos(aa) * sj * q.str;
        const Y = py + Math.sin(aa) * sj;
        if (j) ctx.lineTo(X, Y); else ctx.moveTo(X, Y);
      }
      ctx.closePath();
      ctx.fillStyle = rgba(c, 0.75 * (1 - k)); ctx.fill();
      ctx.lineWidth = 1.5; ctx.strokeStyle = rgba(WHITE, 0.8 * (1 - k)); ctx.stroke();
    }
  } };
}

// éclair : ligne brisée qui change de forme toutes les 45 ms, avec une petite branche
function bolt(x0, y0, x1, y1, o) {
  const { c, jag = 0.18, seed = 1 } = o;
  const path = (rnd, ax, ay, bx, by, depth, amp) => {
    let pts = [[ax, ay], [bx, by]];
    for (let d = 0; d < depth; d++) {
      const np = [pts[0]];
      for (let i = 1; i < pts.length; i++) {
        const [px, py] = pts[i - 1];
        const [qx, qy] = pts[i];
        const dx = qx - px; const dy = qy - py;
        const off = (rnd() - 0.5) * amp * Math.hypot(dx, dy);
        np.push([(px + qx) / 2 - dy * off / Math.hypot(dx, dy), (py + qy) / 2 + dx * off / Math.hypot(dx, dy)], [qx, qy]);
      }
      pts = np;
    }
    return pts;
  };
  const stroke = (ctx, pts, w, col, a) => {
    ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
    ctx.lineWidth = w; ctx.strokeStyle = rgba(col, a); ctx.stroke();
  };
  return { ...o, draw(ctx, t, p) {
    const slot = Math.floor(t / 0.045);
    const rnd = seeded(seed * 977 + slot);
    const a = (1 - p) * (0.55 + 0.45 * rnd());
    const reach = out5(Math.min(1, p / 0.18));
    const ex = x0 + (x1 - x0) * reach; const ey = y0 + (y1 - y0) * reach;
    if (Math.hypot(ex - x0, ey - y0) < 4) return;
    const main = path(rnd, x0, y0, ex, ey, 6, jag * 2);
    ctx.lineJoin = 'round';
    stroke(ctx, main, 14, c, a * 0.16);
    stroke(ctx, main, 4.5, c, a * 0.9);
    stroke(ctx, main, 1.6, WHITE, a);
    const mid = main[Math.floor(main.length * (0.35 + 0.3 * rnd()))];
    const ang = Math.atan2(ey - y0, ex - x0) + (rnd() - 0.5) * 1.6;
    const L = Math.hypot(ex - x0, ey - y0) * 0.3;
    const br = path(rnd, mid[0], mid[1], mid[0] + Math.cos(ang) * L, mid[1] + Math.sin(ang) * L, 4, jag * 2.4);
    stroke(ctx, br, 2.4, c, a * 0.7);
    stroke(ctx, br, 1, WHITE, a * 0.7);
  } };
}

// fissure de verre : branches brisées qui partent du choc et restent un instant (BUST)
function crack(x, y, o) {
  const { c, n = 9, len = 900, seed = 3 } = o;
  const rnd = seeded(seed);
  const branches = [];
  for (let i = 0; i < n; i++) {
    const ang = (i / n) * TAU + (rnd() - 0.5) * 0.5;
    const L = len * (0.45 + 0.55 * rnd());
    const pts = [[x, y]];
    let px = x; let py = y; let a = ang;
    const steps = 7 + Math.floor(rnd() * 4);
    for (let k = 1; k <= steps; k++) {
      a += (rnd() - 0.5) * 0.7;
      px += Math.cos(a) * L / steps; py += Math.sin(a) * L / steps * 0.8;
      pts.push([px, py]);
    }
    const kid = 2 + Math.floor(rnd() * (steps - 3));                     // une petite branche
    const ka = a + (rnd() > 0.5 ? 1 : -1) * (0.5 + rnd() * 0.6);
    const [kx, ky] = pts[kid];
    branches.push({ pts, kid: [[kx, ky], [kx + Math.cos(ka) * L * 0.25, ky + Math.sin(ka) * L * 0.2]] });
  }
  const draw = (ctx, pts, reach, w, col, a) => {
    const m = Math.max(2, Math.ceil(pts.length * reach));
    ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < m && i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
    ctx.lineWidth = w; ctx.strokeStyle = rgba(col, a); ctx.stroke();
  };
  return { ...o, draw(ctx, t, p) {
    const reach = out5(Math.min(1, p / 0.12));
    const a = p < 0.6 ? 1 : (1 - p) / 0.4;
    ctx.lineJoin = 'miter';
    for (const b of branches) {
      draw(ctx, b.pts, reach, 9, c, 0.18 * a);
      draw(ctx, b.pts, reach, 2.6, c, 0.9 * a);
      draw(ctx, b.pts, reach, 1, WHITE, a);
      if (reach > 0.6) draw(ctx, b.kid, 1, 1.4, WHITE, 0.8 * a);
    }
  } };
}

// flammes : particules qui montent du bas de l'écran, du blanc au rouge (ON FIRE)
function flames(o) {
  const { n = 160, x0 = 0, x1 = 1920, y = 1100, height = 520 } = o;
  const ps = [];
  for (let i = 0; i < n; i++) {
    ps.push({ x: rand(x0, x1), t0: rand(0, 0.9), life: rand(0.5, 1.0), vy: rand(0.7, 1.25) * height,
      sway: rand(-60, 60), r: rand(26, 70), ph: rand(0, TAU) });
  }
  const hot = [255, 245, 200]; const mid = [255, 150, 30]; const cold = [200, 30, 10];
  return { ...o, draw(ctx, t, p) {
    const fade = p < 0.75 ? 1 : (1 - p) / 0.25;
    for (const q of ps) {
      const tt = t - q.t0;
      if (tt < 0 || tt > q.life) continue;
      const k = tt / q.life;
      const col = k < 0.35 ? mixc(hot, mid, k / 0.35) : mixc(mid, cold, (k - 0.35) / 0.65);
      const px = q.x + q.sway * Math.sin(q.ph + tt * 6) * k;
      const py = y - q.vy * tt;
      const r = q.r * (1 - 0.6 * k);
      const s = glowSprite(col);
      ctx.globalAlpha = (1 - k) ** 1.3 * 0.75 * fade;
      ctx.drawImage(s, px - r, py - r * 1.5, 2 * r, 3 * r);
    }
    ctx.globalAlpha = 1;
  } };
}

// paillettes d'or qui tombent en tournoyant (GAME SHOT)
function confetti(x, y, o) {
  const { c, n = 90, speed = 1300 } = o;
  const ps = [];
  for (let i = 0; i < n; i++) {
    const ang = -Math.PI / 2 + (Math.random() - 0.5) * 2.6;
    const v = speed * rand(0.35, 1);
    ps.push({ vx: Math.cos(ang) * v, vy: Math.sin(ang) * v, w: rand(8, 16), h: rand(3, 7), r0: rand(0, TAU),
      vr: rand(-9, 9), life: rand(1.0, 1.8), tint: Math.random() });
  }
  return { ...o, draw(ctx, t) {
    for (const q of ps) {
      if (t > q.life) continue;
      const k = t / q.life;
      const f = (1 - Math.exp(-2.8 * t)) / 2.8;
      const px = x + q.vx * f;
      const py = y + q.vy * f + 0.5 * 700 * t * t;
      const flip = Math.abs(Math.cos(q.r0 + q.vr * t));
      ctx.save(); ctx.translate(px, py); ctx.rotate(q.r0 + q.vr * t * 0.5);
      ctx.fillStyle = rgba(mixc(c, WHITE, q.tint * 0.6 * flip), (1 - k) ** 0.8);
      ctx.fillRect(-q.w / 2, -q.h * flip / 2, q.w, Math.max(1, q.h * flip));
      ctx.restore();
    }
  } };
}

// bande de lumière qui balaie l'écran en diagonale (beaux tours)
function sweep(o) {
  const { c, w = 260, angle = -0.35, a = 0.35 } = o;
  return { ...o, draw(ctx, t, p) {
    const k = out3(p);
    const cx = -400 + 2720 * k;
    ctx.save(); ctx.translate(cx, 540); ctx.rotate(angle);
    const gr = ctx.createLinearGradient(-w, 0, w, 0);
    gr.addColorStop(0, rgba(c, 0)); gr.addColorStop(0.45, rgba(c, a * (1 - p)));
    gr.addColorStop(0.5, rgba(WHITE, a * 1.2 * (1 - p))); gr.addColorStop(0.55, rgba(c, a * (1 - p))); gr.addColorStop(1, rgba(c, 0));
    ctx.fillStyle = gr; ctx.fillRect(-w, -1400, 2 * w, 2800);
    ctx.restore();
  } };
}

function flash(o) {
  const { c, a = 0.4 } = o;
  return { ...o, draw(ctx, t, p) {
    ctx.fillStyle = rgba(c, a * (1 - p) ** 2);
    ctx.fillRect(0, 0, 1920, 1080);
  } };
}

// ---------------------------------------------------------------- recettes
const at = (t0, dur, item) => ({ t0, dur, ...item });

function recipe(kind, x, y) {
  const c = HIT_COLOR[kind];
  const L = [];
  const add = (t0, dur, item) => L.push(at(t0, dur, item));
  switch (kind) {
    case 'S':
      add(0, 0.5, glow(x, y, { c, r: 270 }));
      add(0, 0.45, glow(x, y, { c, r: 700, sx: 1, sy: 0.04, a: 0.6 }));        // reflet horizontal
      add(0, 0.5, ring(x, y, { c, r0: 40, r1: 320, w: 6 }));
      add(0.06, 0.5, ring(x, y, { c: WHITE, r0: 30, r1: 210, w: 2 }));
      add(0, 0.42, slash(x, y, { c, angle: -0.35, len: 620, w: 20 }));
      add(0, 0.75, sparks(x, y, { c, n: 28, speed: 1000 }));
      add(0, 0.7, shards(x, y, { c, n: 6, speed: 800, size: 10 }));
      break;
    case 'D':
      add(0, 0.16, flash({ c, a: 0.12 }));
      add(0, 0.55, glow(x, y, { c, r: 320 }));
      add(0, 0.5, glow(x, y, { c, r: 900, sx: 1, sy: 0.045, a: 0.7 }));
      add(0, 0.55, ring(x, y, { c, r0: 40, r1: 360, w: 7 }));
      add(0.07, 0.55, ring(x, y, { c, r0: 30, r1: 450, w: 4 }));
      add(0.1, 0.5, ring(x, y, { c: WHITE, r0: 20, r1: 240, w: 2 }));
      for (const [k, d] of [[-1, 0], [1, 0.05]]) {
        add(d, 0.45, slash(x + k * 26 * Math.sin(0.35), y + k * 26 * Math.cos(0.35), { c, angle: -0.35, len: 760, w: 18 }));
      }
      add(0, 0.8, sparks(x, y, { c, n: 38, speed: 1150 }));
      add(0, 0.8, shards(x, y, { c, n: 9, speed: 950, size: 12 }));
      break;
    case 'T':
      add(0, 0.55, glow(x, y, { c, r: 300 }));
      [0, 0.05, 0.1].forEach((d, i) => add(d, 0.55, ring(x, y, { c, r0: 30, r1: 300 + 70 * i, w: 6 - i })));
      [-1, 0, 1].forEach((k, i) => add(i * 0.04, 0.45,
        slash(x + k * 40 * Math.sin(0.35), y + k * 40 * Math.cos(0.35), { c, angle: -0.35, len: 720, w: 16 })));
      add(0, 0.9, shards(x, y, { c, n: 14, speed: 1100, size: 16 }));
      add(0, 0.75, sparks(x, y, { c, n: 30, speed: 1250 }));
      break;
    case 'T20': {
      add(0, 0.25, flash({ c, a: 0.3 }));
      add(0, 0.75, glow(x, y, { c, r: 440 }));
      add(0, 0.7, glow(x, y, { c, r: 1100, sx: 1, sy: 0.05, a: 0.9 }));        // reflet horizontal (objectif anamorphique)
      [0, 0.06, 0.12].forEach((d, i) => add(d, 0.7, ring(x, y, { c, r0: 50, r1: 520 + 120 * i, w: 9 - 2 * i })));
      const ends = [[-0.15, 1], [0.55, 1], [1.2, 1], [2.25, 1], [2.9, 1], [3.6, 0.9], [4.4, 1], [5.4, 0.9]];
      ends.forEach(([ang, k], i) => {
        const r = 1150 * k;
        add(0.01 * i, 0.45, bolt(x, y, x + Math.cos(ang) * r, y + Math.sin(ang) * r * 0.62, { c, seed: i + 1 }));
      });
      [-1, 0, 1].forEach((k, i) => add(0.02 + i * 0.04, 0.5,
        slash(x + k * 60 * Math.sin(0.3), y + k * 60 * Math.cos(0.3), { c, angle: -0.3, len: 1500, w: 22 })));
      add(0, 1.0, shards(x, y, { c, n: 26, speed: 1500, size: 20 }));
      add(0, 0.9, sparks(x, y, { c, n: 50, speed: 1700, size: 3.5 }));
      break;
    }
    case 'BULL':
      add(0, 0.22, flash({ c, a: 0.22 }));
      add(0, 0.8, glow(x, y, { c, r: 430 }));
      add(0, 1.05, rays(x, y, { c, n: 16, len: 950, spread: 0.05, rot: 0.35 }));
      add(0, 0.8, ring(x, y, { c, r0: 60, r1: 950, w: 16 }));
      add(0.08, 0.7, ring(x, y, { c, r0: 40, r1: 620, w: 4 }));
      add(0, 1.2, sparks(x, y, { c, n: 50, speed: 1100, grav: 500, drag: 2.4, life: [0.6, 1.2] }));
      break;
    case 'DBULL': {
      const T = 0.18;                                                     // l'iris se referme, puis tout explose
      add(0, T + 0.05, flash({ c: WHITE, a: 0.12 }));
      for (let i = 0; i < 5; i++) add(i * 0.02, T - i * 0.02, ring(x, y, { c, r0: 760 - i * 90, r1: 20, w: 3, collapse: true }));
      add(0, T + 0.02, glow(x, y, { c, r: 160, rise: T }));
      add(T, 0.35, flash({ c: [255, 240, 200], a: 0.5 }));
      add(T, 0.9, glow(x, y, { c, r: 560 }));
      add(T, 0.85, glow(x, y, { c, r: 1250, sx: 1, sy: 0.05 }));
      add(T, 0.7, glow(x, y, { c, r: 520, sx: 0.05, sy: 1, a: 0.8 }));
      add(T, 1.3, rays(x, y, { c, n: 22, len: 1300, spread: 0.05, rot: 0.45 }));
      add(T, 0.9, ring(x, y, { c, r0: 50, r1: 1200, w: 24 }));
      add(T + 0.07, 0.8, ring(x, y, { c: WHITE, r0: 40, r1: 820, w: 6 }));
      add(T + 0.14, 0.7, ring(x, y, { c, r0: 30, r1: 540, w: 4 }));
      add(T, 1.3, sparks(x, y, { c, n: 90, speed: 1700, grav: 520, drag: 2.2, size: 3.6, life: [0.6, 1.3] }));
      add(T, 1.1, shards(x, y, { c, n: 20, speed: 1400, size: 18, sides: 4 }));
      break;
    }
    case 'MISS':
      add(0, 0.45, ring(x, y + 120, { c, r0: 20, r1: 240, w: 4, squash: 0.3 }));
      add(0, 0.6, sparks(x, y + 110, { c, n: 12, speed: 420, grav: 2400, dir: -Math.PI / 2, cone: 2.2, size: 2.5 }));
      break;
    // ------------------------------------------------ total du tour (le chiffre claque au centre)
    case 'SC0':
      add(0, 0.6, ring(x, y + 90, { c, r0: 30, r1: 360, w: 4, squash: 0.28 }));
      add(0, 0.9, sparks(x, y + 60, { c, n: 16, speed: 300, grav: 2200, dir: -Math.PI / 2, cone: 2.6, size: 2.5 }));
      break;
    case 'SC1':
      add(0, 0.55, glow(x, y, { c, r: 300, a: 0.7 }));
      add(0, 0.7, ring(x, y, { c, r0: 60, r1: 480, w: 5 }));
      add(0, 0.8, sparks(x, y, { c, n: 22, speed: 900 }));
      break;
    case 'SC2':
      add(0, 0.65, glow(x, y, { c, r: 380 }));
      add(0, 0.6, glow(x, y, { c, r: 1100, sx: 1, sy: 0.04, a: 0.7 }));
      [0, 0.07].forEach((d, i) => add(d, 0.75, ring(x, y, { c, r0: 60, r1: 560 + 120 * i, w: 7 - 3 * i })));
      add(0, 0.95, sparks(x, y, { c, n: 40, speed: 1200 }));
      add(0, 0.9, shards(x, y, { c, n: 10, speed: 1000, size: 12 }));
      break;
    case 'SC3':
      add(0, 0.25, flash({ c, a: 0.22 }));
      add(0, 0.9, glow(x, y, { c, r: 480 }));
      add(0, 0.85, glow(x, y, { c, r: 1300, sx: 1, sy: 0.05, a: 0.9 }));
      add(0, 1.2, rays(x, y, { c, n: 18, len: 1000, spread: 0.045, rot: 0.3 }));
      [0, 0.06, 0.12].forEach((d, i) => add(d, 0.85, ring(x, y, { c: i === 1 ? WHITE : c, r0: 60, r1: 640 + 140 * i, w: 9 - 3 * i })));
      add(0.1, 0.9, sweep({ c }));
      add(0, 1.3, sparks(x, y, { c, n: 70, speed: 1500, grav: 600, drag: 2.4, size: 3.4, life: [0.6, 1.3] }));
      add(0, 1.5, confetti(x, y, { c, n: 50, speed: 1100 }));
      break;
    case 'SC4':
      add(0, 0.3, flash({ c, a: 0.3 }));
      add(0, 1.0, glow(x, y, { c, r: 560 }));
      add(0, 1.0, glow(x, y, { c, r: 1400, sx: 1, sy: 0.05 }));
      add(0, 1.4, rays(x, y, { c, n: 24, len: 1300, spread: 0.05, rot: 0.4 }));
      [0, 0.06, 0.12].forEach((d, i) => add(d, 0.9, ring(x, y, { c: i === 1 ? WHITE : c, r0: 60, r1: 760 + 160 * i, w: 11 - 3 * i })));
      add(0, 1.7, flames({ n: 140, height: 560 }));
      add(0, 1.5, sparks(x, y, { c, n: 90, speed: 1700, grav: 500, drag: 2.2, size: 3.6, life: [0.7, 1.4] }));
      break;
    // ------------------------------------------------ moments de la partie
    case 'BUST':
      add(0, 0.12, flash({ c: WHITE, a: 0.35 }));
      add(0.04, 0.6, flash({ c, a: 0.32 }));
      add(0, 1.35, crack(x, y, { c, n: 11, len: 1100, seed: 7 }));
      add(0, 0.5, glow(x, y, { c, r: 420 }));
      add(0, 0.7, ring(x, y, { c, r0: 40, r1: 900, w: 14 }));
      add(0, 1.2, shards(x, y, { c: [255, 120, 130], n: 34, speed: 1500, size: 22, sides: 4, grav: 1600 }));
      add(0, 0.9, sparks(x, y, { c, n: 50, speed: 1500, grav: 1400, size: 3 }));
      break;
    case 'GAMESHOT':
      add(0, 0.18, flash({ c: WHITE, a: 0.55 }));
      add(0.05, 0.7, flash({ c, a: 0.25 }));
      add(0, 1.3, glow(x, y, { c, r: 640 }));
      add(0, 1.2, glow(x, y, { c, r: 1500, sx: 1, sy: 0.05 }));
      add(0, 0.9, glow(x, y, { c, r: 600, sx: 0.05, sy: 1, a: 0.8 }));
      add(0, 2.0, rays(x, y, { c, n: 26, len: 1500, spread: 0.05, rot: 0.35 }));
      [0, 0.08, 0.16, 0.3].forEach((d, i) => add(d, 1.0, ring(x, y, { c: i % 2 ? WHITE : c, r0: 60, r1: 900 + 180 * i, w: 16 - 3 * i })));
      add(0.05, 1.1, sweep({ c, w: 340, a: 0.4 }));
      add(0, 2.2, confetti(x, y, { c, n: 160, speed: 1700 }));
      add(0, 1.8, sparks(x, y, { c, n: 120, speed: 1900, grav: 480, drag: 2.0, size: 3.8, life: [0.8, 1.6] }));
      break;
    case 'REQUIRE':
      add(0, 0.9, glow(x, y, { c, r: 330, a: 0.6, rise: 0.2 }));
      [0, 0.35].forEach((d) => add(d, 0.9, ring(x, y, { c, r0: 80, r1: 520, w: 4, squash: 0.42 })));
      add(0.05, 0.8, sparks(x, y, { c, n: 18, speed: 700, grav: 300 }));
      break;
    case 'ONFIRE':
      add(0, 0.35, flash({ c, a: 0.22 }));
      add(0, 1.9, flames({ n: 220, height: 640 }));
      add(0, 1.2, glow(x, y, { c, r: 520 }));
      add(0, 1.4, rays(x, 1080, { c, n: 14, len: 1200, spread: 0.06, rot: 0.15 }));
      add(0, 1.3, sparks(x, 1000, { c: [255, 200, 80], n: 70, speed: 1300, grav: -200, drag: 1.6, dir: -Math.PI / 2, cone: 1.8, life: [0.7, 1.3] }));
      break;
    case 'COMBO':
      add(0, 0.6, glow(x, y, { c, r: 260 }));
      [[-0.4, 1], [0.5, 1], [2.6, 0.9], [3.5, 0.8]].forEach(([ang, k], i) => add(0.02 * i, 0.4,
        bolt(x, y, x + Math.cos(ang) * 700 * k, y + Math.sin(ang) * 420 * k, { c, seed: 40 + i })));
      add(0, 0.7, sparks(x, y, { c, n: 30, speed: 1100 }));
      break;
    default:
      break;
  }
  return L;
}

/** Durée d'un effet (le texte et la secousse s'y calent). */
export const HIT_DUR = { S: 0.9, D: 1.0, T: 1.05, T20: 1.3, BULL: 1.35, DBULL: 1.65, MISS: 0.85,
  SC0: 1.0, SC1: 1.1, SC2: 1.2, SC3: 1.6, SC4: 1.8, BUST: 1.4, GAMESHOT: 2.3, REQUIRE: 1.3, ONFIRE: 2.0, COMBO: 0.8 };
// secousse de l'écran : [amplitude en px, durée en s, retard en s]
const SHAKE = { S: [2, 0.14, 0], D: [4, 0.2, 0], T: [7, 0.26, 0], T20: [15, 0.42, 0], BULL: [10, 0.32, 0],
  DBULL: [22, 0.5, 0.18], MISS: [4, 0.2, 0.05], SC3: [8, 0.3, 0], SC4: [12, 0.4, 0], BUST: [24, 0.55, 0],
  GAMESHOT: [16, 0.5, 0], ONFIRE: [10, 0.6, 0.05], COMBO: [5, 0.2, 0],
  // effets 3D (fx3d.js) : seulement la secousse, calée sur le choc de la vidéo (image 5)
  FX3D_BULL: [14, 0.45, 0.15] };

export class HitFx {
  constructor(canvas) {
    this.c = canvas;
    this.ctx = canvas.getContext('2d');
    this.items = [];
    this.raf = 0;
  }

  play(kind, x, y, shakeEl) {
    const t = fxClock.now();
    for (const it of recipe(kind, x, y)) this.items.push({ ...it, start: t + it.t0 });
    if (this.items.length > 220) this.items.splice(0, this.items.length - 220);
    const sh = SHAKE[kind];
    if (sh && shakeEl && shakeEl.animate) {
      const [amp, dur, delay] = sh;
      const frames = [];
      const n = 9;
      for (let i = 0; i <= n; i++) {
        const k = i === n ? 0 : amp * (1 - i / n) ** 1.5;
        frames.push({ translate: `${(Math.random() * 2 - 1) * k}px ${(Math.random() * 2 - 1) * k}px` });
      }
      shakeEl.animate(frames, { duration: dur * 1000, delay: delay * 1000, easing: 'linear' });
    }
    if (!this.raf && !fxClock.manual) this.raf = requestAnimationFrame(() => this.loop());
  }

  draw() {
    const ctx = this.ctx;
    const now = fxClock.now();
    ctx.globalCompositeOperation = 'source-over';
    ctx.clearRect(0, 0, 1920, 1080);
    ctx.globalCompositeOperation = 'lighter';
    for (const it of this.items) {
      const t = now - it.start;
      if (t < 0 || t > it.dur) continue;
      it.draw(ctx, t, t / it.dur);
    }
    this.items = this.items.filter((it) => now - it.start <= it.dur);
    ctx.globalCompositeOperation = 'source-over';
  }

  loop() {
    this.raf = 0;
    this.draw();
    if (this.items.length && !fxClock.manual) this.raf = requestAnimationFrame(() => this.loop());
  }

  clear() {
    this.items = [];
    this.ctx.clearRect(0, 0, 1920, 1080);
  }
}

// accès pour l'enregistrement image par image (tools/videos/filmer_touches.py)
const engines = new Set();
export function register(e) {
  engines.add(e);
  return () => engines.delete(e);
}
if (typeof window !== 'undefined') {
  window.__hikariFx = { fxClock, draw: () => { runPending(); engines.forEach((e) => e.draw()); } };
}
