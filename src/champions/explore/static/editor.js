// The set editor window: a Pokémon's slots on the left, each with a die, and a browser of what the selected slot can
// take. It edits a working copy; Done hands it to the draft. It owns the window's state.
import {$, PLAYER, TYPE, esc, sprite, typeChip, moveChip, tyIcon} from './chips.js';
import {SP, MOVES, NATURES, usageOf, okMove, speciesName, moveName, abilityName, itemName, natureName, spreadText,
        bestAbility, commonSet, drawMove, drawItem, drawSpread, drawSpecies} from './usage.js';
import {clone, setOf, changesOf, changeSpecies, takeSet} from './draft.js';
import {usageSource, moveRows, speciesRows, abilityRows, itemRows, spreadRows, rowsHtml} from './rows.js';
import {DIE} from './board.js';

// {s, set (the working copy), was (the set in the state), card (the state's card), team, shown (the preview's card for
// the working copy), problems, sel, k, q, cat, type, sort, all, list, hi, preview, done, title}
let ED = null, asked = 0;
const dialog = () => $('#ed');
const CATEGORY = {physical: 'PHY', special: 'SPE', status: 'STA'};
const ROLL_TIP = {species: 'a common Pokémon, with a common set', ability: 'draw an ability by usage', item: 'draw an item by usage',
                  spread: 'draw a nature and spread by usage', move: 'draw a common move for this slot'};

// What the server makes of the working copy alone: the HP, PP and legality the window shows are all its answers.
async function check() {
  const ed = ED, mine = ++asked;
  const reply = await ed.preview(ed.set);
  if (ED !== ed || mine !== asked) return;
  Object.assign(ed, {shown: reply.card, problems: reply.problems});
  render();
}
function changed() {
  render();
  return check().catch(e => { if (ED) { ED.problems = [e.message]; render(); } });
}

// s: the side. card: the Pokémon in the state. set: the draft's set for it. team: the side's other species.
// preview(set): a promise of {card, problems} for this Pokémon with that set. done(set): keep it.
export function openEditor({s, card, set, team, title, part, k, preview, done}) {
  ED = {s, card, was: setOf(card), set: clone(set), opened: clone(set), team, title, shown: null, problems: [], preview, done,
        sel: part || 'move', k: k || 0, q: '', cat: '', type: '', sort: 'common', all: false, list: [], hi: 0};
  render();
  dialog().showModal();
  focus();
  changed();
}
const focus = () => { const q = dialog().querySelector('.q'); if (q) q.focus(); };
function select(sel, k) { Object.assign(ED, {sel, k, q: '', cat: '', type: '', all: false}); render(); focus(); }

const moveSlotHtml = k => {
  const id = ED.set.moves[k];
  if (!id) return '<span class="none">empty: pick a move</span>';
  const view = ED.shown && ED.shown.moves[k] && ED.shown.moves[k].id === id ? ED.shown.moves[k] : null;
  return `${moveChip(MOVES[id])}${!view ? '' : view.bad ? '<span class="badtag">can\'t learn</span>'
    : `<span class="pp" title="PP left">${view.pp}/${view.max}</span>`}`;
};
function head() {
  const {set, card, k} = ED, name = speciesName(set.species), id = set.moves[k];
  const hp = Math.round(card.hp / card.max * 100);
  return {move: `Move ${k + 1}: ${id ? `replacing <b>${esc(moveName(id))}</b>` : 'empty'}<span class="tag"><span class="cnt"></span> it can learn, most used first</span>`,
    species: `Swap ${esc(card.name)} for…<span class="tag">it takes the slot at ${hp}% HP and keeps the moves it can learn &middot; bar: share of tournament teams, #: in-game usage rank</span>`,
    ability: `${esc(name)}'s ability`, item: `${esc(name)}'s item<span class="tag"><span class="cnt"></span> items</span>`,
    spread: `${esc(name)}'s nature and stat points<span class="tag">its most used spreads</span>`}[ED.sel];
}
function filters() {
  const sort = `<span class="seg">${[['common', 'Most used'], ['az', 'A–Z']].map(([v, l]) => `<button class="${ED.sort === v ? 'on' : ''}" data-sort="${v}">${l}</button>`).join('')}</span>`;
  if (ED.sel === 'spread') {
    const used = usageOf(ED.set.species).natures;
    const names = [...Object.keys(used), ...Object.keys(NATURES).filter(n => !(n in used)).sort()];
    return `<label class="tag">Nature <select class="nature">${names.map(n => `<option value="${n}" ${n === ED.set.nature ? 'selected' : ''}>${
      natureName(n)}${used[n] ? ` (${Math.round(used[n] * 100)}%)` : ''}</option>`).join('')}</select></label>`;
  }
  const q = `<input class="q" placeholder="Search…" autocomplete="off" spellcheck="false" value="${esc(ED.q)}">`;
  if (ED.sel !== 'move') return q + (ED.sel === 'ability' ? '' : sort);
  const types = [...new Set(SP[ED.set.species].learn.filter(okMove).map(id => MOVES[id].type))].sort();
  return `${q}${sort}<span class="seg">${Object.keys(CATEGORY).map(c => `<button class="${ED.cat === c ? 'on' : ''}" data-cat="${c}">${CATEGORY[c]}</button>`).join('')}</span>
    <span class="tys ${ED.type ? 'picked' : ''}">${types.map(t => `<button class="${ED.type === t ? 'on' : ''}" data-type="${t}" title="${t}" style="--ty:${TYPE[t]}">${tyIcon(t)}</button>`).join('')}</span>`;
}

function render() {
  const {set, was, card, sel, k} = ED, name = speciesName(set.species), changes = changesOf(was, set);
  const swapped = set.species !== was.species;
  const mark = (kind, n) => !swapped && changes.some(c => c.kind === kind && (n == null || c.k === n));
  const slot = (kind, n, html, edited) => `<div class="slotb ${sel === kind && (kind !== 'move' || k === n) ? 'on' : ''} ${edited ? 'ed' : ''}" data-sel="${kind}" data-k="${n}"><span class="what">${html}</span>
    <button class="roll" title="${ROLL_TIP[kind]}" aria-label="${ROLL_TIP[kind]}" data-roll="${kind}" data-k="${n}">${DIE}</button></div>`;
  const dirty = JSON.stringify(set) !== JSON.stringify(ED.opened), blocked = ED.problems[0];
  dialog().innerHTML = `
    <div class="pv-head"><h2>${sprite(card.species)} ${PLAYER[ED.s]}'s ${esc(card.name)}<span class="tag">${ED.title} &middot; ${card.hp}/${card.max} HP${card.active ? ' &middot; on the field' : ''}</span></h2>
      <span class="right"><button class="btn ghost sm" data-roll="set" title="keep the Pokémon; draw its moves, ability, item, nature and spread by usage">${DIE} Common set</button>
        <button class="pv-x" data-close title="close (Esc)">&times;</button></span></div>
    <div class="body">
      <div class="set">
        <div class="lab">Pokémon</div>${slot('species', 0, `${sprite(set.species)}<b>${esc(name)}</b> ${SP[set.species].types.map(typeChip).join(' ')}`, swapped)}
        <div class="lab">Ability</div>${slot('ability', 0, esc(abilityName(set.ability)), mark('ability'))}
        <div class="lab">Item</div>${slot('item', 0, set.item ? esc(itemName(set.item)) : '<span class="none">no item</span>', mark('item'))}
        <div class="lab">Nature &middot; stat points</div>${slot('spread', 0, `<span><b>${natureName(set.nature)}</b> &middot; ${spreadText(set.sp)}</span>`, mark('spread'))}
        <div class="lab">Moves</div>${[0, 1, 2, 3].map(n => slot('move', n, moveSlotHtml(n), mark('move', n))).join('')}
      </div>
      <div class="browse"><div class="bh">${head()}</div><div class="src">${usageSource(set.species)}</div>
        <div class="filters">${filters()}</div><div class="rows"></div><div class="hid"></div></div>
    </div>
    <div class="pv-foot foot">${changes.map(c => `<span class="chg">${esc(c.text)}</span>`).join('') || '<span class="tag">No changes yet</span>'}
      ${blocked ? `<span class="block">${esc(blocked)}</span>` : ''}<span style="flex:1"></span>
      <button class="btn ghost" data-close>Cancel</button>
      <button class="btn" data-done ${blocked || !dirty ? 'disabled' : ''}>Done</button></div>`;
  list();
}
function list() {                    // only the rows: typing in the search box must not rebuild the box
  const {set, sel} = ED, name = speciesName(set.species);
  const res = {move: () => moveRows(set, name, ED.k, ED), species: () => speciesRows(set, ED.team, ED),
    ability: () => abilityRows(set, name, ED), item: () => itemRows(set, name, ED), spread: () => spreadRows(set, name)}[sel]();
  ED.list = res.rows;
  ED.hi = Math.max(0, ED.list.findIndex(r => !r.off));
  const count = dialog().querySelector('.cnt');
  if (count) count.textContent = ED.list.filter(r => !r.off && r.id !== '').length;
  const what = {move: 'moves', ability: 'abilities', item: 'items'}[sel], one = {move: 'move', ability: 'ability', item: 'item'}[sel];
  dialog().querySelector('.hid').innerHTML = res.hidden ? `<button data-all>${ED.all ? 'Hide' : 'Show'} the ${res.hidden} ${
    res.hidden === 1 ? one : what} the engine can't simulate yet</button>` : '';
  paint();
}
function paint() {
  const box = dialog().querySelector('.rows');
  box.innerHTML = rowsHtml(ED.list, ED.hi);
  const hi = box.querySelector('.hi');
  if (hi) hi.scrollIntoView({block: 'nearest'});
}

async function pick(id) {
  const ed = ED, {set, was} = ED;
  ({move: () => { set.moves[ED.k] = id; }, species: () => changeSpecies(set, was, id), ability: () => { set.ability = id; },
    item: () => { set.item = id || null; }, spread: () => { set.sp = id; }})[ED.sel]();
  const kind = ED.sel;
  Object.assign(ED, {q: '', cat: '', type: '', all: false});
  const answered = changed();
  focus();
  if (kind !== 'move' && kind !== 'species') return;
  await answered;
  // move on to the next empty slot, or the next move the preview says the new species can't learn
  if (ED !== ed) return;
  const next = set.moves.findIndex((m, n) => !m || (ed.shown && ed.shown.moves[n] && ed.shown.moves[n].bad));
  if (next >= 0) select('move', next);
}
function roll(kind, k) {
  const {set, was} = ED, sp = set.species;
  if (kind === 'set') takeSet(set, was, commonSet(sp));
  else if (kind === 'species') {
    const to = drawSpecies([...ED.team, sp]);
    if (to) takeSet(set, was, commonSet(to));
  } else if (kind === 'move') {
    const id = drawMove(sp, set.moves.filter(Boolean));
    if (id) set.moves[k] = id;
    Object.assign(ED, {sel: 'move', k});
  } else {
    if (kind === 'ability') set.ability = bestAbility(sp, true);
    else if (kind === 'item') set.item = drawItem(sp);
    else Object.assign(set, drawSpread(sp));
    ED.sel = kind;
  }
  changed();
}

dialog().addEventListener('click', e => {
  if (!ED) return;
  const hit = s => e.target.closest(s);
  if (hit('[data-roll]')) { const b = hit('[data-roll]'); return roll(b.dataset.roll, +b.dataset.k || 0); }
  if (hit('[data-close]')) return dialog().close();
  if (hit('[data-done]')) { const {set, done} = ED; if (!hit('[data-done]').disabled) { dialog().close(); done(set); } return; }
  if (hit('[data-sel]')) { const b = hit('[data-sel]'); return select(b.dataset.sel, +b.dataset.k); }
  if (hit('[data-all]')) { ED.all = !ED.all; return list(); }
  const row = hit('.rows .row');
  if (row) return row.classList.contains('off') ? undefined : pick(row.dataset.id);
  const filter = hit('[data-cat], [data-type], [data-sort]');
  if (!filter) return;
  const {cat, type, sort} = filter.dataset;
  if (cat) ED.cat = ED.cat === cat ? '' : cat;
  if (type) ED.type = ED.type === type ? '' : type;
  if (sort) ED.sort = sort;
  render();
  focus();
});
dialog().addEventListener('input', e => { if (ED && e.target.classList.contains('q')) { ED.q = e.target.value; list(); } });
dialog().addEventListener('change', e => { if (ED && e.target.classList.contains('nature')) { ED.set.nature = e.target.value; changed(); } });
// ↑ / ↓ move the highlight and Enter picks it; Esc closes the window with nothing changed
dialog().addEventListener('keydown', e => {
  if (!ED || !['ArrowDown', 'ArrowUp', 'Enter'].includes(e.key) || e.target.tagName === 'SELECT') return;
  if (e.key === 'Enter') {
    if (e.target.tagName === 'BUTTON') return;                      // a focused button does its own thing
    e.preventDefault();
    const row = ED.list[ED.hi];
    if (row && !row.off) pick(row.id);
    return;
  }
  e.preventDefault();
  const d = e.key === 'ArrowDown' ? 1 : -1;
  for (let j = ED.hi + d; j >= 0 && j < ED.list.length; j += d) if (!ED.list[j].off) { ED.hi = j; break; }
  paint();
});
dialog().addEventListener('close', () => { ED = null; });
