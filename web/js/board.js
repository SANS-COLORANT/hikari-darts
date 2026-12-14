// Cible virtuelle (SVG) : montre l'état réel des LED, les fléchettes du tour, et sert à saisir à la main.
import { html, cls } from './h.js';
import { useEffect, useMemo, useRef } from 'preact/hooks';
import { onLeds } from './net.js';

export const ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5];
const KINDS = ['E', 'D', 'SO', 'T', 'SI'];
const RADII = { DB: [0, 0.065], SB: [0.065, 0.135], SI: [0.135, 0.56], T: [0.56, 0.645], SO: [0.645, 0.905], D: [0.905, 1.0], E: [1.0, 1.17] };
const R = 400;

export const ZONES = [];
for (const n of ORDER) for (const k of KINDS) ZONES.push(k + n);
ZONES.push('SB', 'DB');

export function kindOf(z) {
  if (z === 'SB' || z === 'DB') return z;
  for (const k of ['SO', 'SI', 'E', 'D', 'T']) if (z.startsWith(k) && /^\d+$/.test(z.slice(k.length))) return k;
  return null;
}
export function numberOf(z) {
  if (z === 'SB' || z === 'DB') return 25;
  return parseInt(z.slice(kindOf(z).length), 10);
}

function pt(r, a) {
  return [(r * Math.sin(a)).toFixed(2), (-r * Math.cos(a)).toFixed(2)];
}

function zonePath(z) {
  const k = kindOf(z);
  const [r0, r1] = RADII[k].map((x) => x * R);
  if (k === 'DB') return `M 0 ${-r1} A ${r1} ${r1} 0 1 1 0 ${r1} A ${r1} ${r1} 0 1 1 0 ${-r1} Z`;
  if (k === 'SB') {
    return `M 0 ${-r1} A ${r1} ${r1} 0 1 1 0 ${r1} A ${r1} ${r1} 0 1 1 0 ${-r1} Z M 0 ${-r0} A ${r0} ${r0} 0 1 0 0 ${r0} A ${r0} ${r0} 0 1 0 0 ${-r0} Z`;
  }
  const i = ORDER.indexOf(numberOf(z));
  const a0 = ((i - 0.5) * Math.PI) / 10;
  const a1 = ((i + 0.5) * Math.PI) / 10;
  const [x0, y0] = pt(r1, a0);
  const [x1, y1] = pt(r1, a1);
  const [x2, y2] = pt(r0, a1);
  const [x3, y3] = pt(r0, a0);
  return `M ${x0} ${y0} A ${r1} ${r1} 0 0 1 ${x1} ${y1} L ${x2} ${y2} A ${r0} ${r0} 0 0 0 ${x3} ${y3} Z`;
}

export function zoneCenter(z, jitter = 0) {
  const k = kindOf(z);
  if (k === 'DB') return [0, 0];
  const [r0, r1] = RADII[k];
  const r = ((r0 + r1) / 2) * R;
  if (k === 'SB') return [0, -r];
  const i = ORDER.indexOf(numberOf(z));
  const a = (i * Math.PI) / 10 + jitter * 0.09;
  return pt(r, a).map(Number);
}

// Couleurs de repos : une cible soft-tip (simples noir/crème, doubles et triples rouge/bleu), éteinte
function baseColor(z) {
  const k = kindOf(z);
  if (k === 'E') return [10, 12, 30];
  if (k === 'DB') return [70, 14, 24];
  if (k === 'SB') return [20, 40, 70];
  const even = ORDER.indexOf(numberOf(z)) % 2 === 0;
  if (k === 'SO' || k === 'SI') return even ? [22, 24, 44] : [44, 46, 70];
  return even ? [72, 16, 34] : [16, 44, 78];
}
const BASE = ZONES.map(baseColor);

export function hitZone(code) {
  if (!code || code === 'MISS') return null;
  if (code === 'SB' || code === 'DB') return code;
  if (code[0] === 'S' && /^\d+$/.test(code.slice(1))) return 'SO' + code.slice(1);
  return code;
}

// zone touchée sur la cible virtuelle -> segment envoyé au jeu
export function zoneToSegment(z) {
  const k = kindOf(z);
  if (k === 'E') return 'MISS';
  if (k === 'SB' || k === 'DB') return k;
  if (k === 'SO' || k === 'SI') return 'S' + numberOf(z);
  return z;
}

/**
 * props : live (aperçu LED), marks [{code, fresh}], highlight [zones], onZone(z), numbers, selected, labels {zone: text}
 */
export function Board({ live = true, marks = [], highlight = [], onZone = null, numbers = true, selected = null, labels = null,
  className = '' }) {
  const refs = useRef([]);
  const paths = useMemo(() => ZONES.map((z) => zonePath(z)), []);

  useEffect(() => {
    if (!live) return undefined;
    const apply = (leds) => {
      const els = refs.current;
      for (let i = 0; i < ZONES.length; i++) {
        const el = els[i];
        if (!el) continue;
        const b = BASE[i];
        const r = Math.min(255, b[0] + leds[3 * i]);
        const g = Math.min(255, b[1] + leds[3 * i + 1]);
        const bl = Math.min(255, b[2] + leds[3 * i + 2]);
        el.setAttribute('fill', `rgb(${r},${g},${bl})`);
      }
    };
    return onLeds(apply);
  }, [live]);

  const click = onZone ? (e) => {
    const z = e.currentTarget.getAttribute('data-z');
    onZone(z);
  } : null;

  return html`<svg class=${cls('dartboard', className)} viewBox="-500 -500 1000 1000">
    <circle r="472" fill="#06081a" />
    ${ZONES.map((z, i) => html`<path key=${z} ref=${(el) => (refs.current[i] = el)} class=${cls('z', onZone && 'click')}
      d=${paths[i]} fill-rule="evenodd" fill=${`rgb(${BASE[i].join(',')})`} data-z=${z} onClick=${click} />`)}
    ${numbers && ORDER.map((n, i) => {
      const [x, y] = pt(1.085 * R, (i * Math.PI) / 10);
      return html`<text key=${'n' + n} class="num" x=${x} y=${y} style="pointer-events:none">${n}</text>`;
    })}
    ${highlight.map((z) => html`<path key=${'h' + z} class="target-hl" d=${zonePath(z)} style="pointer-events:none" />`)}
    ${selected && html`<path class="sel" d=${zonePath(selected)} style="pointer-events:none" />`}
    ${labels && Object.entries(labels).map(([z, t]) => {
      const [x, y] = zoneCenter(z);
      return html`<text key=${'l' + z} x=${x} y=${y} style="pointer-events:none;font:700 15px 'Saira Condensed';fill:#fff;text-anchor:middle;dominant-baseline:central">${t}</text>`;
    })}
    ${marks.map((m, i) => {
      const z = hitZone(m.code);
      if (!z) return null;
      const [x, y] = zoneCenter(z, (i % 3) - 1);
      return html`<g key=${'m' + i} style="pointer-events:none">
        <circle class=${cls('mark', m.fresh && 'fresh')} cx=${x} cy=${y} r="15" />
        <text x=${x} y=${y + 1} style="font:900 17px 'Saira Condensed';text-anchor:middle;dominant-baseline:central;fill:#000">${i + 1}</text>
      </g>`;
    })}
  </svg>`;
}
