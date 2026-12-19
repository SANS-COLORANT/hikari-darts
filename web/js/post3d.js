// Post-traitement de la cible 3D : la scène est rendue en HDR (demi-flottants), puis
//  - halo lumineux (« bloom ») : seuil doux + chaîne descendante/montante à la Kawase (4 niveaux, peu coûteux) ;
//  - étalonnage final : aberration chromatique légère, vignette, grain, flash, glitch rouge (BUST) ;
//  - ACES et conversion sRGB faites ici (le rendu dans une cible ne passe pas par le tone mapping de three).
import * as THREE from '../vendor/three/three.module.min.js';

const VS = `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

const PREFILTER = `uniform sampler2D tSrc; uniform vec2 uTexel; uniform float uThr; uniform float uKnee; varying vec2 vUv;
void main() {
  vec3 c = texture2D(tSrc, vUv + uTexel * vec2(-0.5, -0.5)).rgb + texture2D(tSrc, vUv + uTexel * vec2(0.5, -0.5)).rgb
         + texture2D(tSrc, vUv + uTexel * vec2(-0.5, 0.5)).rgb + texture2D(tSrc, vUv + uTexel * vec2(0.5, 0.5)).rgb;
  c *= 0.25;
  float br = max(c.r, max(c.g, c.b));
  float soft = clamp(br - uThr + uKnee, 0.0, 2.0 * uKnee);
  soft = soft * soft / (4.0 * uKnee + 1e-4);
  float k = max(soft, br - uThr) / max(br, 1e-4);
  gl_FragColor = vec4(min(c * k, vec3(40.0)), 1.0);
}`;

const DOWN = `uniform sampler2D tSrc; uniform vec2 uTexel; varying vec2 vUv;
void main() {
  vec2 h = uTexel;
  vec3 s = texture2D(tSrc, vUv).rgb * 4.0;
  s += texture2D(tSrc, vUv - h).rgb;
  s += texture2D(tSrc, vUv + h).rgb;
  s += texture2D(tSrc, vUv + vec2(h.x, -h.y)).rgb;
  s += texture2D(tSrc, vUv - vec2(h.x, -h.y)).rgb;
  gl_FragColor = vec4(s / 8.0, 1.0);
}`;

const UP = `uniform sampler2D tSrc; uniform sampler2D tBase; uniform vec2 uTexel; uniform float uMix; varying vec2 vUv;
void main() {
  vec2 h = uTexel;
  vec3 s = texture2D(tSrc, vUv + vec2(-h.x * 2.0, 0.0)).rgb;
  s += texture2D(tSrc, vUv + vec2(-h.x, h.y)).rgb * 2.0;
  s += texture2D(tSrc, vUv + vec2(0.0, h.y * 2.0)).rgb;
  s += texture2D(tSrc, vUv + vec2(h.x, h.y)).rgb * 2.0;
  s += texture2D(tSrc, vUv + vec2(h.x * 2.0, 0.0)).rgb;
  s += texture2D(tSrc, vUv + vec2(h.x, -h.y)).rgb * 2.0;
  s += texture2D(tSrc, vUv + vec2(0.0, -h.y * 2.0)).rgb;
  s += texture2D(tSrc, vUv + vec2(-h.x, -h.y)).rgb * 2.0;
  gl_FragColor = vec4(s / 12.0 + texture2D(tBase, vUv).rgb * uMix, 1.0);
}`;

const FINAL = `uniform sampler2D tScene; uniform sampler2D tBloom; uniform float uBloom; uniform float uChroma;
uniform float uGlitch; uniform float uFlash; uniform vec3 uFlashColor; uniform float uTime; uniform float uExposure;
uniform float uVignette; uniform float uGrain; varying vec2 vUv;
float hash(float n) { return fract(sin(n) * 43758.5453); }
float hash2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
vec3 rrt(vec3 v) { vec3 a = v * (v + 0.0245786) - 0.000090537; vec3 b = v * (0.983729 * v + 0.4329510) + 0.238081; return a / b; }
vec3 aces(vec3 c) {
  const mat3 IM = mat3(vec3(0.59719, 0.07600, 0.02840), vec3(0.35458, 0.90834, 0.13383), vec3(0.04823, 0.01566, 0.83777));
  const mat3 OM = mat3(vec3(1.60475, -0.10208, -0.00327), vec3(-0.53108, 1.10813, -0.07276), vec3(-0.07367, -0.00605, 1.07602));
  c *= uExposure / 0.6;
  return clamp(OM * rrt(IM * c), 0.0, 1.0);
}
vec3 srgb(vec3 c) { return mix(1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, c * 12.92, step(c, vec3(0.0031308))); }
void main() {
  vec2 uv = vUv;
  float g = uGlitch;
  if (g > 0.001) {                                         // BUST : bandes décalées, image qui saute
    float band = floor(uv.y * 26.0 + floor(uTime * 24.0) * 3.0);
    float n = hash(band);
    uv.x += (n - 0.5) * 0.09 * g * step(0.55, n);
    uv.y += (hash(floor(uTime * 30.0)) - 0.5) * 0.012 * g;
  }
  vec2 d = uv - 0.5;
  float ca = uChroma + g * 0.018;
  vec3 col;
  col.r = texture2D(tScene, uv + d * ca).r;
  col.g = texture2D(tScene, uv).g;
  col.b = texture2D(tScene, uv - d * ca).b;
  col += texture2D(tBloom, uv).rgb * uBloom;
  float lum = dot(col, vec3(0.299, 0.587, 0.114));
  col = mix(col, vec3(lum * 1.9, lum * 0.28, lum * 0.3) + vec3(0.05, 0.0, 0.0), clamp(g * 0.7, 0.0, 0.7));
  col += uFlash * uFlashColor;
  col = aces(col);
  float v = smoothstep(1.05, 0.25, length(d * vec2(1.0, 0.82)) * 1.35);
  col *= mix(1.0 - uVignette, 1.0, v);
  col += (hash2(uv * 1024.0 + uTime * 61.0) - 0.5) * uGrain;
  if (g > 0.001) col *= 1.0 - 0.18 * g * step(0.5, fract(uv.y * 240.0));   // lignes de balayage
  gl_FragColor = vec4(srgb(clamp(col, 0.0, 1.0)), 1.0);
}`;

export class Post {
  /** Le rendu HDR demande des cibles en demi-flottants : sinon la cible reste en qualité éco. */
  static supported(renderer) {
    const ext = renderer.extensions;
    return !!(ext.has('EXT_color_buffer_float') || ext.has('EXT_color_buffer_half_float'));
  }

  constructor(renderer) {
    this.renderer = renderer;
    this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
    this.quad.frustumCulled = false;
    this.scene = new THREE.Scene();
    this.scene.add(this.quad);
    const mk = (fs, uniforms) => new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: fs, uniforms,
      depthTest: false, depthWrite: false });
    this.mPre = mk(PREFILTER, { tSrc: { value: null }, uTexel: { value: new THREE.Vector2() }, uThr: { value: 1.5 }, uKnee: { value: 0.35 } });
    this.mDown = mk(DOWN, { tSrc: { value: null }, uTexel: { value: new THREE.Vector2() } });
    this.mUp = mk(UP, { tSrc: { value: null }, tBase: { value: null }, uTexel: { value: new THREE.Vector2() }, uMix: { value: 1 } });
    this.mFinal = mk(FINAL, {
      tScene: { value: null }, tBloom: { value: null }, uBloom: { value: 0.75 }, uChroma: { value: 0.0025 },
      uGlitch: { value: 0 }, uFlash: { value: 0 }, uFlashColor: { value: new THREE.Color(1, 1, 1) }, uTime: { value: 0 },
      uExposure: { value: 1.05 }, uVignette: { value: 0.42 }, uGrain: { value: 0.022 },
    });
    this.u = this.mFinal.uniforms;
    this.levels = 4;
    this.w = 0;
    this.h = 0;
  }

  setSize(w, h, samples = 4) {
    if (w === this.w && h === this.h && samples === this.samples) return;
    this.dispose(true);
    this.w = w;
    this.h = h;
    this.samples = samples;
    const opt = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false };
    this.rtScene = new THREE.WebGLRenderTarget(w, h, { ...opt, depthBuffer: true, samples });
    this.down = [];
    this.up = [];
    for (let i = 0; i < this.levels; i++) {
      const s = 2 ** (i + 1);
      this.down.push(new THREE.WebGLRenderTarget(Math.max(1, Math.round(w / s)), Math.max(1, Math.round(h / s)), opt));
      if (i < this.levels - 1) this.up.push(new THREE.WebGLRenderTarget(Math.max(1, Math.round(w / s)), Math.max(1, Math.round(h / s)), opt));
    }
  }

  pass(mat, target) {
    this.quad.material = mat;
    this.renderer.setRenderTarget(target);
    this.renderer.render(this.scene, this.cam);
  }

  render(scene, camera, now) {
    const r = this.renderer;
    const tm = r.toneMapping;
    r.toneMapping = THREE.NoToneMapping;
    r.setRenderTarget(this.rtScene);
    r.render(scene, camera);
    // halo : seuil puis descente
    this.mPre.uniforms.tSrc.value = this.rtScene.texture;
    this.mPre.uniforms.uTexel.value.set(1 / this.w, 1 / this.h);
    this.pass(this.mPre, this.down[0]);
    for (let i = 1; i < this.levels; i++) {
      const src = this.down[i - 1];
      this.mDown.uniforms.tSrc.value = src.texture;
      this.mDown.uniforms.uTexel.value.set(1 / src.width, 1 / src.height);
      this.pass(this.mDown, this.down[i]);
    }
    // remontée : chaque niveau ajoute le sien
    let src = this.down[this.levels - 1];
    for (let i = this.levels - 2; i >= 0; i--) {
      this.mUp.uniforms.tSrc.value = src.texture;
      this.mUp.uniforms.tBase.value = this.down[i].texture;
      this.mUp.uniforms.uTexel.value.set(0.5 / src.width, 0.5 / src.height);
      this.pass(this.mUp, this.up[i]);
      src = this.up[i];
    }
    this.u.tScene.value = this.rtScene.texture;
    this.u.tBloom.value = this.up[0].texture;
    this.u.uTime.value = now;
    this.pass(this.mFinal, null);
    r.toneMapping = tm;
  }

  dispose(keepMaterials = false) {
    for (const t of [this.rtScene, ...(this.down || []), ...(this.up || [])]) if (t) t.dispose();
    this.rtScene = null;
    this.down = [];
    this.up = [];
    if (!keepMaterials) {
      for (const m of [this.mPre, this.mDown, this.mUp, this.mFinal]) m.dispose();
      this.quad.geometry.dispose();
    }
  }
}
