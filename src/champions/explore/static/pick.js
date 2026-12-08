// Picking by name (spec 025): a search box at the top left of the window shows what I've typed, which narrows them; Enter takes the outlined
// one. Nothing is marked until I type.
import {esc} from './chips.js';

let typed = '', cursor = 0, offered = '';
const buttons = () => [...document.querySelectorAll('#choose .opt:not(:disabled)')].filter(b => b.querySelector('b, .mvn'));
const label = b => { const el = b.querySelector('b, .mvn'); el.dataset.name ??= el.textContent; return el; };
const letters = name => name.replace(/^Mega /, '').toLowerCase().replace(/[^a-z]/g, '');
const keyOf = b => letters(label(b).dataset.name);
const matching = () => buttons().filter(b => keyOf(b).startsWith(typed));

// the name with the letters I've typed marked, past any "Mega " and counting letters only
function marked(name, count) {
  const head = name.startsWith('Mega ') ? 'Mega ' : '';
  const from = name.slice(head.length).search(/[a-z]/i) + head.length;
  let end = from;
  for (let seen = 0; end < name.length && seen < count; end++) if (/[a-z]/i.test(name[end])) seen++;
  return `${esc(name.slice(0, from))}<mark>${esc(name.slice(from, end))}</mark>${esc(name.slice(end))}`;
}
// what Enter would take, with whose it is
function named(b) {
  const owner = b.querySelector('.sub2.myname, .sub2.foename');
  return `<b>${esc(label(b).dataset.name)}</b>${owner ? ` · ${esc(owner.textContent)}` : ''}`;
}
function paintBar(hits) {
  const box = document.querySelector('#choose');
  if (!box) return;
  box.querySelectorAll('.typebar').forEach(e => e.remove());
  box.classList.toggle('typing', !!typed);
  const list = buttons();
  if (!list.length) return;
  const expected = box.querySelector('.opt[data-enter]');
  const enter = typed ? `Enter picks ${named(hits[cursor])}` : expected ? `Enter picks ${named(expected)} (expected)` : '';
  const title = box.querySelector('h3'), html = `<div class="typebar"><span class="search"><span class="typed">${esc(typed)}<i></i></span>${
    typed ? '' : '<span class="ph">Type search</span>'}</span>${enter ? `<span class="enter">${enter}</span>` : ''}</div>`;
  if (title) title.insertAdjacentHTML('afterend', html); else box.insertAdjacentHTML('afterbegin', html);     // top left, always
}
// Draw the bar and the marks; what I've typed stays while the same names are on offer.
export function paintPicks() {
  const now = buttons().map(keyOf).join();
  if (now !== offered) { offered = now; typed = ''; cursor = 0; }
  const hits = typed ? matching() : [];
  for (const b of buttons()) {
    const el = label(b), on = hits.includes(b);
    el.innerHTML = on ? marked(el.dataset.name, typed.length) : esc(el.dataset.name);
    b.classList.toggle('nomatch', !!typed && !on);
    b.classList.toggle('cursor', on && b === hits[cursor]);
  }
  paintBar(hits);
}
const clear = () => { typed = ''; cursor = 0; };
// True when there was something typed to drop.
export function clearTyped() {
  if (!typed) return false;
  clear(); paintPicks();
  return true;
}

// True when the key was part of picking by name.
export function pickKey(e) {
  if (e.metaKey || e.ctrlKey || e.altKey || !buttons().length) return false;
  if (/^[a-z]$/i.test(e.key)) {
    typed += e.key.toLowerCase(); cursor = 0;
    if (!matching().length) typed = typed.slice(0, -1);          // a letter that matches nothing is dropped
  } else if (!typed) return false;
  else if (e.key === 'Enter') { const b = matching()[cursor]; clear(); b.click(); return true; }
  else if (e.key === 'Backspace') { typed = typed.slice(0, -1); cursor = 0; }
  else if (e.key === 'Escape') clear();
  else if (e.key === ' ') return true;                           // "wave crash" types as it reads
  else {
    const step = {Tab: e.shiftKey ? -1 : 1, ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[e.key];
    if (!step) return false;
    const n = matching().length;
    cursor = (cursor + step + n) % n;
  }
  paintPicks();
  return true;
}
