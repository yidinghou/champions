// Chips, labels shared by every part, and an option's target wires. Reads the page's start-up data.
export const D = JSON.parse(document.getElementById('start-data').textContent);
export const TYPE = {normal:'#8a8a78',fire:'#e8602a',water:'#3b82e8',electric:'#e8b81a',grass:'#4aa83c',ice:'#4cb8c8',
  fighting:'#b8312b',poison:'#9a3fa8',ground:'#c9a24a',flying:'#7b8fe0',psychic:'#e8457a',bug:'#8aa31a',
  rock:'#a89438',ghost:'#6a4a8a',dragon:'#5b3fd8',dark:'#5a4a40',steel:'#8a8aa0',fairy:'#e883b4'};
const CAT = {physical:'PHY', special:'SPE', status:'STA'};
export const SIDE = ['me', 'foe'];
export const PLAYER = ['Player 1', 'Player 2'];
export const $ = s => document.querySelector(s);
export const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const pct = x => (x * 100).toFixed(x < .1 ? 1 : 0) + '%';
export const hpPercent = (hp, max) => (hp <= 0 ? 0 : hp >= max ? 100 : Math.min(99, Math.max(1, Math.round(hp * 100 / max))));   // as the server words it
export const num = v => (Math.abs(v) < .005 ? '0.00' : (v > 0 ? '+' : '') + v.toFixed(2));
export const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
export const sideTitle = s => `${PLAYER[s]} <span class="tag">MCTS</span>`;

// the one colour scale: true red at -1 through the card's colour to green at +1 (not --bad: orange means damage)
export const NEG = 'var(--red)', POS = 'var(--good)';
export const evColor = v => `color-mix(in srgb, ${v < 0 ? NEG : POS} ${Math.round(Math.min(1, Math.abs(v)) * 100)}%, var(--panel))`;
export const val = v => `<span class="val" style="background:${evColor(v)};color:${Math.abs(v) > .55 ? '#fff' : 'var(--ink)'}">${num(v)}</span>`;
export const favours = v => (Math.abs(v) < .1 ? 'about even' : `favours Player ${v > 0 ? 1 : 2}`);

// a species with no icon file shows a blank, not a broken image
const NO_ICON = new Set(D.catalog.species.filter(s => !s.icon).map(s => s.id));
const BLANK = 'data:image/gif;base64,R0lGODlhAQABAAAAACw=';
export const spriteSrc = sp => D.sprites[sp] || (NO_ICON.has(sp) ? BLANK : `/icon/${encodeURIComponent(sp)}.png${D.iconv ? `?v=${D.iconv}` : ''}`);
export const sprite = sp => `<img src="${spriteSrc(sp)}" alt="" onerror="this.style.visibility='hidden'">`;      // a form with no icon file: an empty space, not a broken frame
// the Mega form one can take, on a preview tile (042)
const megaMark = f => `<span class="t-mega" title="${esc(f.name)}: ${esc(f.ability)} · ${esc(f.types.join('/'))}${f.p == null ? '' : ` · ${Math.round(f.p * 100)}%`}">${sprite(f.species)}</span>`;
export const monChip = (name, sp, side, attr = '') => `<span class="chip mon ${SIDE[side]}" title="${esc(name)}" ${attr}>${sprite(sp)}<span class="nm">${esc(name)}</span></span>`;
export const tyIcon = ty => (D.typeicons[ty] ? `<img src="${D.typeicons[ty]}" alt="">` : '');
export const typeColor = ty => TYPE[ty] || '#888';
export const typeChip = ty => `<span class="chip type" style="background:${typeColor(ty)}">${tyIcon(ty)}${esc(ty)}</span>`;
// a switch and a Mega Evolution, each with its own mark
const mark = (kind, path) => `<svg class="kico ${kind}" viewBox="0 0 16 16" role="img" aria-label="${kind}"><circle cx="8" cy="8" r="8"/><path d="${path}"/></svg>`;
export const ICON = {switch: mark('switch', 'M4 5.8h7.4M9.2 3.6l2.2 2.2-2.2 2.2M12 10.4H4.6M6.8 8.2l-2.2 2.2 2.2 2.2'),
  mega: mark('mega', 'M5 3c0 4.5 6 5.5 6 10M11 3c0 4.5-6 5.5-6 10M6 5h4M6 11h4')};
export const moveChip = (m, cls = '', attr = '') => `<span class="mv ${cls}" ${attr} style="--ty:${typeColor(m.type)}" title="${esc(m.type)}">
  <span class="ico">${tyIcon(m.type)}</span><span class="mvn">${esc(m.move)}</span><span class="cat">${CAT[m.cat] || ''}${m.bp ? ' ' + m.bp : ''}</span></span>`;

export const comboText = combo => combo.map(c => c.switch ? `${c.mon} ⇄ ${c.switch}`
  : `${c.mon} ${c.move}${c.target ? ' → ' + c.target : ''}`).join(' + ');
export const pairText = via => `${esc(comboText(via.rowCombo))} <i>vs</i> ${esc(comboText(via.colCombo))}`;

// One option: its user rows (board order), then a column of the other side's living actives in board order. Each move
// wires from its right end to whoever it is aimed at (c.hits: [side, team index], worked out by the server); a wire to
// the partner U-turns back through the gap between the rows. Moves aimed at nobody have no wire. drawWires() draws them.
export function wiredCombo(combo, side, teams) {
  const foes = teams[1 - side].map((m, i) => ({...m, i})).filter(m => m.active && m.hp > 0);
  const here = new Set([...foes.map(m => 'f' + m.i), ...combo.map(c => 'u' + c.user)]), wires = [], hit = new Set();
  const rows = [...combo].sort((a, b) => a.user - b.user).map(c => {
    const u = `data-u="${c.user}"`;
    if (c.switch) return `<span class="slot">${monChip(c.mon, c.species, side, u)}<span class="swap"><span>&rarr;</span><span>&larr;</span></span>
      ${monChip(c.switch, c.to, side)}</span>`;
    const to = (c.hits || []).map(([s, i]) => (s === side ? 'u' : 'f') + i).filter(k => here.has(k) && k !== 'u' + c.user);
    to.forEach(k => hit.add(k));
    if (to.length) wires.push({u: c.user, color: typeColor(c.type), to});
    return `<span class="slot">${monChip(c.mon, c.species, side, u)}${c.mega ? '<span class="badge mega">MEGA</span>' : ''}${
      moveChip(c, to.length ? 'line' : 'plain', `data-src="${c.user}"`)}</span>`;
  });
  const col = foes.map(m => `<span><span class="chip mon mini ${SIDE[1 - side]} ${hit.has('f' + m.i) ? '' : 'idle'}" data-dst="f${m.i}">${
    sprite(m.species)}${esc(m.name)}</span></span>`).join('');
  return `<div class="tgtrow" data-wires="${esc(JSON.stringify(wires))}"><div class="users">${rows.join('')}</div>
    <div class="lane"></div><div class="tcol">${col}</div><svg class="wires"></svg></div>`;
}

export function drawWires(root = document) {
  root.querySelectorAll('.tgtrow').forEach(row => {
    const R = row.getBoundingClientRect();
    const box = el => { const r = el.getBoundingClientRect();
      return {l: r.left - R.left, r: r.right - R.left, t: r.top - R.top, b: r.bottom - R.top, m: (r.top + r.bottom) / 2 - R.top}; };
    const at = sel => box(row.querySelector(sel)), src = w => at(`.mv[data-src="${w.u}"]`);
    const wires = JSON.parse(row.dataset.wires);
    const lines = [...row.querySelectorAll('.mv.line')].map(box);
    const xc = lines.length ? Math.max(...lines.map(b => b.r)) + 10 : 0;     // where every foe wire starts to bend
    // wires sharing a foe: the one level with it stays straight, the others land offset toward their own row
    const ends = {};
    wires.forEach(w => w.to.forEach(k => { if (k[0] === 'f') (ends[k] = ends[k] || []).push({w, y0: src(w).m}); }));
    Object.entries(ends).forEach(([k, arr]) => {
      const t = at(`[data-dst="${k}"]`), lim = Math.min(9, (t.b - t.t) / 2 - 2);
      const want = g => t.m + (arr.length > 1 ? Math.max(-lim, Math.min(lim, (g.y0 - t.m) * .3)) : 0);
      arr.sort((a, b) => a.y0 - b.y0);
      let a = 0;
      arr.forEach((g, i) => { if (Math.abs(g.y0 - t.m) < Math.abs(arr[a].y0 - t.m)) a = i; });
      arr[a].y1 = want(arr[a]);
      for (let i = a + 1; i < arr.length; i++) arr[i].y1 = Math.max(want(arr[i]), arr[i - 1].y1 + 8);
      for (let i = a - 1; i >= 0; i--) arr[i].y1 = Math.min(want(arr[i]), arr[i + 1].y1 - 8);
    });
    const head = (x, y, dx, dy, col) => {                // tip at (x, y), pointing along (dx, dy)
      const bx = x - dx * 8, by = y - dy * 8, px = -dy * 4.5, py = dx * 4.5;
      return `<path d="M${bx + px} ${by + py}L${x} ${y}L${bx - px} ${by - py}Z" fill="${col}"/>`;
    };
    let svg = '';
    // one group per move: its halos, then its strokes, so a spread move's fork never cuts itself but a later move's wire
    // visibly passes over an earlier one where they cross
    wires.forEach(w => {
      const paths = [], heads = [], s = src(w);
      w.to.forEach(k => {
        if (k[0] === 'f') {
          const t = at(`[data-dst="${k}"]`), y1 = ends[k].find(g => g.w === w).y1, x1 = t.l - 3, e = x1 - 7, h = Math.max(8, (e - xc) / 2);
          paths.push(`M${s.r + 2} ${s.m}H${xc}C${xc + h} ${s.m} ${e - h} ${y1} ${e} ${y1}`);
          heads.push([x1, y1, 1, 0]);
          return;
        }
        // the partner: U-turn off the move's right end, run back along the gap, turn into the partner's edge.
        // dir: which side of that edge the run sits (+1 = below it); the two directions turn in at different x
        const t = at(`[data-u="${k.slice(1)}"]`), up = t.m < s.m, dir = up ? 1 : -1;
        const tip = up ? t.b + 1 : t.t - 1, x1 = t.r - (up ? 14 : 32), sx = s.r + 2, sy = s.m;
        const run = tip + dir * 11, yb = tip + dir * 8, k2 = Math.abs(run - sy) * .67;
        paths.push(`M${sx} ${sy}H${sx + 3}C${sx + 3 + k2} ${sy} ${sx + 3 + k2} ${run} ${sx + 3} ${run}H${x1 + 3}Q${x1} ${run} ${x1} ${yb}`);
        heads.push([x1, tip, 0, -dir]);
      });
      svg += paths.map(d => `<path d="${d}" fill="none" style="stroke:var(--halo)" stroke-width="6"/>`).join('') +
             paths.map(d => `<path d="${d}" fill="none" stroke="${w.color}" stroke-width="2"/>`).join('') +
             heads.map(([x, y, dx, dy]) => head(x, y, dx, dy, w.color)).join('');
    });
    row.querySelector('svg.wires').innerHTML = svg;
  });
}

// a Pokémon at team preview, each part in its own form: who it is (picture, name, types); its item in a box, the other likely
// ones as icons beside their chance; ability and nature as labelled lines; its moves as bars, as long as each is likely
export function monTile(m, {badge = '', cls = '', attr = ''} = {}) {
  const num = p => `${p >= .995 ? 100 : p < .01 ? '<1' : Math.round(p * 100)}%`, pc = p => (p == null ? '' : `<i>${num(p)}</i>`);
  const icon = x => `<img src="/itemicon/${encodeURIComponent(x.id)}.png" alt="" onerror="this.remove()">`, [first, ...others] = m.items;
  return `<div class="t-mon ${cls}" ${attr}>${badge}
    <div class="t-who"><div class="t-pic">${sprite(m.species)}</div><div class="t-nm"><b>${esc(m.name)}</b><span class="t-tys">${m.types.map(t => `<span style="background:${typeColor(t)}" title="${esc(t)}">${tyIcon(t)}</span>`).join('')}${(m.megas || []).map(megaMark).join('')}</span></div></div>
    <div class="t-items">${first ? `<div class="t-item" title="${esc(first.name)}">${icon(first)}<b>${esc(first.name)}</b>${pc(first.p)}</div>` : '<div class="t-item">no item</div>'}${
      others.length ? `<div class="t-or"><span>or</span>${others.map(x => `<span title="${esc(x.name)} ${num(x.p)}">${icon(x)}${pc(x.p)}</span>`).join('')}</div>` : ''}</div>
    <div class="t-traits"><div><small>Ability</small>${m.ability}</div><div><small>Nature</small>${m.nature}</div></div>
    <div class="t-mvs">${m.moves.map(v => `<div class="t-mv ${v.bad ? 'bad' : ''}" style="--ty:${typeColor(v.type)};--p:${v.p == null ? 0 : Math.round(v.p * 100)}%"><span>${tyIcon(v.type)}</span><b title="${esc(v.name)}">${esc(v.name)}</b>${pc(v.p)}</div>`).join('')}</div></div>`;
}
