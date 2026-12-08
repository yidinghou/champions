// Picking by name (spec 025): typing narrows the buttons in the choose window, and Enter takes the outlined one. The
// letters that tell a button apart are drawn as a key cap, so what to type shows before I type.
import {esc} from './chips.js';

let typed = '', cursor = 0, offered = '';
const buttons = () => [...document.querySelectorAll('#choose .opt:not(:disabled)')].filter(b => b.querySelector('b, .mvn'));
const label = b => { const el = b.querySelector('b, .mvn'); el.dataset.name ??= el.textContent; return el; };
const letters = name => name.replace(/^Mega /, '').toLowerCase().replace(/[^a-z]/g, '');
const keyOf = b => letters(label(b).dataset.name);
const matching = () => buttons().filter(b => keyOf(b).startsWith(typed));

// how many letters tell this name apart from every other name on offer
function needed(name, all) {
  let n = 1;
  while (n < name.length && all.some(o => o !== name && o.startsWith(name.slice(0, n)))) n++;
  return n;
}
// the name with its first `count` letters wrapped, past any "Mega " and counting letters only
function wrapped(name, count, cls) {
  const head = name.startsWith('Mega ') ? 'Mega ' : '';
  const from = name.slice(head.length).search(/[a-z]/i) + head.length;
  let end = from;
  for (let seen = 0; end < name.length && seen < count; end++) if (/[a-z]/i.test(name[end])) seen++;
  return `${esc(name.slice(0, from))}<span class="${cls}">${esc(name.slice(from, end))}</span>${esc(name.slice(end))}`;
}
// Draw the hints; what I've typed stays while the same names are on offer.
export function paintPicks() {
  const all = buttons().map(keyOf), now = all.join();
  if (now !== offered) { offered = now; typed = ''; cursor = 0; }
  const hits = typed ? matching() : [];
  for (const b of buttons()) {
    const el = label(b), on = hits.includes(b);
    el.innerHTML = on ? wrapped(el.dataset.name, typed.length, 'tk typed') : wrapped(el.dataset.name, needed(keyOf(b), all), 'tk');
    b.classList.toggle('nomatch', !!typed && !on);
    b.classList.toggle('cursor', on && b === hits[cursor]);
  }
}
const clear = () => { typed = ''; cursor = 0; };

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
