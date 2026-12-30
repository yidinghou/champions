// The battle board (040): a row a side, its two actives as sprite, name, HP and boosts, then its back as minis ("Back · 2
// unseen, could be"). Steps animate in place: HP drains, a sprite shakes, lunges, fades or drops in.
// draw(T, k, p, P, t, ends) sets styles and rewrites text only when it changes, so a 60 fps tick stays cheap.
// What plays over them is fx.js; weather, terrain, Trick Room and each side's screens are weather.js (041).
import {benchText, plateOn, plateTags} from './closed.js';
import {SIDE, esc, sprite, spriteSrc, D, hpPercent} from './chips.js';
import {boostText, hpColor} from './pose.js';
import {arenaLayers, middleLine, sideChips} from './weather.js';
import {Fx, STATUS_COL} from './fx.js';

// the six of each side, for the strips down the field's edges: roster.sides [[species]] and roster.seen [Set of species]
export const roster = {sides: [[], []], seen: [new Set(), new Set()]};

// each species' item used up in these steps: [{species: item name}], one map a side
export const usedIn = steps => {
  const out = [{}, {}];
  for (const st of steps) for (const e of [st, ...(st.effects || [])]) if (e.used && e.mon) out[e.mon[0]][st.board[e.mon[0]][e.mon[1]].species] = e.used.name;
  return out;
};
const boostChips = b => Object.entries(b || {}).filter(([, v]) => v)
  .map(([s, v]) => `<span class="bs ${v > 0 ? 'up' : ''}">${boostText(s, v)}</span>`).join('');

function setHtml(el, html) { if (el._h !== html) { el._h = html; el.innerHTML = html; } }
function setPop(el, pop, down) {
  if (!pop) { el.style.opacity = 0; return; }
  if (el._t !== pop.text + pop.cls) { el._t = pop.text + pop.cls; el.textContent = pop.text; el.className = 'pop ' + pop.cls; }
  el.style.opacity = pop.o;
  el.style.transform = `translate(-50%, ${down - pop.y * 14}px)`;
}

export class Field {
  constructor(box) {
    this.box = box;
    const slot = (s, n) => {
      const plate = `<div class="plate"><b class="nm"></b><div class="hpl"><div class="hpb"><i class="lag"></i><i class="fill"></i></div><span class="hp"></span></div>
        <div class="tags"><span class="st"></span><span class="bst"></span><span class="csh"></span><span class="usd"></span></div></div>`;
      return `<div class="fslot ${SIDE[s]}" data-s="${s}" data-n="${n}"><div class="spw"><i class="ring"></i><img class="spr" alt=""><span class="pop"></span></div>${plate}</div>`;
    };
    const row = s => `<div class="srow ${SIDE[s]}"><div class="slab">${s ? 'Their side' : 'My side'}<div class="sidecs"></div></div>
      <div class="frow ${SIDE[s]}">${slot(s, 0)}${slot(s, 1)}</div><div class="bench ${SIDE[s]}"></div></div>`;
    box.innerHTML = `<div class="fd rows fx">${arenaLayers}${row(1)}${middleLine}${row(0)}<div class="fxl"></div></div>`;
    this.slots = [...box.querySelectorAll('.fslot')].map(e => {
      e._q = Object.fromEntries(['spr', 'spw', 'nm', 'st', 'bst', 'csh', 'usd', 'ring', 'hp', 'fill', 'lag', 'pop', 'plate'].map(c => [c, e.querySelector('.' + c)]));
      return e;
    });
    this.fx = new Fx(box.querySelector('.fd'), this);
  }
  slotOf([side, idx], P) { return this.slots.find(e => +e.dataset.s === side && P.slots[side][+e.dataset.n] === idx); }
  // what the turn has used up so far; the step being played counts once its item has burst
  usedNow(T, k, P) {
    const burst = !P.cues.some(c => c.kind === 'item' && P.ms < c.at + 500) && P.ms > 0;
    if (this._uk !== k + '|' + burst) { this._uk = k + '|' + burst; this._used = usedIn(T.steps.slice(0, burst ? k + 1 : k)); }
    return this._used;
  }
  draw(T, k, p, P, t, ends) {
    const st = T.steps[k];
    if (this.key === undefined) { this.key = null; this.draw(T, k, p, P, t, ends); this.key = null; }      // the first draw only fills it in, to be measured
    if (this.key === null) { this.fx.reset(); this.key = k; }       // the page was laid out again
    this.fx.draw(T, k, P);                                   // first: it says how far a lunge goes
    for (const e of this.slots) {
      const s = +e.dataset.s, id = P.slots[s][+e.dataset.n];
      e.classList.toggle('vacant', id == null);             // only its shadow shows
      if (id == null) continue;
      const m = P[s + ',' + id], q = e._q, info = m.m;
      if (e._sp !== info.species) { e._sp = info.species; q.spr.src = spriteSrc(info.species); }
      let x = m.x + Math.sin(P.ms / 14) * 6 * m.shake, y = 8 * m.fade - 10 * m.hop + m.y, scale = 1, op = 1 - .8 * m.fade;
      let burst = 0;
      if (st.k === 'switch' && st.side === s && id === st.out) {
        scale = 1 - .5 * m.leave; op *= 1 - m.leave; y += (s ? -1 : 1) * 18 * m.leave;
      }
      if (st.k === 'leads' || (st.k === 'switch' && st.side === s && id === st.in)) {   // appears: drops in, flashes white, settles
        const e = m.enter, u = e - 1;
        scale = .25 + .75 * (1 + 2.7 * u * u * u + 1.7 * u * u);
        op = Math.min(1, e * 3); burst = (1 - e) * (1 - e); y -= 34 * burst;
      }
      q.spr.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
      q.spr.style.opacity = op;
      q.spr.style.filter = `grayscale(${m.fade}) brightness(${1 + 1.4 * m.flash + 3 * burst}) drop-shadow(0 0 ${10 * m.glow}px var(--sidec))`;
      q.plate.style.opacity = Math.max(op, .25);
      e.style.setProperty('--rh', m.ringhit);
      q.ring.style.opacity = m.ring;
      q.ring.style.transform = `scale(${1.7 - .7 * m.ring + .14 * m.ringhit})`;
      q.fill.style.width = (m.hp / info.max * 100) + '%';
      q.fill.style.background = hpColor(m.hp / info.max);
      q.lag.style.width = (m.lag / info.max * 100) + '%';
      setHtml(q.nm, esc(info.name));
      setHtml(q.hp, D.pct ? `${hpPercent(m.hp, info.max)}%` : `${Math.round(m.hp)}/${info.max}`);
      setHtml(q.st, m.status ? `<span class="status" style="background:${STATUS_COL[m.status]}">${esc(m.status.toUpperCase())}</span>` : '');
      setHtml(q.bst, boostChips(m.boosts));
      const gone = !m.m.item && (this.usedNow(T, k, P)[s][info.species] || (roster.used || [{}, {}])[s][info.species]);
      setHtml(q.usd, gone ? `<span class="used">${esc(gone)} · used</span>` : '');
      const sheet = plateOn(info.species, s);    // a closed sheet: theirs shows what is confirmed and opens to confirm more; mine opens its stats
      setHtml(q.csh, sheet && s === 1 ? plateTags(info.species) : '');
      q.plate.classList.toggle('cplate', !!sheet);
      if (sheet) { q.plate.dataset.species = info.species; q.plate.dataset.name = info.name; q.plate.dataset.side = s; } else delete q.plate.dataset.species;
      setPop(q.pop, m.pop, m.tagged ? 52 : 0);      // clear of the move's tag over it
    }
    [0, 1].forEach(s => {
      setHtml(this.box.querySelector(`.srow.${SIDE[s]} .sidecs`), sideChips(P.arena, s));
      const board = T.boards[k][s], here = Object.fromEntries(board.map((m, i) => [m.species, i]));
      board.forEach((m, i) => { if (P.slots[s].includes(i)) roster.seen[s].add(m.species); });
      const six = roster.sides[s].length ? roster.sides[s] : board.map(m => m.species);
      const away = six.filter(species => here[species] == null || !P.slots[s].includes(here[species]));
      const unseen = (s || D.pct) ? Math.max(0, 4 - roster.seen[s].size) : 0;
      const head = `<div class="bhead">Back${unseen ? ` · ${unseen} unseen, could be` : ''}</div>`;
      const minis = away.map(species => {
        const i = here[species], m = i == null ? null : P[s + ',' + i];
        const blank = (cls, title) => `<span class="bmini ${cls}" title="${title}${s && benchText(species) ? '\n' + esc(benchText(species)) : ''}">${sprite(species)}<span class="mb"></span></span>`;
        // theirs not seen yet: nothing says whether it was brought, until four others have shown
        if ((s || D.pct) && !roster.seen[s].has(species)) return roster.seen[s].size >= 4 ? blank('off', 'not brought') : blank('unknown', 'not seen yet');
        if (!m) return blank('off', 'not brought');
        const f = m.hp / m.m.max, on = P.slots[s].includes(i);
        const down = m.fade >= 1 || m.hp <= 0;
        const sheet = s ? benchText(species) : '';
        return `<span class="bmini ${down ? 'down' : ''} ${on ? 'on' : ''}" title="${esc(m.m.name)}${down ? ', fainted' : ''}${sheet ? '\n' + esc(sheet) : ''}">${sprite(species)
          }<span class="mb"><i style="width:${f * 100}%;background:${hpColor(f)}"></i></span></span>`;
      }).join('');
      setHtml(this.box.querySelector(`.bench.${SIDE[s]}`), `${head}<div class="bminis">${minis}</div>`);
    });
  }
}
