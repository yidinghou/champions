// The prompt (spec 025, as a line in 040): one line per action, typed as it reads: "staraptor brave bird farigiraf 34".
// Each part narrows the tiles on offer; Tab (or Enter) completes it to the outlined one and confirms it, and the prompt
// then shows the full name. Under the prompt, each part says what it was read as ("bra = Brave Bird"). Backspace with
// nothing typed takes the last part back. The parts stay for the whole line and clear when the next line starts.
import {esc} from './chips.js';

const MAX = 8;                                                     // tiles shown while typing: they fit the screen
let typed = '', cursor = 0, offered = '', words = [], line = '';
const buttons = () => [...document.querySelectorAll('#choose .opt:not(:disabled)')].filter(b => b.querySelector('b, .mvn'));
const label = b => { const el = b.querySelector('b, .mvn'); el.dataset.name ??= el.textContent; return el; };
const letters = name => name.replace(/^Mega /, '').toLowerCase().replace(/[^a-z0-9]/g, '');
const keyOf = b => letters(label(b).dataset.name);
// a name matches what I typed letter by letter ("bravebi"), or word by word ("ge fl" = Gengar flinched)
const wordwise = (name, t) => { const ws = name.toLowerCase().split(/[\s·]+/).filter(Boolean), ts = t.trim().split(/\s+/);
  return ts.length > 1 && ts.length <= ws.length && ts.every((x, i) => ws[i].replace(/[^a-z0-9]/g, '').startsWith(x)); };
const initials = name => name.replace(/^Mega /, '').toLowerCase().split(/[\s-]+/).map(w => w[0] || '').join('');
const matching = () => { const t = letters(typed);                 // or by initials: "rs" = Rock Slide
  return buttons().filter(b => keyOf(b).startsWith(t) || wordwise(label(b).dataset.name, typed) || (t.length > 1 && initials(label(b).dataset.name).startsWith(t) && initials(label(b).dataset.name).length > 1)); };
// the panel's own prompt settings; a panel without them still gets a plain prompt
const RANK = {who: 0, menu: 1, target: 2, 'came in': 2, extra: 3};       // where each part of a line sits
const src = () => document.querySelector('#choose .entry') ? null : document.querySelector('#choose .ph-src') || (buttons().length ? {dataset: {line: offered, ph: 'type a name, or part of'}} : null);

// the name with the letters I've typed marked, past any "Mega " and counting letters only
function marked(name, count) {
  const head = name.startsWith('Mega ') ? 'Mega ' : '';
  const from = name.slice(head.length).search(/[a-z0-9]/i) + head.length;
  let end = from;
  for (let seen = 0; end < name.length && seen < count; end++) if (/[a-z0-9]/i.test(name[end])) seen++;
  return `${esc(name.slice(0, from))}<mark>${esc(name.slice(from, end))}</mark>${esc(name.slice(end))}`;
}
function paintBar(hits) {
  const box = document.querySelector('#choose');
  if (!box) return;
  if (box.querySelector('.entry')) return;                         // the whole-line box draws itself
  box.querySelectorAll('.typebar').forEach(e => e.remove());
  const s = src();
  if (!s) return;
  box.classList.toggle('typing', !!typed);
  const digits = s.dataset.typed || '';           // HP typed on a card: the card holds it, the prompt shows it
  // the box is exactly what I typed; what it's read as goes on the line above, in its gold blank
  const shown = [...words.map(w => (w.typed && w.typed !== 'click' ? w.typed : w.w)), typed + digits].filter(Boolean).join(' ');
  const pick = typed && hits[cursor] ? label(hits[cursor]).dataset.name : '';
  const blank = box.querySelector('.sentence .blank');
  if (blank) {
    blank.dataset.ask ??= blank.textContent;
    blank.textContent = pick ? `${pick} · Tab` : blank.dataset.ask;
    blank.classList.toggle('ghost', !!pick);
  }
  const none = typed.trim() && !hits.length ? `<span class="nomatchmsg">✕ nothing here starts “${esc(typed.trim())}” · Backspace</span>` : '';
  const html = `<div class="typebar"><div class="prompt"><span class="gt">&gt;</span><span class="typed">${esc(shown)}<i></i></span>${
    shown ? '' : `<span class="ph">${esc(s.dataset.ph || '')}</span>`}</div><div class="reads">${none}</div></div>`;
  const col = box.querySelector('.promptcol'), title = box.querySelector('h3');
  if (col) col.insertAdjacentHTML('afterbegin', html);
  else if (title) title.insertAdjacentHTML('afterend', html); else box.insertAdjacentHTML('afterbegin', html);
}
// Draw the prompt and the marks. What I've typed stays while the same names are on offer; the words, for the line.
export function paintPicks() {
  const s = src();
  if (s && s.dataset.line !== line) { line = s.dataset.line; words = []; }
  const at = RANK[document.querySelector('#choose .optcol')?.dataset.what];
  if (at != null) words = words.filter(w => (RANK[w.what] ?? 0) < at || (at === 3 && w.what === 'extra'));
  const now = buttons().map(keyOf).join();
  if (now !== offered) { offered = now; typed = ''; cursor = 0; }
  const hits = typed ? matching() : [];
  const shownHits = hits.slice(Math.max(0, Math.min(cursor - MAX + 1, hits.length - MAX)), Math.max(MAX, cursor + 1));
  for (const b of buttons()) {
    const el = label(b), on = hits.includes(b);
    el.innerHTML = on ? marked(el.dataset.name, letters(typed).length) : esc(el.dataset.name);
    b.classList.toggle('nomatch', !!typed && !on);
    b.classList.toggle('cursor', on && b === hits[cursor]);
    b.style.display = typed && !shownHits.includes(b) ? 'none' : '';      // only the matches, eight at most
  }
  const more = typed ? hits.length - shownHits.length : 0;
  document.querySelectorAll('#choose .moretiles').forEach(e => e.remove());
  if (more > 0) document.querySelector('#choose .optcol')?.insertAdjacentHTML('beforeend', `<p class="moretiles">+${more} more · type on to narrow</p>`);
  paintBar(hits);
}
const clear = () => { typed = ''; cursor = 0; };
// 035 "la dr ki 50": a word that starts no name commits the top pick of the one before it. The keys typed while the
// next blank draws are held, then played into it once it's up (its tiles have changed and it's asking something).
let queue = null;
function hold(key, before) {
  const from = Date.now();
  queue = [key];
  const poll = () => {
    const box = document.querySelector('#choose .optcol[data-what]'), ready = box && box.dataset.what && buttons().map(keyOf).join() !== before;
    if (!ready && Date.now() - from < 2500) { setTimeout(poll, 50); return; }
    const keys = queue; queue = null;
    for (const k of keys) window.dispatchEvent(new KeyboardEvent('keydown', {key: k}));
  };
  setTimeout(poll, 50);
}
// True when there was something typed to drop.
export function clearTyped() {
  if (!typed) return false;
  clear(); paintPicks();
  return true;
}
function take(b) {                                // the word is read as this button
  const what = b.closest('[data-what]')?.dataset.what || '';
  const sel = ['act', 'key', 'i', 'k', 'side', 'slot'].filter(k => b.dataset[k] != null).map(k => `[data-${k}="${CSS.escape(b.dataset[k])}"]`).join('');
  words.push({w: label(b).dataset.name.toLowerCase(), typed: typed.trim(), as: label(b).dataset.name, what, sel});
  clear(); b.click();
}

// True when the key was part of the prompt. Letters (and spaces, inside a name: "brave bird") narrow the tiles;
// Tab completes the part to the outlined one and confirms it, so it fills the line above; Enter does the same, and with
// nothing typed it is the panel's (the outlined tile, or log the line). Backspace on nothing takes the last part back.
export function pickKey(e) {
  if (e.metaKey || e.ctrlKey || e.altKey || !src()) return false;
  if (queue) { queue.push(e.key); return true; }                 // the next blank is drawing: hold the key for it
  const list = buttons();
  if (/^[a-z]$/i.test(e.key) && list.length) {
    const was = typed;
    typed += e.key.toLowerCase(); cursor = 0;
    if (!matching().length && was.endsWith(' ')) {                 // 035: "la dr ki": a word that starts no name commits the top pick
      typed = was; const b = matching()[0];
      if (b) { const before = buttons().map(keyOf).join(); take(b); hold(e.key.toLowerCase(), before); return true; }
    }
  } else if (/^[0-9-]$/.test(e.key) && typed.endsWith(' ') && list.length && matching().length) {
    const before = buttons().map(keyOf).join(); take(matching()[0]); hold(e.key, before); return true;                // "… ki 50": the HP after a name commits the name
  } else if (/^[0-9]$/.test(e.key) && typed && list.length) {
    typed += e.key; cursor = 0;                                    // kept even when it matches nothing: the box is what I typed
  } else if (e.key === ' ' && !typed && src().dataset.typed) { return false;     // the card's own: on to the next target
  } else if (e.key === ' ') {
    if (typed && !typed.endsWith(' ')) typed += ' ';            // a space inside a name; it confirms nothing
    paintPicks(); return true;
  } else if (e.key === 'Tab' && !e.shiftKey) {
    const b = typed ? matching()[cursor] : document.querySelector('#choose .opt[data-enter]:not(:disabled)');
    if (b) take(b);
    return true;                                                   // Tab never leaves the prompt
  } else if (e.key === 'Tab' && e.shiftKey) {
    const n = matching().length;
    if (typed && n) cursor = (cursor - 1 + n) % n;
  } else if (e.key === 'Backspace' && !typed) {
    if (src().dataset.typed) return false;                         // the card's own HP digits
    const last = words[words.length - 1], tile = last && last.what === 'extra' && document.querySelector(`#choose .opt${last.sel}`);
    if (tile) { words.pop(); tile.click(); return true; }            // an extra: pressed again, it's off
    const back = document.querySelector('#choose [data-back]');
    if (!back || back.disabled) return false;
    words.pop(); back.click();
    return true;
  } else if (e.key === 'Escape' && !typed) {                      // back a step: a line logged wrong opens again
    const back = document.querySelector('#choose [data-back]');
    if (!back || back.disabled) return false;
    words.pop(); back.click();
    return true;
  } else if (!typed) return false;
  else if (e.key === 'Enter') { const b = matching()[cursor]; if (b) take(b); return true; }
  else if (e.key === 'Backspace') { typed = e.shiftKey ? typed.slice(0, -1) : ''; cursor = 0; }      // the whole name, as in the entry box; Shift: one letter (052)
  else if (e.key === 'Escape') clear();                         // (Esc with nothing typed: see above)
  else {
    const step = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[e.key];
    if (!step) return false;
    const n = matching().length;
    cursor = (cursor + step + n) % n;
  }
  paintPicks();
  return true;
}
// a click on a button counts as a word too, so the reads under the prompt follow the line
document.addEventListener('click', e => {
  const b = e.target.closest('#choose .opt');
  if (!b || !e.isTrusted || !src() || b.disabled || !b.querySelector('b, .mvn')) return;
  words.push({w: label(b).dataset.name.toLowerCase(), typed: 'click', as: label(b).dataset.name, what: b.closest('[data-what]')?.dataset.what || ''});
}, true);
