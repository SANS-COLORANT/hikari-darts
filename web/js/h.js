import { h, render, Fragment } from 'preact';
import htm from 'htm';
export const html = htm.bind(h);
export { h, render, Fragment };

export const FAM_LABEL = { S: 'SIMPLE', D: 'DOUBLE', T: 'TRIPLE', BULL: 'BULL', MISS: 'RATÉ' };

export function cls(...parts) {
  return parts.filter(Boolean).join(' ');
}

export function pad2(n) {
  return String(n).padStart(2, '0');
}
