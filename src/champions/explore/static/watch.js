// A game's turn screen, in three areas (the owner, 2026-12-30): the field at the top left (field.js, put in #board by the
// page), the turn entry under it, and the turn log down the right. The matrix takes the field's place, and more height, only
// when it is asked for; the entry is always there, so typing never stops. The keys run along the foot. It takes what new.js
// knows and only draws; watch.css styles it, under .w.
import {esc, sprite} from './chips.js';

const some = (n, what) => `${n} ${what}${n === 1 ? '' : 's'}`;
// a finished turn is one row: who was out, how much is in it, and its buttons. A click on its name opens its lines
const pastRow = p => `<div class="s-past ${p.open ? 'open' : ''}" data-rate="turn log: a past turn"><div class="s-ph"><button class="s-tn" data-act="turnopen" data-i="${p.i}" title="${p.open ? 'Close' : 'Show'} its lines"><i>${p.open ? '▾' : '▸'}</i>Turn ${p.turn}</button><span class="s-sps">${p.sprites.map(sprite).join('')}</span><span class="s-k">${
  p.turn ? some(p.count, 'line') : 'leads'}</span>${p.count ? `<button class="s-b" data-act="playturn" data-i="${p.i}" title="Play the whole turn again on the field">▶ Replay</button>` : ''}${
  p.mx != null ? `<button class="s-b ${p.mxOn ? 'on' : ''}" data-act="turnmx" data-i="${p.mx}" title="What MCTS thought in this position">▦ Matrix</button>` : ''}</div>${p.open ? `<div class="w-lines">${p.lines.join('')}</div>` : ''}</div>`;
const part = ([name, lines, on]) => `<div class="s-part ${on ? 'now' : ''}" data-rate="turn log: ${esc(name.toLowerCase())}"><h4>${name}</h4>${lines.length ? lines.join('') : '<p class="s-none">–</p>'}</div>`;
function turnLog(v) {
  const c = v.cur;
  return `<aside class="w-log s-log" data-rate="turn log"><h3>Turn log</h3>${v.past.map(pastRow).join('')}${c ? `<div class="w-cur"><div class="s-ph"><b>Turn ${c.turn}</b><span class="s-k">open · ${some(c.count, 'line')}</span>${
    c.count && v.canPlay ? '<button class="s-b" data-act="playopen" title="Play this turn so far again on the field">▶ Replay</button>' : ''}</div>${c.parts.map(part).join('')}</div>` : ''}</aside>`;
}
export function watchScreen(v) {
  return `<div class="w s gm ${v.mx ? 'open' : ''} ${v.log ? '' : 'nolog'}"><div class="s-board"><div id="board"></div></div>
    ${v.mx ? `<aside class="s-panel" data-rate="matrix panel">${v.mxHtml}</aside>` : ''}
    <section class="w-entry" data-rate="logger"><div id="choose" class="w-choose"></div></section>
    ${v.log ? turnLog(v) : ''}
    ${v.foot}</div>`;
}
