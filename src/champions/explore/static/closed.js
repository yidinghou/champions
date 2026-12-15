// A closed-sheet game (spec 027): of the opponent I know only the six species. The server keeps the guess about each and
// the stand-in sets the engine plays; this module draws the guess where it is used: the move list, the card's "Item or
// ability" step, a note under a log line that taught something, and the sheet so far on each bench icon.
import {D, esc, moveChip, sprite, typeColor} from './chips.js';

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

// ---- the start screen: my team from its file, theirs as six names, each with its icon and its usual set ----
const previews = {};                           // typed name -> its usual set, or {error}, or 'loading'
export function loadPreviews(names, api, done) {
  for (const n of names.filter(Boolean)) {
    if (previews[n]) continue;
    previews[n] = 'loading';
    api('/api/play/species', {name: n}).then(p => { previews[n] = p; }, e => { previews[n] = {error: e.message}; }).then(done);
  }
}
function foeTile(name, i) {
  const p = previews[name], ok = p && p !== 'loading' && !p.error;
  const body = !name ? '<p class="tag">Type a Pokémon</p>' : p && p.error ? `<p class="err">${esc(p.error)}</p>` : !ok ? '<p class="tag">…</p>'
    : `<div class="cmoves">${p.moves.map(m => `<span class="cmv4" style="--ty:${typeColor(m.type)}" title="${esc(m.type)} · ${esc(m.cat)}${m.bp ? ' ' + m.bp : ''}"><b>${esc(m.name)}</b><i>${pc(m.p)}</i></span>`).join('')}</div>
       <p class="cline">${p.items.map(x => `${esc(x.name)} <i>${pc(x.p)}</i>`).join(' · ')}</p>
       <p class="cline">${p.abilities.map(x => `${esc(x.name)} <i>${pc(x.p)}</i>`).join('')} · ${p.natures.map(x => `${esc(x.name)} <i>${pc(x.p)}</i>`).join('')}</p>`;
  return `<div class="ctile"><div class="chead">${ok ? sprite(p.species) : '<span class="cblank"></span>'}<input class="cspecies" data-closed-species="${i}" list="closed-species" value="${esc(name || '')}" placeholder="Pokémon ${i + 1}"></div>${body}</div>`;
}
export function startColumn(species, names, name) {
  return `<div><div class="side-head"><div class="side-title foe">Opponent · closed sheet</div></div>
    <p class="brings">Their six, as team preview shows them. Under each, its usual set from usage data: the guess starts there and learns from what you log.</p>
    <label class="tag cnamerow">Name <input class="cname" data-closed-name value="${esc(name || '')}" placeholder="Opponent"></label>
    <div class="csix">${[0, 1, 2, 3, 4, 5].map(i => foeTile(species[i], i)).join('')}</div>
    <datalist id="closed-species">${names.map(n => `<option value="${esc(n)}">`).join('')}</datalist></div>`;
}
