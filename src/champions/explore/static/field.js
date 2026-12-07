// The battle field: the actives and the bench, the wires of the step being played, and the text box under it.
// draw(T, k, p, P, t, ends) sets styles and rewrites text only when it changes, so a 60 fps tick stays cheap.
import {SIDE, PLAYER, esc, sprite, spriteSrc, monChip, moveChip} from './chips.js';
import {seg, arrowsOf, boostText, hpColor} from './pose.js';

const leadsText = (st, board) => [0, 1].map(s => `${PLAYER[s]} sends in ${
  st.mons.filter(m => m[0] === s).map(m => chipOf(board, m)).join(' ')}`).join(' · ');
import {arenaLayers, drawArena} from './weather.js';

const NS = 'http://www.w3.org/2000/svg';
export const chipOf = (board, [s, i], mini = true) =>
  monChip(board[s][i].name, board[s][i].species, s).replace('chip mon', mini ? 'chip mon mini' : 'chip mon');
const boostChips = b => Object.entries(b || {}).filter(([, v]) => v)
  .map(([s, v]) => `<span class="bs ${v > 0 ? 'up' : ''}">${boostText(s, v)}</span>`).join('');

// one set of wires: a halo, a stroke and an arrowhead per path, and a comet at each drawing tip
function wire(svg, paths, color) {
  const g = document.createElementNS(NS, 'g');
  svg.appendChild(g);
  const add = (tag, attrs, style) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (style) e.setAttribute('style', style);
    g.appendChild(e);
    return e;
  };
  const halo = paths.map(d => add('path', {d, fill: 'none', 'stroke-width': 7.5}, 'stroke:var(--halo)'));
  const line = paths.map(d => add('path', {d, fill: 'none', stroke: color, 'stroke-width': 3.5}));
  const len = line.map(e => e.getTotalLength());
  const heads = line.map((e, i) => {
    const a = e.getPointAtLength(len[i]), b = e.getPointAtLength(Math.max(0, len[i] - 4));
    let dx = a.x - b.x, dy = a.y - b.y;
    const h = Math.hypot(dx, dy) || 1; dx /= h; dy /= h;
    const bx = a.x - dx * 12, by = a.y - dy * 12, px = -dy * 6.6, py = dx * 6.6;
    return add('path', {d: `M${bx + px} ${by + py}L${a.x} ${a.y}L${bx - px} ${by - py}Z`, fill: color});
  });
  const comets = line.map(() => add('circle', {r: 6, fill: color}, `filter:drop-shadow(0 0 5px ${color})`));
  return {set(draw) {
    g.style.opacity = draw > 0 ? 1 : 0;
    line.forEach((e, i) => {
      for (const x of [e, halo[i]]) { x.style.strokeDasharray = `${len[i]} ${len[i]}`; x.style.strokeDashoffset = len[i] * (1 - draw); }
    });
    heads.forEach(h => { h.style.opacity = seg(draw, .9, 1); });
    comets.forEach((c, i) => {
      const q = line[i].getPointAtLength(len[i] * draw);
      c.setAttribute('cx', q.x); c.setAttribute('cy', q.y);
      c.style.opacity = draw > 0 && draw < 1 ? 1 : 0;
    });
  }};
}

function setHtml(el, html) { if (el._h !== html) { el._h = html; el.innerHTML = html; } }
function setPop(el, pop) {
  if (!pop) { el.style.opacity = 0; return; }
  if (el._t !== pop.text + pop.cls) { el._t = pop.text + pop.cls; el.textContent = pop.text; el.className = 'pop ' + pop.cls; }
  el.style.opacity = pop.o;
  el.style.transform = `translate(-50%, ${-pop.y * 14}px)`;
}

function banner(T, k, t, ends) {
  if (t <= 0) return `<span class="n">${esc(ends[0].toUpperCase())}</span><span class="tag">press play to watch ${
    T.steps[0].k === 'leads' ? 'the leads come in' : 'the turn'}</span>`;
  const st = T.steps[k], S = T.boards[k], N = T.boards[k + 1], c = (mon, bd = N) => chipOf(bd, mon);
  const text = {
    leads: () => leadsText(st, N),
    move: () => `${c(st.user)} used ${moveChip(st.move)}${st.notes.length ? ` <span class="tag">${esc(st.notes.join(' · '))}</span>` : ''}`,
    ability: () => `${st.mon ? c(st.mon) + "'s " : ''}${esc(st.ability)} <span class="tag">${
      st.boosts.map(([m, s, v]) => `${esc(N[m[0]][m[1]].name)} ${boostText(s, v)}`).join(' · ')}</span>`,
    switch: () => st.replace || st.out == null ? `${PLAYER[st.side]} sent in ${c([st.side, st.in])}`
      : `${PLAYER[st.side]} withdrew ${c([st.side, st.out], S)} and sent in ${c([st.side, st.in])}`,
    faint: () => `${c(st.mon)} fainted!`,
    cant: () => `${c(st.mon)} couldn't move <span class="tag">${esc(st.why)}</span>`,
    residual: () => st.dmg ? `${c(st.mon)} is hurt by ${esc(st.why)}` : `${c(st.mon)} restored HP <span class="tag">${esc(st.why)}</span>`,
    note: () => `${st.mon ? c(st.mon) : ''}<span>${esc(st.text)}</span>`,
  }[st.k];
  return `<span class="n">${k + 1}/${T.steps.length}</span>${text()}${
    t >= T.total ? `<span class="n end">${esc(ends[1].toUpperCase())}</span>` : ''}`;
}

export class Field {
  constructor(box) {
    this.box = box;
    const slot = (s, n) => {
      const plate = `<div class="plate"><div class="top"><span><b class="nm"></b><span class="st"></span><span class="bst"></span></span><span class="hp"></span></div>
        <div class="hpb"><i class="lag"></i><i class="fill"></i></div></div>`;
      const spr = '<div class="spw"><img class="spr" alt=""><span class="pop"></span></div>';
      return `<div class="fslot ${SIDE[s]}" data-s="${s}" data-n="${n}">${s ? plate + spr : spr + plate}</div>`;
    };
    box.innerHTML = `<div class="fd">${arenaLayers}<div class="bench foe"></div><div class="frow foe">${slot(1, 0)}${slot(1, 1)}</div>
      <div class="frow me">${slot(0, 0)}${slot(0, 1)}</div><div class="bench me"></div><svg class="ov"></svg></div><div class="banner"></div>`;
    this.slots = [...box.querySelectorAll('.fslot')].map(e => {
      e._q = Object.fromEntries(['spr', 'spw', 'nm', 'st', 'bst', 'hp', 'fill', 'lag', 'pop', 'plate'].map(c => [c, e.querySelector('.' + c)]));
      return e;
    });
    this.key = null;
  }
  slotOf([side, idx], P) { return this.slots.find(e => +e.dataset.s === side && P.slots[side][+e.dataset.n] === idx); }
  layout(A, P) {
    const root = this.box.querySelector('.fd'), svg = root.querySelector('svg.ov');
    svg.innerHTML = '';
    const src = A && this.slotOf(A.src, P);
    if (!src) return null;
    const R = root.getBoundingClientRect();
    if (!R.width) return null;                              // not on screen (its window is closing)
    const centre = el => { const r = el._q.spw.getBoundingClientRect(); return [(r.left + r.right) / 2 - R.left, (r.top + r.bottom) / 2 - R.top]; };
    const [sx, sy] = centre(src), side = A.src[0];
    const paths = A.dst.map(mon => this.slotOf(mon, P)).filter(Boolean).map(el => {
      const [tx, ty] = centre(el);
      if (+el.dataset.s === side) {                        // the partner: an arc bowing toward the middle
        const bow = side ? 1 : -1, d = Math.sign(tx - sx);
        return `M${sx + d * 30} ${sy + bow * 26}Q${(sx + tx) / 2} ${sy + bow * 90} ${tx - d * 30} ${ty + bow * 26}`;
      }
      const dx = tx - sx, dy = ty - sy, L = Math.hypot(dx, dy), ux = dx / L, uy = dy / L;
      const ax = sx + ux * 42, ay = sy + uy * 42, bx = tx - ux * 44, by = ty - uy * 44;
      return `M${ax} ${ay}Q${(ax + bx) / 2 - uy * 30} ${(ay + by) / 2 + ux * 30} ${bx} ${by}`;
    });
    return paths.length ? wire(svg, paths, A.color) : null;
  }
  draw(T, k, p, P, t, ends) {
    const st = T.steps[k];
    drawArena(this.box.querySelector('.fd'), P.arena);
    for (const e of this.slots) {
      const s = +e.dataset.s, id = P.slots[s][+e.dataset.n];
      e.classList.toggle('vacant', id == null);             // only its shadow shows
      if (id == null) continue;
      const m = P[s + ',' + id], q = e._q, info = m.m;
      if (e._sp !== info.species) { e._sp = info.species; q.spr.src = spriteSrc(info.species); }
      let y = 26 * m.fade - 10 * m.hop, scale = 1, op = 1 - .8 * m.fade;
      if (st.k === 'switch' && st.side === s && id === st.out) { scale = 1 - .5 * m.leave; op *= 1 - m.leave; y += (s ? -1 : 1) * 18 * m.leave; }
      let burst = 0;
      if (st.k === 'leads' || (st.k === 'switch' && st.side === s && id === st.in)) {   // appears: drops in, flashes white, settles
        const e = m.enter, u = e - 1;
        scale = .25 + .75 * (1 + 2.7 * u * u * u + 1.7 * u * u);
        op = Math.min(1, e * 3); y -= 34 * (1 - e) * (1 - e); burst = (1 - e) * (1 - e);
      }
      q.spr.style.transform = `translate(${Math.sin(p * 110) * 6 * m.shake}px, ${y}px) scale(${scale})`;
      q.spr.style.opacity = op;
      q.spr.style.filter = `grayscale(${m.fade}) brightness(${1 + 1.4 * m.flash + 3 * burst}) drop-shadow(0 0 ${10 * m.glow}px var(--sidec))`;
      q.plate.style.opacity = Math.max(op, .25);
      q.fill.style.width = (m.hp / info.max * 100) + '%';
      q.fill.style.background = hpColor(m.hp / info.max);
      q.lag.style.width = (m.lag / info.max * 100) + '%';
      setHtml(q.nm, esc(info.name));
      setHtml(q.hp, `${Math.round(m.hp)}/${info.max}`);
      setHtml(q.st, m.status ? `<span class="status">${esc(m.status.toUpperCase())}</span>` : '');
      setHtml(q.bst, boostChips(m.boosts));
      setPop(q.pop, m.pop);
    }
    [0, 1].forEach(s => {
      const label = '<span class="lab">bench</span>';
      const minis = T.boards[k][s].map((_, i) => i).filter(i => !P.slots[s].includes(i)).map(i => {
        const m = P[s + ',' + i], f = m.hp / m.m.max;
        return `<span class="bmini ${m.fade >= 1 || m.hp <= 0 ? 'down' : ''}" title="${esc(m.m.name)}">${sprite(m.m.species)
          }<span class="mb"><i style="width:${f * 100}%;background:${hpColor(f)}"></i></span></span>`;
      }).join('');
      setHtml(this.box.querySelector(`.bench.${SIDE[s]}`), s ? minis + label : label + minis);
    });
    if (this.key !== k) { this.key = k; this.wires = this.layout(arrowsOf(st), P); }
    if (this.wires) this.wires.set(P.draw);
    const box = this.box.querySelector('.banner');
    setHtml(box, banner(T, k, t, ends));
    box.style.opacity = t <= 0 ? 1 : .35 + .65 * seg(p, 0, .08);
  }
}
