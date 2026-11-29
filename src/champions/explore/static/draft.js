// The draft: sets edited but not applied, and the board the server previews for them. It works out no edit rule: what
// a change does to HP, PP, status or legality is whatever /api/edit's preview says. It belongs to the board it edits.
import {esc, PLAYER} from './chips.js';
import {SP, speciesName, moveName, abilityName, itemName, natureName, spreadText, okAbility, ownItem, bestAbility} from './usage.js';

export const clone = x => JSON.parse(JSON.stringify(x));
const slots = moves => [0, 1, 2, 3].map(k => moves[k] || null);
// a card's set as the draft holds it: 4 move slots, each an id or null
export const setOf = m => ({species: m.species, ability: m.set.ability, item: m.set.item || null, nature: m.set.nature,
  sp: m.set.sp, moves: slots(m.moves.map(x => x && x.id))});
export const setsOf = board => board.map(team => team.map(setOf));

// the edits themselves, on one draft set. `was` is the same Pokémon's set in the state.
export function changeSpecies(set, was, species) {
  if (species === was.species) return Object.assign(set, clone(was));
  const keeps = SP[species].abilities.includes(set.ability) && okAbility(set.ability);
  Object.assign(set, {species, ability: keeps ? set.ability : bestAbility(species), item: ownItem(species, set.item) ? set.item : null});
  return set;                                       // every move stays in its slot; the preview marks what it can't learn
}
export function takeSet(set, was, to) {             // a whole set; a move the Pokémon already has stays in its slot
  const out = [null, null, null, null], rest = [];
  to.moves.forEach(id => {
    const j = to.species === was.species ? was.moves.indexOf(id) : -1;
    if (j >= 0 && !out[j]) out[j] = id; else rest.push(id);
  });
  rest.forEach(id => { out[out.indexOf(null)] = id; });
  return Object.assign(set, to, {moves: out});
}

// what differs between two sets of one Pokémon, as the page words it
export function changesOf(was, set) {
  const name = speciesName(set.species);
  if (set.species !== was.species) return [{kind: 'species', text: `${speciesName(was.species)} → ${name}`}];
  const out = [];
  if (set.ability !== was.ability) out.push({kind: 'ability', text: `${name}: ${abilityName(was.ability)} → ${abilityName(set.ability)}`});
  if (set.item !== was.item) out.push({kind: 'item', text: `${name}: ${itemName(was.item) || 'no item'} → ${itemName(set.item) || 'no item'}`});
  if (set.nature !== was.nature || set.sp !== was.sp) out.push({kind: 'spread', text: `${name}: ${natureName(set.nature)}, ${spreadText(set.sp)}`});
  [0, 1, 2, 3].forEach(k => {
    const a = was.moves[k], b = set.moves[k];
    if (a !== b) out.push({kind: 'move', k, text: `${name}: ${a ? moveName(a) : 'empty'} → ${b ? moveName(b) : 'empty'}`});
  });
  return out;
}
function summary(was, set) {                        // one line per Pokémon: its change, or a list of what changed
  const all = changesOf(was, set), moves = all.filter(c => c.kind === 'move');
  if (all.length <= 1) return all[0] && all[0].text;
  const parts = [moves.length === 1 ? moves[0].text.split(': ')[1] : moves.length ? `${moves.length} moves` : '',
                 ...all.filter(c => c.kind !== 'move').map(c => c.kind)];
  return `${speciesName(set.species)}: ${parts.filter(Boolean).join(', ')}`;
}

let draft = null, asked = 0;        // {base (the board it edits), sets, shown (the preview of them)}

export const draftFor = node => (draft && draft.base === node.board ? draft : null);
export const setsFor = node => clone(draftFor(node) ? draftFor(node).sets : setsOf(node.board));
export const edits = node => {
  const d = draftFor(node);
  return d ? d.sets.flatMap((team, s) => team.map((set, i) => {
    const was = setOf(node.board[s][i]), text = summary(was, set);
    return text && {s, i, text, title: changesOf(was, set).map(c => c.text).join('\n')};
  })).filter(Boolean) : [];
};
export const blockers = node => (draftFor(node) ? draftFor(node).shown.problems : []);
export const discard = () => { draft = null; asked++; };

// Make `sets` the node's draft. preview(sets): a promise of the server's preview. A reply a later change overtook is
// dropped, so the draft never shows an older board than the latest change.
export async function keep(node, sets, preview) {
  const mine = ++asked;
  const changed = sets.some((team, s) => team.some((set, i) => changesOf(setOf(node.board[s][i]), set).length));
  if (!changed) { if (draftFor(node)) draft = null; return; }
  const shown = await preview(sets);
  if (mine === asked) draft = {base: node.board, sets, shown};
}

// the bar above the boards. applyAs: the name the new state would get.
export function pendingBar(node, {over, busy, applyAs}) {
  const list = edits(node), blocked = blockers(node);
  if (!list.length) return `<div class="pending">${over ? 'The game is over. A random team starts a new game from State 0.'
    : 'Click a card to edit its set, or draw a random team. Changes wait here until you apply them.'}</div>`;
  return `<div class="pending has"><b>&#9998;</b>${list.map(e => `<span class="chg" title="${esc(e.title)}">${esc(e.text)}<button
      title="undo" aria-label="undo ${PLAYER[e.s]} change" data-act="undo" data-s="${e.s}" data-i="${e.i}">&times;</button></span>`).join('')}
    ${blocked.length ? `<span class="block">${esc(blocked[0])}${blocked.length > 1 ? ` (+${blocked.length - 1} more)` : ''}</span>` : ''}
    <span class="go"><button class="btn ghost" data-act="discard" ${busy ? 'disabled' : ''}>Discard</button>
      <button class="btn" data-act="apply" ${blocked.length || busy || over ? 'disabled' : ''}>Apply as ${applyAs} &rarr;</button></span></div>`;
}
