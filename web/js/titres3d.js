// Titres en relief de la cible 3D (TON 80, GAME SHOT, BUST, score du tour…) : lettres de la police de
// l'appli (Saira 900 italique, contours dans lettres3d.json), extrudées et biseautées, en métal qui
// reflète la salle. Le titre est accroché à la caméra : il reste cadré pendant qu'elle tourne autour de la cible.
import * as THREE from '../vendor/three/three.module.min.js';

let FONT = null;
let loading = null;
export function loadLetters() {
  if (!loading) {
    loading = fetch(new URL('./lettres3d.json', import.meta.url))
      .then((r) => r.json())
      .then((j) => { FONT = j; return j; })
      .catch(() => null);
  }
  return loading;
}

/** Formes three d'une ligne de texte (unités de la police, y vers le haut). */
function lineShapes(text) {
  const shapes = [];
  let x = 0;
  for (const ch of text.toUpperCase()) {
    const g = FONT.glyphs[ch] || FONT.glyphs['?'];
    if (!g) continue;
    if (g.p) {
      const sp = new THREE.ShapePath();
      const t = g.p.split(' ');
      for (let i = 0; i < t.length;) {
        const c = t[i++];
        const n = () => parseFloat(t[i++]);
        if (c === 'M') sp.moveTo(n() + x, n());
        else if (c === 'L') sp.lineTo(n() + x, n());
        else if (c === 'Q') { const a = n() + x; const b = n(); sp.quadraticCurveTo(a, b, n() + x, n()); }
        else if (c === 'C') { const a = n() + x; const b = n(); const d = n() + x; const e = n(); sp.bezierCurveTo(a, b, d, e, n() + x, n()); }
      }
      shapes.push(...sp.toShapes(false));            // TrueType : contours extérieurs dans le sens horaire
    }
    x += g.w * 0.94;                                     // un peu plus serré, comme les titres de l'appli
  }
  return { shapes, width: x };
}

const cache = new Map();
/** Géométrie extrudée d'une ligne, centrée, hauteur de capitale = 1. */
function lineGeometry(text) {
  if (cache.has(text)) return cache.get(text);
  const { shapes } = lineShapes(text);
  const em = FONT.em;
  const geo = new THREE.ExtrudeGeometry(shapes, {
    depth: 0.16 * em, curveSegments: 5, bevelEnabled: true, bevelThickness: 0.05 * em, bevelSize: 0.028 * em,
    bevelSegments: 3,
  });
  geo.scale(1 / (0.69 * em), 1 / (0.69 * em), 1 / (0.69 * em));      // capitale de Saira ≈ 0,69 em
  geo.computeBoundingBox();
  const b = geo.boundingBox;
  geo.translate(-(b.min.x + b.max.x) / 2, -(b.min.y + b.max.y) / 2, -b.max.z);
  geo.computeBoundingBox();
  cache.set(text, geo);
  if (cache.size > 40) {
    const k = cache.keys().next().value;
    cache.get(k).dispose();
    cache.delete(k);
  }
  return geo;
}

// styles : face avant / tranches
function materials(style, color) {
  const c = new THREE.Color(color || 0xffffff);
  const S = (o) => new THREE.MeshStandardMaterial({ transparent: true, ...o });
  switch (style) {
    case 'gold':
      return [S({ color: 0xffd77a, metalness: 1, roughness: 0.16, emissive: 0x6a3c00, emissiveIntensity: 0.35, envMapIntensity: 2.2 }),
        S({ color: 0xb8801e, metalness: 1, roughness: 0.28, envMapIntensity: 1.8 })];
    case 'chrome':
      return [S({ color: 0xf2f7ff, metalness: 1, roughness: 0.1, envMapIntensity: 2.4 }),
        S({ color: 0x7d8a9c, metalness: 1, roughness: 0.22, envMapIntensity: 1.6 })];
    case 'red':
      return [S({ color: 0xff6a6a, metalness: 0.3, roughness: 0.3, emissive: 0xff1a2a, emissiveIntensity: 2.2 }),
        S({ color: 0x3a0508, metalness: 1, roughness: 0.25, envMapIntensity: 1.4 })];
    case 'fire':
      return [S({ color: 0xffd08a, metalness: 0.5, roughness: 0.2, emissive: 0xff6a10, emissiveIntensity: 2.0 }),
        S({ color: 0x5a1a02, metalness: 1, roughness: 0.25, envMapIntensity: 1.6 })];
    case 'white':
      return [S({ color: 0xffffff, metalness: 0.5, roughness: 0.2, emissive: 0xffffff, emissiveIntensity: 0.22, envMapIntensity: 1.4 }),
        S({ color: 0x5a6674, metalness: 1, roughness: 0.25, envMapIntensity: 1.4 })];
    case 'dim':
      return [S({ color: 0x9aa4b0, metalness: 1, roughness: 0.3, envMapIntensity: 1.2 }),
        S({ color: 0x3a414a, metalness: 1, roughness: 0.35 })];
    default: {                                           // néon de la couleur demandée (thèmes, joueurs)
      const face = c.clone().lerp(new THREE.Color(1, 1, 1), 0.3);
      return [S({ color: face, metalness: 0.6, roughness: 0.16, emissive: c, emissiveIntensity: 0.75, envMapIntensity: 1.8 }),
        S({ color: c.clone().multiplyScalar(0.25), metalness: 1, roughness: 0.22, envMapIntensity: 1.8 })];
    }
  }
}

const easeOutBack = (k, s = 1.7) => 1 + (s + 1) * (k - 1) ** 3 + s * (k - 1) ** 2;

/**
 * Titre accroché à la caméra. lines : [texte] ou [texte, sous-titre] ; style : gold, chrome, red, fire, dim, neon.
 * Renvoie un effet { update(now), dispose() } (même contrat que fx3dthemes.js), ou null si la police manque.
 */
export function title3d(board, lines, { style = 'gold', color, subStyle = 'white', t0, dur = 2.6, width = 1.15,
  enter = 'slam', cap = 0.42 } = {}) {
  if (!FONT) return null;
  const cam = board.camera;
  const group = new THREE.Group();
  const meshes = [];
  const mats = [];
  const [main, sub] = Array.isArray(lines) ? lines : [lines];
  // titre long : deux lignes
  let rows = [main];
  if (main.length > 11 && main.includes(' ')) {
    const words = main.split(' ');
    let best = 1;
    let bestD = 1e9;
    for (let i = 1; i < words.length; i++) {
      const d = Math.abs(words.slice(0, i).join(' ').length - words.slice(i).join(' ').length);
      if (d < bestD) { bestD = d; best = i; }
    }
    rows = [words.slice(0, best).join(' '), words.slice(best).join(' ')];
  }
  const geos = rows.map(lineGeometry);
  const maxW = Math.max(...geos.map((g) => g.boundingBox.max.x - g.boundingBox.min.x));
  const k = Math.min(width / maxW, rows.length > 1 ? Math.min(cap, 0.3) : cap);
  // sous-titre : plus petit, juste sous la dernière ligne ; l'ensemble est centré verticalement
  let subGeo = null;
  let ks = 0;
  if (sub) {
    subGeo = lineGeometry(sub);
    ks = Math.min(0.085, (width * 0.75) / (subGeo.boundingBox.max.x - subGeo.boundingBox.min.x));
  }
  const gap = 0.2 * k;
  const total = rows.length * k + (rows.length - 1) * gap + (sub ? 0.045 + ks : 0);
  let y = total / 2 - k / 2;
  geos.forEach((g) => {
    const m = materials(style, color);
    const mesh = new THREE.Mesh(g, m);
    mesh.scale.setScalar(k);
    mesh.position.y = y;
    y -= k + gap;
    group.add(mesh);
    meshes.push(mesh);
    mats.push(...m);
  });
  if (sub) {
    const m = materials(subStyle, color);
    const mesh = new THREE.Mesh(subGeo, m);
    mesh.scale.set(ks, ks, ks * 0.6);
    mesh.position.y = y + k + gap - k / 2 - 0.045 - ks / 2;
    group.add(mesh);
    meshes.push(mesh);
    mats.push(...m);
  }
  // reflet qui balaie les lettres (une lumière qui passe devant)
  const sweep = new THREE.PointLight(0xffffff, 0, 1.6, 1.2);
  group.add(sweep);
  const glowColor = new THREE.Color(style === 'gold' ? 0xffc040 : style === 'red' ? 0xff2030 : style === 'fire' ? 0xff7a10
    : style === 'chrome' || style === 'dim' ? 0xbfe8ff : color || 0x39e6ff);
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: board.glow, color: glowColor, transparent: true, opacity: 0,
    depthWrite: false, blending: THREE.AdditiveBlending }));
  halo.position.z = -0.35;
  halo.scale.set(width * 1.5, width * 0.6, 1);
  group.add(halo);
  group.visible = false;
  cam.add(group);
  const Z = -1.5;
  return {
    update(now) {
      const t = now - t0;
      if (t < 0) return true;
      if (t > dur) return false;
      group.visible = true;
      let s = 1;
      let z = Z;
      let rx = 0;
      let ry = Math.sin(t * 1.3) * 0.07;
      let op = 1;
      const kin = Math.min(1, t / 0.32);
      if (enter === 'slam') {                            // arrive de près et se plante
        s = 1 + (1 - easeOutBack(kin, 1.4)) * 0.55;
        z = Z + (1 - kin) ** 2 * 0.45;
        rx = (1 - kin) ** 2 * -0.7;
      } else if (enter === 'rise') {                     // monte et pivote, depuis le fond
        const e = easeOutBack(Math.min(1, t / 0.55), 1.2);
        s = 0.4 + 0.6 * e;
        z = Z - (1 - e) * 2.5;
        rx = (1 - e) * 1.2;
        ry += (1 - e) * -0.6;
      } else if (enter === 'shake') {                    // BUST : arrive en tremblant
        s = 1 + (1 - kin) ** 3 * 0.8;
        if (t < 0.6) {
          group.position.x = (Math.random() - 0.5) * 0.05 * (1 - t / 0.6);
          group.position.y = (Math.random() - 0.5) * 0.035 * (1 - t / 0.6);
        } else group.position.set(0, 0, group.position.z);
      }
      const out = Math.max(0, (t - (dur - 0.35)) / 0.35);  // sortie : file vers le fond en s'effaçant
      if (out > 0) {
        z -= out * out * 2.2;
        rx -= out * 0.5;
        op = 1 - out;
      }
      group.position.z = z;
      group.scale.setScalar(s);
      group.rotation.set(rx, ry, 0);
      mats.forEach((m) => { m.opacity = op; });
      const sk = ((t - 0.25) % 1.6) / 1.6;
      sweep.position.set(-width * 0.8 + sk * width * 1.6, 0.18, 0.35);
      sweep.intensity = t > 0.25 ? 7 * Math.sin(Math.PI * sk) : 0;
      halo.material.opacity = (t < 0.15 ? t / 0.15 : 1) * (0.22 + 0.06 * Math.sin(t * 6)) * op;
      return true;
    },
    dispose() {
      cam.remove(group);
      mats.forEach((m) => m.dispose());
      halo.material.dispose();
      meshes.length = 0;
    },
  };
}
