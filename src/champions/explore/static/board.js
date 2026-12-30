// The board card: both sides' Pokémon, the field's chips and the HP lost getting here. A card opens the set editor,
// and while there is a draft it shows the previewed board with the changed parts outlined.
import {SIDE, esc, sideTitle, sprite, typeChip, moveChip} from './chips.js';
import {setOf, changesOf} from './draft.js';

export const DIE = '<svg class="die" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><rect x="1.5" y="1.5" width="13" height="13" rx="3" fill="none" stroke="currentColor" stroke-width="1.5"/>'
  + [[5, 5], [11, 5], [8, 8], [5, 11], [11, 11]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="1.3" fill="currentColor"/>`).join('') + '</svg>';
const fieldChip = (c, side = '') => `<span class="fchip ${side}">${esc(c.name)}${c.left == null ? '' : ` ${c.left} left`}</span>`;
const moveRow = (mv, attrs, edited) => `<span class="mrow ${edited ? 'ed' : ''}" ${attrs}>${!mv ? '<span class="nomove">empty</span>' : `${moveChip(mv)}${
  mv.bad ? '<span class="badtag">can\'t learn</span>' : mv.pp < mv.max ? `<span class="pp" title="PP left">${mv.pp}/${mv.max}</span>` : ''}`}</span>`;

// m: what to show. was: the same Pokémon in the state. set: its draft set, or null. ghost: it before the turn that led
// here, or null. at: {s, i} when the card can be edited, else null. extra (play's team screen): {cls: more classes,
// badge: html drawn on the card, tip: its title}.
export function monCard(m, was, side, set, ghost, at, extra = {}) {
  const changes = set ? changesOf(setOf(was), set) : [];
  const swapped = changes.some(c => c.kind === 'species');
  const marked = (kind, k) => !swapped && changes.some(c => c.kind === kind && (k == null || c.k === k));
  const part = (name, k = 0) => (at ? `data-part="${name}" data-k="${k}"` : '');
  const span = (name, html) => `<span class="${marked(name) ? 'ed' : ''}" ${part(name)}>${html}</span>`;
  const f = m.hp / m.max, g = ghost ? ghost.hp / ghost.max : 0;
  const colour = f > .5 ? 'var(--good)' : f > .2 ? 'var(--warn)' : 'var(--bad)';
  const lost = g > f ? `<i class="ghost" style="width:${g * 100}%"></i>` : '';
  const lostText = ghost && ghost.hp > m.hp ? ` <span style="color:var(--bad)">&minus;${ghost.hp - m.hp}</span>` : '';
  const open = at ? `data-s="${at.s}" data-i="${at.i}"` : '';
  const tip = extra.tip ? `title="${esc(extra.tip)}"` : was.mega ? 'title="It has Mega Evolved, so its set can\'t change now."' : '';
  const rows = [0, 1, 2, 3].filter(k => m.moves[k] || (swapped || marked('move', k)))
    .map(k => moveRow(m.moves[k], part('move', k), marked('move', k))).join('');
  return `<div class="mon-card ${SIDE[side]} ${m.active ? 'active' : 'bench'} ${m.hp <= 0 ? 'fainted' : ''} ${at ? 'click' : ''} ${
      swapped ? 'swapped' : ''} ${extra.cls || ''}" ${open} ${tip}>${extra.badge || ''}<span ${part('species')}>${sprite(m.look || m.species)}</span>
    <div><div class="mon-top"><span><b ${part('species')}>${esc(m.name)}</b>${swapped ? ` <span class="was">was ${esc(was.name)}</span>` : ''} ${
        m.types.map(typeChip).join(' ')}${m.status ? ` <span class="status">${esc(m.status)}</span>` : ''} ${
        m.effects.map(e => `<span class="fchip">${esc(e)}</span>`).join(' ')}
        <span class="abil">${span('ability', esc(m.ability))} &middot; ${span('item', m.item ? esc(m.item) : 'no item')}</span></span>
      <span class="hp ${marked('spread') ? 'ed' : ''}" ${part('spread')}>${m.hp}/${m.max}${lostText}${at ? '<span class="pen">&#9998; edit</span>' : ''}</span></div>
    <div class="bar">${lost}<i style="width:${f * 100}%;background:${colour}"></i></div>
    <div class="mset">${rows}</div></div></div>`;
}

// node: a state as the page holds it. name: its state name. ghosts: the board before the turn that led here, or null.
// draft: this state's draft, or null. bar: the pending bar. editable: whether cards open the editor.
export function boardCard(node, {name, ghosts, from, draft, bar, editable, busy}) {
  const sub = `${node.winner == null ? `before turn ${node.turn + 1}` : 'game over'}${
    from ? ` &middot; edited from ${from}` : ghosts ? ' &middot; faded red = HP lost getting here' : ''}`;
  const shown = draft ? draft.shown : node, board = draft ? draft.shown.board : node.board;
  const field = shown.field.all.length ? `<div class="field-row">Field ${shown.field.all.map(c => fieldChip(c)).join('')}</div>` : '';
  const random = node.turn ? 'Random team (from State 0)' : 'Random team';
  const randomTip = node.turn ? 'a new team is a new game: this goes back to State 0 and draws it there'
    : 'a common Pokémon for each slot, each with a common set';
  const team = s => board[s].map((m, i) => {
    const was = node.board[s][i], ghost = ghosts && ghosts[s][i].species === m.species ? ghosts[s][i] : null;
    return monCard(m, was, s, draft ? draft.sets[s][i] : null, ghost, editable && !was.mega ? {s, i} : null);
  }).join('');
  return `<div class="card"><h2>${name} &middot; ${sub}</h2>${bar}${field}<div class="boards">${[0, 1].map(s => `<div>
    <div class="side-head"><div class="side-title ${SIDE[s]}">${sideTitle(s)}</div>${shown.field.sides[s].map(c => fieldChip(c, SIDE[s])).join('')}
      <button class="btn ghost sm random" data-act="random" data-s="${s}" ${busy ? 'disabled' : ''} title="${randomTip}">${DIE} ${random}</button></div>
    ${team(s)}</div>`).join('')}</div></div>`;
}
