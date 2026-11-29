// The Path: one tile per state on the line you're on, coloured by its score, with each turn's swing in the gap before
// it and a window on hover saying how it was reached. The page tells it the line; it keeps no state of its own.
import {$, SIDE, PLAYER, NEG, POS, esc, num, val, clamp, evColor, sideTitle, monChip, wiredCombo, drawWires} from './chips.js';

const FLAT = .03, FULL = .3;                // a smaller swing is no change; this one draws full size

const short = v => {
  if (Math.abs(v) < .005) return '0';
  const size = Math.abs(v) >= .995 ? '1' : Math.abs(v).toFixed(2).replace(/^0/, '');
  return (v > 0 ? '+' : '−') + size;
};
const swingOf = (tiles, n) => (n && tiles[n].score != null && tiles[n - 1].score != null ? tiles[n].score - tiles[n - 1].score : null);
const swingText = s => (Math.abs(s) < FLAT ? 'no change' : `${s > 0 ? '▲' : '▼'} ${num(s)}`);

function gap(s) {
  if (s == null) return '<span class="gap"></span>';
  if (Math.abs(s) < FLAT) return '<span class="gap flat">·</span>';
  const size = 8 + 8 * clamp(Math.abs(s) / FULL, 0, 1);
  return `<span class="gap ${s > 0 ? 'up' : 'down'}" style="font-size:${size}px">${s > 0 ? '▲' : '▼'}</span>`;
}

// line: {tiles: [{k, name, score, node}], at (the index of the state on screen)}
export function pathCard({tiles, at}) {
  const row = tiles.map((t, n) => {
    const look = t.score == null ? '' : `style="background:${evColor(t.score)};color:${Math.abs(t.score) > .55 ? '#fff' : 'var(--ink)'}"`;
    return `${n ? gap(swingOf(tiles, n)) : ''}<span class="stop ${n === at ? 'cur' : ''} ${n > at ? 'later' : ''}" data-n="${n}">
      <button class="tile ${t.score == null ? 'unknown' : ''}" ${look}><span>${t.score == null ? '?' : short(t.score)}</span></button>
      <span class="name">${esc(t.name.replace(/^State /, ''))}</span></span>`;
  }).join('');
  const here = tiles[at], s = swingOf(tiles, at);
  const said = here.score == null ? 'not analysed yet'
    : `score for Player 1 ${num(here.score)}${s == null ? '' : ` · ${swingText(s)} on its turn`}`;
  return `<div class="card path"><h2>Path</h2><div class="tiles">${row}</div>
    <div class="path-at">At <b>${esc(here.name)}</b> · ${said}</div>
    <div class="scale-row"><span class="legend"><span>&minus;1 ${PLAYER[1]}</span>
      <span class="grad" style="width:120px;background:linear-gradient(90deg, ${NEG}, var(--panel), ${POS})"></span><span>+1 ${PLAYER[0]}</span></span>
      <span>▲ / ▼ the turn's swing</span><span>hover a state for how it got there, click to go there</span></div></div>`;
}

// a score is only written on a tile with room for it
export function sizeTiles(root) {
  root.querySelectorAll('.tile').forEach(t => t.classList.toggle('narrow', t.offsetWidth < 30));
}

const leads = (board, s) => board[s].filter(m => m.active).map(m => monChip(m.name, m.species, s)).join(' ');

function howReached({tiles}, n) {
  const {node} = tiles[n], parent = tiles[n - 1];
  if (!node.via) return `<h3>The start · leads</h3>${[0, 1].map(s => `<div class="side-head"><span class="side-title ${SIDE[s]}">${PLAYER[s]}</span>${leads(node.board, s)}</div>`).join('')}`;
  if (node.via.edit) return `<h3>✎ ${node.via.edit.map(esc).join(' · ')} · edited from ${esc(parent.name)}</h3>`;
  return `<h3>How we got here · turn ${node.turn}</h3>${[node.via.rowCombo, node.via.colCombo].map((combo, s) =>
    `<div class="side-title ${SIDE[s]}">${sideTitle(s)}</div>${combo.length ? wiredCombo(combo, s, parent.node.board)
      : `<p class="tag">had nothing to choose</p>`}`).join('')}`;
}

function popup(line, n, ending) {
  const t = line.tiles[n], s = swingOf(line.tiles, n);
  return `<div class="pop-head"><b>${esc(t.name)}</b>${t.score == null ? '<span class="tag">not analysed yet</span>'
      : `<span class="tag">score for Player 1</span> ${val(t.score)}`}${s == null ? '' : `<span class="tag">${swingText(s)} this turn</span>`}</div>
    ${howReached(line, n)}${ending ? `<p>${ending} The game ends here.</p>` : ''}
    <div class="hint">${n === line.at ? 'you are here' : 'click to go there'} · Shift+← / Shift+→: the previous / next state</div>`;
}

export const hidePathPopup = () => $('#pathpop').classList.remove('on');

// view(): the line on screen. ending(node): who won, or '' while the game goes on. onGo(k): go to a state.
export function bindPath(root, {view, ending, onGo}) {
  const stop = e => e.target.closest('.stop');
  root.addEventListener('mouseover', e => {
    const el = stop(e);
    if (!el) return;
    const line = view(), n = +el.dataset.n, box = $('#pathpop');
    box.innerHTML = popup(line, n, ending(line.tiles[n].node));
    box.classList.add('on');
    drawWires(box);
    const r = el.getBoundingClientRect(), width = box.offsetWidth, height = box.offsetHeight;
    const below = r.bottom + 8 + height <= innerHeight || r.top - 8 - height < 0;
    box.style.left = `${clamp(r.left + r.width / 2 - width / 2, 8, Math.max(8, document.documentElement.clientWidth - width - 8)) + scrollX}px`;
    box.style.top = `${(below ? r.bottom + 8 : r.top - 8 - height) + scrollY}px`;
  });
  root.addEventListener('mouseout', e => { const el = stop(e); if (el && !el.contains(e.relatedTarget)) hidePathPopup(); });
  root.addEventListener('click', e => { const el = stop(e); if (el) onGo(view().tiles[+el.dataset.n].k); });
}
