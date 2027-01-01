// The effects over the field (041): the move's tag, the lunge, a status acted out, the arrows, an item bursting, the washes and
// Trick Room's twist. fxplan.js says what and when; this draws the cues of one step at one moment, so it can be scrubbed.
import {esc, tyIcon, typeColor} from './chips.js';
import {seg} from './pose.js';
import {drawArena, FIELD_COL, STAYS, still} from './weather.js';

export const STATUS_COL = {par: '#e0b400', slp: '#8c8c94', brn: '#e8702a', psn: '#9a4fc0', tox: '#9a4fc0', frz: '#4aa8dc'};

const key = ([s, i]) => s + ',' + i;
const TWIST = [[0, 0, 1], [.25, -7, .97], [.55, 6, .98], [.8, -3, 1], [1, 0, 1]];         // [when, skew, scale]
const CRUMBS = [...Array(9).keys()].map(i => ({a: i / 9 * 2 * Math.PI + (i % 2) * .3, far: 30 + (i * 7) % 16}));
const sign = d => `<svg viewBox="0 0 24 24"><path d="${d}"/></svg>`, DROP = sign('M12 2.5c4.4 5.2 6.5 8.400 6.500 11.500a6.500 6.500 0 0 1-13 0c0-3.100 2.100-6.300 6.500-11.500Z');
const SIGN = {brn: sign('M12.500 2c.6 4.200 5.900 6.300 5.900 12.200a6.400 6.400 0 0 1-12.800 0c0-3 1.900-4.400 2.300-7.400 1.700.9 2.700 2.200 2.900 4.100 1.400-2.200 2.300-5.200 1.700-8.900Z'), par: sign('M14 2 5 13.500h5.500L8.500 22 18 10h-5.500L14 2Z'),
  slp: '<b>Z</b>', frz: '<b>❄</b>', psn: DROP, tox: DROP};
const fades = (x, up = .1, down = .2) => Math.min(1, x / up, (1 - x) / down);

function twist(x, back) {
  const i = Math.max(1, TWIST.findIndex(([at]) => at >= x)), [a, k0, s0] = TWIST[i - 1], [b, k1, s1] = TWIST[i];
  const f = (1 - Math.cos(Math.PI * seg(x, a, b))) / 2;
  return `skewX(${(k0 + (k1 - k0) * f) * (back ? -1 : 1)}deg) scale(${s0 + (s1 - s0) * f})`;
}

const DASH = 70, EDGE = 30;                                // px: how far a lunge goes at most, and from a sprite's middle to its edge
export class Fx {
  constructor(fd, field) { Object.assign(this, {fd, field, layer: fd.querySelector('.fxl'), T: null, k: null, parts: []}); }
  reset() { this.T = this.k = null; const s = this.fd.querySelector('.shower'); s.dataset.id = '-'; }        // a new size: laid out again
  // the middle of a Pokémon's sprite, in the field's own pixels: the page is zoomed, so the screen's are scaled
  centre(mon, T, k) {
    const e = this.field.slotOf(mon, {slots: T.slots[k]}) || this.field.slotOf(mon, {slots: T.slots[k + 1]});
    if (!e) return null;
    const R = this.fd.getBoundingClientRect(), r = e._q.spw.getBoundingClientRect(), z = R.width / this.fd.offsetWidth || 1;
    return [((r.left + r.right) / 2 - R.left) / z - this.fd.clientLeft, ((r.top + r.bottom) / 2 - R.top) / z - this.fd.clientTop];
  }
  add(cls, html = '', css = '') {
    const e = document.createElement('div');
    e.className = cls; e.innerHTML = html; e.style.cssText = css + ';opacity:0';
    this.layer.appendChild(e);
    return e;
  }
  build(T, k) {
    this.T = T; this.k = k;
    this.fd.style.transform = '';                            // measured flat, not mid-twist
    this.layer.innerHTML = '';
    this.at = {};
    this.parts = !T ? [] : T.plans[k].cues.map(c => {
      const at = c.mon && this.centre(c.mon, T, k);
      for (const to of c.kind === 'lunge' ? c.to : []) this.at[key(to)] = this.centre(to, T, k);      // a lunge may go for more than one
      if (at) this.at[key(c.mon)] = at;
      const make = this[c.kind];
      const set = make && (!c.mon || at) ? make.call(this, c, at) : null;
      return set && {c, set};
    }).filter(Boolean);
  }
  draw(T, k, P) {
    if (!this.fd.offsetWidth) return;                        // not on screen: under the Matrix, or its window closing
    if (this.T !== T || this.k !== k) this.build(T, k);
    const live = P.cues.length > 0, st = T ? T.steps[k] : {};
    for (const {c, set} of this.parts) set(live && P.ms >= c.at && P.ms <= c.at + c.len ? seg(P.ms, c.at, c.at + c.len) : null);
    let air = STAYS, frame = P.arena.room ? 1 : 0, shown = (P.arena.weather || {}).id || '', says = live && st.eot ? 'End of turn' : '', turn = '';
    for (const c of P.cues) {
      if (P.ms < c.at || P.ms > c.at + c.len) continue;
      const x = seg(P.ms, c.at, c.at + c.len);
      if (c.kind === 'weather') {
        if (c.to) air = x < .15 ? x / .15 : x < .65 ? 1 : 1 + (STAYS - 1) * seg(x, .65, 1);
        else { shown = c.from; air = STAYS * (1 - x); }
      } else if (c.kind === 'twist') { frame = c.back ? 1 - x : x; if (!still()) turn = twist(x, c.back); }
      else if (c.kind === 'say') says = c.text;
    }
    this.fd.style.transform = turn;
    drawArena(this.fd, P.arena, {air, frame, says, shown});
    // a lunge: a short dash toward its target (or between several), never past halfway
    this.fd.querySelectorAll('.w-row').forEach(r => { r.style.zIndex = ''; });
    for (const id in this.at) {
      const m = P[id], l = m && m.lunge, a = this.at[id], ends = l ? l.to.map(to => this.at[key(to)]).filter(Boolean) : [];
      if (!l || !a || !ends.length || still()) continue;
      const b = [0, 1].map(i => ends.reduce((n, e) => n + e[i], 0) / ends.length), mid = this.fd.querySelector('.mid');
      const dx = b[0] - a[0], dy = b[1] - a[1], far = Math.hypot(dx, dy) || 1;
      const room = Math.abs(mid.offsetTop + mid.offsetHeight / 2 - a[1]) - EDGE;      // up to halfway, by the sprite's edge
      const go = Math.min(DASH / far, .4, Math.abs(dy) > 20 ? Math.max(8, room) / Math.abs(dy) : 1) * l.reach;
      m.x = dx * go; m.y = dy * go;
      const slot = this.field.slotOf(id.split(',').map(Number), P);
      if (slot) slot.closest('.w-row').style.zIndex = 2;
    }
  }
  // ---- one maker a kind: it adds its elements and returns set(x), x from 0 to 1, or null when it isn't playing ----
  tag(c, [x, y]) {
    const e = this.add(`fxtag ${c.ability ? 'abil' : ''}`, c.ability ? `<small>ability</small>${esc(c.text)}` : `<span class="ico">${tyIcon(c.type)}</span>${esc(c.text)}`,
      `left:${x + 40}px;top:${y - 48}px;--ty:${c.ability ? 'var(--muted)' : typeColor(c.type)}`);
    return q => { e.style.opacity = q == null ? 0 : fades(q); e.style.transform = `translate(-100%, ${q == null ? 0 : 8 * (1 - Math.min(1, q * 8))}px)`; };
  }
  arrows(c, [x, y]) {
    const n = Math.min(3, c.n) * 3;
    const all = [...Array(n).keys()].map(i => ({late: (i % 3) * .09 + Math.floor(i / 3) * .14,
      e: this.add(`fxarrow ${c.mon[0] ? 'foe' : 'me'}`, c.dir > 0 ? '▲' : '▼', `left:${x + (i % 3 - 1) * 22}px;top:${y}px`)}));
    return q => all.forEach(({e, late}) => {
      const p = q == null ? 0 : seg(q, late, late + .5);
      e.style.opacity = q == null ? 0 : Math.sin(Math.PI * p);
      e.style.transform = `translate(-50%, -50%) translateY(${c.dir * (22 - 52 * p)}px)`;
    });
  }
  item(c, [x, y]) {
    const src = `/itemicon/${encodeURIComponent(c.item.id)}.png`;
    const tag = this.add('fxitem', `<img src="${src}" alt="" onerror="this.style.visibility='hidden'"><span>${esc(c.item.name)}</span>`, `left:${x - 22}px;top:${y - 16}px`), img = tag.querySelector('img');
    const bits = CRUMBS.map(({a, far}) => ({a, far, e: this.add('fxcrumb', '', `left:${x - 50}px;top:${y - 24}px`)}));
    return q => {
      const v = q ?? 0, gone = seg(v, .5, .58);
      tag.style.opacity = q == null ? 0 : fades(v, .1, .15);
      tag.style.transform = `translate(-50%, -50%) scale(${.6 + .4 * Math.min(1, v * 7)})`;
      img.style.transform = `scale(${1 + .7 * seg(v, .25, .5)})`; img.style.opacity = 1 - gone;
      bits.forEach(({a, far, e}) => { const p = seg(v, .5, .95);
        e.style.opacity = q == null || !p ? 0 : 1 - p;
        e.style.transform = `translate(${Math.cos(a) * far * p}px, ${Math.sin(a) * far * p + 22 * p * p}px)`; });
    };
  }
  wash(c) {
    const col = c.field ? FIELD_COL[c.field] : typeColor(c.type);
    let css = 'inset:0';
    if (c.where !== 'field') { const r = this.fd.querySelector(`.w-row.${c.where ? 'foe' : 'me'}`); css = `left:${r.offsetLeft}px;width:${r.offsetWidth}px;top:${r.offsetTop}px;height:${r.offsetHeight}px`; }
    const e = this.add('fxwash', '', `${css};--ty:${col}`);
    return q => { e.style.opacity = q == null ? 0 : fades(q, .3, .5) * .5; if (!still()) e.style.clipPath = `inset(0 ${100 * (1 - Math.min(1, (q || 0) / .35))}% 0 0)`; };
  }
  tint(c, [x, y]) { return this.add('fxtint', '', `left:${x}px;top:${y}px;--ty:${STATUS_COL[c.status]}`); }
  status(c, [x, y]) {                          // each does what it is: flames lick up, bolts crackle, Zs drift off, bubbles rise, ice closes over
    const glow = this.tint(c, [x, y]), col = `--ty:${STATUS_COL[c.status]}`, s = c.status, lit = q => { glow.style.opacity = q == null ? 0 : fades(q, .15, .3) * .6; };
    if (s === 'frz') {
      const e = this.add('fxice', '<i></i>', `left:${x}px;top:${y}px;${col}`);
      return q => { const v = q || 0, on = seg(v, 0, .25); lit(q); e.style.opacity = q == null ? 0 : Math.min(on, (1 - v) / .2);
        e.style.clipPath = `inset(${100 * (1 - on)}% 0 0 0)`; e.firstChild.style.transform = `translateX(${-90 + 190 * seg(v, .35, .7)}px) skewX(-20deg)`; };
    }
    const n = {brn: 7, par: 5, slp: 3}[s] || 8, spin = i => (i * 37 % 100) / 100;                          // the same places every time, so it can be scrubbed
    const all = [...Array(n).keys()].map(i => this.add(`fxbit b-${s}`, s === 'psn' || s === 'tox' ? '' : SIGN[s], `left:${x}px;top:${y}px;${col}`));
    return q => { lit(q); all.forEach((e, i) => {
      const at = i / n * .45, p = q == null ? 0 : seg(q, at, at + .5), side = (i * 3 % n + .5) / n * 2 - 1;
      let dx = side * 34, dy = 28 - 62 * p, size = 1.25 - .5 * p, o = fades(p, .15, .35), turn = 0;
      if (s === 'par') { dx = side * 40; dy = (spin(i) - .5) * 56; size = 1.1 + .4 * spin(i + 2); o = p > 0 && p < 1 && Math.floor(p * 6) % 2 === 0 ? 1 : 0; turn = side * 25; }
      else if (s === 'slp') { dx = 14 + 26 * p + i * 5; dy = -10 - 42 * p; size = .6 + .7 * p; }
      else if (s === 'psn' || s === 'tox') { dx += 5 * Math.sin(p * 9 + i); size = .7 + .8 * spin(i); }
      else dx += 4 * Math.sin(p * 8 + i);
      e.style.opacity = p > 0 && p < 1 ? o : 0;
      e.style.transform = `translate(-50%, -50%) translate(${dx}px, ${dy}px) rotate(${turn}deg) scale(${size})`; }); };
  }
}
