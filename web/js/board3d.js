// Cible 3D en direct (Three.js) : l'écran de jeu de la tablette, façon DARTSLIVE.
// Segments alvéolés, numéros, fléchettes plantées là où elles touchent, caméra qui plonge vers chaque
// fléchette, et effets nés à la surface de la cible (thèmes « cyber » et « néon », voir fx3dthemes.js).
// Le temps vient de fxClock (hitfx.js) : la même scène se filme image par image (tools/videos).
// Qualité « haute » : rendu HDR + halo lumineux + ombres (post3d.js) ; « éco » : rendu direct, plus léger.
// En « auto », la cible passe d'elle-même en éco si la tablette n'arrive pas à suivre.
import * as THREE from '../vendor/three/three.module.min.js';
import { RoomEnvironment } from '../vendor/three/RoomEnvironment.js';
import { fxClock } from './hitfx.js';
import { THEMES, glyphAtlas, sparks, ringWave, glowSprite } from './fx3dthemes.js';
import { Post } from './post3d.js';
import { title3d, loadLetters } from './titres3d.js';

export const ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5];
// rayons normalisés (1 = bord extérieur du double), mêmes valeurs que hikari/board.py
export const RADII = { DB: [0, 0.065], SB: [0.065, 0.135], SI: [0.135, 0.56], T: [0.56, 0.645], SO: [0.645, 0.905], D: [0.905, 1.0] };
const STEP = (2 * Math.PI) / 20;

const ease = {
  out3: (k) => 1 - (1 - k) ** 3,
  inOut: (k) => (k < 0.5 ? 4 * k * k * k : 1 - (-2 * k + 2) ** 3 / 2),
};
const clamp01 = (k) => Math.min(1, Math.max(0, k));
const GOLD = new THREE.Color(0xffc23d);
const RED = new THREE.Color(0xff2030);
const LEDS = 64;
// rayons des anneaux, du centre vers le bord (ordre de la vague d'allumage)
const RING_ORDER = ['DB', 'SB', 'SI', 'T', 'SO', 'D'];

/** Couleur d'une touche pour les anneaux de lumière : le numéro ou le bull, jamais un label. */
function zoneOf(label) {
  if (!label) return null;
  if (label === 'D-BULL' || label === 'DB') return { ring: 'DB', number: 25 };
  if (label === 'BULL' || label === 'SB') return { ring: 'SB', number: 25 };
  const m = /^([SDT])(\d+)$/.exec(label);
  return m ? { ring: m[1], number: +m[2] } : null;
}

/** Angle (radians, sens trigo) du milieu du secteur d'un numéro : le 20 en haut. */
export function sectorAngle(n) {
  return Math.PI / 2 - ORDER.indexOf(n) * STEP;
}

// ------------------------------------------------------------------ textures fabriquées au démarrage
function canvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return c;
}

/** Alvéoles en pyramide (cible soft-tip) : carte de normales + carte de relief clair/sombre. */
function dimpleTextures(cells = 8, size = 256) {
  const nc = canvas(size, size);
  const dc = canvas(size, size);
  const nx = nc.getContext('2d');
  const dx = dc.getContext('2d');
  const ni = nx.createImageData(size, size);
  const di = dx.createImageData(size, size);
  const cell = size / cells;
  const k = 0.95;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = ((x % cell) / cell) * 2 - 1;
      const v = ((y % cell) / cell) * 2 - 1;
      let n = [0, 0, 1];
      let shade = 0.55;
      const edge = Math.max(Math.abs(u), Math.abs(v));
      if (edge < 0.9) {                                   // une pyramide par alvéole, arête bien nette
        if (Math.abs(u) > Math.abs(v)) {
          n = [Math.sign(u) * k, 0, 1];
          shade = u > 0 ? 0.62 : 0.86;
        } else {
          n = [0, -Math.sign(v) * k, 1];
          shade = v > 0 ? 0.5 : 1.0;
        }
        shade *= 0.85 + 0.15 * (1 - edge);
      } else {
        shade = 0.25;                                     // rainure entre les alvéoles
      }
      const l = Math.hypot(n[0], n[1], n[2]);
      const i = (y * size + x) * 4;
      ni.data[i] = ((n[0] / l) * 0.5 + 0.5) * 255;
      ni.data[i + 1] = ((n[1] / l) * 0.5 + 0.5) * 255;
      ni.data[i + 2] = ((n[2] / l) * 0.5 + 0.5) * 255;
      ni.data[i + 3] = 255;
      const s = Math.round(shade * 255);
      di.data[i] = s; di.data[i + 1] = s; di.data[i + 2] = s; di.data[i + 3] = 255;
    }
  }
  nx.putImageData(ni, 0, 0);
  dx.putImageData(di, 0, 0);
  const normal = new THREE.CanvasTexture(nc);
  const detail = new THREE.CanvasTexture(dc);
  detail.colorSpace = THREE.SRGBColorSpace;
  for (const t of [normal, detail]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 4;
  }
  return { normal, detail };
}

/** Couronne des numéros, dessinée avec la police de l'appli. */
function numberRing(size = 2048) {
  const c = canvas(size, size);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  const draw = () => {
    const x = c.getContext('2d');
    x.clearRect(0, 0, size, size);
    const half = size / 2;
    const scale = half / 1.32;                             // le plan couvre ±1,32
    x.textAlign = 'center';
    x.textBaseline = 'middle';
    x.font = `italic 900 ${Math.round(0.12 * scale)}px Saira, 'Saira Condensed', sans-serif`;
    ORDER.forEach((n) => {
      const a = sectorAngle(n);
      const r = 1.09 * scale;
      x.save();
      x.translate(half + Math.cos(a) * r, half - Math.sin(a) * r);
      x.rotate(Math.PI / 2 - a);
      const g = x.createLinearGradient(0, -0.06 * scale, 0, 0.06 * scale);
      g.addColorStop(0, '#ffffff');
      g.addColorStop(0.55, '#c9d3dc');
      g.addColorStop(1, '#7d8a96');
      x.fillStyle = g;
      x.fillText(String(n), 0, 0);
      x.restore();
    });
    tex.needsUpdate = true;
  };
  draw();
  if (document.fonts && document.fonts.load) {
    document.fonts.load(`italic 900 64px Saira`).then(draw).catch(() => {});
  }
  return tex;
}

/** Halo rond (lueurs, faux « bloom » des points chauds). */
export function glowTexture(size = 128) {
  const c = canvas(size, size);
  const x = c.getContext('2d');
  const g = x.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  g.addColorStop(0, 'rgba(255,255,255,1)');
  g.addColorStop(0.2, 'rgba(255,255,255,0.55)');
  g.addColorStop(0.5, 'rgba(255,255,255,0.12)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, size, size);
  return new THREE.CanvasTexture(c);
}

// ------------------------------------------------------------------ géométrie
/** Secteur d'anneau en polaire, UV en mètres « déroulés » : les alvéoles gardent la même taille partout. */
function sectorGeometry(r0, r1, a0, a1, cellSize = 0.03) {
  const nr = Math.max(2, Math.ceil((r1 - r0) / 0.02));
  const na = Math.max(4, Math.ceil(((a1 - a0) * r1) / 0.02));
  const pos = [];
  const uv = [];
  const idx = [];
  for (let i = 0; i <= nr; i++) {
    const r = r0 + ((r1 - r0) * i) / nr;
    for (let j = 0; j <= na; j++) {
      const a = a0 + ((a1 - a0) * j) / na;
      pos.push(Math.cos(a) * r, Math.sin(a) * r, 0);
      uv.push(((a - a0) * Math.max(r, 0.05)) / cellSize, r / cellSize);
    }
  }
  for (let i = 0; i < nr; i++) {
    for (let j = 0; j < na; j++) {
      const p = i * (na + 1) + j;
      idx.push(p, p + na + 1, p + 1, p + 1, p + na + 1, p + na + 2);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

function makeDart(color) {
  const g = new THREE.Group();
  const steel = new THREE.MeshStandardMaterial({ color: 0xb8c0c8, metalness: 1, roughness: 0.28 });
  const grip = new THREE.MeshStandardMaterial({ color: 0x5d646c, metalness: 1, roughness: 0.42 });
  const tipM = new THREE.MeshStandardMaterial({ color: 0x14161a, metalness: 0, roughness: 0.4 });
  const shaftM = new THREE.MeshStandardMaterial({ color: 0x0d0f12, metalness: 0.3, roughness: 0.3 });
  const col = new THREE.Color(color);
  const flightM = new THREE.MeshStandardMaterial({ color: col, emissive: col, emissiveIntensity: 0.35, metalness: 0.1,
    roughness: 0.35, side: THREE.DoubleSide, transparent: true, opacity: 0.95 });
  // l'axe de la fléchette est +Z (la pointe en 0, l'empennage vers la caméra)
  const add = (geo, mat, z) => {
    const m = new THREE.Mesh(geo, mat);
    m.rotation.x = Math.PI / 2;
    m.position.z = z;
    g.add(m);
    return m;
  };
  add(new THREE.CylinderGeometry(0.009, 0.0025, 0.11, 16), tipM, 0.055);
  add(new THREE.CylinderGeometry(0.02, 0.013, 0.04, 24), steel, 0.13);
  for (let i = 0; i < 6; i++) add(new THREE.CylinderGeometry(0.021, 0.021, 0.012, 24), i % 2 ? grip : steel, 0.16 + i * 0.016);
  add(new THREE.CylinderGeometry(0.016, 0.02, 0.05, 24), steel, 0.27);
  add(new THREE.CylinderGeometry(0.009, 0.011, 0.2, 12), shaftM, 0.39);
  const shape = new THREE.Shape();
  shape.moveTo(0, 0);
  shape.lineTo(0.075, 0.07);
  shape.lineTo(0.075, 0.2);
  shape.lineTo(0, 0.17);
  shape.lineTo(0, 0);
  const fg = new THREE.ShapeGeometry(shape);
  for (let i = 0; i < 4; i++) {
    const f = new THREE.Mesh(fg, flightM);
    const holder = new THREE.Group();
    holder.add(f);
    f.rotation.set(Math.PI / 2, 0, 0);
    holder.rotation.z = (i * Math.PI) / 2;
    holder.position.z = 0.33;
    g.add(holder);
  }
  g.traverse((m) => { if (m.isMesh) m.castShadow = true; });
  g.userData.flightM = flightM;
  return g;
}

const STREAK_FS = `uniform vec3 uColor; uniform float uI; varying vec2 vUv;
void main() {
  float across = 1.0 - abs(vUv.x - 0.5) * 2.0;
  gl_FragColor = vec4(uColor * pow(across, 3.0) * pow(vUv.y, 2.0) * uI, 1.0);
}`;
const PLAIN_VS = `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;

/** Traînée de lumière derrière une fléchette en vol (deux plans croisés le long de l'axe). */
function makeStreak(color) {
  const g = new THREE.Group();
  const mat = new THREE.ShaderMaterial({ vertexShader: PLAIN_VS, fragmentShader: STREAK_FS, transparent: true, depthWrite: false,
    blending: THREE.AdditiveBlending, side: THREE.DoubleSide, uniforms: { uColor: { value: new THREE.Color(color) }, uI: { value: 0 } } });
  for (let i = 0; i < 2; i++) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.035, 1), mat);
    m.rotation.x = -Math.PI / 2;                       // le long de +Z, la pointe (v=1) côté cible
    m.rotation.y = (i * Math.PI) / 2;
    m.position.z = 0.5;
    const h = new THREE.Group();
    h.add(m);
    g.add(h);
  }
  g.userData.mat = mat;
  return g;
}

// ------------------------------------------------------------------ la scène
export class Board3D {
  constructor(canvasEl, { theme = 'cyber', quality = 'auto' } = {}) {
    this.canvas = canvasEl;
    const r = new THREE.WebGLRenderer({ canvas: canvasEl, antialias: true, alpha: false, powerPreference: 'high-performance' });
    r.setPixelRatio(1);
    r.outputColorSpace = THREE.SRGBColorSpace;
    r.toneMapping = THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = 1.05;
    r.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer = r;
    this.qualityPref = quality;
    this.quality = quality === 'eco' ? 'eco' : 'haute';
    this.perf = { n: 0, sum: 0, last: 0, since: 0 };
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x03060c);
    this.scene = scene;
    const pm = new THREE.PMREMGenerator(r);
    scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.55;

    this.camera = new THREE.PerspectiveCamera(36, canvasEl.width / canvasEl.height, 0.02, 60);
    scene.add(this.camera);                                       // les titres 3D sont accrochés à la caméra
    this.camScript = null;
    this.post = null;
    this.fxs = { flash: [], glitch: { t0: -9, amp: 0, dur: 1 }, chroma: { t0: -9, amp: 0 } };
    this.view = { pos: new THREE.Vector3(-0.42, -0.95, 2.55), look: new THREE.Vector3(0.06, 0.12, 0) };
    this.camFrom = { pos: this.view.pos.clone(), look: this.view.look.clone() };
    this.camTo = this.camFrom;
    this.camT0 = 0;
    this.camDur = 0.01;
    this.camBack = Infinity;
    this.shake = { amp: 0, t0: 0, dur: 0 };

    scene.add(new THREE.HemisphereLight(0x9fc8ff, 0x0a0c12, 0.6));
    const key = new THREE.DirectionalLight(0xfff2e0, 2.2);
    key.position.set(-1.8, 2.4, 3.0);
    key.castShadow = true;                                        // ombre des fléchettes sur la cible
    key.shadow.mapSize.set(1024, 1024);
    Object.assign(key.shadow.camera, { left: -1.4, right: 1.4, top: 1.4, bottom: -1.4, near: 1, far: 8 });
    key.shadow.bias = -0.0004;
    key.shadow.normalBias = 0.004;
    key.shadow.radius = 3;
    scene.add(key);
    this.key = key;
    this.rim = new THREE.PointLight(0x39e6ff, 3.0, 6, 1.6);
    this.rim.position.set(2.0, 1.2, 1.2);
    scene.add(this.rim);
    this.rim2 = new THREE.PointLight(0xff3da8, 2.0, 6, 1.6);
    this.rim2.position.set(-2.2, -1.4, 1.0);
    scene.add(this.rim2);
    this.hitLight = new THREE.PointLight(0x39e6ff, 0, 1.6, 1.4);
    scene.add(this.hitLight);

    this.atlas = glyphAtlas();
    this.glow = glowTexture();
    this.board = new THREE.Group();
    scene.add(this.board);
    this.zones = {};
    this.buildBoard();
    this.buildLeds();
    this.darts = [];
    this.leaving = [];
    this.effects = [];
    this.targets = null;
    this.playerColor = null;
    this.setTheme(theme);
    this.setQuality(this.quality);
    loadLetters();
    if (typeof ResizeObserver !== 'undefined') {
      this.ro = new ResizeObserver(() => this.resize());
      this.ro.observe(canvasEl);
    }
  }

  buildBoard() {
    const { normal, detail } = dimpleTextures();
    const mats = {};
    const mat = (hex) => {
      if (!mats[hex]) {
        mats[hex] = new THREE.MeshStandardMaterial({ color: hex, map: detail, normalMap: normal,
          normalScale: new THREE.Vector2(0.9, 0.9), roughness: 0.62, metalness: 0.0 });
      }
      return mats[hex];
    };
    const col = { light: 0x9aa7ad, dark: 0x2c3338, red: 0xc8222c, blue: 0x2346c8, bullRed: 0xc8222c, bullDark: 0x15181c };
    ORDER.forEach((n, i) => {
      const mid = sectorAngle(n);
      const a0 = mid - STEP / 2;
      const a1 = mid + STEP / 2;
      const even = i % 2 === 0;
      const parts = [['SI', even ? col.dark : col.light], ['T', even ? col.red : col.blue], ['SO', even ? col.dark : col.light],
        ['D', even ? col.red : col.blue]];
      for (const [ring, c] of parts) {
        const [r0, r1] = RADII[ring];
        const geo = sectorGeometry(r0 + 0.004, r1 - 0.004, a0 + 0.004 / ((r0 + r1) / 2), a1 - 0.004 / ((r0 + r1) / 2));
        const m = new THREE.Mesh(geo, mat(c));
        m.position.z = 0.004;
        m.receiveShadow = true;
        this.board.add(m);
        this.zones[`${ring}${n}`] = geo;
      }
    });
    const sb = sectorGeometry(RADII.SB[0] + 0.003, RADII.SB[1] - 0.003, 0, Math.PI * 2);
    const db = sectorGeometry(0, RADII.DB[1] - 0.003, 0, Math.PI * 2);
    [[sb, col.bullRed, 'SB'], [db, col.bullDark, 'DB']].forEach(([g, c, z]) => {
      const m = new THREE.Mesh(g, mat(c));
      m.position.z = 0.004;
      m.receiveShadow = true;
      this.board.add(m);
      this.zones[z] = g;
    });
    // araignée : fils sombres entre les cases (relief)
    const wire = new THREE.MeshStandardMaterial({ color: 0x1a1d22, metalness: 0.85, roughness: 0.32 });
    for (const r of [RADII.DB[1], RADII.SB[1], RADII.SI[1], RADII.T[1], RADII.SO[1], RADII.D[1]]) {
      const t = new THREE.Mesh(new THREE.TorusGeometry(r, 0.0055, 6, 160), wire);
      t.position.z = 0.006;
      this.board.add(t);
    }
    for (let i = 0; i < 20; i++) {
      const a = sectorAngle(ORDER[i]) + STEP / 2;
      const len = RADII.D[1] - RADII.SB[1];
      const b = new THREE.Mesh(new THREE.BoxGeometry(len, 0.009, 0.012), wire);
      const rm = (RADII.D[1] + RADII.SB[1]) / 2;
      b.position.set(Math.cos(a) * rm, Math.sin(a) * rm, 0.006);
      b.rotation.z = a;
      this.board.add(b);
    }
    // fond de cible, couronne des numéros, cadre
    const base = new THREE.Mesh(new THREE.CircleGeometry(1.2, 96),
      new THREE.MeshStandardMaterial({ color: 0x0b0d11, roughness: 0.5, metalness: 0.2 }));
    base.position.z = -0.002;
    base.receiveShadow = true;
    this.board.add(base);
    const nums = new THREE.Mesh(new THREE.PlaneGeometry(2.64, 2.64),
      new THREE.MeshStandardMaterial({ map: numberRing(), transparent: true, metalness: 0.35, roughness: 0.45, depthWrite: false,
        envMapIntensity: 0.7 }));
    nums.position.z = 0.003;
    nums.receiveShadow = true;
    this.board.add(nums);
    const bezel = new THREE.Mesh(new THREE.TorusGeometry(1.24, 0.06, 24, 160),
      new THREE.MeshStandardMaterial({ color: 0x0e1116, roughness: 0.18, metalness: 0.6 }));
    bezel.position.z = 0.02;
    this.board.add(bezel);
    const accent = new THREE.Mesh(new THREE.TorusGeometry(1.305, 0.008, 8, 200),
      new THREE.MeshBasicMaterial({ color: 0x39e6ff }));
    accent.position.z = 0.045;
    this.accent = accent;
    this.board.add(accent);
    const cabinet = new THREE.Mesh(new THREE.CircleGeometry(1.75, 96),
      new THREE.MeshStandardMaterial({ color: 0x070a12, roughness: 0.7, metalness: 0.3 }));
    cabinet.position.z = -0.03;
    this.board.add(cabinet);
  }

  /** Anneau de LED autour de la cible (comme sur la borne) : il respire, réagit aux touches, prend la couleur du joueur. */
  buildLeds() {
    const geo = new THREE.SphereGeometry(0.017, 10, 8);
    geo.scale(1, 1, 0.55);
    const leds = new THREE.InstancedMesh(geo, new THREE.MeshBasicMaterial({ color: 0xffffff }), LEDS);
    const halo = new Float32Array(LEDS * 3);
    const hcol = new Float32Array(LEDS * 3);
    const m = new THREE.Matrix4();
    this.ledAngles = [];
    for (let i = 0; i < LEDS; i++) {
      const a = Math.PI / 2 - (i / LEDS) * Math.PI * 2;
      this.ledAngles.push(a);
      m.makeTranslation(Math.cos(a) * 1.24, Math.sin(a) * 1.24, 0.083);
      leds.setMatrixAt(i, m);
      leds.setColorAt(i, new THREE.Color(0, 0, 0));
      halo.set([Math.cos(a) * 1.24, Math.sin(a) * 1.24, 0.09], i * 3);
    }
    this.board.add(leds);
    const hg = new THREE.BufferGeometry();
    hg.setAttribute('position', new THREE.BufferAttribute(halo, 3));
    hg.setAttribute('color', new THREE.BufferAttribute(hcol, 3));
    const pts = new THREE.Points(hg, new THREE.PointsMaterial({ map: this.glow, size: 0.11, vertexColors: true, transparent: true,
      depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.55 }));
    this.board.add(pts);
    this.leds = { mesh: leds, halo: hcol, haloGeo: hg, base: new THREE.Color(0x2ff3e0), fill: null, layers: [] };
  }

  /** Effet sur l'anneau de LED : hit (vague depuis un angle), flash, chase, blink, rainbow, fire. */
  ledFx(kind, { color = 0xffffff, angle = Math.PI / 2, t0 = fxClock.now(), dur = 1.2, amp = 1 } = {}) {
    this.leds.layers.push({ kind, color: new THREE.Color(color), angle, t0, dur, amp });
  }

  updateLeds(now) {
    const L = this.leds;
    const c = new THREE.Color();
    const tmp = new THREE.Color();
    L.layers = L.layers.filter((l) => now - l.t0 < l.dur + 0.5);
    const fill = L.fill;
    for (let i = 0; i < LEDS; i++) {
      const a = this.ledAngles[i];
      // fond : couleur du joueur (remplissage en balayage depuis le haut), comète lente
      let base = L.base;
      if (fill) {
        const k = clamp01((now - fill.t0) / 0.6);
        const pos = Math.min(i, LEDS - i) / (LEDS / 2);        // 0 en haut, 1 en bas, des deux côtés
        base = pos <= k ? fill.to : fill.from;
      }
      const ph = ((((i / LEDS - now * 0.09) % 1) + 1) % 1) - 0.5;
      const comet = Math.exp(-(ph * ph) / 0.004);
      c.copy(base).multiplyScalar(0.55 + 1.1 * comet);
      for (const l of L.layers) {
        const t = now - l.t0;
        if (t < 0) continue;
        let v = 0;
        let col = l.color;
        const env = t < l.dur ? 1 : Math.max(0, 1 - (t - l.dur) / 0.5);
        if (l.kind === 'hit') {
          let d = Math.abs(a - l.angle) % (Math.PI * 2);
          if (d > Math.PI) d = Math.PI * 2 - d;
          const front = t * 6;
          v = (Math.exp(-((d - front) ** 2) / 0.06) * 3.2 + (d < 0.25 ? 2.5 * Math.exp(-t * 4) : 0)) * Math.exp(-t * 1.8);
        } else if (l.kind === 'flash') {
          v = 3 * Math.exp(-t * 2.6);
        } else if (l.kind === 'chase') {
          v = (0.5 + 0.5 * Math.sin(i * 0.55 - t * 16)) ** 6 * 4 * env;
        } else if (l.kind === 'blink') {
          v = t < l.dur && Math.floor(t * 7) % 2 === 0 ? 3.5 : 0;
        } else if (l.kind === 'rainbow') {
          col = tmp.setHSL((i / LEDS + t * 0.7) % 1, 1, 0.55);
          v = 2.6 * env * (0.6 + 0.4 * Math.sin(i * 0.8 - t * 14));
        } else if (l.kind === 'fire') {
          const f = 0.5 + 0.5 * Math.sin(i * 1.7 + t * 23) * Math.sin(i * 0.43 - t * 11);
          col = tmp.setRGB(1, 0.25 + 0.4 * f, 0.03);
          v = 3 * f * env;
        } else if (l.kind === 'spin') {
          const head = ((t * 1.6) % 1) * LEDS;
          const d = (head - i + LEDS) % LEDS;
          v = Math.exp(-d / 5) * 4 * env;
        }
        if (v > 0) c.r += col.r * v * l.amp, c.g += col.g * v * l.amp, c.b += col.b * v * l.amp;
      }
      L.mesh.setColorAt(i, c);
      L.halo[i * 3] = Math.min(c.r, 3) * 0.6;
      L.halo[i * 3 + 1] = Math.min(c.g, 3) * 0.6;
      L.halo[i * 3 + 2] = Math.min(c.b, 3) * 0.6;
    }
    L.mesh.instanceColor.needsUpdate = true;
    L.haloGeo.attributes.color.needsUpdate = true;
  }

  setTheme(name) {
    if (this.theme && this.theme.dispose) this.theme.dispose();
    const T = THEMES[name] || THEMES.cyber;
    this.themeName = THEMES[name] ? name : 'cyber';
    this.theme = T.create(this);
    this.accent.material.color.set(this.playerColor || T.accent);
    if (!this.playerColor) this.leds.base.set(T.accent);
  }

  /** haute : HDR + halo + ombres ; eco : rendu direct, sans ombres, moins de pixels. */
  setQuality(q) {
    if (q === 'haute' && !Post.supported(this.renderer)) q = 'eco';
    this.quality = q;
    const hdr = q === 'haute';
    this.renderer.shadowMap.enabled = hdr;
    this.key.castShadow = hdr;
    this.scene.traverse((m) => { if (m.material) m.material.needsUpdate = true; });
    if (hdr && !this.post) this.post = new Post(this.renderer);
    if (!hdr && this.post) {
      this.post.dispose();
      this.post = null;
    }
    this.resize();
  }

  /** Taille des points (caractères, étincelles) : pixels par unité à 1 m de la caméra. */
  pixelScale() {
    return this.canvas.height / (2 * Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2)));
  }

  /** Le canvas suit sa taille à l'écran (densité de pixels plafonnée : ~1,5 Mpx, la tablette reste fluide). */
  resize() {
    const c = this.canvas;
    const w = c.clientWidth;
    const h = c.clientHeight;
    if (w && h) {
      const budget = this.quality === 'eco' ? 0.95e6 : 1.5e6;
      const k = Math.min(window.devicePixelRatio || 1, Math.sqrt(budget / (w * h)));
      c.width = Math.round(w * k);
      c.height = Math.round(h * k);
    }
    this.renderer.setSize(c.width, c.height, false);
    if (this.post) this.post.setSize(c.width, c.height, 4);
    this.camera.aspect = c.width / c.height;
    this.camera.updateProjectionMatrix();
  }

  /** Point d'impact sur la cible pour une touche (avec un peu de hasard dans la case). */
  pointFor(hit, seed = Math.random()) {
    const rnd = (k) => {
      const v = Math.sin((seed + k) * 12.9898) * 43758.5453;
      return v - Math.floor(v);
    };
    if (!hit || hit.ring === 'MISS') {                          // à côté : dans la couronne, sur le haut (visible)
      const a = Math.PI / 2 + (rnd(1) - 0.5) * 2.6;
      return new THREE.Vector3(Math.cos(a) * 1.12, Math.sin(a) * 1.12, 0.004);
    }
    let ring = hit.ring;
    if (ring === 'S') ring = rnd(2) < 0.5 ? 'SI' : 'SO';
    if (ring === 'DB' || ring === 'SB') {
      const [r0, r1] = RADII[ring];
      const r = r0 + (r1 - r0) * (0.25 + 0.5 * rnd(3));
      const a = rnd(4) * Math.PI * 2;
      return new THREE.Vector3(Math.cos(a) * r, Math.sin(a) * r, 0.004);
    }
    const [r0, r1] = RADII[ring];
    const r = r0 + (r1 - r0) * (0.3 + 0.4 * rnd(5));
    const a = sectorAngle(hit.number) + (rnd(6) - 0.5) * STEP * 0.55;
    return new THREE.Vector3(Math.cos(a) * r, Math.sin(a) * r, 0.004);
  }

  zoneGeometries(hit) {
    if (!hit || hit.ring === 'MISS') return [];
    if (hit.ring === 'SB' || hit.ring === 'DB') return [this.zones[hit.ring]];
    if (hit.ring === 'S') return [this.zones[`SI${hit.number}`], this.zones[`SO${hit.number}`]];
    return [this.zones[`${hit.ring}${hit.number}`]].filter(Boolean);
  }

  /** Une fléchette arrive en vol, se plante, la caméra plonge vers elle, l'effet du thème naît au point d'impact. */
  hit(hit, color = '#39e6ff', { animate = true } = {}) {
    const now = fxClock.now();
    const p = this.pointFor(hit);
    const dart = makeDart(color);
    const dir = new THREE.Vector3(0.22 + (Math.random() - 0.5) * 0.12, 0.3 + (Math.random() - 0.5) * 0.1, 1).normalize();
    dart.position.copy(p);
    dart.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), dir);
    dart.userData = { ...dart.userData, p, dir, t0: animate ? now : now - 10, wob: (Math.random() - 0.5) * 0.4,
      spin: Math.random() * Math.PI * 2, hit };
    this.board.add(dart);
    this.darts.push(dart);
    if (!animate) return;
    const streak = makeStreak(color);
    streak.quaternion.copy(dart.quaternion);
    streak.position.copy(p);
    streak.visible = false;
    this.board.add(streak);
    dart.userData.streak = streak;
    const T = 0.14;                                              // durée du vol visible
    const kind = !hit || hit.ring === 'MISS' ? 'MISS' : hit.code === 'T20' ? 'T20' : hit.ring === 'DB' ? 'DBULL'
      : hit.ring === 'SB' ? 'BULL' : hit.family || 'S';
    const big = kind === 'T20' || kind === 'BULL' || kind === 'DBULL';
    // caméra : plonge de biais vers la fléchette (plus près et plus lentement pour les grosses), puis revient
    if (kind !== 'MISS' && !this.camScript) {
      const d = big ? 0.9 : kind === 'S' ? 1.25 : 1.05;
      const off = new THREE.Vector3(-0.38, -0.62, 1.0).normalize().multiplyScalar(d);
      this.moveCamera({ pos: p.clone().add(off), look: p.clone().add(new THREE.Vector3(0.03, 0.05, 0.05)) }, big ? 0.5 : 0.38, now + 0.02);
      this.camBack = now + (big ? 1.75 : kind === 'S' ? 1.1 : 1.35);
    }
    const ti = now + T;
    if (big) this.shake = { amp: kind === 'DBULL' ? 0.024 : 0.017, t0: ti, dur: 0.5 };
    else if (kind === 'T' || kind === 'D') this.shake = { amp: 0.008, t0: ti, dur: 0.28 };
    else if (kind === 'MISS') this.shake = { amp: 0.006, t0: ti, dur: 0.2 };
    this.hitLight.position.set(p.x, p.y, 0.25);
    this.hitT0 = ti;
    const tc = new THREE.Color(this.theme.light || 0x39e6ff);
    this.ledFx('hit', { color: kind === 'MISS' ? RED : big ? tc.clone().lerp(new THREE.Color(1, 1, 1), 0.3) : tc,
      angle: Math.atan2(p.y, p.x), t0: ti, dur: 1, amp: big ? 1.3 : kind === 'S' ? 0.6 : 1 });
    if (big) {
      this.flash(0.12, this.theme.light || 0x39e6ff, ti, 6);
      this.fxs.chroma = { t0: ti, amp: 0.006 };
    } else if (kind !== 'S') this.fxs.chroma = { t0: ti, amp: 0.003 };
    this.effects.push(...this.theme.hit({ kind, point: p, color, zones: this.zoneGeometries(hit), t0: ti, hit }));
  }

  clearDarts() {
    for (const d of this.darts) this.dropDart(d);
    this.darts = [];
  }

  dropDart(d) {
    this.board.remove(d);
    if (d.userData.streak) this.board.remove(d.userData.streak);
  }

  removeLastDart() {
    const d = this.darts.pop();
    if (d) this.dropDart(d);
  }

  // ------------------------------------------------------------------ effets plein écran (post-traitement)
  flash(amp, color = 0xffffff, t0 = fxClock.now(), decay = 3) {
    this.fxs.flash.push({ amp, color: new THREE.Color(color), t0, decay });
  }

  glitch(amp = 1, dur = 0.9, t0 = fxClock.now()) {
    this.fxs.glitch = { t0, amp, dur };
  }

  // ------------------------------------------------------------------ caméra
  moveCamera(target, dur, t0 = fxClock.now()) {
    this.camFrom = this.currentCam(t0);
    this.camTo = target;
    this.camT0 = t0;
    this.camDur = dur;
  }

  currentCam(now) {
    if (this.camScript) return this.camScript.last || this.camScript.fn(0);
    const k = Math.min(1, Math.max(0, (now - this.camT0) / this.camDur));
    const e = ease.inOut(k);
    return { pos: this.camFrom.pos.clone().lerp(this.camTo.pos, e), look: this.camFrom.look.clone().lerp(this.camTo.look, e) };
  }

  /** Mouvement de caméra scénarisé (fn(k) -> {pos, look}) ; à la fin, retour en douceur sur toute la cible. */
  cameraScript(dur, fn, t0 = fxClock.now(), back = 0.9, blend = 0.22) {
    const from = this.currentCam(t0);
    this.camScript = { t0, dur, fn, from, back, blend, last: null };
    this.camBack = Infinity;
  }

  /** Point de vue autour de la cible : angle autour de son axe, recul, hauteur (vue d'ensemble = 0, 1, 0). */
  orbit(angle, dist = 1, lift = 0, look = this.view.look) {
    const off = this.view.pos.clone().sub(this.view.look).multiplyScalar(dist);
    off.applyAxisAngle(new THREE.Vector3(0, 0, 1), angle);
    off.z += lift;
    return { pos: look.clone().add(off), look: look.clone() };
  }

  // ------------------------------------------------------------------ grands moments
  /** Début de partie : la caméra arrive de loin en tournant, la cible s'allume en spirale, GAME ON. */
  intro(sub = '') {
    const t0 = fxClock.now();
    const from = this.orbit(-1.25, 2.6, 1.2);
    this.cameraScript(2.7, (k) => {
      const e = ease.out3(k);
      const o = this.orbit(-1.25 * (1 - e), 1 + 1.6 * (1 - e) ** 2, 1.2 * (1 - e) ** 2);
      return k === 0 ? from : o;
    }, t0, 0.01, 0);
    this.sweep(this.theme.light || 0x39e6ff, t0 + 0.5, { spiral: true, dur: 0.5, peak: 0.75 });
    this.ledFx('spin', { color: this.theme.light || 0x39e6ff, t0: t0 + 0.2, dur: 1.6, amp: 1 });
    this.ledFx('flash', { color: 0xffffff, t0: t0 + 2.0, dur: 0.6, amp: 0.8 });
    this.flash(0.18, this.theme.light || 0x39e6ff, t0 + 2.0, 4);
    if (this.theme.boost) this.theme.boost(t0 + 1.9, 1.6);
    this.addTitle(['GAME ON', sub], { style: 'neon', color: this.theme.light || 0x39e6ff, t0: t0 + 1.75, dur: 2.0, enter: 'rise' });
  }

  /** Joueur suivant : on retire les fléchettes, la caméra balaie, l'anneau prend la couleur du joueur. */
  playerChange(color) {
    const t0 = fxClock.now();
    this.darts.forEach((d, i) => { d.userData.out = t0 + i * 0.07; this.leaving.push(d); });
    this.darts = [];
    const col = new THREE.Color(color);
    this.leds.fill = { t0: t0 + 0.25, from: this.leds.fill ? this.leds.fill.to.clone() : this.leds.base.clone(), to: col };
    this.playerColor = color;
    this.accent.material.color.set(color);
    const side = this.flipSide = !this.flipSide;
    this.cameraScript(1.5, (k) => {
      const w = Math.sin(Math.PI * ease.inOut(k));
      return this.orbit((side ? 1 : -1) * 0.42 * w, 1 + 0.18 * w, 0.25 * w);
    }, t0, 0.01);
    this.ledFx('flash', { color, t0: t0 + 0.5, dur: 0.4, amp: 0.7 });
    this.flash(0.18, color, t0 + 0.55, 4);
    this.sweep(color, t0 + 0.45, { spiral: true, dur: 0.35, peak: 0.35, speed: 0.4 });
  }

  /** BUST : image qui saute, rouge, les fléchettes tombent de la cible. */
  bust() {
    const t0 = fxClock.now();
    this.camBack = t0 + 0.05;
    this.glitch(1, 1.0, t0);
    this.flash(0.9, RED, t0, 3.5);
    this.shake = { amp: 0.035, t0, dur: 0.7 };
    this.ledFx('blink', { color: RED, t0, dur: 1.3, amp: 1 });
    this.sweep(RED, t0, { dur: 0.6, peak: 0.55 });
    this.darts.forEach((d, i) => {
      d.userData.fall = { t0: t0 + 0.12 + i * 0.09, v: new THREE.Vector3((Math.random() - 0.5) * 0.6, 0.15 + Math.random() * 0.2, 0.5 + Math.random() * 0.3),
        spin: new THREE.Vector3((Math.random() - 0.5) * 9, (Math.random() - 0.5) * 9, (Math.random() - 0.5) * 4) };
      this.leaving.push(d);
    });
    this.darts = [];
    this.addTitle('BUST', { style: 'red', t0: t0 + 0.08, dur: 1.9, enter: 'shake', cap: 0.3 });
  }

  /** GAME SHOT : la caméra tourne autour de la cible depuis la dernière fléchette, vague d'or, titre. */
  gameshot(color, final = false) {
    const t0 = fxClock.now();
    const last = this.darts[this.darts.length - 1];
    const p = last ? last.userData.p.clone() : new THREE.Vector3();
    const start = this.currentCam(t0);
    this.cameraScript(3.4, (k) => {
      const e = ease.inOut(k);
      const look = p.clone().lerp(new THREE.Vector3(0, 0.05, 0), ease.out3(k));
      const o = this.orbit(-0.2 + 1.15 * e, 0.62 + 0.42 * e, 0.35 * Math.sin(Math.PI * k), look);
      const kin = clamp01(k / 0.12);
      return { pos: start.pos.clone().lerp(o.pos, ease.out3(kin)), look: start.look.clone().lerp(o.look, ease.out3(kin)) };
    }, t0, 1.0, 0);
    this.flash(0.25, GOLD, t0 + 0.05, 3.5);
    this.fxs.chroma = { t0, amp: 0.008 };
    this.ledFx('chase', { color: GOLD, t0, dur: 3.2, amp: 1 });
    this.ledFx('flash', { color: 0xffffff, t0, dur: 0.5, amp: 1 });
    for (let i = 0; i < 3; i++) this.effects.push(ringWave(this, p, i === 1 ? new THREE.Color(1, 1, 1) : GOLD, 2.6, t0 + i * 0.16, 1.2, 0.012));
    this.effects.push(sparks(this, p, [GOLD, new THREE.Color(1, 0.9, 0.6), new THREE.Color(1, 1, 1)], 260, t0 + 0.02, 1.6));
    this.effects.push(glowSprite(this, p, GOLD, 1.6, t0, 1.2));
    this.sweep(GOLD, t0 + 0.1, { from: p, dur: 0.6, peak: 0.8, speed: 0.9 });
    if (this.theme.boost) this.theme.boost(t0, 2);
    this.addTitle(['GAME SHOT', final ? 'AND THE MATCH' : ''], { style: 'gold', t0: t0 + 0.3, dur: 2.9 });
  }

  /** Award (TON 80, HAT TRICK…) : la caméra recule, les fléchettes s'allument une à une, titre en or. */
  award(label, sub = '') {
    const t0 = fxClock.now();
    const start = this.currentCam(t0);
    this.cameraScript(3.3, (k) => {
      const kin = ease.out3(clamp01(k / 0.25));
      const o = this.orbit(0.3 * Math.sin(k * 2.2), 1.05 - 0.05 * k, -0.35 + 0.25 * k);
      return { pos: start.pos.clone().lerp(o.pos, kin), look: start.look.clone().lerp(o.look, kin) };
    }, t0, 0.9, 0);
    this.darts.forEach((d, i) => {
      const tt = t0 + 0.25 + i * 0.18;
      this.effects.push(glowSprite(this, d.userData.p, GOLD, 0.6, tt, 1.6));
      this.effects.push(ringWave(this, d.userData.p, GOLD, 0.7, tt, 0.8, 0.02));
      d.userData.glow = tt;
    });
    this.ledFx('rainbow', { t0: t0 + 0.2, dur: 2.8 });
    this.flash(0.28, GOLD, t0 + 0.55, 3.5);
    this.effects.push(sparks(this, new THREE.Vector3(0, 0, 0.1), [GOLD, new THREE.Color(1, 1, 1)], 200, t0 + 0.55, 1.8));
    if (this.theme.boost) this.theme.boost(t0 + 0.5, 1.6);
    this.addTitle([label, sub], { style: 'gold', t0: t0 + 0.5, dur: 2.8 });
  }

  /** Total du tour en relief (et « NO SCORE »). */
  score(total, tier) {
    const t0 = fxClock.now();
    if (tier === 0) {
      this.addTitle('NO SCORE', { style: 'dim', t0, dur: 1.5, enter: 'rise', width: 0.8 });
      return;
    }
    const style = tier >= 3 ? 'gold' : 'chrome';
    this.addTitle([String(total), tier >= 3 ? 'BELLE VOLÉE' : 'CE TOUR'], { style, t0, dur: tier >= 3 ? 1.9 : 1.5, cap: tier >= 3 ? 0.27 : 0.21 });
    this.ledFx(tier >= 3 ? 'chase' : 'flash', { color: tier >= 3 ? GOLD : this.leds.base, t0, dur: 1.2, amp: 0.8 });
    if (tier >= 3) {
      this.flash(0.35, GOLD, t0 + 0.1, 4);
      this.effects.push(sparks(this, new THREE.Vector3(0, 0, 0.1), [GOLD, new THREE.Color(1, 1, 1)], 120, t0 + 0.1, 1.3));
    }
  }

  onFire(color) {
    const t0 = fxClock.now();
    this.addTitle(['ON FIRE', ''], { style: 'fire', t0, dur: 2.1, enter: 'rise' });
    this.ledFx('fire', { t0, dur: 2.2 });
    this.flash(0.4, 0xff6a10, t0 + 0.2, 3);
    if (this.theme.boost) this.theme.boost(t0, 1.2);
  }

  addTitle(lines, opts = {}) {
    const o = { ...opts, t0: opts.t0 ?? fxClock.now() };
    const fx = title3d(this, lines, o);
    if (fx) this.effects.push(fx);
    else loadLetters().then(() => {                           // police pas encore chargée : le titre suit dès qu'elle arrive
      const f = title3d(this, lines, o);
      if (f) this.effects.push(f);
    });
  }

  /** Les cases s'allument en vague : depuis le centre (anneau après anneau), en spirale, ou depuis un point. */
  sweep(color, t0, { spiral = false, from = null, dur = 0.45, peak = 0.6, speed = 0.6 } = {}) {
    const c = new THREE.Color(color);
    const objs = [];
    for (const [key, g] of Object.entries(this.zones)) {
      const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: 0, depthWrite: false,
        blending: THREE.AdditiveBlending }));
      m.position.z = 0.0075;
      const ring = key.startsWith('DB') ? 'DB' : key.startsWith('SB') ? 'SB' : key.replace(/\d+$/, '');
      const n = +(key.match(/\d+$/) || [25])[0];
      let delay;
      if (from) {
        const r = (RADII[ring][0] + RADII[ring][1]) / 2;
        const a = ring === 'DB' || ring === 'SB' ? 0 : sectorAngle(n);
        delay = Math.hypot(Math.cos(a) * r - from.x, Math.sin(a) * r - from.y) * speed;
      } else if (spiral) {
        const idx = ring === 'DB' || ring === 'SB' ? 0 : ORDER.indexOf(n);
        delay = (idx / 20) * speed + RING_ORDER.indexOf(ring) * 0.06;
      } else {
        delay = RING_ORDER.indexOf(ring) * 0.07 * speed;
      }
      m.userData.delay = delay;
      objs.push(m);
    }
    const total = Math.max(...objs.map((m) => m.userData.delay)) + dur + 0.05;
    objs.forEach((m) => { m.visible = false; this.board.add(m); });
    this.effects.push({
      update: (now) => {
        const t = now - t0;
        if (t < 0) return true;
        if (t > total) return false;
        for (const m of objs) {
          const k = (t - m.userData.delay) / dur;
          m.visible = k > 0 && k < 1;
          if (m.visible) m.material.opacity = peak * (k < 0.15 ? k / 0.15 : (1 - (k - 0.15) / 0.85) ** 2);
        }
        return true;
      },
      dispose: () => objs.forEach((m) => { this.board.remove(m); m.material.dispose(); }),
    });
  }

  /** Cases du chemin de finish conseillé (01) : elles battent doucement dans la couleur du joueur. */
  setTargets(labels, color) {
    const key = (labels || []).join(',') + '|' + color;
    if (this.targets && this.targets.key === key) return;
    if (this.targets) {
      this.targets.objs.forEach((m) => { this.board.remove(m); m.material.dispose(); });
      this.targets = null;
    }
    if (!labels || !labels.length) return;
    const objs = [];
    labels.forEach((l, i) => {
      const z = zoneOf(l);
      if (!z) return;
      const hit = { ring: z.ring, number: z.number };
      for (const g of this.zoneGeometries(hit)) {
        const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: new THREE.Color(color), transparent: true, opacity: 0,
          depthWrite: false, blending: THREE.AdditiveBlending }));
        m.position.z = 0.0072;
        m.userData.phase = i * 0.45;
        objs.push(m);
        this.board.add(m);
      }
    });
    this.targets = { key, objs, t0: fxClock.now() };
  }

  // ------------------------------------------------------------------ image
  frame() {
    const now = fxClock.now();
    // caméra : script en cours, sinon tween ; retour automatique sur toute la cible
    let cam;
    const sc = this.camScript;
    if (sc) {
      const k = clamp01((now - sc.t0) / sc.dur);
      cam = sc.fn(k);
      if (sc.blend && k < sc.blend) {                            // départ en douceur depuis la position actuelle
        const e = ease.inOut(k / sc.blend);
        cam = { pos: sc.from.pos.clone().lerp(cam.pos, e), look: sc.from.look.clone().lerp(cam.look, e) };
      }
      sc.last = { pos: cam.pos.clone(), look: cam.look.clone() };
      if (k >= 1) {
        this.camScript = null;
        this.camFrom = sc.last;
        this.camTo = { pos: this.view.pos.clone(), look: this.view.look.clone() };
        this.camT0 = now;
        this.camDur = sc.back;
      }
      cam = { pos: cam.pos.clone(), look: cam.look.clone() };
    } else {
      if (now >= this.camBack) {
        this.camBack = Infinity;
        this.moveCamera({ pos: this.view.pos.clone(), look: this.view.look.clone() }, 0.75, now);
      }
      cam = this.currentCam(now);
    }
    const idle = Math.sin(now * 0.35) * 0.03;                    // la cible « respire » doucement
    cam.pos.x += idle;
    cam.pos.y += Math.cos(now * 0.27) * 0.02;
    const s = this.shake;
    if (s.amp && now > s.t0 && now < s.t0 + s.dur) {
      const k = (1 - (now - s.t0) / s.dur) ** 1.6 * s.amp;
      cam.pos.x += (Math.random() * 2 - 1) * k;
      cam.pos.y += (Math.random() * 2 - 1) * k;
    }
    this.camera.position.copy(cam.pos);
    this.camera.lookAt(cam.look);
    this.updateDarts(now);
    const hk = this.hitT0 ? now - this.hitT0 : 99;
    this.hitLight.intensity = hk >= 0 && hk < 1.2 ? 5 * Math.exp(-hk * 3) : 0;
    this.hitLight.color.set(this.theme.light || 0x39e6ff);
    if (this.targets) {
      const t = now - this.targets.t0;
      for (const m of this.targets.objs) m.material.opacity = Math.min(1, t * 2) * (0.16 + 0.2 * (0.5 + 0.5 * Math.sin((t - m.userData.phase) * 4.2)));
    }
    if (this.theme.frame) this.theme.frame(now);
    this.updateLeds(now);
    this.effects = this.effects.filter((fx) => {
      const alive = fx.update(now);
      if (!alive) fx.dispose();
      return alive;
    });
    if (this.post) {
      const u = this.post.u;
      let fl = 0;
      const fc = new THREE.Color(0, 0, 0);
      this.fxs.flash = this.fxs.flash.filter((f) => now - f.t0 < 3);
      for (const f of this.fxs.flash) {
        const t = now - f.t0;
        if (t < 0) continue;
        const v = f.amp * (t < 0.04 ? t / 0.04 : Math.exp(-(t - 0.04) * f.decay));
        fc.r += f.color.r * v; fc.g += f.color.g * v; fc.b += f.color.b * v;
        fl = 1;
      }
      u.uFlash.value = fl;
      u.uFlashColor.value.copy(fc).multiplyScalar(0.35);
      const g = this.fxs.glitch;
      const gt = now - g.t0;
      u.uGlitch.value = gt >= 0 && gt < g.dur ? g.amp * (1 - gt / g.dur) ** 1.2 * (0.6 + 0.4 * Math.sin(gt * 40)) : 0;
      const c = this.fxs.chroma;
      const ct = now - c.t0;
      u.uChroma.value = 0.0022 + (ct >= 0 ? c.amp * Math.exp(-ct * 5) : 0);
      this.post.render(this.scene, this.camera, now);
    } else {
      this.renderer.render(this.scene, this.camera);
    }
  }

  /** Vol, impact, vibration ; puis sortie (joueur suivant) ou chute (BUST). */
  updateDarts(now) {
    const Z = new THREE.Vector3(0, 0, 1);
    const T = 0.14;
    for (const d of this.darts) {
      const { p, dir, t0, wob, spin, streak } = d.userData;
      const t = now - t0;
      if (t < 0) { d.visible = false; continue; }
      d.visible = true;
      d.quaternion.setFromUnitVectors(Z, dir);
      if (t < T) {                                               // en vol : arrive depuis le joueur en tournant sur elle-même
        const k = t / T;
        const L = (1 - k) * 2.4;
        d.position.copy(p).addScaledVector(dir, L);
        d.position.x -= (1 - k) ** 2 * 0.25;
        d.position.y -= (1 - k) ** 2 * 0.35;
        d.rotateZ(spin + t * 38);
        if (streak) {
          streak.visible = true;
          streak.position.copy(d.position).addScaledVector(dir, 0.3);
          streak.scale.set(1, 1, 0.4 + 1.4 * (1 - k));
          streak.userData.mat.uniforms.uI.value = 1.6;
        }
      } else {
        const tt = t - T;
        const push = tt < 0.05 ? -0.014 * Math.sin((tt / 0.05) * Math.PI) : 0;   // s'enfonce puis ressort
        d.position.copy(p).addScaledVector(dir, push);
        const w = tt < 0.8 ? Math.sin(tt * 42) * Math.exp(-tt * 6) * 0.055 : 0;
        d.rotateZ(spin + T * 38);
        d.rotateX(w);
        d.rotateY(w * wob);
        if (streak) {
          const v = 1.6 * Math.max(0, 1 - tt / 0.18);
          streak.userData.mat.uniforms.uI.value = v;
          streak.visible = v > 0;
          if (!v) { this.board.remove(streak); d.userData.streak = null; }
        }
      }
      if (d.userData.glow) {
        const g = now - d.userData.glow;
        d.userData.flightM.emissiveIntensity = g > 0 && g < 2 ? 0.35 + 2.5 * Math.exp(-g * 2) : 0.35;
      }
    }
    this.leaving = this.leaving.filter((d) => {
      const { p, dir } = d.userData;
      if (d.userData.fall) {
        const f = d.userData.fall;
        const t = now - f.t0;
        if (t < 0) return true;
        d.position.copy(p).addScaledVector(f.v, t);
        d.position.y -= 2.6 * t * t;
        d.rotation.x += f.spin.x * 0.016;
        d.rotation.y += f.spin.y * 0.016;
        d.rotation.z += f.spin.z * 0.016;
        if (t > 1.6) { this.dropDart(d); return false; }
        return true;
      }
      const t = now - d.userData.out;
      if (t < 0) return true;
      if (t < 0.14) {
        d.position.copy(p).addScaledVector(dir, ease.inOut(t / 0.14) * 0.06);
      } else {
        const k = (t - 0.14) / 0.38;
        d.position.copy(p).addScaledVector(dir, 0.06 + ease.out3(Math.min(1, k)) * 0.2);
        d.position.lerp(this.camera.position, Math.min(1, k) ** 2 * 0.9);
        d.scale.setScalar(Math.max(0.01, 1 - k * 0.4));
        if (k >= 1) { this.dropDart(d); return false; }
      }
      return true;
    });
  }

  start() {
    if (this.raf || fxClock.manual) return;
    const loop = (ts) => {
      this.frame();
      this.watchPerf(ts);
      this.raf = requestAnimationFrame(loop);
    };
    this.raf = requestAnimationFrame(loop);
  }

  /** Qualité auto : si la tablette tient moins de ~30 images/s pendant 2 s, passage en éco. */
  watchPerf(ts) {
    const P = this.perf;
    if (this.qualityPref !== 'auto' || this.quality === 'eco') return;
    if (!P.since) P.since = ts;
    if (P.last && ts - P.since > 2500) {
      P.sum += ts - P.last;
      P.n++;
      if (P.n >= 90) {
        if (P.sum / P.n > 33) this.setQuality('eco');
        P.n = 0;
        P.sum = 0;
      }
    }
    P.last = ts;
  }

  stop() {
    cancelAnimationFrame(this.raf);
    this.raf = 0;
  }

  dispose() {
    this.stop();
    if (this.ro) this.ro.disconnect();
    for (const fx of this.effects) fx.dispose();
    this.effects = [];
    if (this.theme && this.theme.dispose) this.theme.dispose();
    if (this.post) this.post.dispose();
    this.renderer.dispose();
  }
}

export { THREE };
