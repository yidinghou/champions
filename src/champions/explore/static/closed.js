// A closed-sheet game (spec 027): of the opponent I know only the six species. The server keeps the guess about each and
// the stand-in sets the engine plays; this module draws the guess where it is used: the move list, the card's "Item or
// ability" step, a note under a log line that taught something, and the sheet so far on each bench icon.
import {D, esc, moveChip, sprite, typeColor, tyIcon, TYPE} from './chips.js';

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
  return `<div class="crow"><span class="tag">Item</span>${items.map(x => chip('item', x)).join('')}<input class="cother" data-closed-other="item" data-species="${esc(species)}" placeholder="other item…"></div>
    <div class="crow"><span class="tag">Ability</span>${abilities.map(x => chip('ability', x)).join('')}</div>`;
}
export function shownHtml(card) {
  return foesOf(card).map(m => `<div class="cshown"><div class="cwho"><b>${esc(m.name)}</b></div>${sheetRows(m.species)}</div>`).join('');
}

// an item as its icon, named on hover; an item with no icon keeps its name
const itemIcon = (id, name) => `<img class="cicon" src="/itemicon/${encodeURIComponent(id)}.png" alt="${esc(name)}" onerror="this.replaceWith(this.alt)">`;
// Nature and stats: shown, never clicked. They move only as turn order (and, later, damage) says (028).
// As the game's training screen: a row a stat, its likely value, and a bar of its likeliest stat points (0-32). The
// range still likely is the small grey text beside it. The likeliest nature's ▲ and ▼ mark their rows.
const STATS = [['hp', 'HP'], ['attack', 'Attack'], ['defense', 'Defense'], ['special-attack', 'Sp. Atk'], ['special-defense', 'Sp. Def'], ['speed', 'Speed']];
const MAX_SP = 32;
function buildRows(sh, known) {                // known: my own, whose stats are fixed
  if (!sh || !sh.stats) return '';
  const ud = (D.catalog.natures || {})[sh.nature_ids[0]] || [];
  const rows = STATS.map(([k, label], i) => {
    const r = sh.stats[k];
    if (!r) return '';
    const sp = r.sp, w = v => `${v / MAX_SP * 100}%`;
    const mark = ud[0] === i ? '<b class="up">▲</b>' : ud[1] === i ? '<b class="dn">▼</b>' : '';
    const value = r.lo === r.hi ? `${r.likely}` : `${r.likely}<i>${r.lo}–${r.hi}</i>`;
    return `<div class="csrow" title="${esc(label)}: ${r.lo === r.hi ? r.lo : `${r.lo} to ${r.hi}`} · ${sp.lo === sp.hi ? sp.lo : `${sp.lo} to ${sp.hi}`} points, likeliest ${sp.likely}">
      <span class="csn">${esc(label)}</span><span class="csm">${mark}</span><span class="csv">${value}</span>
      <span class="csbar"><span class="csfill" style="width:${w(sp.likely)}"></span></span>
      <span class="csp">${sp.lo === sp.hi ? sp.likely : `${sp.likely}<i>${sp.lo}–${sp.hi}</i>`}</span></div>`;
  }).join('');
  const align = sh.natures.slice(0, 2).map((x, i) => `<span class="calign ${i ? 'second' : ''}">${esc(x.name)}${known ? '' : ` <i>${pc(x.p)}</i>`}</span>`).join('');
  return `<div class="cstats"><div class="cshead"><span>Stat points</span><span>${known ? '' : 'likeliest set · range'}</span></div>${rows}
    <div class="cshead"><span>Stat alignment</span></div><div class="caligns">${align}</div></div>
    ${known ? '' : '<p class="tag chint">Item and ability: click what you saw, again to undo. Stats: the likeliest whole set, moved only by turn order.</p>'}`;
}

// ---- their Pokémon's plate on the field: what is confirmed shows on it; a click opens Item and Ability to confirm, any time ----
export const plateOn = (species, side = 1) => (side === 1 ? !!sheet(species) : !!mineOf(species));
const mineOf = species => {                    // my own, by species (a Mega form reads its base)
  if (!on() || !species) return null;
  const all = closed.game.closed.mine || {};
  return all[species] || all[Object.keys(all).find(k => species.startsWith(k + '-'))] || null;
};
export function plateTags(species) {
  const sh = sheet(species);
  if (!sh) return '';
  const n = sh.seen_names;
  return (sh.seen.item ? `<span class="cseen cseenitem" title="${esc(n.item)} (seen)">${itemIcon(sh.seen.item, n.item)}</span>` : '')
    + (n.ability ? `<span class="cseen">${esc(n.ability)}</span>` : '');
}
export function plateSheet(species, name, side = 1) {
  if (side === 0) {
    const m = mineOf(species);
    return m ? `<div class="cwho"><b>${esc(name)}</b><button class="link" data-act="closedpopclose">close ✕</button></div>
      <div class="crow"><span class="tag">Item</span>${m.item ? `<span class="cknown">${itemIcon(m.item, m.item_name)} ${esc(m.item_name)}</span>` : '<span class="tag">none</span>'}</div>
      <div class="crow"><span class="tag">Ability</span><span class="cknown">${esc(m.ability || '')}</span></div><div class="cbuild">${buildRows(m, true)}</div>` : '';
  }
  return sheet(species) ? `<div class="cwho"><b>${esc(name)}</b><button class="link" data-act="closedpopclose">close ✕</button></div>${sheetRows(species)}
<div class="cbuild">${buildRows(sheet(species), false)}</div>` : '';
}
export function shownSummary(card) {
  const said = foesOf(card).flatMap(m => { const s = sheet(m.species).seen_names; return [s.item && `${m.name} ${s.item}`, s.ability && `${m.name} ${s.ability}`].filter(Boolean); });
  return said.join(', ') || 'nothing';
}

// ---- a note under a log line: what that move, or that turn, taught ----
export function noteFor(species, moveName) {
  const sh = sheet(species);
  if (!sh || closed.turn == null) return '';
  const notes = sh.notes.filter(n => n.turn === closed.turn);
  const mine = notes.filter(n => n.move_name === moveName);
  const rest = closed.noted.has(species) ? [] : notes.filter(n => !n.move_name && !n.hit_by);
  closed.noted.add(species);
  return [...mine, ...rest].map(line).join('');
}
const line = n => `<div class="cnoteline">↳ ${esc(n.text)}</div>`;

// ---- under my move's line: what the hit taught about the one of theirs it struck (028) ----
export function hitNoteFor(moveName) {
  if (!on() || closed.turn == null) return '';
  return Object.values(closed.game.closed.species)
    .flatMap(sh => sh.notes.filter(n => n.turn === closed.turn && n.hit_by === moveName)).map(line).join('');
}

// ---- the sheet so far, on a bench icon ----
export function benchText(species) {
  const sh = sheet(species);
  if (!sh) return '';
  const s = sh.seen, name = id => (sh.moves.find(m => m.id === id) || {name: id}).name;
  const likely = sh.moves.filter(m => !m.seen).slice(0, 4).map(m => `${m.name} ${pc(m.p)}`);
  const item = s.item ? `${sh.seen_names.item} (seen)` : sh.items.slice(0, 2).map(x => `${x.name} ${pc(x.p)}?`).join(', ');
  const ability = s.ability ? `${sh.seen_names.ability} (seen)` : sh.abilities.slice(0, 2).map(x => `${x.name} ${pc(x.p)}?`).join(', ');
  return [`Moves seen: ${s.moves.map(name).join(', ') || 'none'}`, `Likely: ${likely.join(', ')}`, `Item: ${item}`, `Ability: ${ability}`,
    `Nature: ${sh.natures.slice(0, 2).map(x => `${x.name} ${pc(x.p)}`).join(', ')}`, sh.speed ? `Speed ${sh.speed[0]}–${sh.speed[1]}` : '',
    `Engine plays: ${sh.playing.moves.join(', ')}${sh.playing.item ? ` @ ${sh.playing.item}` : ''}`].filter(Boolean).join('\n');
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
// what the middle shows (owner, 2026-12-29): twelve at most. Before any filter, the twelve most used; with a name or a
// type, nothing until twelve or fewer fit, so the tiles never crowd. Enter and ↑↓ go by what's shown.
export const SHOW_MAX = 12;
function shown(six, list) {
  const all = matches(six, list), filtered = !!(pick.q.trim() || pick.types.length);
  return {all, show: !filtered ? all.slice(0, SHOW_MAX) : all.length <= SHOW_MAX ? all : []};
}
const share = u => (u >= 10 ? `${Math.round(u)}%` : u >= 1 ? `${Math.round(u)}%` : u > 0 ? '<1%' : '');
function typeRow(six, list) {
  return TYPES.map(t => {
    const on = pick.types.includes(t);
    const dim = !on && !matches(six, list, [...pick.types.slice(-1), t]).length;      // what picking it would leave
    return `<button class="cty ${on ? 'on' : ''} ${dim ? 'dim' : ''}" style="--ty:${typeColor(t)}" data-closed-type="${t}" title="${t}" tabindex="-1">${tyIcon(t)}<span class="ctyn">${t}</span></button>`;
  }).join('');
}
function matchRow(six, list) {
  const {all, show} = shown(six, list);
  if (!all.length) return '<p class="tag cnone">No species fits.</p>';
  if (!show.length) return `<p class="tag cnone">${all.length} fit · type more, or pick a type, to bring it to ${SHOW_MAX} or fewer</p>`;
  return show.map((s, k) => `<button class="cmatch ${k === pick.at ? 'on' : ''}" data-closed-match="${esc(s.id)}" tabindex="-1">${sprite(s.id)}<b>${esc(s.name)}</b>
    <span class="tys">${s.types.map(t => `<span class="tyd" style="background:${typeColor(t)}">${tyIcon(t)}</span>`).join('')}</span><i>${share(s.use)}</i></button>`).join('');
}
function foeTile(name, i) {
  if (!name) {
    const next = i === pick.next;
    return `<div class="cslot ${next ? 'next' : ''}" data-closed-slot="${i}">${next ? '+ adding here · find one in the middle' : '+ empty · click to add here'}</div>`;
  }
  const p = previews[name], ok = p && p !== 'loading' && !p.error;
  const x = `<button class="cx" data-closed-remove="${i}" title="take it out" tabindex="-1">✕</button>`;
  if (!ok) return `<div class="pvt foe copp-t">${x}<div class="tl-head"><b>${esc(name)}</b></div>${p && p.error ? `<p class="err">${esc(p.error)}</p>` : '<p class="tag">…</p>'}</div>`;
  const moves = p.moves.map(m => `<span class="tm" style="--ty:${typeColor(m.type)}" title="${esc(m.type)} · ${esc(m.cat)}${m.bp ? ' ' + m.bp : ''}"><span class="ti">${tyIcon(m.type) || ''}</span><span class="tmn">${esc(m.name)}</span><i>${pc(m.p)}</i></span>`).join('');
  const items = p.items.map(it => `<span class="citem" title="${esc(it.name)}"><img src="/itemicon/${encodeURIComponent(it.id)}.png" alt="" onerror="this.remove()"><span>${esc(it.name)}</span><i>${pc(it.p)}</i></span>`).join('');
  const ab = p.abilities[0], nat = p.natures[0];
  return `<div class="pvt foe copp-t">${x}
    <div class="tl-head"><b>${esc(name)}</b><span class="tys">${(p.types || []).map(t => `<span class="tyd" style="background:${typeColor(t)}" title="${esc(t)}">${tyIcon(t)}</span>`).join('')}</span></div>
    <div class="tl-sub">${ab ? `<span class="abil">${esc(ab.name)} ${pc(ab.p)}</span>` : ''}${nat ? `<span class="nat">${esc(nat.name)} ${pc(nat.p)}</span>` : ''}</div>
    <div class="tl-body"><div class="tl-moves c6">${moves}</div><div class="tl-pic">${sprite(p.species)}<div class="citems">${items || '<span class="tag">no item</span>'}</div></div></div></div>`;
}
// the closed sheet's start screen in parts (040): their name, the picker (in the middle column), and their six
export function nameBar(form) {
  return `<div class="cnamebar"><label class="tag cnamerow">Name <input class="cname" data-closed-name value="${esc(form.name || '')}" placeholder="Opponent"></label>
      <button class="btn ghost cclear" data-closed-clear title="Take out their name and all six, for the next opponent" ${form.name || form.species.some(Boolean) ? '' : 'disabled'}>Clear</button></div>`;
}
export function picker(form, list) {
  if (form.species[pick.next]) pick.next = nextEmpty(form.species);
  const n = pick.next >= 0 ? pick.next + 1 : null;
  return `<div class="cbar"><label class="cfind"><b>Find</b>
      <input class="csearch" data-closed-search value="${esc(pick.q)}" autocomplete="off" spellcheck="false"
        placeholder="${n ? 'a name or a type' : 'All six are in · ✕ takes one out'}" ${n ? '' : 'disabled'}></label>
      <p class="tag chelp">${n ? `Type a name, or click a type to keep it as a filter · ↑↓ · Enter adds Pokémon ${n} · Esc clears` : ''}</p>
      <div class="ctys">${typeRow(form.species, list)}</div>
      <div class="cmatches">${matchRow(form.species, list)}</div>
    </div>`;
}
export const filled = form => form.species.filter(Boolean).length;
export function sixTiles(form) {
  if (form.species[pick.next]) pick.next = nextEmpty(form.species);
  return `<div class="csix">${[0, 1, 2, 3, 4, 5].map(i => foeTile(form.species[i], i)).join('')}</div>`;
}
// redraw only the types and the matches, so the box keeps its focus while typing
export function paintPicker(form, list) {
  const t = document.querySelector('.cbar .ctys'), m = document.querySelector('.cbar .cmatches');
  if (t) t.innerHTML = typeRow(form.species, list);
  if (m) {
    m.innerHTML = matchRow(form.species, list);
    const on = m.querySelector('.cmatch.on');
    if (on) on.scrollIntoView({block: 'nearest'});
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
  const all = shown(form.species, list).show;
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
