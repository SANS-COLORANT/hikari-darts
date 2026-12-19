// Effets de touche de la cible 3D (board3d.js) : un thème = une ambiance (fond animé, couleur) et une
// recette par genre de touche (S, D, T, T20, BULL, DBULL, MISS). Tout naît au point d'impact, à la surface
// de la cible. Les lueurs sont en mélange additif : elles éclairent sans jamais assombrir.
// Paliers : S discret ; D et T font courir la lumière le long de leur anneau ; BULL et D-BULL sont les « héros ».
import * as THREE from '../vendor/three/three.module.min.js';

const ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5];
const RING = { D: [0.905, 1.0], T: [0.56, 0.645], SB: [0.065, 0.135], DB: [0, 0.065] };
const sectorAngle = (n) => Math.PI / 2 - ORDER.indexOf(n) * ((2 * Math.PI) / 20);

const GLYPHS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ#$%&@*+=<>?!/|{}[]~^:;ΣΩΔΨλπ∞≡◊';

/** Planche de 64 caractères (8 × 8) pour la pluie de code et les caractères qui s'envolent. */
export function glyphAtlas() {
  const size = 512;
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const x = c.getContext('2d');
  x.fillStyle = '#fff';
  x.textAlign = 'center';
  x.textBaseline = 'middle';
  x.font = "bold 46px 'Saira Condensed', monospace";
  for (let i = 0; i < 64; i++) {
    x.fillText(GLYPHS[i % GLYPHS.length], (i % 8) * 64 + 32, Math.floor(i / 8) * 64 + 34);
  }
  const t = new THREE.CanvasTexture(c);
  t.minFilter = THREE.LinearFilter;
  return t;
}

const ADD = { transparent: true, depthWrite: false, blending: THREE.AdditiveBlending };
const SIZE = { S: 0.3, D: 0.38, T: 0.4, T20: 0.55, BULL: 0.58, DBULL: 0.72, MISS: 0.22 };
const COUNT = { S: 26, D: 45, T: 50, T20: 90, BULL: 100, DBULL: 140, MISS: 16 };

/** Effet : des objets 3D, un début, une durée, et une fonction qui les anime (k de 0 à 1). */
function effect(parent, objects, t0, dur, step, shared = []) {
  objects.forEach((o) => { o.visible = false; parent.add(o); });
  return {
    update(now) {
      const t = now - t0;
      if (t < 0) return true;
      if (t > dur) return false;
      objects.forEach((o) => { o.visible = true; });
      step(t / dur, t);
      return true;
    },
    dispose() {
      for (const o of objects) {
        parent.remove(o);
        o.traverse((m) => {
          if (m.geometry && !shared.includes(m.geometry)) m.geometry.dispose();
          if (m.material) m.material.dispose();
        });
      }
    },
  };
}

// ------------------------------------------------------------------ briques communes
/** La case touchée s'allume (mêmes géométries que la cible). */
function zoneGlow(board, zones, color, t0, dur = 1.1, peak = 0.85) {
  if (!zones.length) return [];
  const objs = zones.map((g) => {
    const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color, opacity: 0, ...ADD }));
    m.position.z = 0.007;
    return m;
  });
  return [effect(board.board, objs, t0, dur, (k) => {
    const v = k < 0.06 ? k / 0.06 : (1 - (k - 0.06) / 0.94) ** 2;
    const flick = k < 0.3 ? 0.75 + 0.25 * Math.sin(k * 90) : 1;
    objs.forEach((m) => { m.material.opacity = peak * v * flick; });
  }, zones)];
}

/** Halo rond au point d'impact (faux « bloom »). */
export function glowSprite(board, p, color, size, t0, dur = 0.7) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: board.glow, color, opacity: 0, ...ADD }));
  s.position.set(p.x, p.y, 0.06);
  return effect(board.board, [s], t0, dur, (k) => {
    const v = k < 0.08 ? k / 0.08 : (1 - k) ** 2;
    s.material.opacity = v;
    s.scale.setScalar(size * (0.6 + 0.8 * k));
  });
}

/** Anneau fin qui s'élargit sur la cible. */
export function ringWave(board, p, color, r1, t0, dur = 0.7, width = 0.012, z = 0.008) {
  const m = new THREE.Mesh(new THREE.RingGeometry(1 - width, 1, 128), new THREE.MeshBasicMaterial({ color, opacity: 0, side: THREE.DoubleSide, ...ADD }));
  m.position.set(p.x, p.y, z);
  return effect(board.board, [m], t0, dur, (k) => {
    const e = 1 - (1 - k) ** 3;
    m.scale.setScalar(0.02 + r1 * e);
    m.material.opacity = (1 - k) ** 1.5;
  });
}

const ARC_FS = `uniform vec3 uColor; uniform float uT; uniform float uA; uniform float uSpeed; uniform float uI; varying vec2 vP;
void main() {
  float a = atan(vP.y, vP.x);
  float d = abs(mod(a - uA + 3.14159265, 6.2831853) - 3.14159265);
  float front = uT * uSpeed;
  float head = exp(-pow(d - front, 2.0) / 0.012);
  float tail = d < front ? exp(-(front - d) * 2.2) * 0.45 : 0.0;
  float origin = exp(-d * d / 0.02) * exp(-uT * 3.0) * 1.5;
  gl_FragColor = vec4(uColor * (head * 1.6 + tail + origin) * uI, 1.0);
}`;
const ARC_VS = `varying vec2 vP; void main() { vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;

/** La lumière court le long d'un anneau (double, triple) dans les deux sens, depuis la case touchée. */
export function arcRun(board, ring, angle, color, t0, dur = 0.9, speed = 5.5, amp = 1) {
  const [r0, r1] = RING[ring];
  const mat = new THREE.ShaderMaterial({ vertexShader: ARC_VS, fragmentShader: ARC_FS, ...ADD, side: THREE.DoubleSide,
    uniforms: { uColor: { value: new THREE.Color(color) }, uT: { value: 0 }, uA: { value: angle }, uSpeed: { value: speed }, uI: { value: 0 } } });
  const m = new THREE.Mesh(new THREE.RingGeometry(r0 + 0.004, r1 - 0.004, 180, 1), mat);
  m.position.z = 0.0078;
  return effect(board.board, [m], t0, dur, (k, t) => {
    mat.uniforms.uT.value = t;
    mat.uniforms.uI.value = amp * (1 - k) ** 1.2;
  });
}

const labelCache = new Map();
function labelTexture(text, color) {
  const key = text + color.getHexString();
  if (labelCache.has(key)) return labelCache.get(key);
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 128;
  const x = c.getContext('2d');
  x.font = "italic 900 92px Saira, 'Saira Condensed', sans-serif";
  x.textAlign = 'center';
  x.textBaseline = 'middle';
  x.shadowColor = `#${color.getHexString()}`;
  x.shadowBlur = 22;
  x.fillStyle = `#${color.getHexString()}`;
  x.fillText(text, 256, 68);
  x.shadowBlur = 0;
  x.fillStyle = 'rgba(255,255,255,0.92)';
  x.fillText(text, 256, 68);
  x.globalCompositeOperation = 'destination-out';      // lignes de balayage : effet holographique
  x.fillStyle = 'rgba(0,0,0,0.35)';
  for (let y = 0; y < 128; y += 4) x.fillRect(0, y, 512, 1.5);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  labelCache.set(key, t);
  return t;
}

/** Étiquette holographique qui flotte au-dessus de la fléchette (TRIPLE, DOUBLE, BULL…). */
export function floatLabel(board, text, p, color, t0, dur = 1.25) {
  const c = new THREE.Color(color);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: labelTexture(text, c), transparent: true, opacity: 0,
    depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending }));
  const base = new THREE.Vector3(p.x + 0.14, p.y + 0.16, 0.16);
  s.renderOrder = 5;
  return effect(board.board, [s], t0, dur, (k, t) => {
    const flick = t < 0.18 ? (Math.sin(t * 120) > 0 ? 1 : 0.25) : 1;
    const v = (k < 0.1 ? k / 0.1 : 1) * (k > 0.7 ? (1 - k) / 0.3 : 1);
    s.material.opacity = v * flick * 1.4;
    s.position.copy(base).add(new THREE.Vector3(0, 0.04 * k, 0.05 * k));
    const sc = 0.34 * (t < 0.12 ? 0.7 + 0.3 * (t / 0.12) : 1);
    s.scale.set(sc, sc / 4, 1);
  });
}

const LABEL = { D: 'DOUBLE', T: 'TRIPLE', T20: 'TRIPLE 20', BULL: 'BULL', DBULL: 'D-BULL', MISS: 'MISS' };

/** Recette commune aux thèmes : course de lumière sur l'anneau, étiquette, cascade des bulls. */
function common(board, { kind, point, hit, t0 }, color, alt) {
  const out = [];
  const a = hit && hit.number && hit.number !== 25 ? sectorAngle(hit.number) : Math.atan2(point.y, point.x);
  if (kind === 'D') out.push(arcRun(board, 'D', a, color, t0, 0.95, 5.5, 1.1));
  if (kind === 'T' || kind === 'T20') out.push(arcRun(board, 'T', a, color, t0, kind === 'T20' ? 1.2 : 0.95, kind === 'T20' ? 7 : 5.5, 1.2));
  if (kind === 'T20') out.push(arcRun(board, 'D', a, alt, t0 + 0.12, 1.0, 7, 0.8));
  if (kind === 'BULL' || kind === 'DBULL') {               // cascade : chaque anneau s'allume quand l'onde passe
    out.push(arcRun(board, 'T', Math.PI / 2, color, t0 + 0.14, 1.1, 9, 1.1));
    out.push(arcRun(board, 'D', -Math.PI / 2, alt, t0 + 0.24, 1.1, 9, 1.1));
    out.push(ringWave(board, new THREE.Vector3(), color, 1.25, t0, 0.9, 0.01));
    if (kind === 'DBULL') {
      out.push(starLines(board, new THREE.Vector3(0, 0, 0), new THREE.Color(1, 1, 1), 20, 1.0, t0 + 0.03, 0.55, true));
      out.push(arcRun(board, 'T', -Math.PI / 2, alt, t0 + 0.34, 1.0, 9, 0.9));
    }
  }
  if (LABEL[kind]) out.push(floatLabel(board, LABEL[kind], point, kind === 'MISS' ? new THREE.Color(0xff3040) : color, t0 + 0.05));
  if (kind === 'MISS') {
    out.push(sparks(board, point, [new THREE.Color(0xff3040), new THREE.Color(0xffa080)], 40, t0, 0.7));
    out.push(ringWave(board, point, new THREE.Color(0xff3040), 0.25, t0, 0.5, 0.05));
  }
  return out;
}

// ------------------------------------------------------------------ thème CYBER (comme l'appli DARTSLIVE)
const DISK_FS = `uniform float uI; uniform float uSpin; uniform vec3 uColor; varying vec2 vUv;
void main() {
  vec2 q = vUv * 2.0 - 1.0;
  float r = length(q);
  if (r > 1.0) discard;
  float a = atan(q.y, q.x) + uSpin;
  float spokes = smoothstep(0.93, 1.0, abs(cos(a * 12.0))) * smoothstep(0.12, 0.3, r) * (1.1 - r);
  float rings = smoothstep(0.018, 0.0, abs(r - 0.62)) + 0.7 * smoothstep(0.012, 0.0, abs(r - 0.38))
              + 0.5 * smoothstep(0.01, 0.0, abs(r - 0.8));
  float dots = step(0.5, fract(a / 6.2832 * 64.0)) * smoothstep(0.03, 0.0, abs(r - 0.93));
  float edge = smoothstep(0.025, 0.0, abs(r - 0.985));
  float ticks = step(0.8, fract(a / 6.2832 * 16.0)) * smoothstep(0.05, 0.0, abs(r - 0.72)) * 0.6;
  float fill = pow(1.0 - r, 2.2) * 0.3;
  float v = fill + spokes * 0.9 + rings + dots * 1.3 + edge * 0.8 + ticks;
  gl_FragColor = vec4(uColor * v * uI, 1.0);
}`;
const PLAIN_VS = `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;

function holoDisk(board, p, color, radius, t0, dur = 1.35) {
  const mat = new THREE.ShaderMaterial({ vertexShader: PLAIN_VS, fragmentShader: DISK_FS, ...ADD, side: THREE.DoubleSide,
    uniforms: { uI: { value: 0 }, uSpin: { value: 0 }, uColor: { value: new THREE.Color(color) } } });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat);
  m.position.set(p.x, p.y, 0.012);
  return effect(board.board, [m], t0, dur, (k, t) => {
    const grow = 1 - Math.exp(-k * 9);
    m.scale.setScalar(radius * (0.15 + 0.85 * grow));
    const flicker = k < 0.25 ? 0.7 + 0.3 * Math.sin(t * 70) : 1;
    mat.uniforms.uI.value = (k < 0.05 ? k / 0.05 : (1 - k) ** 1.4) * 1.1 * flicker;
    mat.uniforms.uSpin.value = t * 0.8;
  });
}

const GLYPH_VS = `attribute vec3 aVel; attribute float aGlyph; attribute float aDelay; attribute float aSize;
uniform float uT; uniform float uPx; varying float vA; varying float vG;
void main() {
  float t = max(uT - aDelay, 0.0);
  vec3 p = position + aVel * t + vec3(0.0, 0.0, 0.35 * t);
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = aSize * uPx / -mv.z;
  float life = clamp(t / 1.1, 0.0, 1.0);
  vA = (uT < aDelay) ? 0.0 : smoothstep(0.0, 0.05, t) * (1.0 - life);
  vG = aGlyph;
}`;
const GLYPH_FS = `uniform sampler2D uAtlas; uniform vec3 uColor; varying float vA; varying float vG;
void main() {
  float c = mod(vG, 8.0);
  float r = floor(vG / 8.0);
  vec2 uv = vec2((c + gl_PointCoord.x) / 8.0, 1.0 - (r + gl_PointCoord.y) / 8.0);
  float g = texture2D(uAtlas, uv).a;
  gl_FragColor = vec4(uColor * g * vA * 1.1, 1.0);
}`;

function glyphBurst(board, p, color, n, t0, spread = 1.0) {
  const pos = new Float32Array(n * 3);
  const vel = new Float32Array(n * 3);
  const glyph = new Float32Array(n);
  const delay = new Float32Array(n);
  const size = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const a = Math.random() * Math.PI * 2;
    const r = Math.random() * 0.04;
    pos.set([p.x + Math.cos(a) * r, p.y + Math.sin(a) * r, 0.02], i * 3);
    const v = (0.15 + Math.random() * 0.55) * spread;
    vel.set([Math.cos(a) * v, Math.sin(a) * v + 0.08, Math.random() * 0.3], i * 3);
    glyph[i] = Math.floor(Math.random() * 64);
    delay[i] = Math.random() * 0.25;
    size[i] = 0.018 + Math.random() * 0.03;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('aVel', new THREE.BufferAttribute(vel, 3));
  g.setAttribute('aGlyph', new THREE.BufferAttribute(glyph, 1));
  g.setAttribute('aDelay', new THREE.BufferAttribute(delay, 1));
  g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
  const mat = new THREE.ShaderMaterial({ vertexShader: GLYPH_VS, fragmentShader: GLYPH_FS, ...ADD,
    uniforms: { uT: { value: 0 }, uPx: { value: board.pixelScale() }, uAtlas: { value: board.atlas }, uColor: { value: new THREE.Color(color) } } });
  const pts = new THREE.Points(g, mat);
  pts.frustumCulled = false;
  return effect(board.board, [pts], t0, 1.5, (k, t) => {
    mat.uniforms.uT.value = t;
    mat.uniforms.uPx.value = board.pixelScale();
  });
}

const RAIN_FS = `uniform sampler2D uAtlas; uniform float uTime; uniform float uBoost; uniform vec3 uColor; varying vec2 vUv;
float h(float n) { return fract(sin(n) * 43758.5453); }
void main() {
  vec2 grid = vec2(78.0, 44.0);
  vec2 cell = floor(vUv * grid);
  vec2 f = fract(vUv * grid);
  float col = cell.x;
  float speed = 0.5 + h(col * 3.7) * 1.1;
  float head = mod(uTime * speed * 9.0 + h(col * 7.1) * 80.0, grid.y + 26.0);
  float row = grid.y - 1.0 - cell.y;
  float d = head - row;
  float trail = d > 0.0 ? exp(-d / 7.0) : 0.0;
  float hd = smoothstep(1.5, 0.0, abs(d));
  float gi = floor(h(col * 13.1 + cell.y * 1.7 + floor(uTime * (2.0 + 6.0 * h(cell.y + col)))) * 64.0);
  vec2 uv = vec2((mod(gi, 8.0) + f.x) / 8.0, 1.0 - (floor(gi / 8.0) + 1.0 - f.y) / 8.0);
  float g = texture2D(uAtlas, uv).a;
  vec3 c = mix(uColor, vec3(0.85, 1.0, 1.0), hd);
  float a = g * (trail * 0.5 + hd * 0.9) * (0.45 + uBoost) * (0.35 + 0.65 * h(col * 1.3));
  gl_FragColor = vec4(c * a, 1.0);
}`;

function cyberTheme(board) {
  const cyan = new THREE.Color(0x2ff3e0);
  const rainMat = new THREE.ShaderMaterial({ vertexShader: PLAIN_VS, fragmentShader: RAIN_FS, ...ADD,
    uniforms: { uAtlas: { value: board.atlas }, uTime: { value: 0 }, uBoost: { value: 0 }, uColor: { value: new THREE.Color(0x14c8b4) } } });
  const rain = new THREE.Mesh(new THREE.PlaneGeometry(9, 5.2), rainMat);
  rain.position.set(0.2, 0.2, -0.6);
  board.scene.add(rain);
  board.scene.background = new THREE.Color(0x021014);
  let boostT = -10;
  let boostAmp = 0;
  return {
    accent: 0x2ff3e0,
    light: 0x2ff3e0,
    boost(t0, amp = 1.4) { boostT = t0; boostAmp = amp; },
    hit({ kind, point, zones, t0, hit }) {
      const big = kind === 'T20' || kind === 'BULL' || kind === 'DBULL';
      const out = common(board, { kind, point, hit, t0 }, cyan, new THREE.Color(0x9ffcff));
      if (kind !== 'MISS') {
        out.push(...zoneGlow(board, zones, new THREE.Color(0x0c8f8a), t0, big ? 1.4 : 1.1, big ? 0.6 : 0.45));
        out.push(holoDisk(board, point, cyan, SIZE[kind], t0, big ? 1.6 : 1.3));
      }
      out.push(glowSprite(board, point, kind === 'MISS' ? new THREE.Color(0xff3040) : cyan, big ? 0.7 : 0.4, t0));
      if (kind !== 'MISS') out.push(glyphBurst(board, point, cyan, COUNT[kind], t0, big ? 1.5 : 1.0));
      if (big) {
        out.push(ringWave(board, point, cyan, 1.6, t0 + 0.04, 0.8, 0.008));
        out.push(ringWave(board, point, new THREE.Color(0xffffff), 1.1, t0, 0.5, 0.015));
        out.push(holoDisk(board, point, new THREE.Color(0x9ffcff), SIZE[kind] * 0.55, t0 + 0.12, 1.2));
      }
      boostT = t0;
      boostAmp = big ? 1.4 : kind === 'MISS' ? 0.2 : 0.6;
      return out;
    },
    frame(now) {
      rainMat.uniforms.uTime.value = now;
      const k = now - boostT;
      rainMat.uniforms.uBoost.value = k >= 0 ? boostAmp * Math.exp(-k * 2.2) : 0;
    },
    dispose() {
      board.scene.remove(rain);
      rain.geometry.dispose();
      rainMat.dispose();
    },
  };
}

// ------------------------------------------------------------------ thème NÉON HIKARI
const SPARK_VS = `attribute vec3 aVel; attribute vec3 aCol; attribute float aSize; attribute float aLife;
uniform float uT; uniform float uPx; varying vec3 vC; varying float vA;
void main() {
  float t = uT;
  float drag = (1.0 - exp(-2.6 * t)) / 2.6;
  vec3 p = position + aVel * drag + vec3(0.0, -0.9 * t * t, 0.0);
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  float life = clamp(t / aLife, 0.0, 1.0);
  gl_PointSize = aSize * uPx / -mv.z * (1.0 - 0.6 * life);
  vA = 1.0 - life;
  vC = aCol;
}`;
const SPARK_FS = `varying vec3 vC; varying float vA;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  float g = smoothstep(1.0, 0.0, d);
  gl_FragColor = vec4(vC * g * g * vA * 1.8, 1.0);
}`;

export function sparks(board, p, colors, n, t0, speed = 1.0) {
  const pos = new Float32Array(n * 3);
  const vel = new Float32Array(n * 3);
  const col = new Float32Array(n * 3);
  const size = new Float32Array(n);
  const life = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    pos.set([p.x, p.y, 0.02], i * 3);
    const a = Math.random() * Math.PI * 2;
    const v = (0.4 + Math.random() * 1.3) * speed;
    vel.set([Math.cos(a) * v, Math.sin(a) * v + 0.25, 0.2 + Math.random() * 0.9 * speed], i * 3);
    const c = colors[i % colors.length];
    col.set([c.r, c.g, c.b], i * 3);
    size[i] = 0.012 + Math.random() * 0.02;
    life[i] = 0.5 + Math.random() * 0.7;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('aVel', new THREE.BufferAttribute(vel, 3));
  g.setAttribute('aCol', new THREE.BufferAttribute(col, 3));
  g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
  g.setAttribute('aLife', new THREE.BufferAttribute(life, 1));
  const mat = new THREE.ShaderMaterial({ vertexShader: SPARK_VS, fragmentShader: SPARK_FS, ...ADD,
    uniforms: { uT: { value: 0 }, uPx: { value: board.pixelScale() } } });
  const pts = new THREE.Points(g, mat);
  pts.frustumCulled = false;
  return effect(board.board, [pts], t0, 1.3, (k, t) => {
    mat.uniforms.uT.value = t;
    mat.uniforms.uPx.value = board.pixelScale();
  });
}

const PILLAR_FS = `uniform vec3 uColor; uniform float uI; varying vec2 vUv;
void main() {
  float across = 1.0 - abs(vUv.x - 0.5) * 2.0;
  float along = pow(1.0 - vUv.y, 1.5);
  gl_FragColor = vec4(uColor * pow(across, 2.0) * along * uI, 1.0);
}`;

/** Pilier de lumière qui sort de la cible vers le joueur (deux plans croisés). */
function pillar(board, p, color, height, t0, dur = 0.8) {
  const mats = [];
  const g = new THREE.Group();
  for (let i = 0; i < 2; i++) {
    const mat = new THREE.ShaderMaterial({ vertexShader: PLAIN_VS, fragmentShader: PILLAR_FS, ...ADD, side: THREE.DoubleSide,
      uniforms: { uColor: { value: new THREE.Color(color) }, uI: { value: 0 } } });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.09, height), mat);
    m.rotation.x = Math.PI / 2;
    m.rotation.y = (i * Math.PI) / 2;
    m.position.z = height / 2;
    g.add(m);
    mats.push(mat);
  }
  g.position.set(p.x, p.y, 0.01);
  return effect(board.board, [g], t0, dur, (k) => {
    const v = k < 0.06 ? k / 0.06 : (1 - k) ** 2;
    mats.forEach((m) => { m.uniforms.uI.value = 2.2 * v; });
    g.scale.set(1 + 2 * k, 1 + 2 * k, 0.4 + 0.6 * Math.min(1, k * 6));
  });
}

/** Éclair en étoile à la surface de la cible (grosses touches). */
export function starLines(board, p, color, n, len, t0, dur = 0.6, wires = false) {
  const objs = [];
  for (let i = 0; i < n; i++) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1, wires ? 0.008 : 0.012), new THREE.MeshBasicMaterial({ color, opacity: 0, ...ADD }));
    const a = wires ? sectorAngle(ORDER[i % 20]) + Math.PI / 20 : (i / n) * Math.PI * 2 + Math.random() * 0.2;
    m.rotation.z = a;
    m.userData.a = a;
    m.position.set(p.x, p.y, 0.011);
    objs.push(m);
  }
  return effect(board.board, objs, t0, dur, (k) => {
    const e = 1 - (1 - k) ** 3;
    objs.forEach((m) => {
      const L = len * e;
      m.scale.x = L;
      m.position.set(p.x + (Math.cos(m.userData.a) * L) / 2, p.y + (Math.sin(m.userData.a) * L) / 2, 0.011);
      m.material.opacity = (1 - k) ** 1.3;
    });
  });
}

function neonTheme(board) {
  const cyan = new THREE.Color(0x39e6ff);
  const magenta = new THREE.Color(0xff3da8);
  const gold = new THREE.Color(0xffd23f);
  const white = new THREE.Color(0xffffff);
  board.scene.background = new THREE.Color(0x07040f);
  // fond : deux grandes lueurs cyan et magenta qui respirent derrière la cible
  const back = [];
  for (const [c, x, y] of [[cyan, 1.6, 0.9], [magenta, -1.7, -0.8]]) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: board.glow, color: c, opacity: 0.35, ...ADD }));
    s.position.set(x, y, -0.5);
    s.scale.setScalar(3.6);
    board.scene.add(s);
    back.push(s);
  }
  let pulseT = -10;
  return {
    accent: 0xff3da8,
    light: 0xff3da8,
    boost(t0) { pulseT = t0; },
    hit({ kind, point, color, zones, t0, hit }) {
      const big = kind === 'T20' || kind === 'BULL' || kind === 'DBULL';
      const pc = new THREE.Color(color);
      const out = common(board, { kind, point, hit, t0 }, magenta, cyan);
      if (kind !== 'MISS') out.push(...zoneGlow(board, zones, pc, t0, big ? 1.4 : 1.0, big ? 0.95 : 0.75));
      out.push(glowSprite(board, point, pc, big ? 0.8 : 0.45, t0, 0.8));
      if (kind !== 'MISS') {
        out.push(ringWave(board, point, magenta, SIZE[kind] * 1.6, t0, 0.65, 0.03));
        out.push(ringWave(board, point, cyan, SIZE[kind] * 2.2, t0 + 0.07, 0.75, 0.02));
        out.push(pillar(board, point, pc, big ? 0.7 : 0.32, t0, big ? 0.8 : 0.5));
        out.push(sparks(board, point, [pc, cyan, magenta, white], Math.round(COUNT[kind] * 0.8), t0, big ? 1.4 : 1.0));
      }
      if (big) {
        out.push(starLines(board, point, gold, 14, 1.2, t0 + 0.02, 0.6));
        out.push(ringWave(board, point, white, 1.9, t0 + 0.1, 0.9, 0.006));
      }
      pulseT = t0;
      return out;
    },
    frame(now) {
      const k = now - pulseT;
      const boost = k >= 0 ? 0.5 * Math.exp(-k * 2) : 0;
      back.forEach((s, i) => { s.material.opacity = 0.28 + 0.08 * Math.sin(now * 0.8 + i * 2) + boost; });
    },
    dispose() {
      back.forEach((s) => { board.scene.remove(s); s.material.dispose(); });
    },
  };
}

export const THEMES = {
  cyber: { label: 'CYBER', accent: 0x2ff3e0, create: cyberTheme },
  neon: { label: 'NÉON', accent: 0xff3da8, create: neonTheme },
};
