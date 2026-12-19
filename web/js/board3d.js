// Cible 3D en direct (Three.js) : l'écran de jeu de la tablette, façon DARTSLIVE.
// Segments alvéolés, numéros, fléchettes plantées là où elles touchent, caméra qui plonge vers chaque
// fléchette, et effets nés à la surface de la cible (thèmes « cyber » et « néon », voir fx3dthemes.js).
// Le temps vient de fxClock (hitfx.js) : la même scène se filme image par image (tools/videos).
import * as THREE from '../vendor/three/three.module.min.js';
import { RoomEnvironment } from '../vendor/three/RoomEnvironment.js';
import { fxClock } from './hitfx.js';
import { THEMES, glyphAtlas } from './fx3dthemes.js';

export const ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5];
// rayons normalisés (1 = bord extérieur du double), mêmes valeurs que hikari/board.py
export const RADII = { DB: [0, 0.065], SB: [0.065, 0.135], SI: [0.135, 0.56], T: [0.56, 0.645], SO: [0.645, 0.905], D: [0.905, 1.0] };
const STEP = (2 * Math.PI) / 20;

const ease = {
  out3: (k) => 1 - (1 - k) ** 3,
  inOut: (k) => (k < 0.5 ? 4 * k * k * k : 1 - (-2 * k + 2) ** 3 / 2),
};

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
  return g;
}

// ------------------------------------------------------------------ la scène
export class Board3D {
  constructor(canvasEl, { theme = 'cyber' } = {}) {
    this.canvas = canvasEl;
    const r = new THREE.WebGLRenderer({ canvas: canvasEl, antialias: true, alpha: false, powerPreference: 'high-performance' });
    r.setPixelRatio(1);
    r.outputColorSpace = THREE.SRGBColorSpace;
    r.toneMapping = THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = 1.05;
    this.renderer = r;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x03060c);
    this.scene = scene;
    const pm = new THREE.PMREMGenerator(r);
    scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.55;

    this.camera = new THREE.PerspectiveCamera(36, canvasEl.width / canvasEl.height, 0.02, 60);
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
    scene.add(key);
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
    this.darts = [];
    this.effects = [];
    this.setTheme(theme);
    this.resize();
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
        this.board.add(m);
        this.zones[`${ring}${n}`] = geo;
      }
    });
    const sb = sectorGeometry(RADII.SB[0] + 0.003, RADII.SB[1] - 0.003, 0, Math.PI * 2);
    const db = sectorGeometry(0, RADII.DB[1] - 0.003, 0, Math.PI * 2);
    [[sb, col.bullRed, 'SB'], [db, col.bullDark, 'DB']].forEach(([g, c, z]) => {
      const m = new THREE.Mesh(g, mat(c));
      m.position.z = 0.004;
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
    this.board.add(base);
    const nums = new THREE.Mesh(new THREE.PlaneGeometry(2.64, 2.64),
      new THREE.MeshStandardMaterial({ map: numberRing(), transparent: true, metalness: 0.7, roughness: 0.25, depthWrite: false }));
    nums.position.z = 0.003;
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

  setTheme(name) {
    if (this.theme && this.theme.dispose) this.theme.dispose();
    const T = THEMES[name] || THEMES.cyber;
    this.themeName = THEMES[name] ? name : 'cyber';
    this.theme = T.create(this);
    this.accent.material.color.set(T.accent);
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
      const k = Math.min(window.devicePixelRatio || 1, Math.sqrt(1.5e6 / (w * h)));
      c.width = Math.round(w * k);
      c.height = Math.round(h * k);
    }
    this.renderer.setSize(c.width, c.height, false);
    this.camera.aspect = c.width / c.height;
    this.camera.updateProjectionMatrix();
  }

  /** Point d'impact sur la cible pour une touche (avec un peu de hasard dans la case). */
  pointFor(hit, seed = Math.random()) {
    const rnd = (k) => {
      const v = Math.sin((seed + k) * 12.9898) * 43758.5453;
      return v - Math.floor(v);
    };
    if (!hit || hit.ring === 'MISS') {
      const a = rnd(1) * Math.PI * 2;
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

  /** Une fléchette arrive : elle se plante, la caméra plonge vers elle, l'effet du thème naît au point d'impact. */
  hit(hit, color = '#39e6ff', { animate = true } = {}) {
    const now = fxClock.now();
    const p = this.pointFor(hit);
    const dart = makeDart(color);
    const dir = new THREE.Vector3(0.22 + (Math.random() - 0.5) * 0.12, 0.3 + (Math.random() - 0.5) * 0.1, 1).normalize();
    dart.position.copy(p);
    dart.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), dir);
    dart.userData = { p, dir, t0: animate ? now : now - 10, wob: (Math.random() - 0.5) * 0.4 };
    this.board.add(dart);
    this.darts.push(dart);
    if (!animate) return;
    const kind = !hit || hit.ring === 'MISS' ? 'MISS' : hit.code === 'T20' ? 'T20' : hit.ring === 'DB' ? 'DBULL'
      : hit.ring === 'SB' ? 'BULL' : hit.family || 'S';
    const big = kind === 'T20' || kind === 'BULL' || kind === 'DBULL';
    // caméra : plonge de biais vers la fléchette, puis revient sur toute la cible
    if (kind !== 'MISS') {
      const d = big ? 0.95 : 1.1;
      const off = new THREE.Vector3(-0.38, -0.62, 1.0).normalize().multiplyScalar(d);
      this.moveCamera({ pos: p.clone().add(off), look: p.clone().add(new THREE.Vector3(0.03, 0.05, 0.05)) }, 0.38, now + 0.04);
      this.camBack = now + (big ? 1.7 : 1.3);
    }
    if (big) this.shake = { amp: kind === 'DBULL' ? 0.022 : 0.016, t0: now + 0.12, dur: 0.45 };
    else if (kind === 'T' || kind === 'D') this.shake = { amp: 0.007, t0: now + 0.12, dur: 0.25 };
    this.hitLight.position.set(p.x, p.y, 0.25);
    this.hitT0 = now + 0.1;
    this.effects.push(...this.theme.hit({ kind, point: p, color, zones: this.zoneGeometries(hit), t0: now + 0.1 }));
  }

  clearDarts() {
    for (const d of this.darts) this.board.remove(d);
    this.darts = [];
  }

  removeLastDart() {
    const d = this.darts.pop();
    if (d) this.board.remove(d);
  }

  moveCamera(target, dur, t0 = fxClock.now()) {
    this.camFrom = this.currentCam(t0);
    this.camTo = target;
    this.camT0 = t0;
    this.camDur = dur;
  }

  currentCam(now) {
    const k = Math.min(1, Math.max(0, (now - this.camT0) / this.camDur));
    const e = ease.inOut(k);
    return { pos: this.camFrom.pos.clone().lerp(this.camTo.pos, e), look: this.camFrom.look.clone().lerp(this.camTo.look, e) };
  }

  frame() {
    const now = fxClock.now();
    if (now >= this.camBack) {
      this.camBack = Infinity;
      this.moveCamera({ pos: this.view.pos.clone(), look: this.view.look.clone() }, 0.75, now);
    }
    const cam = this.currentCam(now);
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
    // fléchettes : arrivée en 0,1 s depuis la caméra, puis petit tremblement de l'empennage
    for (const d of this.darts) {
      const { p, dir, t0, wob } = d.userData;
      const t = now - t0;
      if (t < 0.1) {
        d.position.copy(p).addScaledVector(dir, (1 - t / 0.1) * 1.6);
      } else {
        d.position.copy(p);
        const w = t < 0.8 ? Math.sin((t - 0.1) * 40) * Math.exp(-(t - 0.1) * 6) * 0.05 : 0;
        d.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), dir);
        d.rotateX(w);
        d.rotateY(w * wob);
      }
    }
    const hk = this.hitT0 ? now - this.hitT0 : 99;
    this.hitLight.intensity = hk >= 0 && hk < 1.2 ? 4 * Math.exp(-hk * 3) : 0;
    this.hitLight.color.set(this.theme.light || 0x39e6ff);
    if (this.theme.frame) this.theme.frame(now);
    this.effects = this.effects.filter((fx) => {
      const alive = fx.update(now);
      if (!alive) fx.dispose();
      return alive;
    });
    this.renderer.render(this.scene, this.camera);
  }

  start() {
    if (this.raf || fxClock.manual) return;
    const loop = () => {
      this.frame();
      this.raf = requestAnimationFrame(loop);
    };
    this.raf = requestAnimationFrame(loop);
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
    this.renderer.dispose();
  }
}

export { THREE };
