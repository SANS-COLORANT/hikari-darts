// Connexion WebSocket au Raspberry Pi : état de la borne, événements, aperçu des LED.
import { useEffect, useState } from 'preact/hooks';

export const store = { info: null, state: null, connected: false, view: 'borne' };
const listeners = new Set();
const eventListeners = new Set();
const ledListeners = new Set();
let ws = null;
let ledSubs = 0;
let retry = 0;

function notify() {
  for (const fn of listeners) fn();
}

// Appli Android : la liaison passe par Bluetooth. Le pont natif HikariNative (Java/Kotlin)
// joue le rôle du WebSocket et appelle window.__hikari.open / msg / close.
export const NATIVE = typeof window !== 'undefined' && window.HikariNative ? window.HikariNative : null;

class NativeSocket {
  constructor() {
    this.readyState = 0;
    window.__hikari = {
      open: () => {
        if (this.readyState !== 0) return;
        this.readyState = 1;
        if (this.onopen) this.onopen();
      },
      msg: (data) => { if (this.onmessage) this.onmessage({ data }); },
      close: () => {
        if (this.readyState === 3) return;
        this.readyState = 3;
        if (this.onclose) this.onclose();
      },
    };
    NATIVE.open();
  }

  send(text) { NATIVE.send(text); }

  close() { this.readyState = 3; NATIVE.close(); }
}

export function connect(view) {
  store.view = view;
  if (NATIVE) {
    ws = new NativeSocket();
  } else {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    ws = new WebSocket(`${proto}://${location.host}/ws`);
  }
  ws.onopen = () => {
    retry = 0;
    store.connected = true;
    send({ t: 'hello', view, leds: ledSubs > 0 });
    notify();
  };
  ws.onmessage = (e) => {
    let m;
    try { m = JSON.parse(e.data); } catch { return; }
    if (m.t === 'state') {
      store.state = m.s;
      notify();
    } else if (m.t === 'info') {
      store.info = m;
      notify();
    } else if (m.t === 'events') {
      for (const fn of eventListeners) fn(m.ev);
    } else if (m.t === 'leds') {
      const bin = atob(m.d);
      const arr = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
      store.leds = arr;
      for (const fn of ledListeners) fn(arr);
    }
  };
  ws.onclose = () => {
    store.connected = false;
    notify();
    retry = Math.min(retry + 1, 5);
    setTimeout(() => connect(view), 400 * retry);
  };
}

export function send(obj) {
  if (ws && ws.readyState === 1) ws.send(JSON.stringify(obj));
}

export function action(a, extra = {}) {
  send({ t: 'action', a, ...extra });
}

export function hit(seg) {
  send({ t: 'hit', seg });
}

export function useStore() {
  const [, set] = useState(0);
  useEffect(() => {
    const fn = () => set((x) => x + 1);
    listeners.add(fn);
    return () => listeners.delete(fn);
  }, []);
  return store;
}

export function onEvents(fn) {
  eventListeners.add(fn);
  return () => eventListeners.delete(fn);
}

export function onLeds(fn) {
  ledListeners.add(fn);
  ledSubs++;
  if (ledSubs === 1) send({ t: 'leds', on: true });
  if (store.leds) fn(store.leds);
  return () => {
    ledListeners.delete(fn);
    ledSubs--;
    if (ledSubs === 0) send({ t: 'leds', on: false });
  };
}
