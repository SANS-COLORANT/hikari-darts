// Préférences de la tablette (gardées sur l'appareil) et contexte d'affichage partagé entre les écrans.
// affichage : auto = écran unique tant qu'aucun écran n'est branché sur la borne ; solo ; duo (avec l'écran du haut)
// son : auto = la tablette joue les sons quand elle est l'écran unique ; on ; off
// cible : 3d = écran de jeu en cible 3D (tablette écran unique) ; 2d = écran classique
// theme3d : effets de la cible 3D (cyber, neon) ; qualite3d : auto (s'adapte à la tablette), haute, eco
import { useEffect, useState } from 'preact/hooks';

export const PREFS = { affichage: 'auto', son: 'auto', cible: '3d', theme3d: 'cyber', qualite3d: 'auto' };
try { Object.assign(PREFS, JSON.parse(localStorage.getItem('hikari.tablette') || '{}')); } catch { /* stockage indisponible */ }
const prefListeners = new Set();

export function setPref(k, v) {
  PREFS[k] = v;
  try { localStorage.setItem('hikari.tablette', JSON.stringify(PREFS)); } catch { /* stockage indisponible */ }
  for (const fn of prefListeners) fn();
}

if (typeof window !== 'undefined') window.__hikariPrefs = { PREFS, setPref };   // démos filmées (tools/videos)

export function usePrefs() {
  const [, set] = useState(0);
  useEffect(() => {
    const fn = () => set((x) => x + 1);
    prefListeners.add(fn);
    return () => prefListeners.delete(fn);
  }, []);
  return PREFS;
}

/** Contexte d'affichage, mis à jour par app.js : la tablette est-elle l'écran de jeu ? */
export const display = { solo: false };

let webgl = null;
/** La cible 3D demande WebGL 2 (testé une fois). */
export function hasWebGL() {
  if (webgl === null) {
    try {
      webgl = !!document.createElement('canvas').getContext('webgl2');
    } catch {
      webgl = false;
    }
  }
  return webgl;
}

/** L'écran de jeu de cette partie est-il la cible 3D ? (tablette écran unique, jeux à points) */
export function use3d(game) {
  return !!(game && display.solo && PREFS.cible === '3d' && hasWebGL() && (game.layout === 'x01' || game.layout === 'score'));
}
