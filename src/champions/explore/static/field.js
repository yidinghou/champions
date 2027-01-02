// The board of a game's turn screen (040, 041): their row over mine, the middle line between them, my back down
// the left and theirs down the right. One element for the whole game: the page puts it back in place when it redraws around it, so what plays on it
// (player.js) isn't cut short. draw() changes only what differs, so a 60 fps tick stays cheap. What flies over the board is
// fx.js; weather, terrain, Trick Room and each side's screens are weather.js.
import {SIDE, D, esc, sprite, spriteSrc, hpPercent} from './chips.js';
import {boostText} from './pose.js';
import {arenaLayers, middleLine, sideChips} from './weather.js';
import {Fx, STATUS_COL} from './fx.js';
import {fitted} from './fxplan.js';

// each species' item used up in these steps: {species: item name}, one map a side
export const usedIn = steps => {
  const out = [{}, {}];
  for (const st of steps) for (const e of [st, ...(st.effects || [])]) if (e.used && e.mon) out[e.mon[0]][st.board[e.mon[0]][e.mon[1]].species] = e.used.name;
  return out;
};
const boostNotes = b => Object.entries(b || {}).filter(([, v]) => v).map(([s, v]) => `<span class="w-note">${esc(boostText(s, v))}</span>`).join('');
// what lasts on it: Taunt, Encore, confusion (055)
const effectTags = (effects, width) => {
  const {shown, rest} = fitted(effects, width / 5.7);                    // a letter of a tag is about 5.7 px wide
  return shown.map(e => `<span class="w-ef">${esc(e)}</span>`).join('') + (rest.length ? `<span class="w-ef" title="${esc(rest.join(', '))}">+${rest.length}</span>` : '');
};
const FLAGS = {went: '<span class="w-flag" title="moved">✓<i> moved</i></span>', moving: '<span class="w-flag on">• moving</span>', fainted: '<span class="w-flag">fainted</span>', '': ''};
function setHtml(el, html) { if (el._h !== html) { el._h = html; el.innerHTML = html; } }

const place = (s, n) => `<div class="w-mon" data-s="${s}" data-n="${n}" data-rate="${s ? 'their' : 'my'} Pokémon on the board"><span class="w-ask"></span>
  <div class="w-spr"><i class="ring"></i><img class="spr" alt=""><span class="pop"></span></div><div class="w-pl">
    <div class="w-nm"><b></b><span class="w-fl"></span></div>
    <div class="w-hpl"><div class="w-hpb"><i class="lag"></i><i class="fill"></i></div><span class="w-hp"></span></div>
    <div class="w-tags"></div></div><div class="w-eff"></div></div>`;
const row = s => `<div class="w-row ${SIDE[s]}">${place(s, 0)}${place(s, 1)}</div>`;
// a side's column (045): its name, its screens and hazards, and its back
const bench = s => `<div class="w-back ${SIDE[s]}" data-rate="${s ? 'their' : 'my'} back"><div class="w-lab">${s ? 'Their side' : 'My side'}<div class="sidecs"></div></div><div class="w-bh"></div><div class="w-minis"></div></div>`;

export class Field {
  constructor() {
    this.el = document.createElement('section');
    this.el.className = 'w-board'; this.el.dataset.rate = 'board';
    this.el.innerHTML = `${arenaLayers}${bench(0)}<div class="w-field">${row(1)}${middleLine}${row(0)}</div>${bench(1)}<div class="fxl"></div>`;
    this.slots = [...this.el.querySelectorAll('.w-mon')];
    for (const e of this.slots) e._q = Object.fromEntries(Object.entries({ask: '.w-ask', spw: '.w-spr', spr: '.spr', ring: '.ring', pop: '.pop', plate: '.w-pl', nm: '.w-nm b', flag: '.w-fl',
      hpl: '.w-hpl', fill: '.fill', lag: '.lag', hp: '.w-hp', tags: '.w-tags', eff: '.w-eff'}).map(([k, sel]) => [k, e.querySelector(sel)]));
    this.fx = new Fx(this.el, this);
  }
  slotOf([side, idx], P) { return this.slots.find(e => +e.dataset.s === side && P.slots[side][+e.dataset.n] === idx); }
  // v: what the page knows beside the board: marks {'side,place': 'moving'|'went'}, gold {'side,place': the question there},
  //    back(board) -> [their minis, mine], unseen: how many of theirs haven't shown, used: items gone before T
  // P: the pose to draw (pose.js); T, k: the turn and step it is from, or null for a board at rest
  draw(v, P, T = null, k = 0) {
    const st = T ? T.steps[k] : {}, on = P.board;
    this.fx.draw(T, k, P);                                   // first: it says how far a lunge goes
    const burst = T && P.ms > 0 && !P.cues.some(c => c.kind === 'item' && P.ms < c.at + 500);        // an item is gone once it has burst
    if (this._uk !== [k, burst].join() || this._uT !== T) { this._uk = [k, burst].join(); this._uT = T; this._used = T ? usedIn(T.steps.slice(0, burst ? k + 1 : k)) : [{}, {}]; }
    for (const e of this.slots) {
      const s = +e.dataset.s, n = +e.dataset.n, at = `${s},${n}`, id = P.slots[s][n], q = e._q, mark = v.marks[at] || '';
      e.classList.toggle('empty', id == null);
      setHtml(q.ask, id == null && v.gold && v.gold[at] ? `<span class="w-gold">${esc(v.gold[at])}</span>` : '');
      e.classList.toggle('moving', id != null && mark === 'moving');
      if (id == null) continue;
      const m = P[s + ',' + id], info = m.m;
      const look = info.look || info.species;                                     // its Mega's, a stance's, or an Illusion's (042)
      if (e._sp !== look) { e._sp = look; q.spr.src = spriteSrc(look); }
      let x = m.x + Math.sin(P.ms / 14) * 6 * m.shake, y = 8 * m.fade - 10 * m.hop + m.y, scale = 1, op = 1 - .65 * m.fade, white = 0;
      if (st.k === 'switch' && st.side === s && id === st.out) { scale = 1 - .5 * m.leave; op *= 1 - m.leave; y += (s ? -1 : 1) * 18 * m.leave; }
      if (st.k === 'leads' || (st.k === 'switch' && st.side === s && id === st.in)) {   // drops in, flashes white, settles
        const u = m.enter - 1;
        scale = .25 + .75 * (1 + 2.7 * u * u * u + 1.7 * u * u); op = Math.min(1, m.enter * 3); white = u * u; y -= 34 * white;
      }
      q.spr.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
      q.spr.style.opacity = op;
      q.spr.style.filter = `grayscale(${m.fade}) brightness(${1 + 1.4 * m.flash + 3 * white}) drop-shadow(0 0 ${10 * m.glow}px var(--sidec))`;
      q.plate.style.opacity = Math.max(op, .25);
      q.ring.style.opacity = m.ring;
      q.ring.style.transform = `scale(${1.7 - .7 * m.ring + .14 * m.ringhit})`;
      e.style.setProperty('--rh', m.ringhit);
      q.hpl.hidden = !!info.nohp;
      q.fill.style.width = `${Math.max(0, m.hp) / info.max * 100}%`; q.lag.style.width = `${Math.max(0, m.lag) / info.max * 100}%`;
      setHtml(q.hp, s ? `${hpPercent(Math.max(0, m.hp), info.max)}%` : `${Math.max(0, Math.round(m.hp))}/${info.max}`);
      setHtml(q.nm, esc(info.name));
      const flag = FLAGS[m.fade >= 1 ? 'fainted' : mark], line = q.flag.parentElement;
      if (q.flag._f !== info.name + flag) {                               // a long name leaves room for the tick alone
        setHtml(q.flag, flag); line.classList.remove('tight');
        line.classList.toggle('tight', line.scrollWidth > line.clientWidth);
        q.flag._f = line.clientWidth ? info.name + flag : null;
      }
      const gone = !info.item && ((this._used[s] || {})[info.species] || ((v.used || [])[s] || {})[info.species]);
      setHtml(q.tags, `${m.status ? `<span class="status" style="background:${STATUS_COL[m.status]}">${esc(m.status.toUpperCase())}</span>` : ''}${boostNotes(m.boosts)}${
        info.form ? `<span class="w-form">${esc(info.form)}</span>` : ''}${
        info.item ? `<span class="w-item">${esc(info.item)}</span>` : gone ? `<span class="w-item gone" title="${esc(gone)}, used"><span>${esc(gone)}</span>&nbsp;· used</span>` : ''}`);
      const lasts = (info.effects || []).join('|');
      if (q.eff._e !== lasts) {
        setHtml(q.eff, effectTags(info.effects, q.eff.clientWidth || 280));
        q.eff._e = q.eff.clientWidth ? lasts : null;                      // not on the page yet: fit it once it is
      }
      if (!m.pop) { if (q.pop._t) { q.pop._t = ''; q.pop.textContent = ''; q.pop.style.opacity = 0; } }
      else {
        if (q.pop._t !== m.pop.text + m.pop.cls) { q.pop._t = m.pop.text + m.pop.cls; q.pop.textContent = m.pop.text; q.pop.className = 'pop ' + m.pop.cls; }
        q.pop.style.opacity = m.pop.o; q.pop.style.transform = `translate(-50%, ${(m.tagged ? 52 : 0) - m.pop.y * 14}px)`;      // clear of the move's tag over it
      }
    }
    const back = v.back(on);
    for (const s of [0, 1]) {
      const r = this.el.querySelector(`.w-back.${SIDE[s]}`);
      setHtml(r.querySelector('.sidecs'), sideChips(P.arena, s));
      setHtml(r.querySelector('.w-bh'), s && v.unseen ? `Back · ${v.unseen} unseen, could be` : 'Back');
      setHtml(r.querySelector('.w-minis'), back[s].map(b => `<span class="w-mini ${b.down ? 'down' : ''} ${b.unseen ? 'unseen' : ''}" title="${esc(b.label || b.species)}">${sprite(b.species)}<i>${esc(b.label || '')}</i></span>`).join(''));
    }
  }
}
