// A game's turn screen, in three areas (the owner, 2026-12-30): the field at the top left (field.js, put in #board by the
// page), the turn entry under it, and the turn log down the right. The matrix covers the whole screen when it is asked for
// (046); a letter typed there closes it and starts my line. The keys run along the foot. It takes what new.js
// knows and only draws; watch.css styles it, under .w.
import {esc, sprite} from './chips.js';

const some = (n, what) => `${n} ${what}${n === 1 ? '' : 's'}`;
// turns are banded darker and lighter in turn, by number, so one keeps its shade when it closes (056)
export const band = turn => (turn % 2 ? 'odd' : 'even');
// a finished turn is one row: who was out, how much is in it, and its buttons. A click on its name opens its lines
const pastRow = p => `<div class="s-past ${band(p.turn)} ${p.open ? 'open' : ''}" data-rate="turn log: a past turn"><div class="s-ph"><button class="s-tn" data-act="turnopen" data-i="${p.i}" title="${p.open ? 'Close' : 'Show'} its ${some(p.count, 'line')}"><i>${p.open ? '▾' : '▸'}</i>Turn ${p.turn}</button><span class="s-sps">${p.sprites.map(sprite).join('')}</span><span class="s-k">${p.turn ? '' : 'leads'}</span>${p.count ? `<button class="s-b" data-act="playturn" data-i="${p.i}" title="Play the whole turn again on the field" aria-label="Replay">▶<span class="s-word"> Replay</span></button>` : ''}${
  p.mx != null ? `<button class="s-b ${p.mxOn ? 'on' : ''}" data-act="turnmx" data-i="${p.mx}" title="What MCTS thought in this position" aria-label="Matrix">▦<span class="s-word"> Matrix</span></button>` : ''}${
  p.back ? `<button class="s-b" data-act="goback" data-turn="${p.turn}" title="Go back and play on from turn ${p.turn}. The turns after it are set aside, and you can return to them">↶ Back</button>` : ''}${
  p.roll ? `<button class="s-b" data-act="reroll" data-turn="${p.turn}" title="Play the turn again with new dice: hits, misses and damage. ${p.roll.one ? 'MCTS has one choice worth playing here, so it stays' : 'MCTS draws its choice from its mix again'}. Yours stays">⚄ Reroll</button>` : ''}</div>${p.roll ? p.roll.html : ''}${p.open ? `<div class="w-lines">${p.lines.join('')}</div>` : ''}</div>`;
// a turn's three parts, always all three: Pre-move (switches, Megas and what they set off), Moves, Post-move (burn, recovery, send-ins)
export const PARTS = ['Pre-move', 'Moves', 'Post-move'];
export const part = (name, lines, on, none = '–') => `<div class="s-part ${on ? 'now' : ''}" data-rate="turn log: ${esc(name.toLowerCase())}"><h4>${name}${
  lines.some(l => l && !/^<div class="step[^>]* hidden>/.test(l)) ? '' : ` <span class="s-none">${none}</span>`}</h4>${lines.join('')}</div>`;
// a line I left by going back (050): where it parts from this one, how far it got, and the way back to it
const asideRow = (l, k) => `<div class="s-past s-aside" data-rate="turn log: a line set aside"><div class="s-ph"><span>Set aside: turn${l.last > l.from ? `s ${l.from}–${l.last}` : ` ${l.last}`}${l.over ? ` · ${l.winner === 0 ? 'I won' : l.winner === 1 ? 'MCTS won' : 'nobody won'}` : ''}</span><button class="s-b" data-act="takeline" data-k="${k}" title="Return to it; the line you are on is set aside instead">↷ Return</button></div></div>`;
function turnLog(v) {
  const c = v.cur;
  return `<aside class="w-log s-log" data-rate="turn log"><h3>Turn log</h3>${(v.aside || []).map(asideRow).join('')}${v.past.map(pastRow).join('')}${c ? `<div class="w-cur ${band(c.turn)}"><div class="s-ph"><b>Turn ${c.turn}</b><span class="s-k">open · ${some(c.count, 'line')}</span>${
    c.count && v.canPlay ? '<button class="s-b" data-act="playopen" title="Play this turn so far again on the field">▶ Replay</button>' : ''}</div>${c.parts.map(p => part(...p)).join('')}</div>` : ''}</aside>`;
}
export function watchScreen(v) {
  return `<div class="w s gm ${v.mx ? 'open' : ''} ${v.log ? '' : 'nolog'}"><div class="s-board"><div id="board"></div></div>
    ${v.mx ? `<aside class="s-panel" role="dialog" aria-modal="true" aria-label="What MCTS thinks" data-rate="matrix panel">${v.mxHtml}</aside>` : ''}
    <section class="w-entry" data-rate="logger"><div id="choose" class="w-choose"></div></section>
    ${v.log ? turnLog(v) : ''}
    ${v.foot}</div>`;
}
