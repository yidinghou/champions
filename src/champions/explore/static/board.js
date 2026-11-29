// The board card: both sides' Pokémon, the field's chips and the HP lost getting here.
import {SIDE, esc, sideTitle, sprite, typeChip, moveChip} from './chips.js';

const moveRow = mv => `<span class="mrow">${moveChip(mv)}${mv.pp < mv.max ? `<span class="pp" title="PP left">${mv.pp}/${mv.max}</span>` : ''}</span>`;
const fieldChip = (c, side = '') => `<span class="fchip ${side}">${esc(c.name)}${c.left == null ? '' : ` ${c.left} left`}</span>`;

function monCard(m, side, ghost) {
  const f = m.hp / m.max, g = ghost ? ghost.hp / ghost.max : 0;
  const col = f > .5 ? 'var(--good)' : f > .2 ? 'var(--warn)' : 'var(--bad)';
  const lost = g > f ? `<i class="ghost" style="width:${g * 100}%"></i>` : '';
  const lostTxt = ghost && ghost.hp > m.hp ? ` <span style="color:var(--bad)">&minus;${ghost.hp - m.hp}</span>` : '';
  return `<div class="mon-card ${SIDE[side]} ${m.active ? 'active' : 'bench'} ${m.hp <= 0 ? 'fainted' : ''}">${sprite(m.species)}
    <div><div class="mon-top"><span><b>${esc(m.name)}</b> ${m.types.map(typeChip).join(' ')}${
        m.status ? ` <span class="status">${esc(m.status)}</span>` : ''} ${m.effects.map(e => `<span class="fchip">${esc(e)}</span>`).join(' ')}
        <span class="abil">${esc(m.ability)}${m.item ? ' &middot; ' + esc(m.item) : ''}</span></span>
      <span class="hp">${m.hp}/${m.max}${lostTxt}</span></div>
    <div class="bar">${lost}<i style="width:${f * 100}%;background:${col}"></i></div>
    <div class="mset">${m.moves.map(moveRow).join('')}</div></div></div>`;
}

// node: a state as the page holds it. name: its state name. ghosts: the board before the turn that led here, or null.
export function boardCard(node, {name, ghosts}) {
  const sub = `${node.winner == null ? `before turn ${node.turn + 1}` : 'game over'}${ghosts ? ' &middot; faded red = HP lost getting here' : ''}`;
  const field = node.field.all.length ? `<div class="field-row">Field ${node.field.all.map(c => fieldChip(c)).join('')}</div>` : '';
  const team = s => node.board[s].map((m, i) => monCard(m, s, ghosts && ghosts[s][i].species === m.species ? ghosts[s][i] : null)).join('');
  return `<div class="card"><h2>${name} &middot; ${sub}</h2>${field}<div class="boards">${[0, 1].map(s => `<div>
    <div class="side-head"><div class="side-title ${SIDE[s]}">${sideTitle(s)}</div>${node.field.sides[s].map(c => fieldChip(c, SIDE[s])).join('')}</div>
    ${team(s)}</div>`).join('')}</div></div>`;
}
