// A game's turn screen (040; against the engine too since 041, with the field that plays as its board), drawn from scratch: the board (their row, then mine, as the game shows them), the
// logger under it, and the turn log down the right in three parts. It takes what new.js knows and only draws: no
// animation, nothing of the old field's markup or styles (watch.css styles it, under .w).
import {esc, sprite, hpPercent} from './chips.js';
import {sideChips} from './weather.js';

const BOOST = {atk: 'Atk', def: 'Def', spa: 'SpA', spd: 'SpD', spe: 'Spe', accuracy: 'Acc', evasion: 'Eva'};
const boosts = b => Object.entries(b || {}).filter(([, v]) => v).map(([k, v]) => `${BOOST[k] || k} ${v > 0 ? '+' : ''}${v}`).join(' ');

// one Pokémon on the field. mark: 'moving', 'went' or ''; mine shows its HP, theirs a percentage
function mon(m, s, mark, gold) {
  if (!m) return `<div class="w-mon empty">${gold ? `<span class="w-gold">${esc(gold)}</span>` : ''}</div>`;
  const f = m.max ? Math.max(0, m.hp) / m.max : 0, down = m.hp <= 0;
  const hp = s ? `${hpPercent(m.hp, m.max)}%` : `${Math.max(0, Math.round(m.hp))}/${m.max}`;
  const flag = down ? '<span class="w-flag">fainted</span>' : mark === 'went' ? '<span class="w-flag">✓ went already</span>' : mark === 'moving' ? '<span class="w-flag on">• moving</span>' : '';
  const notes = [m.status ? m.status.toUpperCase() : '', boosts(m.boosts)].filter(Boolean).map(t => `<span class="w-note">${esc(t)}</span>`).join('');
  const item = m.item ? `<span class="w-item">${esc(m.item)}</span>` : '';
  return `<div class="w-mon ${mark} ${down ? 'down' : ''}" data-rate="${s ? 'their' : 'my'} Pokémon on the board"><div class="w-spr">${sprite(m.species)}</div><div class="w-pl">
    <div class="w-nm"><b>${esc(m.name)}</b>${flag}</div>
    ${m.nohp ? '' : `<div class="w-hpl"><div class="w-hpb"><i style="width:${(f * 100).toFixed(1)}%"></i></div><span class="w-hp">${hp}</span></div>`}
    <div class="w-tags">${notes}${item}</div></div></div>`;
}
// v.board: the two sides; v.marks: {'side,slot': mark}; v.gold: {'side,slot': text} for a place still to be named;
// v.back: [{species, down, unseen}] a side, v.unseen: how many of theirs haven't shown
function row(v, s) {
  const team = v.board[s] || [], at = [];
  team.forEach(m => { if (m.slot != null) at[m.slot] = m; });
  const places = [0, 1].map(i => mon(at[i], s, v.marks[`${s},${i}`] || '', (v.gold || {})[`${s},${i}`]));
  const back = (v.back[s] || []).map(b => `<span class="w-mini ${b.down ? 'down' : ''} ${b.unseen ? 'unseen' : ''}" title="${esc(b.species)}">${sprite(b.species)}<i>${esc(b.label || '')}</i></span>`).join('');
  const head = s && v.unseen ? `Back · ${v.unseen} unseen, could be` : 'Back';
  return `<div class="w-row ${s ? 'foe' : 'me'}"><div class="w-lab">${s ? 'Their side' : 'My side'}<div class="sidecs">${sideChips(v.arena || {}, s)}</div></div>${places.join('')}
    <div class="w-back" data-rate="${s ? 'their' : 'my'} back"><div class="w-bh">${head}</div><div class="w-minis">${back}</div></div></div>`;
}
const arenaLine = arena => Object.values(arena || {}).filter(c => c && c.name && c.left != null).map(c => `${esc(c.name)} ${c.left}`).join(' · ');

// the turn log: the turns before as one line each, then this one in its three parts
function log(v) {
  const past = v.past.map(p => `<details class="w-past" ${p.open ? 'open' : ''} data-rate="turn log: a past turn"><summary><span class="w-tn">Turn ${p.turn}</span><span class="w-sps">${p.sprites.map(sprite).join('')}</span><span class="w-k">${p.count ?? p.lines.length} line${(p.count ?? p.lines.length) === 1 ? '' : 's'}</span></summary><div class="w-lines">${p.lines.join('')}</div></details>`).join('');
  const part = (name, lines, on) => `<div class="w-part ${on ? 'now' : ''}" data-rate="turn log: ${esc(name.toLowerCase())}"><div class="w-ph">${name}</div>${lines.length ? lines.join('') : '<div class="w-none">–</div>'}</div>`;
  const c = v.cur;
  const now = c ? `<div class="w-cur"><div class="w-ch">Turn ${c.turn} · open <b>${c.count}</b> line${c.count === 1 ? '' : 's'}</div>${
    (c.parts || [['Before anyone moved', c.before], ['Moves', c.moves], ['End of turn', c.end, c.endNow]]).map(p => part(...p)).join('')}</div>` : '';
  return `<aside class="w-log" data-rate="turn log"><div class="w-lt">Turn log <span class="legend"><span class="ent">Pokémon</span><span class="act">action</span><span class="fxt st-note">status · effect</span></span></div>${past}${now}</aside>`;
}
export function watchScreen(v) {
  const wx = arenaLine(v.arena), board = v.field ? `<section class="w-board played" data-rate="board">${v.field}</section>`       // against the engine (041): the field that plays
    : `<section class="w-board ${v.editing ? 'edit' : ''}" data-rate="board">${row(v, 1)}<div class="w-arena" data-rate="field conditions">${wx}</div>${row(v, 0)}</section>`;
  return `<div class="w ${v.mx ? 'mx' : ''}"><div class="w-main">
      ${board}
      <section class="w-entry" data-rate="logger"><div id="choose" class="w-choose"></div></section>
      ${v.mxHtml || ''}
    </div>${log(v)}</div>`;
}
