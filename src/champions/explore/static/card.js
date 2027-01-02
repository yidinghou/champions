// A real game's card for one action (spec 023), in up to three panes: before (did it happen), damage (the HP left), and
// after (its effects). Each pane holds only what this move can have done; "Something else" sets anything. It works out no
// battle rule: the server's card says who was hurt and what applies, and what I change is kept in `rec.fixes`.
import {hasShown, shownHtml, shownSummary} from './closed.js';
import {esc, sprite, hpPercent} from './chips.js';

const STATUS = [['brn', 'b', 'Burn'], ['par', 'p', 'Paralysis'], ['slp', 's', 'Sleep'], ['frz', 'f', 'Freeze'], ['psn', 'o', 'Poison'], ['tox', 'x', 'Toxic']];
const STATS = [['atk', 'q', 'Atk'], ['def', 'w', 'Def'], ['spa', 'e', 'SpA'], ['spd', 'r', 'SpD'], ['spe', 't', 'Spe']];
const PANES = {before: 'Did it happen?', damage: 'Damage', after: 'After effects', shown: 'Item or ability', none: '', all: 'Something else'};
const nameOfStatus = id => (STATUS.find(s => s[0] === id) || [])[2] || id;
const nameOfStat = id => (STATS.find(s => s[0] === id) || [])[2] || id;
const signed = n => (n > 0 ? `+${n}` : `−${-n}`);

// HP is a percentage, as the screen of a watched game shows it.
const shown = (m, hp) => hpPercent(hp, m.max);
const toHp = (m, v) => (v <= 0 ? 0 : v >= 100 ? m.max : Math.min(m.max - 1, Math.max(1, Math.round(v * m.max / 100))));
const hpText = (m, hp) => `${shown(m, hp)}%`;

const fixOf = (rec, card, ref) => (rec.fixes[card.key] || {})[ref] || {};
// What the card shows for a Pokémon: the engine's card, with what I changed since it was sent for.
function view(rec, card, m) {
  const f = fixOf(rec, card, m.ref);
  return {hp: f.hp ?? m.hp, status: 'status' in f ? f.status : m.status, boosts: {...m.boosts, ...f.boosts},
    item: 'item' in f ? f.item || null : m.item, confused: f.confused ?? m.confused, said: f};
}
function set(rec, card, ref, field, value) {
  const fix = (rec.fixes[card.key] ||= {}), mon = (fix[ref] ||= {});
  mon[field] = field === 'boosts' ? {...mon.boosts, ...value} : value;
}
const unset = (rec, card, ref, field) => { if ((rec.fixes[card.key] || {})[ref]) delete rec.fixes[card.key][ref][field]; };
const refOf = m => `p${m.side + 1}:${m.species}`;
const baseOf = d => d.key.split(/[:|]/)[0];
const targetOf = (card, d) => card.mons.find(m => d.target === refOf(m));

// a switch the action caused is asked after the panes, as a switch
export const switches = card => (card ? card.draws.filter(d => d.kind === 'switch') : []);
// Did it happen: grouped by the Pokémon each is about (a spread move rolls to hit each target), in the order they come up.
function beforeDraws(card) {
  const all = card.draws.filter(d => !d.after && !['switch', 'trace'].includes(d.kind) && !['able', 'crit', 'secondary', 'damage_roll'].includes(baseOf(d)));
  const order = [...new Set(all.map(d => d.target || ''))];
  return order.flatMap(t => all.filter(d => (d.target || '') === t));
}
const drawLabel = d => d.text.replace(/ \([^)]*\)$/, '');            // "Hit (heatwave)" under the Pokémon's name is "Hit"
const drawValue = d => (d.kind === 'chance' ? (d.value ? 'yes' : 'no') : d.kind === 'pick' ? (d.options.find(o => o.slot === d.value) || {}).name || '' : d.value);
const byTarget = card => {                                            // [[the Pokémon or null, [[draw, its number]]]]
  const out = [];
  beforeDraws(card).forEach((d, i) => {
    const m = targetOf(card, d) || null, last = out[out.length - 1];
    if (last && last[0] === m) last[1].push([d, i]); else out.push([m, [[d, i]]]);
  });
  return out;
};
const critOf = (card, m) => card.draws.filter(d => baseOf(d) === 'crit' && d.target === refOf(m));
// The after pane: a yes or no for each thing that applies.
function effects(card) {
  const out = [];
  const after = card.draws.filter(d => d.after);                   // a die the server names stands in for its buttons
  for (const m of card.mons) {
    if (m.species === '?') continue;                               // a guess not seen yet: nothing about it is shown
    const covered = kind => after.some(d => d.instead === kind && d.on === refOf(m));
    if (!covered('status')) for (const id of m.can.status) out.push({m, kind: 'status', id, text: nameOfStatus(id)});
    if (!covered('stats')) for (const [id, n] of Object.entries(m.can.stats)) out.push({m, kind: 'stat', id, n, text: `${nameOfStat(id)} ${signed(n)}`});
    if (m.can.confused) out.push({m, kind: 'confused', text: card.confused});
    if (m.can.item) out.push({m, kind: 'item', text: 'Lost its item'});
  }
  for (const d of after) {
    const m = card.mons.find(x => d.on === refOf(x));
    if (m) out.push({m, kind: 'draw', d, text: d.after});
  }
  return out;
}
function isOn(rec, card, e) {
  const v = view(rec, card, e.m);
  if (e.kind === 'status') return v.status === e.id;
  if (e.kind === 'stat') return v.boosts[e.id] !== e.m.was.boosts[e.id];
  if (e.kind === 'confused') return v.confused;
  if (e.kind === 'item') return !!e.m.was.item && !v.item;
  return !!e.d.value;
}
// What the card says happened, a line each, for the entry in the game log.
export function results(rec, card) {
  const hurt = card.mons.filter(m => m.hurt).map(m => {
    const v = view(rec, card, m);
    return `${m.name}: ${hpText(m, m.was.hp)} → ${v.hp <= 0 ? 'fainted' : hpText(m, v.hp)}${critOf(card, m).some(d => d.value) ? ' · crit' : ''}`;
  });
  return hurt.concat(effects(card).filter(e => isOn(rec, card, e)).map(e => `${e.m.name}: ${e.text}`));
}
// What a pane holds once filled in, in a few words, for the checklist beside the card.
export function summary(rec, card, pane) {
  if (pane === 'before') return byTarget(card).map(([m, ds]) => {
    const said = ds.map(([d]) => (baseOf(d) === 'accuracy' ? (d.value ? 'hit' : 'missed') : d.kind === 'hits' && !d.value ? 'missed' : `${drawLabel(d)}: ${drawValue(d)}`));
    return m ? `${m.name} ${said.join(', ')}` : said.join(' · ');
  }).join(' · ');
  if (pane === 'damage') return hurt(card).map(m => {
    const v = view(rec, card, m);
    return `${m.name} ${v.hp <= 0 ? 'fainted' : hpText(m, v.hp)}${critOf(card, m).some(d => d.value) ? ', crit' : ''}`;
  }).join(' · ');
  if (pane === 'after') return effects(card).filter(e => isOn(rec, card, e)).map(e => e.text).join(', ') || 'none';
  if (pane === 'shown') return shownSummary(card);
  return '';
}
export function panes(card) {
  const out = [];
  if (beforeDraws(card).length) out.push('before');
  if (card.mons.some(m => m.hurt)) out.push('damage');
  if (effects(card).length) out.push('after');
  if (hasShown(card)) out.push('shown');                  // a closed sheet (027): did one of theirs show its item or ability?
  return out.length ? out : ['none'];
}
export const paneOf = (rec, card) => (rec.more ? 'all' : panes(card)[Math.min(rec.pane, panes(card).length - 1)]);

const hurt = card => card.mons.filter(m => m.hurt);
const rows = (rec, card) => (rec.more ? card.mons : hurt(card));
const selected = (rec, card) => rows(rec, card).find(m => m.ref === rec.sel) || rows(rec, card)[0];

const face = m => `<span class="mhead">${m.species === '?' ? '<span class="q">?</span>' : sprite(m.species)}<b>${esc(m.name)}</b></span>`;
const toggle = (act, data, on, mark, key, text) => `<button class="tog side${data.side} ${on ? 'on' : ''} ${mark}" data-act="${act}" ${Object.entries(data).map(([k, v]) => `data-${k}="${esc(String(v))}"`).join(' ')}>${key ? `<kbd>${key}</kbd>` : ''}${text}</button>`;

function beforeHtml(card) {                     // a row per Pokémon: Heat Wave asks "Hit?" of each target on its own
  return byTarget(card).map(([m, ds]) => {
    const marks = ds.map(([d, i]) => {
      if (d.kind === 'hits') return hitsRow(d, m, i);
      const text = m ? drawLabel(d) : d.text, pct = d.kind === 'chance' && d.pct ? ` <i class="dpct">${Math.round(d.pct)}%</i>` : '';
      return toggle('recflip', {key: d.key, side: m ? m.side : ''}, d.kind === 'chance' && d.value, d.told ? 'said' : '', i + 1, `${esc(text)}${pct}: <b>${esc(String(drawValue(d)))}</b>`);
    }).join('');
    return m ? `<div class="bgroup side${m.side}">${face(m)}<div class="marks">${marks}</div></div>` : `<div class="marks">${marks}</div>`;
  }).join('');
}
// How many times it hit, as one row of numbers (Population Bomb: 1 to 10); its key cycles through them too.
function hitsRow(d, m, i) {
  const lo = d.min ?? 2, hi = d.max ?? 5, side = m ? m.side : '', nums = [];
  for (let n = lo; n <= hi; n++) nums.push(`<button class="tog num side${side} ${d.value === n ? 'on' : ''} ${d.told ? 'said' : ''}" data-act="rechits" data-key="${esc(d.key)}" data-n="${n}">${n}</button>`);
  return `<span class="hitsrow"><kbd>${i + 1}</kbd>${esc(drawLabel(d))}: ${nums.join('')}</span>`;
}
function hpRow(rec, card, m, on) {
  const v = view(rec, card, m), said = 'hp' in v.said ? 'said' : '';
  const pct = Math.max(0, v.hp) * 100 / m.max, tone = pct > 50 ? 'ok' : pct > 20 ? 'mid' : 'low';
  const crit = critOf(card, m).map((d, i) => toggle('recflip', {key: d.key, side: m.side}, d.value, d.told ? 'said' : '', on && !i ? 'k' : '', 'Crit')).join('');
  return `<div class="rmon side${m.side} ${on ? 'on' : ''}" data-act="recsel" data-ref="${m.ref}">${face(m)}
    <div class="hpline"><span class="was">${hpText(m, m.was.hp)} →</span>
      <input type="range" class="hpr ${tone} ${said}" min="0" max="100" value="${shown(m, v.hp)}" data-ref="${m.ref}" aria-label="${esc(m.name)} HP" style="--p:${pct}%">
      <output class="${said}">${v.hp <= 0 ? 'fainted' : hpText(m, v.hp)}</output>${crit}</div></div>`;
}
function afterHtml(rec, card) {
  return effects(card).map((e, i) => toggle('receffect', {i, side: e.m.side}, isOn(rec, card, e), '', i < 9 ? i + 1 : '', `${esc(e.m.name)}: <b>${esc(e.text)}</b>`)).join('');
}
// Something else: every status and stat of the selected Pokémon.
function anything(rec, card) {
  const m = selected(rec, card), v = view(rec, card, m), data = {ref: m.ref, side: m.side};
  return `<div class="marks">${STATUS.map(([id, key, name]) => toggle('recstatus', {...data, v: id}, v.status === id, '', key, name)).join('')}
    ${toggle('recconfused', data, v.confused, '', 'c', esc(card.confused))}${m.was.item ? toggle('recitem', data, !v.item, '', 'i', 'Lost its item') : ''}</div>
    <div class="marks">${STATS.map(([id, key, name]) => `<span class="stat"><kbd>${key}</kbd><button data-act="recboost" data-ref="${m.ref}" data-v="${id}" data-n="-1">−</button><b>${name} ${v.boosts[id] ? signed(v.boosts[id]) : 0}</b><button data-act="recboost" data-ref="${m.ref}" data-v="${id}" data-n="1">+</button></span>`).join('')}</div>`;
}

const HINT = {
  before: 'A number changes that line.',
  damage: 'Type the HP left · <kbd>←→</kbd> ±1, <kbd>[ ]</kbd> ±10 · <kbd>↑↓</kbd> Pokémon',
  after: 'A number turns that effect on or off.',
  shown: 'Only what showed (recoil, a berry, a Sash, a Choice lock, an ability\'s message) · again takes it back · nothing: <kbd>Shift Enter</kbd>',
  none: 'Nothing to fill in.',
  all: '<kbd>↑↓</kbd> Pokémon · type the HP · a letter sets it, <kbd>Shift</kbd> raises a stat · <kbd>z</kbd> undo',
};

export function cardHtml(rec, card, title, bare = false) {        // bare: the checklist beside it names the move and its steps
  const pane = paneOf(rec, card), list = panes(card);
  const steps = rec.more || list.length < 2 ? '' : list.map(p => `<span class="pstep ${p === pane ? 'on' : ''}">${PANES[p]}</span>`).join('');
  let body = '';
  if (pane === 'before') body = beforeHtml(card);
  else if (pane === 'damage') body = hurt(card).map(m => hpRow(rec, card, m, m === selected(rec, card))).join('');
  else if (pane === 'after') body = `<div class="marks">${afterHtml(rec, card)}</div>`;
  else if (pane === 'shown') body = shownHtml(card);
  else if (pane === 'all') body = card.mons.map(m => hpRow(rec, card, m, m === selected(rec, card))).join('') + anything(rec, card);
  const head = bare ? (rec.more ? `<div class="rtitle"><span class="pstep on">${PANES.all}</span></div>` : '')
    : `<div class="rtitle"><b>${title}</b>${steps || (PANES[pane] ? `<span class="pstep on">${PANES[pane]}</span>` : '')}</div>`;
  return `<div class="rcard2">${head}
    ${body}
    <p class="keys">${HINT[pane]} · <button class="link" data-act="recmore"><kbd>a</kbd> ${rec.more ? 'close' : 'something else'}</button></p></div>`;
}

function flip(rec, d) {
  if (d.kind === 'chance') d.value = !d.value;
  else if (d.kind === 'hits') d.value = d.value >= (d.max ?? 5) ? (d.min ?? 2) : d.value + 1;
  else d.value = d.options[(d.options.findIndex(o => o.slot === d.value) + 1) % d.options.length].slot;
  rec.told[d.key] = d.value; d.told = true;
}
function switchEffect(rec, card, e) {
  const was = e.m.was, on = isOn(rec, card, e), ref = e.m.ref;
  if (e.kind === 'status') set(rec, card, ref, 'status', on ? was.status : e.id);
  else if (e.kind === 'stat') set(rec, card, ref, 'boosts', {[e.id]: on ? was.boosts[e.id] : Math.max(-6, Math.min(6, was.boosts[e.id] + e.n))});
  else if (e.kind === 'confused') set(rec, card, ref, 'confused', !on);
  else if (e.kind === 'item') {                            // an item can only be taken, so "kept" is no correction
    if (on) unset(rec, card, ref, 'item'); else set(rec, card, ref, 'item', false);
  } else flip(rec, e.d);
}

// A click on the card. Returns true when what I said changed.
export function edit(rec, card, name, d) {
  if (name === 'recflip') { flip(rec, card.draws.find(x => x.key === d.key)); return true; }
  if (name === 'rechits') { const x = card.draws.find(y => y.key === d.key); x.value = +d.n; rec.told[x.key] = x.value; x.told = true; return true; }
  if (name === 'receffect') { switchEffect(rec, card, effects(card)[+d.i]); return true; }
  const m = card.mons.find(x => x.ref === d.ref);
  if (!m) return false;
  const v = view(rec, card, m);
  rec.sel = m.ref; rec.typed = '';
  if (name === 'recstatus') set(rec, card, m.ref, 'status', v.status === d.v ? null : d.v);
  else if (name === 'recconfused') set(rec, card, m.ref, 'confused', !v.confused);
  else if (name === 'recitem') { if (v.said.item === false) unset(rec, card, m.ref, 'item'); else set(rec, card, m.ref, 'item', false); }
  else if (name === 'recboost') set(rec, card, m.ref, 'boosts', {[d.v]: Math.max(-6, Math.min(6, v.boosts[d.v] + +d.n))});
  else return false;
  return true;
}
export function setHp(rec, card, ref, value) {            // value in percent, as the row shows it
  const m = card.mons.find(x => x.ref === ref);
  if (m) set(rec, card, ref, 'hp', toHp(m, Math.max(0, Math.min(100, value))));
}

function hpKey(rec, card, e) {
  const m = selected(rec, card);
  if (!m) return null;
  if (/^[0-9]$/.test(e.key)) {
    let typed = (rec.typed || '') + e.key;
    if (+typed > 100) typed = e.key;
    rec.typed = typed; rec.sel = m.ref;
    setHp(rec, card, m.ref, +typed);
    return 'edit';
  }
  if (e.key === 'Backspace' && rec.typed) {
    rec.typed = rec.typed.slice(0, -1);
    if (rec.typed) setHp(rec, card, m.ref, +rec.typed); else unset(rec, card, m.ref, 'hp');
    return 'edit';
  }
  rec.typed = '';
  const all = rows(rec, card);
  if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
    rec.sel = all[(all.indexOf(m) + (e.key === 'ArrowUp' ? all.length - 1 : 1)) % all.length].ref;
    return 'look';
  }
  const step = {ArrowLeft: -1, ArrowRight: 1, '[': -10, ']': 10}[e.key];     // Shift with an arrow goes back or on
  if (step) {
    rec.sel = m.ref;
    setHp(rec, card, m.ref, shown(m, view(rec, card, m).hp) + step);
    return 'edit';
  }
  return null;
}
// A key on a card. Returns 'edit' (an HP), 'draw' (a yes or no), 'look' (only the page changed), or null.
export function cardKey(rec, card, e) {
  const pane = paneOf(rec, card), k = e.key.toLowerCase();
  if (k === 'a' || (e.key === 'Escape' && rec.more)) { rec.more = !rec.more; rec.typed = ''; return 'look'; }
  if (pane === 'before' || pane === 'after') {
    if (!/^[1-9]$/.test(e.key)) return null;
    const list = pane === 'before' ? beforeDraws(card) : effects(card), item = list[+e.key - 1];
    if (!item) return null;
    if (pane === 'before') flip(rec, item); else switchEffect(rec, card, item);
    return 'draw';
  }
  if (pane === 'none') return null;
  const did = hpKey(rec, card, e);
  if (did) return did;
  const m = selected(rec, card);
  if (k === 'k') { const d = critOf(card, m)[0]; if (!d) return null; flip(rec, d); return 'draw'; }
  if (pane !== 'all') return null;
  if (k === 'z') { if (rec.fixes[card.key]) delete rec.fixes[card.key][m.ref]; return 'edit'; }
  const status = STATUS.find(x => x[1] === k), stat = STATS.find(x => x[1] === k), data = {ref: m.ref};
  if (status) return edit(rec, card, 'recstatus', {...data, v: status[0]}) && 'draw';
  if (stat) return edit(rec, card, 'recboost', {...data, v: stat[0], n: e.shiftKey ? 1 : -1}) && 'draw';
  if (k === 'c') return edit(rec, card, 'recconfused', data) && 'draw';
  if (k === 'i' && m.was.item) return edit(rec, card, 'recitem', data) && 'draw';
  return null;
}
// 040: "Finished · log it, or add an extra": what the move did besides the HP, as tiles to type or click, all optional.
// A miss or a failure, a crit, a status, a stat, a lost item: each one flips what the engine has happen.
export function extrasHtml(rec, card) {
  const tile = (act, data, on, text, sub) => `<button class="opt xtra ${on ? 'picked' : ''}" data-act="${act}" ${Object.entries(data).map(([k, v]) => `data-${k}="${esc(String(v))}"`).join(' ')}><b>${esc(text)}</b>${sub ? `<span class="sub2">${esc(sub)}</span>` : ''}</button>`;
  const out = [];
  beforeDraws(card).forEach((d, i) => {
    const m = targetOf(card, d);
    if (d.kind === 'hits') { out.push(hitsRow(d, m, i)); return; }
    const label = drawLabel(d) === 'Hit' && d.kind === 'chance' ? (d.value ? 'miss' : 'hit after all') : `${drawLabel(d)}: ${drawValue(d)}`;     // the tile says what a press does
    out.push(tile('recflip', {key: d.key}, d.told, label, m ? m.name : ''));
  });
  for (const m of hurt(card)) { const d = critOf(card, m)[0]; if (d) out.push(tile('recflip', {key: d.key}, d.value, 'crit', m.name)); }
  effects(card).forEach((e, i) => out.push(tile('receffect', {i}, isOn(rec, card, e), e.text, e.m.name)));
  return out.join('');
}
// 040, the owner's rating of 2026-12-29: the damage step shows only what's typed; a miss, a KO, a crit and a flinch
// are said as words. These find the die each one sets.
export const hurtMons = card => hurt(card);
export const hitDraw = (card, ref) => beforeDraws(card).find(d => d.kind === 'chance' && drawLabel(d) === 'Hit' && (targetOf(card, d) || {}).ref === ref);
export const critDraw = (card, ref) => { const m = card.mons.find(x => x.ref === ref); return m ? critOf(card, m)[0] : null; };
export const flinchAt = (card, ref) => effects(card).findIndex(e => e.m.ref === ref && /flinch/i.test(e.text));
export function setDraw(rec, d, value) { d.value = value; d.told = true; rec.told[d.key] = value; }
// the reader (040) sets what a line said: exact HP, a status, a stat stage
export function fix(rec, card, ref, field, value) { set(rec, card, ref, field, value); }
