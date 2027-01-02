// A closed-sheet game (spec 027): of the opponent I know only the six species. The server keeps the guess about each and
// the stand-in sets the engine plays; this module draws the guess where it is used: the move list, the card's "Item or
// ability" step, and a note under a log line that taught something.
import {D, esc, moveChip, monTile, sprite, typeColor, tyIcon, TYPE} from './chips.js';

export const closed = {game: null, turn: null, noted: new Set()};
export const on = () => !!(closed.game && closed.game.closed);
const sheet = species => {                     // a Mega form reads its base species' sheet
  if (!on() || !species) return null;
  const all = closed.game.closed.species;
  return all[species] || all[Object.keys(all).find(k => species.startsWith(k + '-'))] || null;
};
const pc = p => (p >= .995 ? '100%' : p < .01 ? `${(p * 100).toFixed(1)}%` : `${Math.round(p * 100)}%`);
export const SHOWN = 6, LIKELY = .05;

// which turn the log on screen is, so its notes can be found; and the species whose notes were already drawn there
export function setTurn(turn) { closed.turn = turn; closed.noted = new Set(); }

// ---- what it used: the guess's likely moves, then every other move it can learn, found by typing ----
export function moveList(species) {
  const sh = sheet(species);
  if (!sh) return '';
  const all = sh.moves;
  const likely = all.filter((m, i) => m.seen || i < SHOWN || m.p >= LIKELY);
  const rest = all.filter(m => !likely.includes(m));
  const button = (m, extra) => `<button class="opt cmove ${extra ? 'cx' : ''} ${m.engine ? '' : 'cnoengine'}" data-act="closeduse" data-move="${esc(m.id)}">${
    moveChip({move: m.name, type: m.type, cat: m.cat, bp: m.bp})}<span class="cpct ${m.seen ? 'seen' : ''}">${m.seen ? 'seen' : m.p ? pc(m.p) : 'not listed'}</span></button>`;
  return `<div class="cmd closedmoves">${likely.map(m => button(m, false)).join('')}${rest.map(m => button(m, true)).join('')}</div>
    <p class="tag cnote">${likely.length} likely · type to find any of the ${rest.length} more it can learn</p>`;
}

// ---- the card's step: an item or ability that showed, for each of theirs the action involved ----
const foesOf = card => {
  if (!on() || !card) return [];
  const actor = card.key && card.key !== 'end' ? +card.key.split(',')[0] : null;
  return card.mons.filter(m => m.side === 1 && m.species !== '?' && sheet(m.species)
    && (m.hurt || (actor === 1 && card.key === `1,${m.slot}`)));
};
export const hasShown = card => foesOf(card).length > 0;
// Item and Ability, as chips: the likely few (the rest by typing), and the one seen marked. The step and the plate share it.
const FEW = .02;
function sheetRows(species) {
  const sh = sheet(species), seen = sh.seen;
  const chip = (kind, x) => {
    const isOn = seen[kind] === x.id;
    const face = kind === 'item' ? itemIcon(x.id, x.name) : esc(x.name);
    return `<button class="tog side1 ${kind === 'item' ? 'citem' : ''} ${isOn ? 'on' : ''}" title="${esc(x.name)}" data-act="closedshown" data-species="${esc(species)}" data-kind="${kind}" data-value="${esc(x.id || '')}" ${x.id ? '' : 'disabled'}>${face}<span class="cpct2">${isOn ? 'seen' : pc(x.p)}</span></button>`;
  };
  const few = list => list.filter((x, i) => x.id === seen.item || x.id === seen.ability || i < 2 || x.p >= FEW);
  const items = few(sh.items.filter(x => x.id)).slice(0, 4), abilities = few(sh.abilities).slice(0, 3);
  if (seen.item && !items.some(x => x.id === seen.item)) items.unshift({id: seen.item, name: sh.seen_names.item, p: 1});
  return `<div class="crow"><span class="tag">Item</span>${items.map(x => chip('item', x)).join('')}<input class="cother" data-closed-other="item" list="allitems" data-species="${esc(species)}" placeholder="other item…"></div>
    <div class="crow"><span class="tag">Ability</span>${abilities.map(x => chip('ability', x)).join('')}</div>`;
}
export function shownHtml(card) {
  return foesOf(card).map(m => `<div class="cshown"><div class="cwho"><b>${esc(m.name)}</b></div>${sheetRows(m.species)}</div>`).join('');
}

// an item as its icon, named on hover; an item with no icon keeps its name
export const itemIcon = (id, name) => `<img class="cicon" src="/itemicon/${encodeURIComponent(id)}.png" alt="${esc(name)}" onerror="this.replaceWith(this.alt)">`;
export function shownSummary(card) {
  const said = foesOf(card).flatMap(m => { const s = sheet(m.species).seen_names; return [s.item && `${m.name} ${s.item}`, s.ability && `${m.name} ${s.ability}`].filter(Boolean); });
  return said.join(', ') || 'nothing';
}

// an ability is a star and its name, the one thing on the page with a star (the owner, 2026-12-30)
export const abilityTag = (name, cls = '') => `<span class="abl ${cls}"><i>✦</i>${esc(name)}</span>`;
// "rough skin", as an effect's cause is written, back to its name when it is an ability someone here has
export function abilityCalled(text) {
  const names = [...(on() ? Object.values(closed.game.closed.species).flatMap(s => [...s.abilities.map(a => a.name), s.seen_names.ability]) : []), ...[D.team, D.vs].flatMap(t => ((t || {}).cards || []).map(c => c.ability))];
  const plain = t => String(t || '').toLowerCase().replace(/[^a-z]/g, '');
  return names.find(n => n && plain(n) === plain(text)) || null;
}
// what theirs showed in a turn that none of its lines says ("inc sit", typed on its own): a line each. A Mega Stone shows as the Mega
export function shownRows(turn, lines) {
  if (!on()) return [];
  const told = lines.map(l => l.replace(/<div class="det">.*$/s, '')).join(' ').replace(/title="[^"]*"/g, '').toLowerCase();
  return Object.entries(closed.game.closed.species).flatMap(([sp, sh]) => (sh.shown || []).filter(x => x.turn === turn && !told.includes(x.name.toLowerCase()) && !sh.stones.some(s => s.id === x.id))
    .map(x => `<div class="s-shown lg"><span class="lk k1"><span class="lp" title="${esc(sh.name)}">${sprite(sp)}<span class="sr">${esc(sh.name)} </span></span></span><span class="lmid"><span class="lm dim">showed </span></span><span class="lts"><span class="lown">${esc(x.name)}</span></span></div>`));
}
// what one of theirs has beside its name in the turn entry: what it showed (✓), else its likely items and ability. pick: the one being typed
export function gearOf(species, pick) {
  const sh = sheet(species);
  if (!sh) return '';
  const is = (kind, x) => pick && pick.kind === kind && pick.id === x.id, faint = kind => (pick && pick.kind === kind ? 'no' : '');
  let items, seen = sh.seen;
  if (seen.item && !(pick && pick.kind === 'item' && pick.id !== seen.item)) items = `<span class="kn">${itemIcon(seen.item, sh.seen_names.item)}${esc(sh.seen_names.item)}<em>✓</em></span>`;
  else {
    const list = sh.items.filter(x => x.id).slice(0, 3);
    if (pick && pick.kind === 'item' && !list.some(x => x.id === pick.id)) list.splice(2, 1, pick);
    items = list.map(x => (is('item', x) ? `<span class="hit">${itemIcon(x.id, x.name)}${esc(x.name)}</span>` : `<span class="${faint('item')}" title="${esc(x.name)}">${itemIcon(x.id, x.name)}${faint('item') ? '' : pc(x.p)}</span>`)).join('');
  }
  const a = pick && pick.kind === 'ability' ? pick : sh.abilities.find(x => x.id);
  const ability = seen.ability && !(pick && pick.kind === 'ability') ? `${abilityTag(sh.seen_names.ability, 'kn')}<em>✓</em>` : a ? abilityTag(a.name, is('ability', a) ? 'hit' : 'guess') + (a.p < .95 && a !== pick ? `<span>${pc(a.p)}</span>` : '') : '';
  return items + `<span>${ability}</span>`;
}

// ---- a note under a log line: what that move, or that turn, taught ----
export function noteFor(species, moveName) {
  const sh = sheet(species);
  if (!sh || closed.turn == null) return '';
  const notes = sh.notes.filter(n => n.turn === closed.turn);
  const mine = notes.filter(n => n.move_name === moveName);
  const rest = closed.noted.has(species) ? [] : notes.filter(n => !n.move_name && !n.hit_by);
  closed.noted.add(species);
  return mark([...mine, ...rest]);
}
const mark = notes => notes.map(n => `<div>${esc(n.text)}</div>`).join('');      // what a line taught: it shows on the hover, with the rest

// ---- under my move's line: what the hit taught about the one of theirs it struck (028) ----
export function hitNoteFor(moveName) {
  if (!on() || closed.turn == null) return '';
  return mark(Object.values(closed.game.closed.species).flatMap(sh => sh.notes.filter(n => n.turn === closed.turn && n.hit_by === moveName)));
}

// ---- the start screen (033): one search, by name or by the types I can see, fills their six in slot order ----
const previews = {};                           // a slot's name -> its usual set, or {error}, or 'loading'
export function loadPreviews(names, api, done) {
  for (const n of names.filter(Boolean)) {
    if (previews[n]) continue;
    previews[n] = 'loading';
    api('/api/play/species', {name: n}).then(p => { previews[n] = p; }, e => { previews[n] = {error: e.message}; }).then(done);
  }
}
export const pick = {q: '', types: [], at: -1, next: 0};       // what is typed, the types picked, the highlighted match, the slot next
const TYPES = Object.keys(TYPE);
const fold = t => String(t).toLowerCase();
const nextEmpty = six => { const k = [0, 1, 2, 3, 4, 5].find(i => !six[i]); return k == null ? -1 : k; };
function inSlots(six) {                        // the names in the slots, and the species their usual sets resolved to
  const out = new Set();
  for (const n of six.filter(Boolean)) { out.add(fold(n)); const p = previews[n]; if (p && p.species) out.add(p.species); }
  return out;
}
function fits(s, q, types) {
  if (q) {
    const name = fold(s.name);
    if (!name.startsWith(q) && !name.split(/[\s-]+/).some(part => part.startsWith(q))) return false;
  }
  return types.every(t => s.types.includes(t));
}
function matches(six, list, types = pick.types) {
  const taken = inSlots(six), q = fold(pick.q.trim());
  return list.filter(s => !taken.has(s.id) && !taken.has(fold(s.name)) && fits(s, q, types));
}
// what the middle shows: everyone who fits, the most used first, in a list that scrolls. Enter and ↑↓ go by it.
const share = u => (u >= 10 ? `${Math.round(u)}%` : u >= 1 ? `${Math.round(u)}%` : u > 0 ? '<1%' : '');
function typeRow(six, list) {
  return TYPES.map(t => {
    const on = pick.types.includes(t);
    const dim = !on && !matches(six, list, [...pick.types.slice(-1), t]).length;      // what picking it would leave
    return `<button class="cty ${on ? 'on' : ''} ${dim ? 'dim' : ''}" style="--ty:${typeColor(t)}" data-closed-type="${t}" title="${t}" tabindex="-1">${tyIcon(t)}<span class="ctyn">${t}</span></button>`;
  }).join('');
}
function matchRow(six, list) {
  const all = matches(six, list);
  if (!all.length) return '<p class="tag cnone">No species fits.</p>';
  return all.map((s, k) => `<button class="cmatch ${k === pick.at ? 'on' : ''}" data-closed-match="${esc(s.id)}" title="${esc(s.name)}" tabindex="-1">${sprite(s.id)}<b>${esc(s.name)}</b>
    <span class="tys">${s.types.map(t => `<span class="tyd" style="background:${typeColor(t)}">${tyIcon(t)}</span>`).join('')}</span><i>${share(s.use)}</i></button>`).join('');
}
// over the list: how many fit, and what it is filtered by
function countRow(six, list) {
  const n = matches(six, list).length, by = [...pick.types.map(t => `<span class="cby" style="--ty:${typeColor(t)}">${tyIcon(t)}${t}</span>`), pick.q.trim() && `“${esc(pick.q.trim())}”`].filter(Boolean);
  return `<b>${n}</b> ${by.length ? `fit ${by.join(' + ')}` : 'Pokémon'}<span>most used first</span>`;
}
function foeTile(name, i) {
  if (!name) return `<div class="t-mon foe empty ${i === pick.next ? 'next' : ''}" data-closed-slot="${i}" title="Add one here"><div class="t-pic">+</div></div>`;
  const p = previews[name], ok = p && p !== 'loading' && !p.error;
  const badge = `<button class="t-x" data-closed-remove="${i}" title="take it out" tabindex="-1">✕</button>`;
  if (!ok) return `<div class="t-mon foe">${badge}<div class="t-pic"></div><div class="t-nm"><b>${esc(name)}</b></div>${p && p.error ? `<p class="err">${esc(p.error)}</p>` : '<p class="tag">…</p>'}</div>`;
  const ab = p.abilities[0], nat = p.natures[0], likely = x => (x ? `<span>${esc(x.name)}</span><i>${pc(x.p)}</i>` : '');
  return monTile({name, species: p.species, types: p.types || [], ability: likely(ab), nature: likely(nat), megas: p.megas || [], items: p.items, moves: p.moves}, {badge, cls: 'foe'});
}
// the closed sheet's start screen in parts (040): their name, the picker (in the middle column), and their six
export function nameBar(form) {
  return `<input class="cname" data-closed-name value="${esc(form.name || '')}" placeholder="Their name" aria-label="Their name">
      <button class="btn ghost sm" data-closed-clear title="Take out their name and all six, for the next opponent" ${form.name || form.species.some(Boolean) ? '' : 'disabled'}>Clear</button>`;
}
export function picker(form, list) {
  if (form.species[pick.next]) pick.next = nextEmpty(form.species);
  const n = pick.next >= 0 ? pick.next + 1 : null;
  return `<div class="cbar"><label class="cfind"><span class="gt">&gt;</span>
      <input class="csearch" data-closed-search value="${esc(pick.q)}" autocomplete="off" spellcheck="false"
        placeholder="their Pokémon ${n}: a name"></label>
      <div class="ctys">${typeRow(form.species, list)}</div>
      <div class="chead tag">${countRow(form.species, list)}</div>
      <div class="cmatches">${matchRow(form.species, list)}</div>
    </div>`;
}
export const filled = form => form.species.filter(Boolean).length;
export function sixTiles(form) {
  if (form.species[pick.next]) pick.next = nextEmpty(form.species);
  return [0, 1, 2, 3, 4, 5].map(i => foeTile(form.species[i], i)).join('');
}
// redraw only the types and the matches, so the box keeps its focus while typing
export function paintPicker(form, list) {
  const t = document.querySelector('.cbar .ctys'), m = document.querySelector('.cbar .cmatches');
  if (t) t.innerHTML = typeRow(form.species, list);
  const h = document.querySelector('.cbar .chead');
  if (h) h.innerHTML = countRow(form.species, list);
  if (m) {
    m.innerHTML = matchRow(form.species, list);
    const on = m.querySelector('.cmatch.on');
    if (pick.at <= 0) m.scrollTop = 0; else if (on) on.scrollIntoView({block: 'nearest'});
  }
}
function add(form, list, id) {
  const s = list.find(x => x.id === id);
  if (!s || pick.next < 0) return null;
  form.species[pick.next] = s.name;
  Object.assign(pick, {q: '', types: [], at: -1, next: nextEmpty(form.species)});
  return pick.next < 0 ? 'full' : 'render';
}
// each returns what changed: 'render' (the whole screen), 'full' (the sixth went in), 'paint' (the search alone), or null
export function pickerInput(value) {
  pick.q = value;
  pick.at = value.trim() ? 0 : -1;
  return 'paint';
}
export function pickerKey(e, form, list) {
  const all = matches(form.species, list);
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    if (!all.length) return null;
    pick.at = pick.at < 0 ? 0 : Math.max(0, Math.min(all.length - 1, pick.at + (e.key === 'ArrowDown' ? 1 : -1)));
    return 'paint';
  }
  if (e.key === 'Enter') return pick.at >= 0 && all[pick.at] ? add(form, list, all[pick.at].id) : null;
  if (e.key === 'Escape') { Object.assign(pick, {q: '', types: [], at: -1}); return 'render'; }
  return null;
}
export function pickerClick(target, form, list) {
  const ty = target.closest('[data-closed-type]');
  if (ty) {
    const t = ty.dataset.closedType, at = pick.types.indexOf(t);
    if (at >= 0) pick.types.splice(at, 1);
    else { pick.types.push(t); if (pick.types.length > 2) pick.types.shift(); }    // two at most: a third replaces the oldest
    pick.at = pick.types.length || pick.q.trim() ? 0 : -1;
    return 'paint';
  }
  const m = target.closest('[data-closed-match]');
  if (m) return add(form, list, m.dataset.closedMatch);
  if (target.closest('[data-closed-clear]')) {     // the next opponent: no name, no six, the search back on Pokémon 1
    form.name = ''; form.species.fill('');
    Object.assign(pick, {q: '', types: [], at: -1, next: 0});
    return 'render';
  }
  const x = target.closest('[data-closed-remove]');
  if (x) { form.species[+x.dataset.closedRemove] = ''; pick.next = +x.dataset.closedRemove; return 'render'; }
  const slot = target.closest('[data-closed-slot]');
  if (slot) { pick.next = +slot.dataset.closedSlot; return 'render'; }
  return null;
}
