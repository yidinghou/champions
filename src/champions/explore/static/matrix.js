// The Matrix card: the grid of pairings, its folding and sizing, the hover popup and the pinned options.
// It owns which folds are open. The page tells it what is on screen through bindMatrix().
import {$, SIDE, PLAYER, NEG, POS, esc, pct, num, val, clamp, evColor, favours, sideTitle, spriteSrc, tyIcon, typeColor,
        comboText, wiredCombo, drawWires} from './chips.js';

const CUT = .05, WEIGHT = .5, ROWS = 320;
const open = new Set();                     // 'r' / 'c' = Player 1's / 2's folded options are shown
const SHORT = {'both foes': 'both', 'everyone else': 'all'};

function vsBar(o, side) {                   // the option's expected score against the other side's mix, in Player 1's view
  const v = side === 0 ? o.score : -o.score;
  const w = Math.min(1, Math.abs(v)) * 50;
  return `<div class="ev-bar"><i style="left:${v < 0 ? 50 - w : 50}%;width:${w}%;background:${evColor(v < 0 ? -1 : 1)}"></i></div>
    <div class="ev-txt">against ${PLAYER[1 - side]}'s mix: <b>${num(v)}</b> &middot; ${favours(v)}</div>`;
}
// A compact label. A target with a sprite is just its sprite, ringed in its own side's colour. Each slot is two
// unbreakable groups (user + move, then target) so a narrow column can wrap it after the move.
const ring = (sp, s) => `<img class="sd ${SIDE[s]}" src="${spriteSrc(sp)}" alt="">`;
const miniCombo = (combo, side) => combo.map(c => `<div class="mini-slot">${c.switch
  ? `<span class="g">${ring(c.species, side)}<span class="to">&#8644;</span>${ring(c.to, side)}</span>`
  : `<span class="g">${ring(c.species, side)}<span class="ico" style="--ty:${typeColor(c.type)}">${tyIcon(c.type)}</span>${esc(c.move)}</span>${c.target
    ? `<span class="g">${c.target_species ? ring(c.target_species, c.target_side)
      : `<span class="to">&rarr; ${esc(SHORT[c.target] || c.target)}</span>`}</span>` : ''}`}</div>`).join('');

function matrixHead(T) {
  return `<div class="scale-row"><span title="the position's expected score: +1 = Player 1 wins, &minus;1 = Player 2 wins"><b style="color:var(--me);font-size:12px">${
      PLAYER[0]}</b> ${val(T.value)}</span>
    <span>${T.iterations.toLocaleString()} iterations</span>
    <span class="legend" title="&minus;1 = Player 2 won every simulated game, +1 = Player 1 won every one"><span>&minus;1</span>
      <span class="grad" style="width:120px;background:linear-gradient(90deg, ${NEG}, var(--panel), ${POS})"></span><span>+1</span></span>
    <span><span class="hatch"></span> untried</span></div>`;
}
// Options under CUT of their side's mix fold away, except the top 2 and the played one.
function pickIdx(ps, played, k) {
  const all = ps.map((_, i) => i), main = all.filter(i => ps[i] >= CUT || i < 2 || i === played);
  return {shown: open.has(k) ? all : main, hid: all.filter(i => !main.includes(i))};
}
const optHtml = (o, side, teams) => `<div class="opt ${SIDE[side]}"><div class="optrow">${wiredCombo(o.combo, side, teams)}<span class="pct">${
  pct(o.p)}</span></div>${vsBar(o, side)}</div>`;
function pinnedHtml(T, pin, teams) {
  const one = s => {
    const k = pin[s], o = k == null ? null : s ? T.table.cols[k] : T.options[k];
    return `<div><div class="side-title ${SIDE[s]}">${sideTitle(s)}${o ? ' <span class="tag">&middot; pinned</span>' : ''}</div>${o ? optHtml(o, s, teams)
      : `<div class="empty">Click one of ${PLAYER[s]}'s ${s ? 'column' : 'row'} headers to see that option here.</div>`}</div>`;
  };
  const [i, j] = pin, n = i != null && j != null ? T.table.tries[i][j] : -1;
  const both = n < 0 ? '' : n ? `These two together: <b>${num(T.table.cells[i][j])}</b> &middot; average of ${n} simulated game${n > 1 ? 's' : ''}`
    : 'These two together: MCTS never tried this pair';
  return `<div class="pinned"><div class="picks">${one(0)}${one(1)}</div>${both ? `<div class="together">${both}</div>` : ''}</div>`;
}

// T: an analyze reply. played: [row, col] of the outlined pair, or null. clickable: cells open the preview.
// pin: [row, col] of the options drawn in full under the grid (either may be null). teams: the board they were chosen on.
export function matrixCard(T, {played, clickable, pin, teams}) {
  const R = pickIdx(T.options.map(o => o.p), played ? played[0] : -1, 'r');
  const C = pickIdx(T.table.cols.map(c => c.p), played ? played[1] : -1, 'c');
  const rp = R.shown.map(i => T.options[i].p), cp = C.shown.map(j => T.table.cols[j].p);
  const m = R.shown.length, n = C.shown.length, xr = R.hid.length > 0, xc = C.hid.length > 0;
  const head = (cls, place, o, side, k) => `<div class="${cls} ${o.p < .02 ? 'dim' : ''} ${pin[side] === k ? 'pin' : ''}" style="${place}"
    data-side="${side}" data-opt="${k}"><div>${miniCombo(o.combo, side)}</div><span class="p">${pct(o.p)}</span></div>`;
  const cells = R.shown.map((i, a) => C.shown.map((j, b) => {
    const v = T.table.cells[i][j], tries = T.table.tries[i][j];
    const tip = esc(`${comboText(T.options[i].combo)}  vs  ${comboText(T.table.cols[j].combo)}\n` +
      (tries ? `${num(v)}: average of ${tries} simulated game${tries > 1 ? 's' : ''} starting with this pair` : 'MCTS never tried this pair'));
    const cls = [played && played[0] === i && played[1] === j ? 'played' : '', clickable ? 'click' : '',
                 !tries ? 'untried' : Math.abs(v) > .55 ? 'strong' : ''].join(' ');
    return `<div class="hy-cell ${cls}" data-r="${i}" data-c="${j}" title="${tip}" style="grid-row:${a + 3};grid-column:${b + 2}${
      tries ? ';background:' + evColor(v) : ''}">${tries ? num(v) : 'untried'}</div>`;
  }).join('')).join('');
  // a line in every gap, out through both header areas but not into the fold arrows' tracks
  const lines = [...C.shown.map((_, b) => `<i class="hy-vl" style="grid-row:2 / ${m + 3};grid-column:${b + 2}"></i>`),
    `<i class="hy-vl end" style="grid-row:2 / ${m + 3};grid-column:${n + 1}"></i>`,
    ...R.shown.map((_, a) => `<i class="hy-hl" style="grid-column:1 / ${n + 2};grid-row:${a + 3}"></i>`),
    `<i class="hy-hl end" style="grid-column:1 / ${n + 2};grid-row:${m + 2}"></i>`].join('');
  const more = (k, hid, pOf, who, place) => {
    const isOpen = open.has(k), share = pct(hid.reduce((s, i) => s + pOf(i), 0)), arr = k === 'c' ? ['&rarr;', '&larr;'] : ['&darr;', '&uarr;'];
    return `<button class="hy-more ${k}" data-fold="${k}" style="${place}" title="${isOpen ? `Hide ${who}'s options under ${CUT * 100}%`
      : `Show ${hid.length} more ${who} option${hid.length > 1 ? 's' : ''} (${share} of the mix)`}"><span class="arr">${arr[+isOpen]}</span><span>view${
      k === 'c' ? '<br>' : ' '}${isOpen ? 'less' : 'more'}</span></button>`;
  };
  const arrows = (xc ? more('c', C.hid, j => T.table.cols[j].p, 'Player 2', `grid-row:2;grid-column:${n + 2}`) : '') +
    (xr ? more('r', R.hid, i => T.options[i].p, 'Player 1', `grid-row:${m + 3};grid-column:1`) : '');
  const how = `Each cell: the average result of MCTS's simulated games starting with that pair. Outlined: the pair you went with. ` +
    `Hover a row or column header to see its option, click it to pin it below.${clickable ? ' Click a cell to watch it play out.' : ''}`;
  return `<div class="card"><h2 title="${how}">Matrix</h2>${matrixHead(T)}
    <div class="hy-wrap"><div class="hybrid" data-rp="${rp.join(',')}" data-cp="${cp.join(',')}" data-xr="${+xr}" data-xc="${+xc}"
      style="${hyTemplate(rp, cp.map(() => 'max-content').join(' '), xr, xc)}">${lines}
      <div class="hy-title foe" style="grid-row:1;grid-column:2 / -1">${sideTitle(1)} <span class="tag">&middot; % = its mix</span></div>
      <div class="hy-title me" style="grid-row:1 / 3;grid-column:1">${sideTitle(0)}<br><span class="tag">% = its mix</span></div>
      ${C.shown.map((j, b) => head('hy-ch', `grid-row:2;grid-column:${b + 2}`, T.table.cols[j], 1, j)).join('')}
      ${R.shown.map((i, a) => head('hy-rh', `grid-row:${a + 3};grid-column:1`, T.options[i], 0, i)).join('')}${cells}${arrows}</div></div>
    ${pinnedHtml(T, pin, teams)}</div>`;
}

export function hidePopup() {
  $('#optpop').classList.remove('on');
  document.querySelectorAll('.hybrid.focusing').forEach(g => g.classList.remove('focusing'));
}
// a hovered header: its option in full beside it (right of a row, below a column), and only its row / column lit
function showPopup(header, {analysis: T, pin, teams}) {
  const s = +header.dataset.side, k = +header.dataset.opt, o = s ? T.table.cols[k] : T.options[k], pop = $('#optpop');
  pop.innerHTML = `<div class="side-title ${SIDE[s]}">${sideTitle(s)}</div>${optHtml(o, s, teams)}
    <div class="hint">${pin[s] === k ? 'pinned below &middot; click to unpin' : 'click to pin it below the grid'}</div>`;
  pop.classList.add('on');
  const r = header.getBoundingClientRect(), W = pop.offsetWidth, H = pop.offsetHeight;
  const x = s === 0 ? r.right + 10 : r.left + r.width / 2 - W / 2, y = s === 0 ? r.top + r.height / 2 - H / 2 : r.bottom + 10;
  pop.style.left = clamp(x, 8, innerWidth - W - 8) + scrollX + 'px';
  pop.style.top = clamp(y, 8, innerHeight - H - 8) + scrollY + 'px';
  drawWires(pop);
  const grid = header.closest('.hybrid');
  grid.classList.add('focusing');
  grid.querySelectorAll('.hy-cell').forEach(c => c.classList.toggle('lit', +c.dataset[s ? 'c' : 'r'] === k));
}

// root: where the Matrix is drawn. view(): {analysis, pin, teams} on screen now. onPin(side, option), onCell(row, col),
// rerender(): draw the page again (a fold opened or closed).
export function bindMatrix(root, {view, onPin, onCell, rerender}) {
  const header = e => e.target.closest('[data-opt]');
  root.addEventListener('mouseover', e => { const h = header(e); if (h && !h.contains(e.relatedTarget)) showPopup(h, view()); });
  root.addEventListener('mouseout', e => { const h = header(e); if (h && !h.contains(e.relatedTarget)) hidePopup(); });
  root.addEventListener('click', e => {
    const h = header(e), cell = e.target.closest('.hy-cell.click'), fold = e.target.closest('[data-fold]');
    if (h) { hidePopup(); onPin(+h.dataset.side, +h.dataset.opt); }
    else if (cell) onCell(+cell.dataset.r, +cell.dataset.c);
    else if (fold) { const k = fold.dataset.fold; if (!open.delete(k)) open.add(k); rerender(); }
  });
}

// Rows: max(label, WEIGHT x share x ROWS). Columns share the card's width left after Player 1's options: each gets
// max(label, k x share), with k as close to WEIGHT x that width as fits. If the labels alone are too wide, .narrow wraps
// Player 2's labels after the move name and the columns split the width (.hy-wrap scrolls only if even that can't fit).
// minmax() drops a max below its min, which is what makes "max(label, ...)" work. xr / xc: the fold arrows' tracks.
const fit = px => `minmax(max-content, ${Math.round(px)}px)`;
const hyTemplate = (rp, cols, xr, xc) => `grid-template-columns:max-content ${cols}${xc ? ' max-content' : ''};` +
  `grid-template-rows:auto max-content ${rp.map(p => fit(WEIGHT * p * ROWS)).join(' ')}${xr ? ' max-content' : ''}`;
export function sizeGrids() {
  document.querySelectorAll('.hybrid').forEach(g => {
    const rp = g.dataset.rp.split(',').map(Number), cp = g.dataset.cp.split(',').map(Number);
    const xr = g.dataset.xr === '1', xc = g.dataset.xc === '1', set = cols => { g.style.cssText = hyTemplate(rp, cols.join(' '), xr, xc); };
    g.classList.remove('narrow');
    set(cp.map(() => 'max-content'));                                                // labels only, to measure them
    const tracks = getComputedStyle(g).gridTemplateColumns.split(' ').map(parseFloat);
    const first = tracks[0], label = tracks.slice(1, 1 + cp.length), arrow = xc ? tracks[1 + cp.length] + 7 : 0;
    const room = g.parentElement.clientWidth - 5 - first - 7 * cp.length - arrow;    // 5: .hy-wrap's right padding
    const need = k => cp.reduce((s, p, j) => s + Math.max(label[j], k * p), 0);
    if (need(0) > room) { g.classList.add('narrow'); set(cp.map(() => 'minmax(min-content, max-content)')); return; }
    let lo = 0, hi = WEIGHT * room;
    if (need(hi) > room) { for (let i = 0; i < 24; i++) { const k = (lo + hi) / 2; if (need(k) > room) hi = k; else lo = k; } hi = lo; }
    set(cp.map(p => fit(hi * p)));
  });
}
