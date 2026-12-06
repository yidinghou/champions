// The play page: my team and the bring on one screen, then a battle against the engine's search. The page works out
// no rule: the menu, the legal pairs, who comes in after a faint and what the engine did all
// come from /api/play/*. The cards, the set editor and the turn player are the explorer's own.
import {$, D, esc, num, sprite, moveChip} from './chips.js';
import {monCard, DIE} from './board.js';
import {Player, playerKey} from './player.js';
import {openEditor} from './editor.js';
import {setOf, changesOf, clone} from './draft.js';
import {commonSet, drawSpecies, speciesName} from './usage.js';

const SEED_NEXT = 1;
const G = {
  seed: D.seed,
  mine: {saved: D.team.sets, sets: clone(D.team.sets), cards: D.team.cards, savedCards: D.team.cards, problems: D.team.problems, each: []},
  bring: [...D.team.bring], error: '', busy: '', saved: '',
  game: null,
};

async function api(path, body) {
  const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const out = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(out.error || `${r.status} ${r.statusText}`);
  Object.assign(D.sprites, out.sprites || {});
  return out;
}

// ---- words the page uses for choices (the engine's slot views) ----
export function slotText(v) {
  if (v.switch) return `${v.mon} ⇄ ${v.switch}`;
  return `${v.mon}${v.mega ? ' (Mega)' : ''} ${v.move}${v.target ? ` → ${v.target}` : ''}${v.pivot ? `, sending in ${v.pivot}` : ''}`;
}
export const comboText = views => views.map(slotText).join(' + ');
const pctText = p => `${(p * 100).toFixed(1)}%`;
const kilo = n => (n >= 1000 ? `${Math.round(n / 1000)}k` : String(n));
const bytes = mb => (mb >= 1000 ? `${(mb / 1000).toFixed(1)} GB` : `${Math.round(mb)} MB`);

// ---- the team and bring screen ----
const draftChanged = () => JSON.stringify(G.mine.sets) !== JSON.stringify(G.mine.saved);

async function setDraft(sets) {
  const r = await api('/api/play/check', {sets, side: 0});
  Object.assign(G.mine, {sets, cards: r.cards, problems: r.problems, each: r.each});
  G.bring = G.bring.filter(i => i < sets.length);
  await searchBring();
}
// the engine chooses its four by search while I choose mine: ask for it on my six as they are
async function searchBring() {
  const {sets, problems} = G.mine;
  if (!D.vs.hidden || problems.length || sets.length < 4) return;
  try {
    const r = await api('/api/play/preview', {sets});
    G.previewEnd = r.left == null ? 0 : Date.now() + r.left * 1000;
  } catch (e) { G.error = e.message; }
}
function randomTeam() {
  const picked = [], sets = [];
  for (let i = 0; i < 6; i++) {
    const species = drawSpecies(picked);
    if (!species) break;
    picked.push(species);
    sets.push(commonSet(species));
  }
  G.bring = [];
  return run('Drawing a team…', () => setDraft(sets));
}
async function run(label, work) {
  G.busy = label; G.error = ''; render();
  try { await work(); } catch (e) { G.error = e.message; }
  G.busy = '';
  render();
}
function openCard(i, part, k) {
  const sets = G.mine.sets, card = G.mine.savedCards[i] || G.mine.cards[i];
  if (!card || (card.broken && !D.catalog.species.some(s => s.id === sets[i].species))) return;
  openEditor({s: 0, card, set: clone(sets[i]), team: sets.filter((_, j) => j !== i).map(x => x.species), title: 'your team',
    part, k,
    async preview(set) {
      const alone = clone(sets);
      alone[i] = set;
      const r = await api('/api/play/check', {sets: alone, side: 0});
      return {card: r.cards[i], problems: r.each[i]};
    },
    done(set) {
      const next = clone(sets);
      next[i] = set;
      run('Checking your change…', () => setDraft(next));
    }});
}
function toggleBring(i) {
  const at = G.bring.indexOf(i);
  if (at >= 0) G.bring.splice(at, 1);
  else if (G.bring.length < 4) G.bring.push(i);
  render();
}
async function save() {
  await run('Saving…', async () => {
    const r = await api('/api/play/save', {sets: G.mine.sets});
    G.mine.saved = clone(G.mine.sets);
    G.mine.savedCards = G.mine.cards;
    D.team.new = false;
    G.saved = `Saved to ${r.saved}`;
  });
}
function discard() {
  G.mine.sets = clone(G.mine.saved);
  G.mine.cards = G.mine.savedCards;
  G.mine.problems = D.team.problems; G.mine.each = [];
  G.saved = '';
  run('Checking…', () => setDraft(G.mine.sets));
}
function undo(i) {
  const next = clone(G.mine.sets);
  next[i] = clone(G.mine.saved[i]);
  run('Checking…', () => setDraft(next));
}

function teamBar() {
  const was = G.mine.saved.length ? G.mine.saved : G.mine.sets;
  const edits = draftChanged() ? G.mine.sets.flatMap((set, i) => {
    if (!was[i]) return [{i, text: `${speciesName(set.species)} (new)`}];
    const cs = changesOf(setOf(G.mine.savedCards[i] || G.mine.cards[i]), set);
    return cs.length ? [{i, text: cs.length === 1 ? cs[0].text : `${speciesName(set.species)}: ${cs.length} changes`,
      title: cs.map(c => c.text).join('\n')}] : [];
  }) : [];
  const blocked = G.mine.problems;
  if (!edits.length && !D.team.new) {
    return `<div class="pending">${G.saved ? esc(G.saved) : 'Click a move, a sprite or an ability to edit its set. Changes wait here until you save them.'}</div>`;
  }
  return `<div class="pending has"><b>&#9998;</b>${edits.length ? edits.map(e => `<span class="chg" title="${esc(e.title || '')}">${esc(e.text)}<button
      title="undo" data-act="undo" data-i="${e.i}">&times;</button></span>`).join('') : '<span class="chg">a new team</span>'}
    <span class="go"><button class="btn ghost" data-act="discard" ${G.busy ? 'disabled' : ''}>Discard</button>
      <button class="btn" data-act="save" ${blocked.length || G.busy || G.mine.sets.length < 4 ? 'disabled' : ''}>Save to ${esc(D.team.path)}</button></span></div>`;
}
const joinNames = names => (names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`);

// pressing Start before the engine has chosen: the button counts down what is left
const waiting = () => {
  const left = Math.ceil((G.previewEnd - Date.now()) / 1000);
  return G.busy === 'Starting…' && D.vs.hidden && left > 0 ? ` · MCTS is still choosing its four (${left} s)` : '';
};

function teamScreen() {
  const {cards, savedCards, sets, problems} = G.mine, ready = G.bring.length === 4;
  const full = G.bring.length >= 4;
  const mineHtml = cards.map((m, i) => {
    const was = savedCards[i] || m, n = G.bring.indexOf(i) + 1, changed = JSON.stringify(sets[i]) !== JSON.stringify(G.mine.saved[i] || null);
    const badge = n ? `<span class="bnum on" data-bring="${i}" title="click to take it out">${n}</span>`
      : `<span class="bnum off" data-bring="${i}">${full ? 'not bringing' : 'bring'}</span>`;
    return monCard(m, was, 0, changed && G.mine.saved[i] ? sets[i] : null, null, {s: 0, i},
      {badge, cls: `${n ? 'bringing' : full ? 'out' : ''} ${m.broken ? 'brokenmon' : ''}`});
  }).join('');
  const theirs = D.vs.cards.map((m, i) => {
    const n = D.vs.bring.indexOf(i) + 1;
    if (D.vs.hidden) return monCard(m, m, 1, null, null, null, {badge: '', cls: ''});
    return monCard(m, m, 1, null, null, null, {badge: n ? `<span class="bnum foe on">${n}</span>` : '<span class="bnum foe off">not bringing</span>',
      cls: n ? 'foebring' : 'out'});
  }).join('');
  const names = D.vs.bring.map(i => D.vs.cards[i].name);
  const lead = names.length === 4 ? `${names[0]} and ${names[1]} to lead, then ${names[2]} and ${names[3]}` : joinNames(names);
  const under = ready ? '1 and 2 lead · you choose who comes in when one faints · MCTS sends in its 3, then 4' : `bring ${4 - G.bring.length} more: click your Pokémon in the order you want them`;
  const why = G.busy ? G.busy : draftChanged() ? 'Save or discard your changes first.'
    : problems.length ? '' : ready ? '' : 'Bring 4 of your Pokémon.';
  return `<div class="card"><h2>Your team and who you bring</h2>${teamBar()}
    ${problems.length ? `<div class="problems">${problems.map(p => `<div>${esc(p)}</div>`).join('')}</div>` : ''}
    <div class="boards"><div><div class="side-head"><div class="side-title me">Player 1 · ${esc(D.team.name)} <span class="tag">you</span></div>
        <button class="btn ghost sm random" data-act="random" ${G.busy ? 'disabled' : ''} title="a common Pokémon for each slot, each with a common set">${DIE} Random team</button></div>
      <p class="brings">${esc(under)}</p>${mineHtml || '<p class="tag">No team yet: draw one.</p>'}</div>
      <div><div class="side-head"><div class="side-title foe">Player 2 · ${esc(D.vs.name)} <span class="tag">MCTS</span></div></div>
      <p class="brings">${D.vs.hidden ? 'MCTS is choosing its four.' : `MCTS brings: <b>${esc(lead)}</b>`}</p>${theirs}</div></div>
    <div class="startbar"><button class="btn" data-act="start" ${ready && !problems.length && !draftChanged() && !G.busy && G.mine.sets.length >= 4 ? '' : 'disabled'}>Start${waiting()}</button>
      <span class="tag">${esc(why)}</span><span class="err">${esc(G.error)}</span></div></div>`;
}

// ---- the battle screen ----
// G.game: {node (the state on screen), record, t (the turn's think reply), picks (option index per slot), mega, tab,
//   step (a move being aimed), last (the turn just played), log, player, busy, error}
const view = {key: null};
const nameOf = n => `Turn ${n}`;
const asTurn = n => ({before: n.before, arena_before: n.arena_before, steps: n.steps});
const nodeOf = s => ({state: s.state, board: s.board || s.after, field: s.field, before: s.before, steps: s.steps,
  arena_before: s.arena_before, log: s.log, winner: s.winner, turn: s.turn});
const over = () => G.game.node.winner != null || G.game.node.turn >= D.max_turns;

function skeleton() {
  $('#view').innerHTML = `<div class="card"><div class="turnhead"><h2 id="turntitle"></h2><span class="explore-bar"><button class="ghost" data-act="teams">Back to teams</button></span></div>
    <div id="field"></div></div><div class="card" id="last" hidden></div>
    <div class="card" id="log" hidden></div>`;
}

// The turn panel is drawn over the field, inside its own box, so that showing, hiding or changing it never moves
// anything. It comes up when the turn has been played to its end (or skipped to it).
function playTurn(node, from, to, autoplay) {
  const g = G.game;
  if (g.player) g.player.stop();
  g.shown = false;
  g.player = new Player($('#field'), asTurn(node), [from, to], autoplay, () => { if (G.game === g) { g.shown = true; render(); } });
  const box = document.createElement('div');
  box.id = 'panelbox';
  ($('#field .fd') || $('#field')).appendChild(box);
  $('#field').onclick = e => {
    const slot = e.target.closest('.fslot.aim');
    if (slot && g.step) aim(+slot.dataset.n);
  };
  showAim();
}

async function begin() {
  G.error = '';
  G.mine.sets = clone(G.mine.sets);
  const tick = setInterval(() => { if (!G.game) render(); }, 1000);
  await run('Starting…', async () => {
    const start = await api('/api/play/start', {bring: G.bring, seed: G.seed});
    G.game = {node: nodeOf(start), record: {seed: G.seed, teams: start.teams, preview: start.preview, turns: []}, t: null, picks: [], mega: [], tab: [],
      step: null, last: null, log: [], player: null, busy: false, error: ''};
    skeleton();
    view.key = 'game';
    playTurn(G.game.node, 'Leads', nameOf(0), true);
  });
  clearInterval(tick);
  if (G.game) { render(); think(); }
}

async function think() {
  const g = G.game, node = g.node;
  if (over() || g.rep) { g.t = null; render(); return; }
  g.t = null; g.picks = []; g.mega = []; g.tab = []; g.step = null; g.error = ''; g.hint = null; g.hinted = [];
  render();
  try {
    const t = await api('/api/play/think', {state: node.state, seed: G.seed});
    if (G.game !== g || g.node !== node) return;
    g.t = t;
  } catch (e) { g.error = e.message; }
  render();
}

// ---- the command panel ----
const menu = s => G.game.t.menu[s];
const slots = () => G.game.t.menu.length;
const current = () => {
  const g = G.game;
  for (let s = 0; s < slots(); s++) if (g.picks[s] == null) return s;
  return null;
};
const canMega = s => menu(s).some(o => o.view.mega);
const ppOf = (user, id) => {
  const m = G.game.node.board[0][user].moves.find(x => x.id === id);
  return m ? `${m.pp}/${m.max}` : '';
};
function groups(s) {                       // the moves of slot s, one group per move
  const out = [];
  menu(s).forEach((o, k) => {
    if (o.choice.switch != null) return;
    let g = out.find(x => x.id === o.choice.move);
    if (!g) out.push(g = {id: o.choice.move, view: o.view, opts: []});
    g.opts.push(k);
  });
  return out;
}
const liveOpts = (s, g) => {
  const want = !!G.game.mega[s] && canMega(s), live = g.opts.filter(k => !!menu(s)[k].view.mega === want);
  return live.length ? live : g.opts;
};
const distinct = (s, ks, key) => [...new Map(ks.map(k => [key(menu(s)[k]), k])).values()];
const targetKey = o => JSON.stringify(o.choice.target);
const pivotKey = o => String(o.choice.pivot_to);

function pickMove(s, gi) {
  const g = G.game, grp = groups(s)[gi], live = liveOpts(s, grp);
  g.step = {s, live, stage: null};
  advance();
}
function advance() {
  const g = G.game, {s, live} = g.step, first = menu(s)[live[0]];
  const targets = distinct(s, live, targetKey);
  if (targets.length > 1 && first.view.target) g.step.stage = 'target';
  else if (distinct(s, live, pivotKey).length > 1 || (first.view.pivot_default && first.choice.pivot_to == null)) g.step.stage = 'pivot';
  else return pick(s, live[0]);
  render();
}
function aimAt(key) {
  const g = G.game, {s, live} = g.step;
  g.step.live = live.filter(k => targetKey(menu(s)[k]) === key);
  g.step.stage = null;
  advance();
}
function aim(n) {
  const g = G.game;
  if (!g.step || g.step.stage !== 'target') return;
  const {s, live} = g.step, hit = live.find(k => menu(s)[k].choice.target && menu(s)[k].choice.target[1] === n);
  if (hit != null) aimAt(targetKey(menu(s)[hit]));
}
function pick(s, k) {
  const g = G.game;
  g.picks[s] = k;
  g.step = null;
  render();
}
function change(s) {
  const g = G.game;
  g.mega[s] = !!menu(s)[g.picks[s]].view.mega;
  g.picks.length = s;                      // this slot, and the ones after it, choose again
  g.step = null;
  render();
}
function showAim() {                       // outline the foes the move can hit, on the field
  const g = G.game, box = $('#field');
  if (!box) return;
  box.querySelectorAll('.fslot.aim').forEach(e => e.classList.remove('aim'));
  if (!g || !g.step || g.step.stage !== 'target') return;
  const {s, live} = g.step;
  for (const k of distinct(s, live, targetKey)) {
    const t = menu(s)[k].choice.target, el = t && box.querySelector(`.fslot[data-s="${t[0]}"][data-n="${t[1]}"]`);
    if (!el) continue;
    el.classList.add('aim');
  }
}

// ---- the hint: a snapshot of the engine's running search, read for my side on request ----
const share = p => (p >= .1 ? `${Math.round(p * 100)}%` : `${(p * 100).toFixed(1)}%`);
function slotPanel(s) {
  const g = G.game, who = menu(s)[0].view.mon, user = menu(s)[0].view.user;
  const tab = g.tab[s] || 'fight', mega = canMega(s)
    ? `<label class="megat ${g.mega[s] ? 'on' : ''}" data-act="mega" data-s="${s}" title="Mega Evolve this Pokémon as it moves">${g.mega[s] ? '✔' : '○'} Mega Evolve</label>` : '';
  let body;
  if (g.step && g.step.stage === 'target') {
    body = `<p class="tag">Click a foe on the field, or pick here</p><div class="cmd">${distinct(s, g.step.live, targetKey).map(k => {
      const o = menu(s)[k], same = g.step.live.filter(j => targetKey(menu(s)[j]) === targetKey(o));
      return `<button class="opt" data-act="aimat" data-key='${esc(targetKey(o))}'>${sprite(o.view.target_species)}<b>${esc(o.view.target)}</b></button>`;
    }).join('')}</div>`;
  } else if (g.step && g.step.stage === 'pivot') {
    body = `<p class="tag">Then send in:</p><div class="cmd">${distinct(s, g.step.live, pivotKey).map(k => {
      const o = menu(s)[k], same = g.step.live.filter(j => pivotKey(menu(s)[j]) === pivotKey(o));
      const card = o.choice.pivot_to != null ? g.node.board[0][o.choice.pivot_to] : g.node.board[0].find(c => c.name === o.view.pivot_default);
      return `<button class="opt" data-act="pivotto" data-k="${k}">${sprite(card.species)}<b>${esc(card.name)}</b>
        <span class="sub2">${card.hp}/${card.max} HP</span></button>`;
    }).join('')}</div>`;
  } else if (tab === 'switch') {
    const sw = menu(s).map((o, k) => [o, k]).filter(([o]) => o.choice.switch != null);
    body = `<div class="cmd">${sw.map(([o, k]) => {
      const card = g.node.board[0][o.choice.switch];
      return `<button class="opt" data-act="pick" data-k="${k}">${sprite(card.species)}<b>${esc(card.name)}</b>
        <span class="sub2">${card.hp}/${card.max} HP</span></button>`;
    }).join('') || '<span class="tag">Nobody to switch to.</span>'}</div>`;
  } else {
    body = `<div class="cmd">${groups(s).map((gr, gi) => {
      const live = liveOpts(s, gr), v = gr.view;
      return `<button class="opt" data-act="move" data-gi="${gi}">${moveChip({move: v.move, type: v.type, cat: v.cat, bp: v.bp})}
        <span class="sub2">PP ${esc(ppOf(user, gr.id))}</span></button>`;
    }).join('')}</div>`;
  }
  const tabs = g.step ? `<button class="btn ghost sm" data-act="cancel">&larr; back</button>`
    : `<span class="tabs"><button class="${tab === 'fight' ? 'on' : ''}" data-act="tab" data-s="${s}" data-v="fight">Fight</button><button class="${
      tab === 'switch' ? 'on' : ''}" data-act="tab" data-s="${s}" data-v="switch">Switch</button></span>`;
  const hintBtn = `<button class="btn ghost sm" data-act="hint" ${g.busy ? 'disabled' : ''}>${g.hint ? 'Hint again' : 'Hint'}</button>`;
  return `<h3>What will ${esc(who)} do?</h3><div class="cmd" style="align-items:center">${tabs}${g.step ? '' : mega}${hintBtn}</div>${hintBlock()}${body}`;
}

const rowKey = pick => pick.join(',');
const rowView = r => r.combo.map((k, s) => menu(s)[k].view);
const cellText = v => (v == null ? '·' : num(v));
const shade = v => (v == null ? '' : `style="background:color-mix(in srgb, ${v >= 0 ? 'var(--me)' : 'var(--foe)'} ${Math.round(Math.min(1, Math.abs(v)) * 45)}%, transparent)"`);
// the turn's Matrix: my rows against its columns, the mean result of each cell (its tries beneath), my pick's row and its
// played column marked
function matrixTable(t) {
  const {row, col} = t.played;
  const head = t.cols.map((c, j) => `<th class="${j === col ? 'played' : ''}" title="${esc(comboText(c.view))}">${share(c.p)}<span>${esc(comboText(c.view))}</span></th>`).join('');
  const body = t.rows.map((r, i) => `<tr class="${i === row ? 'mine' : ''}"><th>${share(r.p)}<span>${esc(comboText(r.view))}</span></th>${
    t.cells[i].map((v, j) => `<td class="${j === col ? 'played' : ''}" ${shade(v)}>${cellText(v)}<i>${t.tries[i][j] || ''}</i></td>`).join('')}</tr>`).join('');
  return `<div class="mxwrap"><table class="mx"><thead><tr><th></th>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}
function hintBlock() {
  const g = G.game, h = g.hint;
  if (!h) return g.hinting ? '<p class="tag">Reading the search…</p>' : '';
  const when = h.stopped_by === 'fixed' ? `as of ${h.iterations.toLocaleString('en-US')} iterations (this case fixes it)`
    : h.stopped_by === 'peek' ? `as of ${kilo(h.iterations)} iterations &middot; ${h.seconds.toFixed(1)} s`
    : `as of ${kilo(h.iterations)} iterations &middot; stopped at its cap`;
  const bars = h.options.map((r, i) => `<button class="hbar" data-act="usepair" data-pair="${rowKey(r.combo)}"><span class="hp">${share(r.p)}</span>
    <span class="hl">${esc(comboText(rowView(r)))}</span><span class="hs">${num(r.score)}${i === h.best ? ' <b class="star">&#9733; best reply</b>' : ''}</span></button>`).join('');
  return `<div class="hint"><div class="hh"><b>MCTS would play for you</b><span class="tag">${when} &middot; value ${num(h.value)}</span></div>${bars}
    <details class="mxbox"><summary>Matrix: my rows against its</summary>${matrixTable(h.table)}</details></div>`;
}
async function hint() {
  const g = G.game;
  g.hinting = true; g.error = ''; render();
  try {
    g.hint = await api('/api/play/hint', {search: g.t.search, state: g.node.state});
    g.hinted.push(g.hint.iterations);
  } catch (e) { g.error = e.message; }
  g.hinting = false;
  render();
}
function usePair(key) {
  const g = G.game, row = g.hint.options.find(r => rowKey(r.combo) === key);
  if (!row) return;
  g.picks = row.combo.slice();
  g.mega = row.combo.map((k, s) => !!menu(s)[k].view.mega);
  g.step = null;
  render();
}

function picksLine() {
  const g = G.game;
  return g.picks.map((k, s) => {
    const o = menu(s)[k];
    return `<div class="pk"><span>${esc(slotText(o.view))}</span><button data-act="change" data-s="${s}">change</button></div>`;
  }).join('') + summaryLine();
}
function summaryLine() {
  const g = G.game;
  if (!g.hint || g.picks.length < slots() || g.picks.some(k => k == null)) return '';
  const row = g.hint.options.find(r => rowKey(r.combo) === rowKey(g.picks));
  return `<div class="pk sum"><b>${esc(comboText(g.picks.map((k, s) => menu(s)[k].view)))}</b>${row ? ` &middot; ${share(row.p)} &middot; ${num(row.score)}` : ' &middot; not among its top six'}</div>`;
}

// the question when one of mine fainted and others wait: one question per empty slot, a button per waiting Pokémon
function replacePanel() {
  const g = G.game, rep = g.rep, k = rep.chosen.length;
  if (k >= rep.options[0].pick.length) return '<p class="tag">Sending in…</p>';
  const left = rep.options.filter(o => rep.chosen.every((c, i) => o.pick[i].switch === c.switch));
  const seen = new Map(left.map(o => [o.pick[k].switch, o]));
  const who = left[0].view[k].mon;
  const done = rep.chosen.map((c, i) => `<div class="pk"><span>${esc(left[0].view[i].switch)} comes in for ${esc(left[0].view[i].mon)}</span></div>`).join('');
  return `<h3>Who comes in for ${esc(who)}?</h3><div class="cmd">${[...seen.values()].map(o => {
    const card = g.node.board[0][o.pick[k].switch];
    return `<button class="opt" data-act="comesin" data-to="${o.pick[k].switch}">${sprite(card.species)}<b>${esc(card.name)}</b>
      <span class="sub2">${card.hp}/${card.max} HP</span><span class="sub2">comes in</span></button>`;
  }).join('')}</div>${done ? `<div class="picks">${done}</div>` : ''}${g.error ? `<p class="err">${esc(g.error)}</p>` : ''}`;
}
function comesIn(to) {
  const g = G.game, rep = g.rep;
  rep.chosen.push({switch: +to});
  const left = rep.options.filter(o => rep.chosen.every((c, i) => o.pick[i].switch === c.switch));
  if (left.length === 1 && rep.chosen.length === left[0].pick.length) return sendReplace(left[0]);
  render();
}
async function sendReplace(option) {
  const g = G.game;
  g.busy = true; g.error = ''; render();
  try {
    const r = await api('/api/play/replace', {state: g.node.state, pick: option.pick});
    const from = g.node.turn;
    g.node = nodeOf(r);
    g.rep = null; g.busy = false;
    g.record.turns[g.record.turns.length - 1].replace = option.pick;
    const line = option.view.map(v => `${v.switch} comes in for ${v.mon}`).join(' + ');
    g.last.comes = line;
    g.log[g.log.length - 1].lines.push(...r.log);
    g.log[g.log.length - 1].comes = line;
    $('#last').dataset.turn = ''; $('#log').dataset.n = '';          // redraw the two cards with it
    playTurn(g.node, nameOf(from), nameOf(from), true);
    render();
    think();
  } catch (e) { g.busy = false; g.error = e.message; g.rep.chosen = []; render(); }
}

function panel() {
  const g = G.game;
  if (g.rep) return replacePanel();
  if (over()) {
    const w = g.node.winner;
    return `<div class="over">${w === 0 ? 'Player 1 wins' : w === 1 ? 'Player 2 wins' : w === -1 ? 'A draw' : 'No winner (turn limit)'}</div>
      <div class="explore-bar"><button data-act="again">Play again</button><span class="tag">back to your team, the next seed (${G.seed + SEED_NEXT})</span></div>`;
  }
  if (g.error && !g.t) return `<p class="err">${esc(g.error)}</p><div class="explore-bar"><button data-act="retry">Try again</button></div>`;
  if (!g.t) return '<p class="tag">Opening the turn…</p>';
  const s = current();
  let h = s == null ? '<h3>Ready?</h3>' : slotPanel(s);
  if (g.picks.length) h += `<div class="picks">${picksLine()}</div>`;
  if (s == null) {
    const key = g.picks.join(','), legal = g.t.pairs.some(p => p.join(',') === key);
    h += `<div class="lockbar"><button class="btn" data-act="lock" ${legal && !g.busy ? '' : 'disabled'}>Lock in</button>
      <span class="${legal ? 'tag' : 'err'}">${g.busy ? 'Locked in.' : legal ? '' : esc(g.t.refusals[key] || "Those picks can't be played together.")}</span></div>`;
  }
  return h + (g.error ? `<p class="err">${esc(g.error)}</p>` : '');
}

// ---- lock in, and what happened ----
async function lock() {
  const g = G.game, picked = g.picks.map((k, s) => menu(s)[k]);
  g.busy = true; g.error = ''; render();
  try {
    const r = await api('/api/play/lock', {search: g.t.search, state: g.node.state, row: picked.map(o => o.choice)});
    const from = g.node.turn;
    g.node = nodeOf(r);
    g.record.turns.push({...r.record, hints: g.hinted || []});
    const you = comboText(picked.map(o => o.view)), them = comboText(r.engine.view);
    g.last = {r, you, them};
    g.log.push({turn: r.record.turn, you, them, lines: r.log, hint: !!(g.hinted && g.hinted.length)});
    g.busy = false; g.t = null;
    g.rep = r.replace ? {options: r.replace.options, chosen: []} : null;
    playTurn(g.node, nameOf(from), nameOf(r.turn), true);
    render();
    think();
  } catch (e) { g.busy = false; g.error = e.message; render(); }
}

function thoughtLine(t) {
  if (t.stopped_by === 'fixed') return `MCTS thought for ${t.iterations.toLocaleString('en-US')} iterations (this case fixes it)`;
  const secs = `${t.seconds.toFixed(1)} s`;
  if (t.stopped_by === 'cap') return `MCTS thought for ${kilo(t.iterations)} iterations · stopped at its ${bytes(D.think.cap_mb)} cap after ${secs}`;
  return `MCTS thought for ${secs} · ${kilo(t.iterations)} iterations · ${bytes(t.tree_mb)} of tree`;
}
function lastCard() {
  const g = G.game, L = g.last;
  if (!L) return '';
  const {r} = L, rv = r.reveal, e = r.engine;
  const bars = rv.options.map(o => `<div class="bar2 ${o.played ? 'played' : ''}"><span>${pctText(o.p)}${o.played ? ' ★' : ''}</span>
    <div class="track"><i style="width:${Math.min(100, o.p * 100)}%"></i><span>${esc(comboText(o.view))}</span></div></div>`).join('');
  const yours = rv.yours ? `Your pick scores ${num(rv.yours.score)} against its mix` : 'Your pick was never tried, so it has no score';
  const best = rv.best ? `; the best reply it found for you, ${esc(comboText(rv.best.view))}, scores ${num(rv.best.score)}.` : '.';
  const how = e.contenders === 1 ? `its top pick (${pctText(e.p)})` : `drawn from its top ${e.contenders} (${pctText(e.p)})`;
  return `<h2>Turn ${r.record.turn}</h2><div class="said"><b>You:</b> ${esc(L.you)}</div>${L.comes ? `<div class="said"><b></b>${esc(L.comes)}</div>` : ''}
    <div class="said"><b>MCTS:</b> ${esc(L.them)}, ${how}</div>
    <div class="thought">${esc(thoughtLine(r.thought))}</div>
    <details><summary>What MCTS was thinking</summary><p class="said">Its value from your side: <b>${num(rv.value)}</b></p>
      <div class="bars">${bars}</div><p class="said">${yours}${best}</p>
      <p class="tag">The Matrix: my rows against its columns, the mean result of each cell and how often it was tried.</p>${matrixTable(rv.table)}</details>`;
}
function logCard() {
  const g = G.game;
  return `<h2>Battle log</h2><div class="blog">${g.log.map(e => `<details><summary>Turn ${e.turn} · ${esc(e.you)} · vs · ${esc(e.them)}${e.comes ? ` · ${esc(e.comes)}` : ''}${e.hint ? ' · <span class="notexp">hint</span>' : ''}</summary><pre>${
    esc(e.lines.join('\n'))}</pre></details>`).join('')}</div>`;
}

// ---- drawing ----
function render() {
  if (G.game) {
    const g = G.game;
    $('#turntitle').textContent = over() ? 'Game over' : `Turn ${g.node.turn + 1} · Player 1 (you) vs Player 2 (MCTS)`;
    const box = $('#panelbox');
    if (box) {
      const compact = !!(g.step && g.step.stage === 'target') && !g.rep;
      box.hidden = !g.shown;
      box.className = `panelbox ${compact ? 'compact' : ''} ${g.hidden ? 'folded' : ''}`;
      const toggle = `<button class="pill" data-act="fold">${g.hidden ? 'Show' : 'Hide'}</button>`;
      box.innerHTML = g.shown ? `<div class="phead">${toggle}</div>${g.hidden ? '' : panel()}` : '';
    }
    const last = $('#last'), log = $('#log');
    last.hidden = !g.last; if (g.last && last.dataset.turn !== String(g.last.r.record.turn)) { last.dataset.turn = g.last.r.record.turn; last.innerHTML = lastCard(); }
    log.hidden = !g.log.length; if (g.log.length) { const n = String(g.log.length); if (log.dataset.n !== n) { log.dataset.n = n; log.innerHTML = logCard(); } }
    showAim();
    return;
  }
  $('#view').innerHTML = teamScreen();
}
function renderCase() {
  if (!D.case) return;
  $('#case').innerHTML = `<div class="card casebox"><details><summary>${esc(D.case.title)}</summary><ol>${D.case.look_for.map(l => `<li>${esc(l)}</li>`).join('')}</ol></details></div>`;
}

function again() {
  G.seed += SEED_NEXT;
  G.game = null; view.key = null; G.saved = '';
  render();
  searchBring().then(render);
}
const act = {
  random: () => randomTeam(), start: begin, save, discard, undo: ({i}) => undo(+i),
  teams: () => { G.game = null; view.key = null; render(); searchBring().then(render); },
  again, retry: () => think(), lock,
  mega({s}) { const g = G.game; g.mega[+s] = !g.mega[+s]; render(); },
  tab({s, v}) { G.game.tab[+s] = v; render(); },
  move({gi}) { const s = current(); pickMove(s, +gi); },
  aimat: ({key}) => aimAt(key),
  pivotto({k}) { const g = G.game, s = g.step.s; pick(s, +k); },
  pick({k}) { pick(current(), +k); },
  cancel() { G.game.step = null; render(); },
  hint, usepair: ({pair}) => usePair(pair),
  fold() { G.game.hidden = !G.game.hidden; render(); },
  comesin: ({to}) => comesIn(to),
  change: ({s}) => change(+s),
};
$('#view').addEventListener('click', e => {
  const b = e.target.closest('[data-act]');
  if (b) { if (!b.disabled && act[b.dataset.act]) act[b.dataset.act]({...b.dataset}); return; }
  if (G.game) return;
  const bring = e.target.closest('[data-bring]');
  if (bring) return toggleBring(+bring.dataset.bring);
  const card = e.target.closest('.mon-card.click');
  if (!card || G.busy) return;
  const i = +card.dataset.i, part = e.target.closest('[data-part]');
  if (part) openCard(i, part.dataset.part, +part.dataset.k || 0);
  else toggleBring(i);
});
addEventListener('keydown', e => {
  if ($('#ed').open || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
  if (G.game && G.game.player) playerKey(G.game.player, e);
});
addEventListener('resize', () => { if (G.game && G.game.player) G.game.player.relayout(); });

renderCase();
if (D.team.new && !D.team.sets.length) randomTeam(); else { render(); searchBring().then(render); }
