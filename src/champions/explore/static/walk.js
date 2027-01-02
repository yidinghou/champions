// A case that plays itself (043): ?walk=1 types the case's own steps into the page as I would, and stops longer at each
// check, where it reads the page and marks ✓ or ✕. The keys go through the page's own key handling: nothing is faked
// past that. Nothing it types is kept in the key log, the typed-line log or the reader's habits.
//
// A step: {type: "incin"} (then Enter) · {press: "Escape", times: 3} · {press: "u", ctrl: true} · {draft: "op"} (no Enter)
//   · {click: "start"} (a button's data-act) · {back: 2} (the Back button, twice) · {check: "what should be there", see: {line: "…"}, not: {theirs: "…"}}
//   · {press: "ArrowUp", alt: true} · {drag: "rock slide", onto: "flare blitz"} (lines of the turn log, by their words)
//   · {tap: ".cty"} (anything else to click, by its selector) · {scroll: ".cmatches"} (slowly to its end, and back up)
//   any of them can carry note: "…", the caption from there on
const esc = s => String(s).replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]));

const AREAS = {line: '#choose .sentence', box: '#choose .typebar', tiles: '#choose .optcol', back: '#choose .steps', picker: '.cbar', six: '.t-row.foe', dark: '.s-log > .even', light: '.s-log > .odd', darkscreen: 'body.turn-even #top', lightscreen: 'body.turn-odd #top', logged: '#choose .logged', log: '.w-log', top: '#top'};
const flat = t => String(t).replace(/\s+/g, ' ').trim().toLowerCase();
const textOf = area => {
  if (area === 'moves') return flat([...document.querySelectorAll('.w-act')].map((e, i) => `${i + 1} ${e.innerText.replace('⠿', '')}`).join(' '));      // the lines, numbered
  const rows = document.querySelectorAll('.w-row');
  const els = area === 'theirs' ? [rows[0]] : area === 'mine' ? [rows[1]] : [...document.querySelectorAll(AREAS[area])];
  return flat(els.filter(Boolean).map(e => e.innerText).join(' '));
};
const list = x => (Array.isArray(x) ? x : [x]);
export function missing(step, read = textOf) {     // what a check doesn't find, in words; none when it holds
  const out = [];
  for (const [area, want] of Object.entries(step.see || {})) for (const w of list(want)) if (!read(area).includes(flat(w))) out.push(`no “${w}” in ${area}`);
  for (const [area, bad] of Object.entries(step.not || {})) for (const w of list(bad)) if (read(area).includes(flat(w))) out.push(`“${w}” is still in ${area}`);
  return out;
}

const SPEED = {normal: {key: 130, go: 1000, check: 4500}, slow: {key: 1000, go: 1500, check: 7000}, fast: {key: 30, go: 350, check: 1500}};
export function startWalk(steps, {idle, over}) {
  let speed = 'normal', paused = false, stopped = false, note = '', state = '';
  const total = steps.filter(s => s.check).length, done = [];
  const bar = document.createElement('div');
  bar.id = 'walk'; document.body.append(bar); document.body.classList.add('walking');
  const paint = () => {
    bar.innerHTML = `<div class="wk-say"><b class="${state}">${state === 'ok' ? '✓' : state === 'bad' ? '✕' : state === 'end' ? '■' : '▶'}</b> <span>${esc(note)}</span></div>
      <div class="wk-do"><span>${done.length} of ${total} checks</span>${stopped ? '<button data-walk="again">Run again</button>' : `<button data-walk="pause">${paused ? 'Go on' : 'Pause'} · Space</button>
      ${Object.keys(SPEED).map(s => `<button data-walk="${s}" class="${s === speed ? 'on' : ''}">${s}</button>`).join('')}<button data-walk="stop">Stop</button>`}</div>`;
  };
  const say = (text, s = '') => { note = text; state = s; paint(); };
  const nap = async kind => { for (let ms = 0; !stopped && (paused || ms < SPEED[speed][kind]); ms += 30) await new Promise(r => setTimeout(r, 30)); };
  const settle = async (ok, most) => { const from = Date.now(); while (!stopped && !ok() && Date.now() - from < most) await new Promise(r => setTimeout(r, 60)); };
  const press = (key, ctrlKey = false, altKey = false) => document.body.dispatchEvent(new KeyboardEvent('keydown', {key, ctrlKey, altKey, bubbles: true, cancelable: true}));
  const stop = (text, s) => { stopped = true; removeEventListener('keydown', mine, true); over(); say(text, s); };
  const act = {pause() { paused = !paused; paint(); }, stop() { stop('Stopped. The page is yours from here.', 'end'); }, again() { location.reload(); }};
  const mine = e => {                              // my own keys would land in the middle of a line: only Space, to pause
    if (!e.isTrusted || e.metaKey || e.ctrlKey || e.altKey) return;
    e.preventDefault(); e.stopImmediatePropagation();
    if (e.key === ' ') act.pause();
  };
  addEventListener('keydown', mine, true);
  bar.addEventListener('click', e => { const k = (e.target.closest('[data-walk]') || {dataset: {}}).dataset.walk; if (SPEED[k]) { speed = k; paint(); } else if (act[k]) act[k](); e.target.blur?.(); });
  (async () => {
    say('Starting…');
    for (const step of steps) {
      await settle(idle, 15000);
      if (stopped) return;
      if (step.note) say(step.note);
      if (step.check) {
        await settle(() => !missing(step).length, 6000);
        if (stopped) return;
        const bad = missing(step);
        if (bad.length) return stop(`${step.check}. It didn't: ${bad.join('; ')}. Stopped here.`, 'bad');
        done.push(step.check); say(step.check, 'ok');
        await nap('check');
        continue;
      }
      if (step.drag) {                             // slowly enough to see the line it would land on
        const row = words => [...document.querySelectorAll('.w-act')].find(e => flat(e.innerText).includes(flat(words)));
        const a = row(step.drag), b = row(step.onto);
        if (!a || !b) return stop(`There is no line “${a ? step.onto : step.drag}” to drag. Stopped here.`, 'bad');
        const A = a.getBoundingClientRect(), B = b.getBoundingClientRect(), from = A.top + 8, to = B.top > A.top ? B.bottom - 3 : B.top + 3;
        const at = (el, type, y) => el.dispatchEvent(new PointerEvent(type, {clientX: A.left + 20, clientY: y, button: 0, bubbles: true, cancelable: true}));
        at(a, 'pointerdown', from);
        for (let i = 1; i <= 10; i++) { at(document.body, 'pointermove', from + (to - from) * i / 10); await nap('key'); }
        await nap('go');
        at(document.body, 'pointerup', to);
        await nap('go'); continue;
      }
      if (step.scroll) {
        const el = () => document.querySelector(step.scroll);
        await settle(el, 15000);
        if (stopped) return;
        if (!el()) return stop(`There is no “${step.scroll}” to scroll. Stopped here.`, 'bad');
        for (let i = 1; i <= 60 && !stopped; i++) { el().scrollTop = (el().scrollHeight - el().clientHeight) * i / 60; await nap('key'); }
        await nap('go'); if (stopped) return; el().scrollTop = 0; continue;
      }
      if (step.click || step.tap) {
        const button = () => document.querySelector(step.tap || `[data-act="${step.click}"]:not(:disabled)`);
        await settle(button, 15000);
        await nap('go');
        if (stopped) return;
        if (!button()) return stop(`There is no “${step.click || step.tap}” button to press. Stopped here.`, 'bad');
        button().click(); continue;
      }
      for (let i = 0; i < (step.back || 0); i++) {      // going back has no key (054)
        const button = () => document.querySelector('#choose [data-back]:not(:disabled)');
        await nap('go'); await settle(idle, 15000); await settle(button, 15000);
        if (stopped) return;
        if (!button()) return stop('There is no Back button to press. Stopped here.', 'bad');
        button().click();
      }
      for (const k of step.type || step.draft || '') { if (stopped) return; press(k); await nap('key'); }
      if (step.type) { await nap('go'); if (stopped) return; press('Enter'); }
      for (let i = 0; step.press && i < (step.times || 1); i++) { await nap('go'); await settle(idle, 15000); if (stopped) return; press(step.press, !!step.ctrl, !!step.alt); }
      await nap('go');
    }
    if (!stopped) stop(`Done: all ${total} checks were as expected. The page is yours from here.`, 'ok');
  })();
}
