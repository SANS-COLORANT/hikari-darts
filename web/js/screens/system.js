import { html, cls } from '../h.js';
import { useState } from 'preact/hooks';
import { action, send, hit, store } from '../net.js';
import { Board, ORDER, kindOf, numberOf, zoneToSegment } from '../board.js';
import { TopBar, Hints, Rows, MENU_HINTS } from './common.js';

const AWARD_SHORT = { ton80: 'TON 80', hat_trick: 'HAT TRICK', three_black: '3 IN BLACK', high_ton: 'HIGH TON', low_ton: 'LOW TON',
  three_bed: '3 IN A BED', white_horse: 'WHITE HORSE', shanghai: 'SHANGHAI', perfect: 'PARFAIT', jackpot: 'JACKPOT',
  checkout: 'CHECKOUT', killer: 'KILLER', half: 'HALF-IT' };

function awardsText(aw) {
  return Object.entries(aw || {}).map(([k, v]) => `${AWARD_SHORT[k] || k.toUpperCase()}${v > 1 ? ' ×' + v : ''}`).join(' · ');
}

export function Results() {
  const st = store.state;
  const r = st.results;
  if (!r) return null;
  const players = r.players || [];
  const win = r.winners.map((i) => players[i]).filter(Boolean);
  const color = win[0] ? win[0].color : '#ffcc3d';
  const statLabel = r.summary.some((s) => s.mpr) ? 'MPR' : 'PPD';
  return html`<div>
    <${TopBar} title=${r.title} sub=${r.subtitle} />
    <div class="results">
      <div>
        <div class="winner" style=${`--c:${color}`}>
          <small>${win.length > 1 ? 'ÉGALITÉ' : 'VAINQUEUR'}</small>
          <h2>${win.map((p) => p.name).join(' & ') || '—'}</h2>
        </div>
        <div class="rtable">
          <div class="rline head"><span>#</span><span>JOUEUR</span><span>SCORE</span><span>${statLabel}</span><span>MEILLEUR TOUR</span></div>
          ${r.ranking.map((i, k) => {
            const s = r.summary[i];
            const p = players[i] || {};
            return html`<div class="rline panel edge" style=${`--c:${p.color}`}>
              <span>${k + 1}</span><span>${s.name}</span><b>${s.score}</b><b>${statLabel === 'MPR' ? s.mpr.toFixed(2) : s.ppd.toFixed(2)}</b><b>${s.best_turn}</b>
              ${Object.keys(s.awards || {}).length ? html`<span class="awards">${awardsText(s.awards)}</span>` : null}
            </div>`;
          })}
        </div>
      </div>
      <div style="padding-top:60px"><${Rows} rows=${r.rows.map((l) => ({ label: l }))} cursor=${r.row} /></div>
    </div>
    <${Hints} items=${[['▲▼', 'Choisir'], ['OK', 'Valider']]} />
  </div>`;
}

export function Settings() {
  const s = store.state.settings;
  if (!s) return null;
  const L = s.leds;
  return html`<div>
    <${TopBar} title="Réglages" />
    <div class="sys" style="grid-template-columns:1000px 1fr">
      <${Rows} rows=${s.rows} cursor=${store.state.cursor.row % s.rows.length} />
      <div class="kv">
        <div>Pilote LED : <b>${L.driver}</b> · <b>${L.count}</b> LED</div>
        <div>Courant estimé : <b>${(L.current_ma / 1000).toFixed(2)} A</b> / ${(L.max_ma / 1000).toFixed(1)} A ${L.limited ? html`<b style="color:var(--gold)">· limité</b>` : ''}</div>
        <div>Calcul d'une image : <b>${L.frame_ms} ms</b></div>
        <div class="warn" style="font-size:22px;color:var(--muted)">Le courant max protège votre alimentation : mettez la valeur
          de votre bloc 5 V moins 0,5 A pour le Raspberry.</div>
      </div>
    </div>
    <${Hints} items=${[['▲▼', 'Réglage'], ['◀▶', 'Changer'], ['RETOUR', 'Menu']]} />
  </div>`;
}

export function Profiles() {
  const list = store.state.profiles || [];
  const add = () => {
    const name = window.prompt('Nom du nouveau joueur');
    if (name && name.trim()) send({ t: 'profile', op: 'add', name });
  };
  const rename = (p) => {
    const name = window.prompt('Nouveau nom', p.name);
    if (name && name.trim()) send({ t: 'profile', op: 'rename', id: p.id, name });
  };
  const del = (p) => {
    if (window.confirm(`Supprimer ${p.name} ?`)) send({ t: 'profile', op: 'delete', id: p.id });
  };
  const COLORS = ['#39E6FF', '#FF3E8A', '#FFCC3D', '#7DFF6A', '#FF8A3D', '#B18CFF', '#FF4D4D', '#3DFFC5'];
  const recolor = (p) => {
    const i = COLORS.indexOf(p.color.toUpperCase());
    send({ t: 'profile', op: 'color', id: p.id, color: COLORS[(i + 1) % COLORS.length] });
  };
  return html`<div>
    <${TopBar} title="Joueurs" />
    <div class="sys" style="grid-template-columns:1fr">
      <div>
        <div class="btns" style="margin:0 0 20px"><button class="btn primary" onClick=${add}>Ajouter un joueur</button></div>
        <div class="rtable" style="margin-top:0">
          <div class="rline head" style="grid-template-columns:1fr 160px 160px 160px 160px 420px"><span>JOUEUR</span><span>PARTIES</span><span>VICTOIRES</span><span>PPD 01</span><span>MPR</span><span /></div>
          ${list.map((p) => {
            const s = p.stats || {};
            return html`<div class="rline panel edge" style=${`--c:${p.color};grid-template-columns:1fr 160px 160px 160px 160px 420px`}>
              <span>${p.name}</span><b>${s.games || 0}</b><b>${s.wins || 0}</b><b>${s.ppd_x01 ? s.ppd_x01.toFixed(1) : '—'}</b><b>${s.mpr_best ? s.mpr_best.toFixed(2) : '—'}</b>
              <span class="btns" style="margin:0"><button class="btn" onClick=${() => rename(p)}>Renommer</button>
                <button class="btn" onClick=${() => recolor(p)}>Couleur</button><button class="btn danger" onClick=${() => del(p)}>Supprimer</button></span>
            </div>`;
          })}
          ${!list.length && html`<div class="kv">Aucun joueur enregistré. Ajoutez-en depuis la tablette : leurs statistiques seront suivies d'une partie à l'autre.</div>`}
        </div>
      </div>
    </div>
    <${Hints} items=${[['RETOUR', 'Menu']]} />
  </div>`;
}

export function Calibrate() {
  const c = store.state.calib;
  if (!c) return null;
  const seg = c.segment;
  const hl = seg && !seg.startsWith('btn:') ? (seg === 'SB' || seg === 'DB' ? [seg] : seg[0] === 'S' ? ['SO' + seg.slice(1), 'SI' + seg.slice(1)] : [seg]) : [];
  const sim = store.info && store.info.hw && store.info.hw.sim;
  return html`<div>
    <${TopBar} title="Calibrer la cible" sub=${`${c.learned} CODES APPRIS`} />
    <div class="sys">
      <div class="boardbox"><${Board} highlight=${hl} onZone=${sim ? (z) => hit(zoneToSegment(z)) : null} /></div>
      <div>
        ${c.done ? html`
          <div class="callout"><small>TERMINÉ</small>${c.learned} codes</div>
          <div class="kv" style="margin:20px 0">Enregistrez pour utiliser ces codes. Ils sont écrits dans data/keys.ini.</div>
          <${Rows} rows=${[{ label: 'Enregistrer' }, { label: 'Recommencer' }, { label: 'Annuler' }]} cursor=${store.state.cursor.row % 3} />
        ` : html`
          <div class="callout"><small>LANCEZ UNE FLÉCHETTE DANS</small>${c.label}</div>
          <div class="progress"><i style=${`width:${(100 * c.index) / c.total}%`} /></div>
          <div class="kv">Segment <b>${c.index + 1}</b> sur ${c.total} · la zone clignote sur la cible si les LED sont réglées</div>
          ${c.last && html`<div class="kv">Dernier : <b>${c.last.segment}</b> = code <b>${c.last.code}</b></div>`}
          ${c.dup && html`<div class="warn">Attention : le code ${c.dup.code} était déjà celui de ${c.dup.segment}. Vérifiez le câblage ou recommencez ce segment (◀).</div>`}
          ${c.matrix !== 'gpio' && !sim ? html`<div class="warn">La matrice n'est pas activée dans hardware.ini ([matrix] driver = gpio).</div>` : null}
          <div class="btns">
            <button class="btn" onClick=${() => action('left')}>◀ Segment précédent</button>
            <button class="btn" onClick=${() => action('right')}>Passer ▶</button>
            <button class="btn danger" onClick=${() => action('back')}>Quitter</button>
          </div>`}
      </div>
    </div>
    <${Hints} items=${[['◀', 'Précédent'], ['▶ / OK', 'Passer'], ['RETOUR', 'Quitter sans enregistrer']]} />
  </div>`;
}

export function BoardTest() {
  const b = store.state.boardtest;
  if (!b) return null;
  const sim = store.info && store.info.hw && store.info.hw.sim;
  return html`<div>
    <${TopBar} title="Tester la cible" sub=${`${b.known} SEGMENTS CONNUS`} />
    <div class="sys">
      <div class="boardbox"><${Board} onZone=${sim ? (z) => hit(zoneToSegment(z)) : null} /></div>
      <div>
        <div class="callout" style="font-size:80px"><small>DERNIÈRES FLÉCHETTES</small></div>
        ${b.log.map((l) => html`<div class="logline panel"><span>${l.time}</span><b>${l.segment || 'INCONNU'}</b><span class="mono">${l.code}</span></div>`)}
        ${!b.log.length && html`<div class="kv">Lancez des fléchettes : chacune s'affiche ici avec son code matrice et s'allume sur la cible.</div>`}
      </div>
    </div>
    <${Hints} items=${[['RETOUR', 'Menu']]} />
  </div>`;
}

const PER_DEFAULT = { E: 0, D: 3, SO: 4, T: 2, SI: 4 };

export function LedMap() {
  const m = store.state.ledmap;
  const [per, setPer] = useState(PER_DEFAULT);
  if (!m) return null;
  const op = (o, extra = {}) => send({ t: 'ledmap', op: o, ...extra });
  const labels = {};
  for (const [z, v] of Object.entries(m.zones)) {
    if (kindOf(z) !== 'E') labels[z] = v.length > 9 ? v.split(/[,-]/)[0] + '…' : v;
  }
  const step = (k, d) => setPer({ ...per, [k]: Math.max(0, Math.min(20, per[k] + d)) });
  return html`<div>
    <${TopBar} title="Assistant LED" sub=${`${m.count} LED ASSOCIÉES`} />
    <div class="sys">
      <div class="boardbox"><${Board} live=${false} labels=${labels} onZone=${(z) => op('assign', { zone: z })} /></div>
      <div>
        <div class="kv">Le ruban allume en blanc les LED <b>${m.cursor}</b> à <b>${m.cursor + m.size - 1}</b>.
          Touchez sur la cible virtuelle la zone où elles se trouvent : elles lui sont associées et on passe au morceau suivant.</div>
        <div class="num-input" style="margin-top:20px">Taille du morceau
          <button class="btn" onClick=${() => op('size', { delta: -1 })}>−</button><b>${m.size}</b>
          <button class="btn" onClick=${() => op('size', { delta: 1 })}>+</button></div>
        <div class="btns">
          <button class="btn" onClick=${() => op('undo')}>Annuler (${m.history})</button>
          <button class="btn" onClick=${() => op('skip')}>Sauter ces LED</button>
          <button class="btn" onClick=${() => { const v = window.prompt('Aller à la LED n°', m.cursor); if (v !== null) op('cursor', { value: parseInt(v, 10) || 0 }); }}>Aller à…</button>
          <button class="btn danger" onClick=${() => window.confirm('Tout effacer ?') && op('clear')}>Tout effacer</button>
        </div>
        <div class="kv" style="margin-top:34px">Câblage régulier ? Générez tout d'un coup (secteur 20 d'abord, sens horaire, de l'extérieur vers le centre, un secteur sur deux en sens inverse) :</div>
        <div class="btns">
          ${['E', 'D', 'SO', 'T', 'SI'].map((k) => html`<span class="num-input">${{ E: 'Anneau', D: 'Double', SO: 'S ext', T: 'Triple', SI: 'S int' }[k]}
            <button class="btn" onClick=${() => step(k, -1)}>−</button><b>${per[k]}</b><button class="btn" onClick=${() => step(k, 1)}>+</button></span>`)}
        </div>
        <div class="btns">
          <button class="btn" onClick=${() => op('generate', { per, serpentine: true })}>Générer (aller-retour)</button>
          <button class="btn" onClick=${() => op('generate', { per, serpentine: false })}>Générer (même sens)</button>
        </div>
        <div class="btns" style="margin-top:34px">
          <button class="btn primary" onClick=${() => op('save')}>Enregistrer</button>
          <button class="btn" onClick=${() => op('quit')}>Quitter</button>
        </div>
      </div>
    </div>
  </div>`;
}

export function LedTest() {
  const t = store.state.ledtest;
  if (!t) return null;
  const L = t.leds;
  return html`<div>
    <${TopBar} title="Test LED" />
    <div class="sys">
      <div class="boardbox"><${Board} /></div>
      <div>
        <div class="btns" style="margin:0 0 30px">${t.modes.map((m, i) => html`<button class=${cls('btn', i === t.mode && 'primary')}
          onClick=${() => action('noop', { mode: i })}>${m}</button>`)}</div>
        <div class="callout"><small>${t.modes[t.mode].toUpperCase()}</small>${t.mode === 2 ? `LED ${t.index}` : t.label || '—'}</div>
        ${t.mode === 2 && html`<div class="btns">
          <button class="btn" onClick=${() => action('down')}>◀ LED précédente</button>
          <button class="btn" onClick=${() => action('up')}>LED suivante ▶</button></div>`}
        <div class="kv" style="margin-top:30px">
          <div>Pilote : <b>${L.driver}</b> · ${L.count} LED · luminosité ${Math.round(L.brightness * 100)} %</div>
          <div>Courant estimé : <b>${(L.current_ma / 1000).toFixed(2)} A</b>${L.limited ? ' (limité)' : ''}</div>
        </div>
      </div>
    </div>
    <${Hints} items=${[['◀▶', 'Mode'], ['▲▼', 'LED suivante / précédente'], ['RETOUR', 'Menu']]} />
  </div>`;
}

export function Power() {
  const p = store.state.power;
  if (!p) return null;
  return html`<div>
    <${TopBar} title="Arrêt" />
    <div class="sys" style="grid-template-columns:900px 1fr">
      <${Rows} rows=${p.rows.map((l) => ({ label: l }))} cursor=${p.row} />
      <div class="kv">Éteignez toujours le Raspberry depuis ici avant de couper le courant : la carte SD n'aime pas les coupures brutales.</div>
    </div>
    <${Hints} items=${MENU_HINTS.slice(0, 3)} />
  </div>`;
}
