// The matrix's small replayer (049): a cell, played on. The server plays the turn with that pair and then MCTS for both sides, several
// times; this shows one of those games a turn at a time, on a board of its own. It sits in <body>, so the page can redraw under it.
import {esc, num} from './chips.js';
import {Field, usedIn} from './field.js';
import {Player} from './player.js';
import {prepTurn, rest} from './pose.js';
import {stepRow, unseen} from './steplist.js';

let L = null, asked = 0;            // L: what is open: {cell, title, still, pics, data, game, turn, error}
const field = new Field(), player = new Player(field), box = document.createElement('div');
box.className = 'on-back';
export const isOpen = () => !!L;
export const busy = () => !!L && player.playing;
const game = () => L.data.games[L.game], turn = () => game().turns[L.turn];
const result = g => (g.winner === 0 ? 'won' : g.winner === 1 ? 'lost' : g.over ? 'drawn' : 'open');
const WORD = {won: 'I win', lost: 'MCTS wins', drawn: 'A draw', open: 'Still going'};
const times = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;

// cell: {row, col: each side's option as the matrix holds it, score, tries, view}. ask(body): the server's reply
export async function open({cell, title, still, pics, ask}) {
  close();
  const mine = ++asked;
  L = {cell, title, still, pics, data: null, game: 0, turn: 0, error: ''};
  document.body.append(box); draw();
  let data = null, error = '';
  try { data = await ask({row: cell.row.choices, col: cell.col.choices, view: cell.view}); } catch (e) { error = e.message; }
  if (mine !== asked || !L) return;                 // closed, or another cell since
  Object.assign(L, {data, error, game: data ? data.first : 0});
  draw(); show(0);
}
export function close() { asked++; player.stop(); L = null; box.remove(); }

// a turn from its start; the next follows by itself, and the last stays as it ends
function show(i, on = true) {
  if (!L || !L.data) return;
  L.turn = Math.max(0, Math.min(game().turns.length - 1, i));
  player.stop(); paint(); field.fx.reset();
  if (L.still || !on) return atEnd();
  const t = turn();
  player.play({turn: t, v: beside(), hold: 900, rows: () => box.querySelectorAll('.on-steps .step'), done: () => (L.turn + 1 < game().turns.length ? show(L.turn + 1) : atEnd())});
}
function atEnd() { const t = turn(), end = t.steps.at(-1); field.draw(beside(), rest(t.board, end ? end.arena : t.arena_before)); paint(); }
function beside() {
  const back = board => board.map(team => team.filter(m => m.slot == null).map(m => ({species: m.species, down: m.hp <= 0, label: m.name})));
  return {marks: {}, gold: null, back, unseen: 0, used: usedIn(game().turns.slice(0, L.turn).flatMap(t => t.steps))};
}
export function act({do: what, i}) {
  if (!L) return;
  if (what === 'close') return close();
  if (!L.data) return;
  if (what === 'turn') show(+i);
  if (what === 'by') show(L.turn + +i);
  if (what === 'again') show(L.turn);
  if (what === 'end') show(L.turn, false);
  if (what === 'game') pick(+i);
}
function pick(k) { const n = L.data.games.length; L.game = (k + n) % n; L.turn = 0; show(0); }
export function key(e) {                            // everything typed while it is open is for it
  const k = e.key, go = {Escape: {do: 'close'}, ArrowRight: {do: 'by', i: 1}, ArrowLeft: {do: 'by', i: -1}, ' ': {do: player.playing ? 'end' : 'again'}}[k];
  if (go) return act(go);
  if (L.data && (k === ']' || k === '[')) pick(L.game + (k === ']' ? 1 : -1));
}
export function resized() { if (L && L.data) { field.fx.reset(); if (player.playing) player.draw(); else atEnd(); } }

const button = (act, body, {on = false, off = false, cls = '', title = ''} = {}) => `<button data-act="playon" ${Object.entries(act).map(([k, v]) => `data-${k}="${v}"`).join(' ')} class="${cls} ${on ? 'on' : ''}" ${on ? 'aria-current="true"' : ''} ${off ? 'disabled' : ''} title="${esc(title)}">${body}</button>`;
function draw() {
  const {cell, pics, title} = L;
  box.innerHTML = `<section class="onbox" role="dialog" aria-modal="true" aria-label="What tends to follow">
    <header><h2>${esc(title)}</h2><span class="on-pair me">${pics(cell.row)}</span><em>against</em><span class="on-pair foe">${pics(cell.col)}</span>${button({do: 'close'}, '✕ Close', {cls: 'btn sm', title: 'Back to the matrix (Esc)'})}</header>
    <div class="on-sum"></div>
    <div class="on-main"><div class="w s gm on-board"></div><aside class="w-log on-log"></aside></div>
    <div class="on-turns"></div>
    <p class="mxkeys">${[['← →', 'turn before, after'], ['Space', 'to its end, or again'], ['[ ]', 'another game'], ['Esc', 'back to the matrix']].map(([k, what]) => `<span><kbd>${k}</kbd>${what}</span>`).join('')}</p></section>`;
  box.querySelector('.on-board').append(field.el);
  field.el.style.visibility = L.data ? '' : 'hidden';
  paint();
}
// a watched game (077): those not seen yet are only what MCTS plays in their place
const guessed = d => [['My', d.guesses[0]], ['Their', d.guesses[1]]].filter(([, names]) => names.length).map(([who, names]) => ` <span class="on-guess">${who} ${names.map(esc).join(' and ')} ${names.length > 1 ? 'are guesses' : 'is a guess'}: not seen yet.</span>`).join('') + (d.drawn ? ' <span class="on-guess">Each game draws their sets from the guess.</span>' : '');
function paint() {
  const {cell, data, error} = L, $ = s => box.querySelector(s);
  const guess = cell.score == null ? 'MCTS never tried this pair' : `The matrix says <b>${num(cell.score)}</b> after ${times(cell.tries, 'try').replace('trys', 'tries')}`;
  if (!data) { $('.on-sum').innerHTML = `<p>${guess}.</p><p>${error ? `<b class="bad">${esc(error)}</b>` : 'MCTS is playing it on for both sides…'}</p>`; return; }
  const rest = data.games.length - data.won - data.lost, g = game(), t = turn();
  $('.on-sum').innerHTML = `<p>Played on ${data.games.length} times by MCTS for both sides: <b class="good">I win ${data.won}</b>, <b class="bad">it wins ${data.lost}</b>${rest ? `, ${rest} neither` : ''}. ${guess}.${guessed(data)}</p>
    <div class="on-games"><span>Game</span>${data.games.map((x, k) => button({do: 'game', i: k}, k + 1, {cls: result(x), on: k === L.game, title: `${WORD[result(x)]} after ${times(x.turns.length, 'turn')}${k === data.first ? ' · the most typical' : ''}`})).join('')}<span>${WORD[result(g)]} after ${times(g.turns.length, 'turn')}${L.game === data.first ? ' · the most typical' : ''}</span></div>`;
  $('.on-turns').innerHTML = `${g.turns.map((x, i) => button({do: 'turn', i}, g.turns.length > 9 ? x.turn : `Turn ${x.turn}`, {on: i === L.turn, title: `Turn ${x.turn}`})).join('')}<span class="on-end ${result(g)}">${WORD[result(g)]}</span>${button({do: 'again'}, '↻ Play again', {cls: 'again'})}`;
  const T = prepTurn(t), rows = T.steps.map((st, n) => stepRow(T, st, n));
  $('.on-log').innerHTML = `<h3>Turn ${t.turn}${t.value == null ? '' : ` <i title="MCTS's score for me before this turn">MCTS reads ${num(t.value)}</i>`}</h3><div class="on-chose"><span class="on-pair me">${L.pics({view: t.mine})}</span><span class="on-pair foe">${L.pics({view: t.theirs})}</span></div><div class="on-steps">${rows.join('')}</div>${T.steps.every((_, n) => unseen(T.steps, n)) ? '<p>Nothing happened.</p>' : ''}`;
}
