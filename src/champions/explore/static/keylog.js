// The key and click log (040): every key pressed and every button clicked, sent to POST /api/keys, which appends them
// to runs/keys/<log>.jsonl. One log per game, its team screen included: a new id when a game is left (and on each page load). It changes nothing on the page.
const queue = [];
let log = newId(), where = () => ({});

function newId() {
  const d = new Date(), p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}-${p(d.getMinutes())}-${p(d.getSeconds())}-${Math.random().toString(36).slice(2, 6)}`;
}
// where(): {screen, sheet}, read when each event happens
export function startLog(context) { where = context; }
export function newGameLog() { for (const e of queue) delete e.open; flush(); log = newId(); }

let quiet = false;                                // a case playing itself: its keys aren't mine
export function hush(on) { quiet = on; }
function push(event) { if (quiet) return; const ev = {t: Date.now(), ...where(), ...event}; queue.push(ev); if (queue.length >= 200) flush(); return ev; }
function flush(beacon) {
  if (!queue.length) return;
  // one whose answer isn't in yet waits for it, unless the page is going (052)
  const open = beacon ? -1 : queue.findIndex(e => e.open), events = (open < 0 ? queue.splice(0) : queue.splice(0, open)).map(({open: _, ...e}) => e);
  if (!events.length) return;
  const body = JSON.stringify({log, events});
  if (beacon && navigator.sendBeacon) { navigator.sendBeacon('/api/keys', new Blob([body], {type: 'application/json'})); return; }
  fetch('/api/keys', {method: 'POST', headers: {'Content-Type': 'application/json'}, body, keepalive: true}).catch(() => {});
}

// 059: the page as it was just before each key or click: the turn, the blank being filled, the box, the menu (16
// tiles at most) and the lit tile. After an Enter, Tab or click: what the page said and the box as it ended up.
const q = s => document.querySelector(s);
const tiles = () => [...document.querySelectorAll('#choose .optcol .opt')].filter(b => b.offsetParent && !b.disabled);
const name = b => ((b.querySelector('b, .mvn') || b).textContent + (b.querySelector('.sub2') ? ` · ${b.querySelector('.sub2').textContent}` : '')).trim().replace(/\s+/g, ' ');
function page() {
  const lit = q('#choose .opt.cursor') || q('#choose .opt[data-enter]'), turn = ((q('#top .title') || {}).textContent || '').match(/turn (\d+)/);
  return {turn: turn ? +turn[1] : null, want: ((q('#choose .blank') || {}).textContent || '').trim(), box: ((q('#choose .prompt .typed') || {}).textContent || '').trim(),
    menu: tiles().slice(0, 16).map(name), sel: lit ? name(lit) : ''};
}
function after(ev) {                              // what it did, once the page has answered
  if (!ev) return;
  ev.open = true;
  setTimeout(() => { delete ev.open; ev.msg = ((q('#choose .reads .nomatchmsg:last-child') || q('#choose .err') || {}).textContent || '').trim(); ev.after = ((q('#choose .prompt .typed') || {}).textContent || '').trim(); }, 250);
}
// each line as it's logged or taken back (new.js says when)
export function logLine(how, text, typed, read, keys) { push({kind: 'line', how, turn: page().turn, text: String(text).replace(/\s*\n\s*/g, ' ').trim(), ...(typed ? {typed, read} : {}), ...(keys || {})}); }
const TEXT = /INPUT|TEXTAREA/;
addEventListener('keydown', e => {
  if (['Shift', 'Control', 'Alt', 'Meta'].includes(e.key)) return;
  const mods = ['ctrl', 'alt', 'meta', 'shift'].filter(m => e[`${m}Key`]).join('+');
  const typing = TEXT.test(e.target.tagName) && e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey;
  const ev = {kind: 'key', ...page(), ...(typing ? {typed: true} : {key: e.key, ...(mods ? {mods} : {})})};       // a letter typed in a box: only that one was
  const kept = push(ev);
  if (['Enter', 'Tab'].includes(e.key)) after(kept);
}, true);
addEventListener('click', e => {
  const b = e.target.closest('button, [data-act], select, a');
  if (!b || !e.isTrusted) return;                                 // a click the page makes for a key is the key's
  if (b.tagName === 'SELECT') return;                            // its pick is logged on change
  const at = tiles().indexOf(b);
  const ev = {kind: 'click', ...page(), act: b.dataset.act || b.tagName.toLowerCase(), label: (at >= 0 ? name(b) : (b.textContent || b.getAttribute('title') || '').trim().replace(/\s+/g, ' ')).slice(0, 60), ...(at >= 0 ? {i: at} : {})};
  after(push(ev));
}, true);
addEventListener('change', e => {
  if (e.target.tagName === 'SELECT') push({kind: 'click', act: e.target.dataset.act || 'select', label: e.target.value.slice(0, 60)});
}, true);
setInterval(() => flush(), 3000);
addEventListener('pagehide', () => flush(true));
