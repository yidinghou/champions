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
export function newGameLog() { flush(); log = newId(); }

function push(event) { queue.push({t: Date.now(), ...where(), ...event}); if (queue.length >= 200) flush(); }
function flush(beacon) {
  if (!queue.length) return;
  const body = JSON.stringify({log, events: queue.splice(0)});
  if (beacon && navigator.sendBeacon) { navigator.sendBeacon('/api/keys', new Blob([body], {type: 'application/json'})); return; }
  fetch('/api/keys', {method: 'POST', headers: {'Content-Type': 'application/json'}, body, keepalive: true}).catch(() => {});
}

const TEXT = /INPUT|TEXTAREA/;
addEventListener('keydown', e => {
  if (['Shift', 'Control', 'Alt', 'Meta'].includes(e.key)) return;
  const mods = ['ctrl', 'alt', 'meta', 'shift'].filter(m => e[`${m}Key`]).join('+');
  const typing = TEXT.test(e.target.tagName) && e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey;
  push(typing ? {typed: true} : {key: e.key, ...(mods ? {mods} : {})});       // a letter typed in a box: only that one was
}, true);
addEventListener('click', e => {
  const b = e.target.closest('button, [data-act], select, a');
  if (!b) return;
  if (b.tagName === 'SELECT') return;                            // its pick is logged on change
  push({act: b.dataset.act || b.tagName.toLowerCase(), label: (b.textContent || b.getAttribute('title') || '').trim().replace(/\s+/g, ' ').slice(0, 60)});
}, true);
addEventListener('change', e => {
  if (e.target.tagName === 'SELECT') push({act: e.target.dataset.act || 'select', label: e.target.value.slice(0, 60)});
}, true);
setInterval(() => flush(), 5000);
addEventListener('pagehide', () => flush(true));
