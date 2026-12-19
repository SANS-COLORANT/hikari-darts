// Effets 3D « LIVE EFFECT » : petites animations rendues dans Blender, jouées par-dessus l'écran de jeu.
// La vidéo est double : couleur prémultipliée en haut, masque en bas (tools/videos/fx3d_pack.py). Un canvas
// WebGL recompose couleur + masque : le jeu reste visible derrière, et le halo s'ajoute à sa lumière.
import { fxClock } from './hitfx.js';

/** Effets disponibles : clé -> fichier (web/fx3d/). */
export const FX3D_FILES = { BULL: '/static/fx3d/bull.mp4' };

const VS = `attribute vec2 p; varying vec2 uv;
void main() { uv = vec2((p.x + 1.0) * 0.5, (1.0 - p.y) * 0.5); gl_Position = vec4(p, 0.0, 1.0); }`;
// moitié haute = couleur, moitié basse = masque ; on reste à un demi-texel de la jointure
const FS = `precision mediump float; varying vec2 uv; uniform sampler2D t; uniform float edge;
void main() {
  vec3 c = texture2D(t, vec2(uv.x, min(uv.y * 0.5, 0.5 - edge))).rgb;
  float a = texture2D(t, vec2(uv.x, max(0.5 + uv.y * 0.5, 0.5 + edge))).r;
  gl_FragColor = vec4(c, a);
}`;

function shader(gl, type, src) {
  const s = gl.createShader(type);
  gl.shaderSource(s, src);
  gl.compileShader(s);
  return s;
}

export class Fx3D {
  constructor(canvas) {
    this.canvas = canvas;
    this.videos = new Map();
    this.cur = null;
    const gl = canvas.getContext('webgl', { premultipliedAlpha: true, alpha: true, antialias: false, depth: false });
    if (!gl) return;
    const prog = gl.createProgram();
    gl.attachShader(prog, shader(gl, gl.VERTEX_SHADER, VS));
    gl.attachShader(prog, shader(gl, gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return;
    gl.useProgram(prog);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, 'p');
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    this.edge = gl.getUniformLocation(prog, 'edge');
    this.tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    this.gl = gl;
    this.clear();
  }

  /** Prépare les vidéos (hors de la page : elles ne servent que de texture). */
  load(files = FX3D_FILES) {
    if (!this.gl) return;
    for (const [key, url] of Object.entries(files)) {
      if (this.videos.has(key)) continue;
      const v = document.createElement('video');
      v.muted = true;
      v.playsInline = true;
      v.setAttribute('playsinline', '');
      v.preload = 'auto';
      v.src = url;
      v.load();
      const entry = { v, ok: false };
      v.addEventListener('loadeddata', () => { entry.ok = true; }, { once: true });
      v.addEventListener('error', () => { entry.ok = false; entry.failed = true; });
      this.videos.set(key, entry);
    }
  }

  has(key) {
    const e = this.videos.get(key);
    return !!(this.gl && e && !e.failed && (e.ok || e.v.readyState >= 2));
  }

  play(key) {
    if (!this.has(key)) return false;
    this.stop();
    const v = this.videos.get(key).v;
    this.cur = { key, v, t0: fxClock.now() };
    this.canvas.classList.add('on');
    v.currentTime = 0;
    if (fxClock.manual) {                       // film image par image : stepManual() avance la vidéo
      v.pause();
      return true;
    }
    const p = v.play();
    if (p && p.catch) p.catch(() => this.stop());
    const step = () => {
      if (!this.cur || this.cur.v !== v) return;
      if (v.ended) { this.stop(); return; }
      this.draw();
      this.raf = requestAnimationFrame(step);
    };
    this.raf = requestAnimationFrame(step);
    return true;
  }

  draw() {
    const gl = this.gl;
    const v = this.cur && this.cur.v;
    if (!gl || !v || v.readyState < 2) return;
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, v);
    gl.uniform1f(this.edge, 1.0 / Math.max(2, v.videoHeight || 1440));
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  clear() {
    const gl = this.gl;
    if (!gl) return;
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
  }

  stop() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = 0;
    if (this.cur) this.cur.v.pause();
    this.cur = null;
    this.canvas.classList.remove('on');
    this.clear();
  }

  /** Film image par image (horloge manuelle) : place la vidéo à l'instant voulu puis dessine. */
  async stepManual() {
    if (!this.cur) return;
    const v = this.cur.v;
    const t = fxClock.now() - this.cur.t0;
    if (v.duration && t >= v.duration - 0.02) { this.stop(); return; }
    if (Math.abs(v.currentTime - t) > 0.001) {
      await new Promise((r) => { v.addEventListener('seeked', r, { once: true }); setTimeout(r, 800); v.currentTime = t; });
    }
    this.draw();
  }
}
