// The play page at /new. It draws what the server holds (GET /api/play) and sends my picks; it works out no battle rule:
// the menu, the legal pairs, how effective a move is, why one can't be chosen, who comes in, and what the engine did all
// come from the server.
import {$, D, esc, num, sprite, spriteSrc, moveChip, tyIcon, typeColor} from './chips.js';
import {monCard, DIE} from './board.js';
import {Player, playerKey} from './player.js';
import {roster} from './field.js';
import {cardHtml, cardKey, edit, setHp, panes} from './card.js';

const SEED_NEXT = 1;
const G = {seed: D.seed, bring: [...D.team.bring], error: '', busy: '', game: D.game || null, previewEnd: 0,
  picks: [], mega: [], tab: [], step: null, hint: null, live: null, shown: null, view: null, ratings: {}, rec: null, exp: null, leads: [], real: false};
try { G.real = localStorage.getItem('newPageReal') === '1'; } catch (e) { /* no storage */ }

async function api(path, body) {
  const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  const out = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(out.error || `${r.status} ${r.statusText}`);
  Object.assign(D.sprites, out.sprites || {});
  return out;
}

// ---- words ----
export function slotText(v) {
  if (v.switch) return `${v.mon} ⇄ ${v.switch}`;
  return `${v.mon}${v.mega ? ' (Mega)' : ''} ${v.move}${v.target ? ` → ${v.target}` : ''}${v.charges ? ' (aim unseen)' : ''}${v.pivot ? `, sending in ${v.pivot}` : ''}`;
}
const comboText = views => views.map(slotText).join(' + ');
const pctText = p => `${(p * 100).toFixed(1)}%`;
const share = p => (p >= .1 ? `${Math.round(p * 100)}%` : `${(p * 100).toFixed(1)}%`);
const kilo = n => (n >= 1000 ? `${Math.round(n / 1000)}k` : String(n));
const bytes = mb => (mb >= 1000 ? `${(mb / 1000).toFixed(1)} GB` : `${Math.round(mb)} MB`);
const joinNames = names => (names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`);

// ---- the game, as the page holds it ----
const nodes = () => G.game.nodes;
const last = () => nodes()[nodes().length - 1];
const now = () => G.game.now;
const turns = () => nodes().filter(n => n.mine && !n.preplayed);       // the turns MCTS searched for
const played = () => nodes().filter(n => n.mine);
const over = () => now().kind === 'over';
const apply = reply => {                       // merge the nodes the server sent: from `at` on
  const g = reply.game;
  if (!g) { G.game = null; return; }
  const prior = G.game ? G.game.nodes.slice(0, g.at) : [];
  G.game = {...g, nodes: [...prior, ...g.nodes]};
};

// ---- the team screen ----
function toggleBring(i) {
  const at = G.bring.indexOf(i);
  if (at >= 0) G.bring.splice(at, 1);
  else if (G.bring.length < 4) G.bring.push(i);
  render();
}
async function searchBring() {                 // the engine chooses its four by search while I choose mine
  if (!D.vs.hidden || G.real || D.team.problems.length || D.team.sets.length < 4) return;
  try {
    const r = await api('/api/play/preview', {});
    G.previewEnd = r.left == null ? 0 : Date.now() + r.left * 1000;
  } catch (e) { G.error = e.message; }
}
const waiting = () => {
  const left = Math.ceil((G.previewEnd - Date.now()) / 1000);
  return G.busy === 'Starting…' && D.vs.hidden && left > 0 ? ` · MCTS is still choosing its four (${left} s)` : '';
};
const STAT = ['HP', 'Attack', 'Defense', 'Sp. Atk', 'Sp. Def', 'Speed'];
function natureChips(nature) {                 // the nature's name, then the stat it raises and the one it lowers
  const ud = D.catalog.natures[nature];
  if (!ud) return `<span class="nat">${esc(nature)}</span>`;
  return `<span class="nat">${esc(nature)}</span><span class="ud"><b class="up">&#9650; ${STAT[ud[0]]}</b><b class="dn">&#9660; ${STAT[ud[1]]}</b></span>`;
}
function teamTile(m, badge, cls, attr = '') {  // one Pokémon as a team-preview tile: name and types, ability and nature, four moves, and its picture with its item
  const moves = [0, 1, 2, 3].map(k => { const mv = m.moves[k];
    return mv ? `<span class="tm ${mv.bad ? 'bad' : ''}" style="--ty:${typeColor(mv.type)}"><span class="ti">${tyIcon(mv.type) || ''}</span>${esc(mv.move)}</span>` : '<span class="tm empty"></span>'; }).join('');
  return `<div class="pvt ${cls}" ${attr}>${badge}
    <div class="tl-head"><b>${esc(m.name)}</b><span class="tys">${m.types.map(t => `<span class="tyd" style="background:${typeColor(t)}" title="${esc(t)}">${tyIcon(t)}</span>`).join('')}</span></div>
    <div class="tl-sub"><span class="abil">${esc(m.ability)}</span>${natureChips(m.set.nature)}</div>
    <div class="tl-body"><div class="tl-moves">${moves}</div>
      <div class="tl-pic">${sprite(m.species)}<span class="tl-item">${m.set.item ? `<img src="/itemicon/${encodeURIComponent(m.set.item)}.png" alt="" onerror="this.remove()">` : ''}${m.item ? esc(m.item) : 'no item'}</span></div></div></div>`;
}
function teamScreen() {
  const {cards, sets, problems} = D.team, ready = G.bring.length === 4, full = G.bring.length >= 4;
  const mine = cards.map((m, i) => {
    const n = G.bring.indexOf(i) + 1;
    const badge = n ? `<span class="bnum on" data-bring="${i}" title="click to take it out">${n}</span>`
      : `<span class="bnum off" data-bring="${i}">${full ? 'not bringing' : 'bring'}</span>`;
    return teamTile(m, badge, `me ${n ? 'bringing' : full ? 'out' : ''} ${m.broken ? 'brokenmon' : ''}`, `data-s="0" data-i="${i}"`);
  }).join('');
  const theirs = D.vs.cards.map((m, i) => {
    if (D.vs.hidden || G.real) return teamTile(m, '', 'foe');
    const n = D.vs.bring.indexOf(i) + 1;
    return teamTile(m, n ? `<span class="bnum foe on">${n}</span>` : '<span class="bnum foe off">not bringing</span>', `foe ${n ? 'foebring' : 'out'}`);
  }).join('');
  const names = D.vs.bring.map(i => D.vs.cards[i].name);
  const lead = names.length === 4 ? `${names[0]} and ${names[1]} to lead, then ${names[2]} and ${names[3]}` : joinNames(names);
  const under = ready ? '1 and 2 lead · you choose who comes in when one faints · MCTS sends in its 3, then 4'
    : `bring ${4 - G.bring.length} more: click your Pokémon, or press 1 to 6, in the order you want them`;
  const why = G.busy || (problems.length ? '' : ready ? '' : 'Bring 4 of your Pokémon.');
  return `<div class="card" data-rate="team screen"><h2>Your team and who you bring</h2>
    ${problems.length ? `<div class="problems">${problems.map(p => `<div>${esc(p)}</div>`).join('')}</div>` : ''}
    <div class="boards tiles"><div><div class="side-head"><div class="side-title me">You · ${esc(D.team.name)} <span class="tag">${esc(D.team.path)}</span></div></div>
      <p class="brings">${esc(under)}</p>${mine}</div>
      <div><div class="side-head"><div class="side-title foe">MCTS · ${esc(D.vs.name)}</div></div>
      <p class="brings">${G.real ? 'A real game: say who they led with once it starts. Their back two stay ? until they come in.' : D.vs.hidden ? 'MCTS is choosing its four.' : `MCTS brings: <b>${esc(lead)}</b>`}</p>${theirs}</div></div>
    <div class="startbar"><span class="oppos" data-rate="opponent"><button class="${G.real ? '' : 'on'}" data-act="opp" data-v="0">vs MCTS</button><button class="${G.real ? 'on' : ''}" data-act="opp" data-v="1">A real game</button></span>
      <button class="btn" data-act="start" ${ready && !problems.length && !G.busy && sets.length >= 4 ? '' : 'disabled'}>Start${esc(waiting())}</button>
      <span class="tag">${esc(why)} Enter starts.</span><span class="err">${esc(G.error)}</span></div></div>`;
}
async function begin() {
  G.error = '';
  const tick = setInterval(() => { if (!G.game) render(); }, 1000);
  G.busy = 'Starting…'; render();
  try {
    apply(await api('/api/play/start', {bring: G.bring, seed: G.seed, real: G.real}));
    G.busy = '';
    resetTurn();
    G.shown = null; G.leads = [];
  } catch (e) { G.error = e.message; G.busy = ''; }
  clearInterval(tick);
  render();                                     // the battle screen first: the leads play on its field
  if (G.game && nodes().length) playNode(nodes().length - 1, 'Leads', true);
  syncLive();
}

// ---- the field ----
const nameOf = n => `Turn ${n}`;
let player = null, boxOf = null;
function playNode(i, from, autoplay, onlyReplaced) {
  const n = nodes()[i], field = $('#field');
  if (!field) return;
  if (player) player.stop();
  G.parked = false;
  const arm = (p, once) => { p.once = once; p.onReplay = () => { G.parked = false; paintChoose(); }; paintChoose(); return p; };   // played again by hand: the choices go away again
  const chain = n.replaced ? () => { player = arm(new Player(field, {before: n.replaced.before, arena_before: n.replaced.arena_before, steps: n.replaced.steps}, [nameOf(n.turn), nameOf(n.turn)], autoplay, done)) } : null;
  const done = () => { G.parked = true; render(); };
  if (onlyReplaced && n.replaced) {               // the turn is already on the field: only the one coming in plays
    player = arm(new Player(field, {before: n.replaced.before, arena_before: n.replaced.arena_before, steps: n.replaced.steps}, [nameOf(n.turn), nameOf(n.turn)], autoplay, done));
    boxOf = i;
    return;
  }
  player = arm(new Player(field, {before: n.before, arena_before: n.arena_before, steps: n.steps}, [from, nameOf(n.turn)], autoplay, chain || done), !!chain);
  boxOf = i;
}
function replayMark(i) {                        // a click on the arc also puts the field back at that turn and replays it
  const n = turns()[i] || last(), at = nodes().indexOf(n);
  if (at < 0 || !$('#field')) return;
  playNode(at, n.turn > 1 ? nameOf(n.turn - 1) : 'Leads', true);
}
function resetTurn() { Object.assign(G, {picks: [], mega: [], tab: [], step: null, hint: null, error: '', cur: null}); }
function otherSlot() {                          // Tab: the other Pokémon, if it has not chosen yet
  const s = current();
  if (s == null || slots() < 2) return;
  const o = [...Array(slots()).keys()].find(i => i !== s && G.picks[i] == null);
  if (o != null) { G.cur = o; G.step = null; render(); }
}

// ---- the bar, the arc and the thinking line ----
let poll = null;
function syncLive() {
  clearInterval(poll);
  G.live = null;
  const live = () => G.game && ['choose', 'record'].includes(now().kind);
  if (!live()) return;
  const read = async () => {
    if (!live() || G.busy) return;
    try { G.live = await api('/api/play/value', {}); } catch (e) { return; }
    paintLive();
    if (G.live.stopped_by === 'fixed' || G.live.stopped_by === 'nodes' || G.live.stopped_by === 'budget') clearInterval(poll);
  };
  setTimeout(read, D.think.iterations ? 50 : D.think.floor * 1000 + 50);
  poll = setInterval(read, 1000);
}
const valueNow = () => (over() ? ({0: 1, 1: -1}[last().winner] ?? 0) : G.live ? G.live.value : null);
function arcMarks() {
  const out = turns().map(n => ({v: n.analysis.value, turn: n.turn}));
  const cur = valueNow();
  out.push({v: cur == null ? 0 : cur, turn: nodes().length, now: true, wait: cur == null});
  return out;
}
function topBar() {
  const fb = `<button class="btn ghost sm ratetoggle ${G.rateOn ? 'on' : ''}" data-act="ratetoggle" title="Show 👍 / 👎 on parts of the page, to say what to change">👍👎 Feedback: ${G.rateOn ? 'on' : 'off'}</button><span class="fbnote" id="fbnote">${G.rateOn ? pointsText() : ''}</span>`;
  if (!G.game) return `<span class="title">You <span class="vs">vs</span> MCTS</span>${fb}`;
  const marks = arcMarks();
  const arc = marks.map((m, i) => `<button class="${m.v > .05 ? 'pos' : m.v < -.05 ? 'neg' : ''} ${G.view === i ? 'sel' : ''}" data-act="mark" data-i="${i}"
    style="height:${Math.max(3, Math.round(Math.abs(m.v) * 24) + 4)}px" title="${m.wait ? 'waiting for the search' : `turn ${m.i === undefined ? i + 1 : i + 1}: ${num(m.v)} for you`}"></button>`).join('');
  return `<span class="title" data-rate="top bar">You <span class="vs">vs</span> MCTS</span><span class="arc" data-rate="arc">${arc}</span><span class="think" data-rate="thinking line" id="think">${thinkText()}</span><button class="btn ghost sm theme" data-act="theme" title="Switch between the dark and light page">${document.documentElement.dataset.theme === 'light' ? '🌙 Dark' : '☀ Light'}</button><button class="btn ghost sm restart" data-act="teams" title="Back to the team screen to start a new game">Restart</button>${fb}`;
}
function thinkText() {
  if (!G.game) return '';
  if (over()) return `Game over · ${num(valueNow())}`;
  if (now().kind === 'replace') return 'MCTS paused: choose who comes in';
  if (D.think.iterations) return `MCTS thought for ${D.think.iterations.toLocaleString('en-US')} iterations (this case fixes it)${G.live ? ` · reads ${num(G.live.value)}` : ''}`;
  if (!G.live) return 'MCTS thinking…';
  return `MCTS thinking · ${Math.round(G.live.seconds)} s · ${G.live.iterations.toLocaleString('en-US')} iterations · reads ${num(G.live.value)}`;
}
function evalBar() {
  const v = valueNow(), h = v == null ? 50 : Math.round((v + 1) * 50);
  return `<div class="evalbar" data-rate="evaluation bar" title="MCTS's value from your side"><i style="height:${h}%"></i><b></b><span>${v == null ? '…' : num(v)}</span></div>`;
}
function paintLive() {
  const t = $('#think'); if (t) t.textContent = thinkText();
  const bar = $('.evalbar'); if (bar) bar.outerHTML = evalBar();
  const mx = $('#mxbody'); if (mx && G.view == null) mx.innerHTML = matrixBody();
  const arc = $('#top .arc'); if (arc) arc.outerHTML = `<span class="arc" data-rate="arc">${topBar().match(/<span class="arc"[^>]*>([\s\S]*?)<\/span><span class="think"/)[1]}</span>`;
}

// ---- choosing ----
const menu = s => now().menu[s];
const slots = () => now().menu.length;
const current = () => {
  if (G.cur != null && G.picks[G.cur] == null && G.cur < slots()) return G.cur;
  for (let s = 0; s < slots(); s++) if (G.picks[s] == null) return s;
  return null;
};
const canMega = s => menu(s).some(o => o.view.mega);
const ppOf = (user, id) => { const m = last().board[0][user].moves.find(x => x.id === id); return m ? `${m.pp}/${m.max}` : ''; };
function groups(s) {
  const out = [];
  menu(s).forEach((o, k) => {
    if (o.choice.switch != null) return;
    let g = out.find(x => x.id === o.choice.move);
    if (!g) out.push(g = {id: o.choice.move, view: o.view, opts: []});
    g.opts.push(k);
  });
  // a move the engine won't let me choose still shows, greyed, with its reason
  const user = menu(s)[0].view.user, card = last().board[0][user];
  for (const m of card.moves) if (!out.some(g => g.id === m.id) && now().unusable[s][m.id]) out.push({id: m.id, view: {move: m.move, type: m.type, cat: m.cat, bp: m.bp}, opts: [], why: now().unusable[s][m.id]});
  return out;
}
const liveOpts = (s, g) => {
  const want = !!G.mega[s] && canMega(s), live = g.opts.filter(k => !!menu(s)[k].view.mega === want);
  return live.length ? live : g.opts;
};
const distinct = (s, ks, key) => [...new Map(ks.map(k => [key(menu(s)[k]), k])).values()];
const targetKey = o => JSON.stringify(o.choice.target);
const pivotKey = o => String(o.choice.pivot_to);
const X = {0: '×0', .25: '×¼', .5: '×½', 1: '×1', 2: '×2', 4: '×4'};
const xText = x => X[x] ?? `×${x}`;
function effChip(s, id) {
  const eff = now().eff[s][id];
  if (!eff) return '';
  const cls = x => (x === 0 ? 'zero' : x > 1 ? 'up' : x < 1 ? 'down' : '');
  return eff.map(e => {
    const f = last().board[1][e.i] || {};
    return `<span class="eff ${cls(e.x)}" title="${esc(f.name || '')}: ${xText(e.x)} damage">${f.species ? sprite(f.species) : ''}${esc(f.name || '')} ${xText(e.x)}</span>`;
  }).join(' ');
}
const foeName = i => (last().board[1][i] || {}).name || '';
function pickMove(s, gi) {
  const grp = groups(s)[gi];
  if (!grp.opts.length) return;
  G.step = {s, live: liveOpts(s, grp), stage: null};
  advance();
}
function advance() {
  const {s, live} = G.step, first = menu(s)[live[0]];
  const targets = distinct(s, live, targetKey);
  if (targets.length > 1 && first.view.target) G.step.stage = 'target';
  else if (distinct(s, live, pivotKey).length > 1 || (first.view.pivot_default && first.choice.pivot_to == null)) G.step.stage = 'pivot';
  else return pick(s, live[0]);
  render();
}
function aimAt(key) { const {s, live} = G.step; G.step.live = live.filter(k => targetKey(menu(s)[k]) === key); G.step.stage = null; advance(); }
function aim(n) {
  if (!G.step || G.step.stage !== 'target') return;
  const {s, live} = G.step, hit = live.find(k => menu(s)[k].choice.target && menu(s)[k].choice.target[1] === n);
  if (hit != null) aimAt(targetKey(menu(s)[hit]));
}
function pick(s, k) { G.picks[s] = k; G.step = null; G.cur = null; render(); }
function change(s) { G.mega[s] = !!menu(s)[G.picks[s]].view.mega; G.picks[s] = null; G.cur = s; G.step = null; render(); }
function back() {
  if (G.step) { G.step = null; render(); return; }
  const filled = G.picks.map((k, i) => (k == null ? -1 : i)).filter(i => i >= 0).pop();
  if (filled != null) change(filled);
}
function showAim() {
  const box = $('#field'); if (!box) return;
  box.querySelectorAll('.fslot.aim').forEach(e => e.classList.remove('aim'));
  if (!G.step || G.step.stage !== 'target') return;
  const {s, live} = G.step;
  for (const k of distinct(s, live, targetKey)) {
    const t = menu(s)[k].choice.target, el = t && box.querySelector(`.fslot[data-s="${t[0]}"][data-n="${t[1]}"]`);
    if (el) el.classList.add('aim');
  }
}

let keyN = 0;
const keyed = html => { keyN++; return html.replace('<!--k-->', `<kbd class="key">${keyN}</kbd>`); };
function slotPanel(s) {
  keyN = 0;
  const who = menu(s)[0].view.mon, user = menu(s)[0].view.user, tab = G.tab[s] || 'fight';
  const mega = canMega(s) ? `<label class="megat ${G.mega[s] ? 'on' : ''}" data-act="mega" data-s="${s}" title="Mega Evolve this Pokémon as it moves (M)">${G.mega[s] ? '✔' : '○'} Mega Evolve</label>` : '';
  let body;
  if (G.step && G.step.stage === 'target') {
    body = `<p class="tag">Click a foe on the field, or pick here</p><div class="cmd">${distinct(s, G.step.live, targetKey).map(k => {
      const o = menu(s)[k];
      return keyed(`<button class="opt" data-act="aimat" data-key='${esc(targetKey(o))}'><!--k-->${sprite(o.view.target_species)}<b>${esc(o.view.target)}</b></button>`);
    }).join('')}</div>`;
  } else if (G.step && G.step.stage === 'pivot') {
    body = `<p class="tag">Then send in:</p><div class="cmd">${distinct(s, G.step.live, pivotKey).map(k => {
      const o = menu(s)[k];
      const card = o.choice.pivot_to != null ? last().board[0][o.choice.pivot_to] : last().board[0].find(c => c.name === o.view.pivot_default);
      return keyed(`<button class="opt" data-act="pivotto" data-k="${k}"><!--k-->${sprite(card.species)}<b>${esc(card.name)}</b><span class="sub2">${card.hp}/${card.max} HP</span></button>`);
    }).join('')}</div>`;
  } else if (tab === 'switch') {
    const sw = menu(s).map((o, k) => [o, k]).filter(([o]) => o.choice.switch != null);
    body = `<div class="cmd">${sw.map(([o, k]) => {
      const card = last().board[0][o.choice.switch];
      return keyed(`<button class="opt" data-act="pick" data-k="${k}"><!--k-->${sprite(card.species)}<b>${esc(card.name)}</b><span class="sub2">${card.hp}/${card.max} HP</span></button>`);
    }).join('') || '<span class="tag">Nobody to switch to.</span>'}</div>`;
  } else {
    body = `<div class="cmd">${groups(s).map((gr, gi) => {
      const v = gr.view;
      if (gr.why) return `<button class="opt no" disabled title="${esc(gr.why)}">${moveChip({move: v.move, type: v.type, cat: v.cat, bp: v.bp})}<span class="why">${esc(gr.why)}</span></button>`;
      return keyed(`<button class="opt" data-act="move" data-gi="${gi}"><!--k-->${moveChip({move: v.move, type: v.type, cat: v.cat, bp: v.bp})}
        <span class="sub2">PP ${esc(ppOf(user, gr.id))} ${effChip(s, gr.id)}</span></button>`);
    }).join('')}</div>`;
  }
  const tabs = G.step ? `<button class="btn ghost sm" data-act="cancel">&larr; back</button>`
    : `<span class="tabs"><button class="${tab === 'fight' ? 'on' : ''}" data-act="tab" data-s="${s}" data-v="fight">Fight</button><button class="${tab === 'switch' ? 'on' : ''}" data-act="tab" data-s="${s}" data-v="switch">Switch</button></span>`;
  const other = slots() > 1 ? `<button class="btn ghost sm" data-act="other" title="the other Pokémon (Tab)">Tab: other</button>` : '';
  return `<h3>What will ${esc(who)} do?</h3><div class="cmdbar">${tabs}${G.step ? '' : mega}${other}</div>${body}`;
}
function picksLine() {
  return G.picks.map((k, s) => (k == null ? '' : `<div class="pk"><span>${esc(slotText(menu(s)[k].view))}</span><button data-act="change" data-s="${s}">change</button></div>`)).join('') + summaryLine();
}
function summaryLine() {
  if (!G.hint || G.picks.length < slots() || G.picks.some(k => k == null)) return '';
  const row = G.hint.options.find(r => r.picks.join(',') === G.picks.join(','));
  return `<div class="pk sum"><b>${esc(comboText(G.picks.map((k, s) => menu(s)[k].view)))}</b>${row ? ` &middot; ${share(row.p)} &middot; ${num(row.score)}` : ' &middot; not among its top six'}</div>`;
}
function replacePanel() {
  const n = now(), chosen = G.chosen || (G.chosen = []), k = chosen.length;
  if (k >= n.options[0].pick.length) return '<p class="tag">Sending in…</p>';
  const left = n.options.map((o, i) => [o, i]).filter(([o]) => chosen.every((c, i) => o.pick[i].switch === c));
  const seen = new Map(left.map(([o, i]) => [o.pick[k].switch, [o, i]]));
  const who = left[0][0].view[k].mon;
  const done = chosen.map((c, i) => `<div class="pk"><span>${esc(left[0][0].view[i].switch)} comes in for ${esc(left[0][0].view[i].mon)}</span></div>`).join('');
  keyN = 0;
  return `<h3>Who comes in for ${esc(who)}?</h3><div class="cmd">${[...seen.values()].map(([o]) => {
    const card = last().board[0][o.pick[k].switch];
    return keyed(`<button class="opt" data-act="comesin" data-to="${o.pick[k].switch}"><!--k-->${sprite(card.species)}<b>${esc(card.name)}</b><span class="sub2">${card.hp}/${card.max} HP</span><span class="sub2">comes in</span></button>`);
  }).join('')}</div>${done ? `<div class="picks">${done}</div>` : ''}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
async function comesIn(to) {
  const chosen = G.chosen || (G.chosen = []);
  chosen.push(+to);
  const n = now(), left = n.options.map((o, i) => [o, i]).filter(([o]) => chosen.every((c, i) => o.pick[i].switch === c));
  if (left.length === 1 && chosen.length === left[0][0].pick.length) return sendReplace(left[0][1]);
  render();
}
async function sendReplace(index) {
  G.busy = 'Sending in…'; G.error = ''; render();
  try {
    const before = nodes().length - 1;
    apply(await api('/api/play/replace', {pick: index}));
    G.chosen = null; G.busy = '';
    playNode(before, nameOf(last().turn), true, true);
    resetTurn(); G.view = null;
  } catch (e) { G.busy = ''; G.error = e.message; G.chosen = null; }
  render(); syncLive();
}
// ---- a real game: who they led with, and after I lock in, what happened ----
const seenSix = () => {                         // their six, the ones that have shown themselves
  const known = new Set(nodes().length ? last().board[1].filter(m => m.name !== '?').map(m => m.species) : []);
  return D.vs.sets.map((set, i) => ({i, name: D.vs.cards[i].name, species: set.species, seen: known.has(set.species)}));
};
function leadsPanel() {
  keyN = 0;
  const six = seenSix(), picked = G.leads;
  return `<h3>Who did they lead with?</h3><div class="cmd">${six.map(m => keyed(`<button class="opt ${picked.includes(m.i) ? 'sel' : ''}" data-act="leadpick" data-i="${m.i}"><!--k-->${sprite(m.species)}<b>${esc(m.name)}</b></button>`)).join('')}</div>
    <div class="lockbar"><button class="btn" data-act="begin" ${picked.length === 2 ? '' : 'disabled'}>Begin</button><span class="tag">pick two</span></div>${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
async function begin2() {
  G.busy = 'Starting…'; G.error = ''; render();
  try {
    apply(await api('/api/play/leads', {leads: G.leads}));
    G.busy = ''; G.leads = [];
    playNode(nodes().length - 1, 'Leads', true);
  } catch (e) { G.error = e.message; G.busy = ''; }
  render(); syncLive();
}
const actors = () => [0, 1].flatMap(side => last().board[side].filter(m => m.active).map(m => ({side, slot: m.slot, name: m.name, species: m.species})));
const same = (a, b) => a.side === b[0] && a.slot === b[1];
function recStart() {
  const n = now(), mineSwitch = n.mine.filter(c => c.switch != null).map(c => [c.side, c.slot]);
  // order: who acted, as said; done: how many of their cards I have confirmed; hand: which places I picked myself
  G.rec = {theirs: [], mega: {}, order: [...mineSwitch], hand: [], done: 0, ended: false, told: {}, fixes: {}, sends: {}, megaAsked: false, sel: null, typed: '', pane: 0, more: false, asked: {}, using: null};
  G.exp = null;
}
const recBody = () => ({theirs: theirSlots().map(i => G.rec.theirs[i] ?? null), mega: G.rec.mega, order: G.rec.order, told: G.rec.told, fixes: G.rec.fixes, sends: G.rec.sends});
let asking = 0, expTimer = null;
async function recExpect() {                    // only the newest answer counts
  const mine = ++asking, rec = G.rec;
  clearTimeout(expTimer); expTimer = null;
  G.expBusy = true;
  try {
    const out = await api('/api/play/expect', recBody());
    if (mine !== asking || rec !== G.rec) return;
    G.exp = out; G.error = '';
  } catch (e) { if (mine !== asking) return; G.error = e.message; }
  G.expBusy = false;
  G.expStale = false;
  render();
}
function recChanged(wait) {                     // what I said changed: show it at once, ask the engine shortly after
  asking++;
  G.expStale = true;
  clearTimeout(expTimer);
  expTimer = setTimeout(recExpect, wait || 0);
  render();
}
const theirSlots = () => now().menu.map((_, s) => s);
const canMegaTheirs = s => now().menu[s].some(o => o.choice.mega);
const keyOf = o => `${o[0]},${o[1]}`;
const actorOf = o => actors().find(a => same(a, o)) || {name: '?', species: ''};
const cardOf = key => G.exp && G.exp.cards.find(c => c.key === key);
function stateAfter(done) {                     // the field as my confirmed cards left it, or null at the turn's start
  for (let i = done - 1; i >= 0; i--) { const c = cardOf(keyOf(G.rec.order[i])); if (c) return c; }
  return null;
}
const monAt = (card, o) => card && card.mons.find(m => m.side === o[0] && m.slot === o[1]);
const downed = (card, o) => !!card && (!monAt(card, o) || monAt(card, o).hp <= 0);
// Where the record stands: which question is next.
function recStep() {
  const r = G.rec;
  if (theirSlots().some(canMegaTheirs) && !r.megaAsked) return {ask: 'mega'};
  if (!G.exp) return {ask: 'wait'};
  const before = stateAfter(r.done);
  if (r.done < r.order.length) {
    const o = r.order[r.done], flinched = (monAt(before, o) || {}).flinched;
    const card = cardOf(keyOf(o)), able = card && card.draws.find(d => d.key.startsWith('able|'));
    if (able && !r.asked[keyOf(o)]) return {ask: 'able', o, draw: able};            // before what it used: could it move?
    if (able && !able.value) return {ask: 'card', o, card, stuck: true};
    if (o[0] === 1 && r.theirs[o[1]] == null && !flinched && !downed(before, o) && now().menu[o[1]]) return {ask: 'move', o};
    return {ask: 'card', o, card};
  }
  const won = G.exp.winner != null && !cardOf('end');
  const left = won ? [] : actors().filter(a => !r.order.some(o => same(a, o)) && !downed(before, [a.side, a.slot]));
  if (left.length > 1) {                          // the engine's own order, by priority and Speed, is the suggestion
    const keys = G.exp.cards.map(c => c.key), rank = a => { const i = keys.indexOf(`${a.side},${a.slot}`); return i < 0 ? keys.length : i; };
    return {ask: 'who', left, guess: [...left].sort((a, b) => rank(a) - rank(b))};
  }
  if (left.length === 1) { r.order.push([left[0].side, left[0].slot]); return recStep(); }     // only one can be next
  if (!r.ended && cardOf('end')) return {ask: 'card', o: null, card: cardOf('end')};
  return {ask: 'done'};
}
function recLog() {                              // the turn so far, a line per action; any of them reopens it
  const r = G.rec;
  const lines = r.order.slice(0, r.done).map((o, i) => {
    const card = cardOf(keyOf(o));
    const unsaid = o[0] === 1 && r.theirs[o[1]] == null && card && card.draws.some(d => d.key.startsWith('able|') && !d.value);   // its stand-in's name is not what it did
    return `<button class="rline side${o[0]}" data-act="recopen" data-i="${i}"><b>${i + 1} ${esc(actorOf(o).name)}</b> ${esc(unsaid ? "couldn't move" : card ? card.lines.join(' · ') || 'nothing happened' : "didn't get to move")}</button>`;
  });
  if (r.ended && cardOf('end')) lines.push(`<button class="rline" data-act="recopen" data-i="end"><b>End of turn</b> ${esc(cardOf('end').lines.join(' · ') || 'nothing happened')}</button>`);
  return lines.length ? `<div class="rlines">${lines.join('')}</div>` : '';
}
// What theirs used: the move first (a switch is one button each), then, when it matters, at whom.
function usedButtons(s) {
  const r = G.rec, menu = now().menu[s], mega = !!r.mega[s], matching = menu.some(o => !!o.choice.mega === mega);
  const opts = menu.map((o, k) => [o, k]).filter(([o]) => !matching || !!o.choice.mega === mega);
  const chip = o => moveChip({move: o.view.move, type: o.view.type, cat: o.view.cat, bp: o.view.bp});
  // options that read the same (Helping Hand, a move on the user) are one choice
  const alike = list => [...new Map(list.map(x => [`${x[0].view.target}|${x[0].view.target_side}|${x[0].view.pivot}`, x])).values()];
  const picked = alike(opts.filter(([o]) => o.choice.move && o.choice.move === r.using));
  if (picked.length) {
    return `<div class="rtitle">${chip(picked[0][0])}<span>at whom?</span></div><div class="cmd">${picked.map(([o, k]) => {
      const v = o.view, side = v.target_side == null ? '' : `side${v.target_side}`;
      return keyed(`<button class="opt ${side}" data-act="recsay" data-s="${s}" data-k="${k}"><!--k-->${v.target_species ? sprite(v.target_species) : ''}<b>${esc(v.target || 'no target')}</b>${v.pivot ? `<span class="sub2">then ${esc(v.pivot)}</span>` : ''}${
        side ? `<span class="sub2 ${v.target_side ? 'foename' : 'myname'}">${v.target_side ? 'theirs' : 'yours'}</span>` : ''}</button>`);
    }).join('')}</div>`;
  }
  const moves = new Map();
  for (const [o, k] of opts) {
    const key = o.choice.move || `switch ${k}`;
    if (!moves.has(key)) moves.set(key, []);
    moves.get(key).push([o, k]);
  }
  return `<div class="cmd">${[...moves.values()].map(list => {
    const [o, k] = list[0];
    if (!o.choice.move) return keyed(`<button class="opt" data-act="recsay" data-s="${s}" data-k="${k}"><!--k--><b>⇄ ${esc(o.view.switch)}</b></button>`);
    const act = alike(list).length > 1 ? `data-act="recuse" data-move="${esc(o.choice.move)}"` : `data-act="recsay" data-s="${s}" data-k="${k}"`;
    return keyed(`<button class="opt" ${act}><!--k-->${chip(o)}${o.view.mega ? '<span class="sub2">(Mega)</span>' : ''}</button>`);
  }).join('')}</div>`;
}
function recordPanel() {
  keyN = 0;
  const n = now();
  if (!G.rec) recStart();
  const r = G.rec;
  if (!G.exp && !G.expBusy && !expTimer) recExpect();
  let html = `<h3>${esc(n.picks.map(slotText).join(' + '))} <span class="tag">locked in</span></h3>`;
  const step = recStep(), canUndo = r.order.length || r.megaAsked;
  if (step.ask === 'mega') {
    const theirActors = actors().filter(a => a.side === 1);
    const megaSlots = theirSlots().filter(canMegaTheirs);
    html += `<p class="tag">Before anyone moved</p><div class="cmd">${megaSlots.map(s => keyed(`<button class="opt side1 ${r.mega[s] ? 'picked' : ''}" data-act="recmega" data-s="${s}"><!--k-->${sprite((theirActors[s] || {}).species)}<b>${r.mega[s] ? '✔ Mega Evolved' : 'Mega Evolve'}</b><span class="sub2">their ${esc((theirActors[s] || {}).name || '')}</span></button>`)).join('')}</div><div class="lockbar"><button class="btn" data-act="recmegadone" data-enter="1">${megaSlots.some(s => r.mega[s]) ? 'Next' : 'No Mega'}</button><span class="tag">Enter</span></div>`;
    return html + unlockBtn();
  }
  if (step.ask === 'wait') return html + '<p class="tag">Working out what the engine has happen…</p>' + unlockBtn();
  html += recLog();
  if (step.ask === 'who') {
    html += `<p class="tag">${r.done ? 'Who moved next?' : 'Who moved first?'}</p><div class="cmd inorder">${step.guess.map((a, i) =>
      keyed(`<button class="opt side${a.side} ${i ? '' : 'likely'}" data-act="recorder" data-side="${a.side}" data-slot="${a.slot}" ${i ? '' : 'data-enter="1"'}><!--k-->${sprite(a.species)}<b>${esc(a.name)}</b><span class="sub2 ${a.side ? 'foename' : 'myname'}">${a.side ? 'theirs' : 'yours'}</span></button>`)).join('')}</div>`;
  } else if (step.ask === 'able') {
    const a = actorOf(step.o), button = (v, text, extra) => keyed(`<button class="opt side${step.o[0]}" data-act="recable" data-v="${v}" ${extra}><!--k--><b>${text}</b></button>`);
    const yes = step.draw.value;                     // Enter takes the engine's likely answer
    html += `<p class="tag">Was <b class="${step.o[0] ? 'foename' : 'myname'}">${step.o[0] ? 'their' : 'your'} ${esc(a.name)}</b> able to move?</p><div class="cmd">${button(1, 'It moved', yes ? 'data-enter="1"' : '')}${button(0, "It couldn't move", yes ? '' : 'data-enter="1"')}</div>`;
  } else if (step.ask === 'move') {
    html += `<p class="tag">What did <b class="foename">their ${esc(actorOf(step.o).name)}</b> use?</p>${usedButtons(step.o[1])}`;
  } else if (step.ask === 'card') {
    const who = step.o && actorOf(step.o);
    if (step.stuck && step.o[0] === 1 && r.theirs[step.o[1]] == null) step.card = {...step.card, lines: [`${who.name} couldn't move`]};
    if (!step.card) html += `<p class="tag">${esc(who.name)} didn't get to move.</p>`;
    else html += cardHtml(r, step.card, step.o ? `${r.done + 1} · <span class="${step.o[0] ? 'foename' : 'myname'}">${step.o[0] ? 'Their' : 'Your'} ${esc(who.name)}</span>` : 'End of turn');
    html += `<div class="lockbar"><button class="btn" data-act="recnext" data-enter="1" ${G.expStale ? 'disabled' : ''}>Next</button><span class="tag">Enter</span>${
      step.o && step.o[0] === 1 && r.theirs[step.o[1]] != null ? '<button class="btn ghost sm" data-act="recredo">It used something else</button>' : ''}</div>`;
  } else {
    const e = G.exp;
    html += e.sends.map(q => `<p class="tag">Who did they send in?</p><div class="cmd">${q.options.map(i => keyed(`<button class="opt ${r.sends[q.slot] === i ? 'sel' : ''}" data-act="recsend" data-slot="${q.slot}" data-i="${i}"><!--k--><b>${esc(sendName(i))}</b></button>`)).join('')}</div>`).join('');
    if (e.first_out.length) {
      const six = seenSix().filter(m => !m.seen);
      html += e.first_out.map(() => `<p class="tag">First time out: which of theirs is it?</p><div class="cmd">${six.map(m => keyed(`<button class="opt" data-act="recreveal" data-species="${esc(m.species)}"><!--k-->${sprite(m.species)}<b>${esc(m.name)}</b><span class="sub2">first time out</span></button>`)).join('')}</div>`).join('');
    }
    const waiting = e.sends.some(q => r.sends[q.slot] == null);
    html += `<div class="lockbar"><button class="btn" data-act="recdone" data-enter="1" ${G.busy || G.expStale || waiting ? 'disabled' : ''}>Done</button><span class="tag">${waiting ? 'Say who they sent in first.' : "That's the turn. Check it, then Done."}</span></div>`;
  }
  return html + unlockBtn(canUndo ? 'recundo' : null);
}
const sendName = i => { const m = last().board[1][i]; return m && m.name !== '?' ? m.name : 'a Pokémon not seen yet'; };
const unlockBtn = (undo) => `<div class="cmd">${undo ? `<button class="btn ghost sm" data-act="${undo}">Esc: back</button>` : ''}<button class="btn ghost sm" data-act="unlock">Change my picks</button></div>${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
function recUndo() {                             // one step back: the end, then a move said, a Pokémon placed, a card confirmed
  const r = G.rec, switches = now().mine.filter(c => c.switch != null).length;
  r.sel = null; r.typed = '';
  if (r.using) { r.using = null; return; }
  if (r.more) { r.more = false; return; }
  if (r.pane > 0) { r.pane--; return; }                        // the pane before, on the same card
  if (r.ended) { r.ended = false; return; }
  const o = r.order[r.done];
  if (o && r.asked[keyOf(o)] && !(o[0] === 1 && r.theirs[o[1]] != null)) { delete r.asked[keyOf(o)]; return; }
  if (o && o[0] === 1 && r.theirs[o[1]] != null) { r.theirs[o[1]] = null; recChanged(); return; }
  if (o && r.hand.includes(keyOf(o))) { r.hand = r.hand.filter(k => k !== keyOf(o)); r.order.length = r.done; recChanged(); return; }
  if (r.done > 0) { if (r.done >= switches) r.order.length = Math.max(r.done, switches); r.done--; return; }
  r.order.length = switches; r.megaAsked = false;
}
// the card on screen, if one is
function openStep() {
  return G.game && G.rec && G.exp && now().kind === 'record' ? recStep() : null;
}
function openCard() {
  const step = openStep();
  return step && step.ask === 'card' ? step : null;
}
async function recAct(name, data) {
  const r = G.rec, step = openStep();
  if (name === 'recmega') { r.mega[data.s] = !r.mega[data.s]; recChanged(); return; }
  if (name === 'recmegadone') r.megaAsked = true;
  else if (name === 'recorder') { const o = [+data.side, +data.slot]; r.order.push(o); r.hand.push(keyOf(o)); r.sel = null; recChanged(); return; }
  else if (name === 'recable') { r.told[step.draw.key] = data.v === '1'; r.asked[keyOf(step.o)] = true; recChanged(); return; }
  else if (name === 'recuse') r.using = data.move;
  else if (name === 'recsay') { r.using = null; r.theirs[+data.s] = +data.k; recChanged(); return; }
  else if (name === 'recredo') { r.pane = 0; r.more = false; r.theirs[step.o[1]] = null; delete r.fixes[keyOf(step.o)]; recChanged(); return; }
  else if (name === 'recnext') {
    if (G.expStale) return;
    r.sel = null; r.typed = ''; r.more = false;
    if (step.card && r.pane < panes(step.card).length - 1) r.pane++;
    else { r.pane = 0; if (step.o) r.done++; else r.ended = true; }
  } else if (name === 'recopen') { r.using = null; if (data.i !== 'end') r.done = +data.i; r.ended = false; r.sel = null; r.typed = ''; r.pane = 0; r.more = false; }
  else if (name === 'recmore') { r.more = !r.more; r.typed = ''; }
  else if (name === 'recundo') recUndo();
  else if (name === 'recsel') { if (r.sel === data.ref) return; r.sel = data.ref; r.typed = ''; }
  else if (name === 'recsend') { r.sends[+data.slot] = +data.i; recChanged(); return; }
  else if (name === 'recreveal') {
    try { apply(await api('/api/play/reveal', {species: data.species})); G.rec = null; G.exp = null; } catch (e) { G.error = e.message; }
  } else if (step && step.ask === 'card' && step.card && edit(r, step.card, name, data)) { recChanged(150); return; }
  render();
}
function recKey(e) {                             // true when the key was the record's
  if (!G.game || !G.rec || now().kind !== 'record') return false;
  const enter = $('#choose [data-enter]');
  if (e.key === 'Enter') { e.preventDefault(); if (enter && !enter.disabled) enter.click(); return true; }
  const step = openCard();
  if (step && step.card) {
    const did = cardKey(G.rec, step.card, e);
    if (did) { e.preventDefault(); if (did === 'look') render(); else recChanged(did === 'edit' ? 250 : 0); return true; }
  }
  if (e.key === 'Escape' || e.key === 'Backspace') { e.preventDefault(); recAct('recundo', {}); return true; }
  if (e.key === 'm' || e.key === 'M') { const b = $('#choose [data-act="recmega"]'); if (b) b.click(); return true; }
  if (/^[1-9]$/.test(e.key)) { const b = [...document.querySelectorAll('#choose .opt')][+e.key - 1]; if (b) b.click(); return true; }
  return true;
}
async function recDone() {
  G.busy = 'Playing'; G.error = ''; render();
  try {
    const from = last().turn;
    apply(await api('/api/play/record', recBody()));
    G.busy = ''; G.rec = null; G.exp = null; G.view = null;
    resetTurn();
    playNode(nodes().length - 1, nameOf(from), true);
  } catch (e) { G.busy = ''; G.error = e.message; }
  render(); syncLive();
}
async function unlock() {
  try { apply(await api('/api/play/unlock', {})); G.rec = null; G.exp = null; } catch (e) { G.error = e.message; }
  render();
}

function choosePanel() {
  if (!G.game) return '';
  if (G.parked === false) return '';           // the choices wait until the animation has ended
  const n = now();
  if (n.kind === 'leads') return leadsPanel();
  if (n.kind === 'record') return recordPanel();
  if (n.kind === 'over') {
    const w = n.winner;
    return `<div class="over">${w === 0 ? 'You win' : w === 1 ? 'MCTS wins' : w === -1 ? 'A draw' : 'No winner (turn limit)'}</div>
      ${G.game.saved ? `<p class="tag" data-rate="saved line">${G.game.saved.at ? `Saved to ${esc(G.game.saved.at)}` : esc(G.game.saved.error)}</p>` : ''}
      <div class="explore-bar"><button data-act="again">Play again</button><span class="tag">the same teams, the next seed (${G.seed + SEED_NEXT})</span></div>`;
  }
  if (n.kind === 'replace') return replacePanel();
  const s = current();
  let h = s == null ? '<h3>Ready?</h3>' : slotPanel(s);
  if (G.picks.some(k => k != null)) h += `<div class="picks">${picksLine()}</div>`;
  if (s == null) {
    const key = G.picks.join(','), legal = n.pairs.some(p => p.join(',') === key);
    h += `<div class="lockbar"><button class="btn" data-act="lock" ${legal && !G.busy ? '' : 'disabled'}>Lock in</button>
      <span class="${legal ? 'tag' : 'err'}">${G.busy ? 'Locked in.' : legal ? 'Enter locks in' : esc(n.refused[key] || "Those picks can't be played together.")}</span></div>`;
  }
  return h + (G.error ? `<p class="err">${esc(G.error)}</p>` : '');
}
async function lock() {
  G.busy = 'Locking in'; G.error = ''; render();
  try {
    const from = last().turn;
    apply(await api('/api/play/lock', {picks: G.picks}));
    G.busy = ''; G.chosen = null; G.view = null; G.rec = null; G.exp = null;
    if (now().kind === 'record') { render(); syncLive(); return; }
    resetTurn();
    playNode(nodes().length - 1, nameOf(from), true);
  } catch (e) { G.busy = ''; G.error = e.message; }
  render(); syncLive();
}
async function hint() {
  G.error = ''; render();
  try { G.hint = await api('/api/play/hint', {}); } catch (e) { G.error = e.message; }
  render();
}
function usePair(key) {
  const row = G.hint.options.find(r => r.picks.join(',') === key);
  if (!row) return;
  G.picks = row.picks.slice();
  G.mega = row.picks.map((k, s) => !!menu(s)[k].view.mega);
  G.step = null;
  render();
}

// ---- the side column ----
const rowText = r => comboText(r.view);
const mini = sp => `<img class="mini" src="${spriteSrc(sp)}" alt="">`;
function slotPic(v) {
  if (v.switch) return `<span class="sl">${mini(v.species)}<em>⇄</em>${mini(v.to)}</span>`;
  return `<span class="sl">${mini(v.species)}${v.mega ? '<sup>M</sup>' : ''}<b>${esc(v.move)}</b>${v.target_species ? `<em>→</em>${mini(v.target_species)}` : v.target ? `<em>→ ${esc(v.target)}</em>` : ''}${
    v.charges ? '<em>?</em>' : ''}${v.pivot ? `<em>↩ ${esc(v.pivot)}</em>` : ''}</span>`;
}
const pics = r => r.view.map(slotPic).join('');
const shade = v => (v == null ? '' : `style="background:color-mix(in srgb, ${v >= 0 ? 'var(--good)' : 'var(--red)'} ${Math.round(Math.min(1, Math.abs(v)) * 55)}%, transparent)"`);
function matrixTable(t) {
  const {row, col} = t.played;
  const head = t.cols.map((c, j) => `<th class="${j === col ? 'played' : ''}" title="${esc(rowText(c))}"><b class="pct">${share(c.p)}</b>${pics(c)}</th>`).join('');
  const body = t.rows.map((r, i) => `<tr class="${i === row ? 'mine' : ''}"><th title="${esc(rowText(r))}"><b class="pct">${share(r.p)}</b>${pics(r)}</th>${
    t.cells[i].map((v, j) => `<td class="${j === col ? 'played' : ''}" ${shade(v)}>${v == null ? '·' : num(v)}<i>${t.tries[i][j] || ''}</i></td>`).join('')}</tr>`).join('');
  return `<div class="mxwrap"><table class="mx"><thead><tr><th></th>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}
function matrixBody() {
  if (G.view != null) {
    const n = turns()[G.view];
    return n ? matrixTable(n.analysis.table) : '<p class="tag">That state is the one you are choosing in.</p>';
  }
  if (over()) { const t = turns(); return t.length ? matrixTable(t[t.length - 1].analysis.table) : ''; }
  if (!G.live) return '<p class="tag">MCTS is still thinking…</p>';
  return matrixTable(G.live.table);
}
function matrixCard() {
  if (!G.game) return '';
  const k = G.view != null ? G.view + 1 : turns().length + 1;
  const title = G.view != null ? `What MCTS thought · turn ${k}` : over() ? 'What MCTS thought · last turn' : `What MCTS thinks · turn ${k} (searching)`;
  return `<div class="card mxcard" data-rate="matrix panel"><h2>${title}</h2><div id="mxbody">${matrixBody()}</div></div>`;
}
function thoughtLine(t) {
  if (t.stopped_by === 'fixed') return `MCTS thought for ${t.iterations.toLocaleString('en-US')} iterations (this case fixes it)`;
  const secs = `${t.seconds.toFixed(1)} s`;
  if (t.stopped_by === 'cap') return `MCTS thought for ${kilo(t.iterations)} iterations · stopped at its ${bytes(D.think.cap_mb)} cap after ${secs}`;
  return `MCTS thought for ${secs} · ${kilo(t.iterations)} iterations · ${bytes(t.tree_mb)} of tree`;
}

// ---- drawing ----
function battleScreen() {
  const caseBox = '';
  return `${caseBox}<div class="stagewrap"><div class="stagegrid"><div><div class="stage" data-rate="field">${evalBar()}<div id="field"></div></div>
    <p class="keys">Keys: a number presses what shows it · Esc or Backspace goes back · Tab, the other Pokémon · Enter locks in · F, S and M press Fight, Switch and Mega</p></div>
    </div>${matrixCard()}</div>`;
}
function setRoster() {                         // the six of each side, and who has shown up so far
  roster.sides = [D.team.sets.map(s => s.species), D.vs.sets.map(s => s.species)];
  roster.seen = [new Set(), new Set()];
  for (const n of nodes()) for (const b of [n.before, ...n.steps.map(st => st.board)]) [0, 1].forEach(s => b[s].forEach(m => { if (m.active) roster.seen[s].add(m.species); }));
}
function paintChoose() {                       // the choose window lives under the field, in the player's own box
  let box = $('#choose');
  if (!box) {
    const host = $('.choosehost') || $('#field').insertAdjacentElement('beforeend', Object.assign(document.createElement('div'), {className: 'choosehost'}));
    host.innerHTML = '<div class="choosebox" data-rate="choose window" id="choose"></div>';
    box = $('#choose');
  }
  box.innerHTML = G.game ? choosePanel() : '';
  paintRatings();
}
let drawn = null;
function render() {
  $('#top').innerHTML = topBar();
  if (G.game) setRoster();
  if (!G.game) { drawn = null; player = null; $('#view').innerHTML = teamScreen(); paintRatings(); return; }
  if (drawn !== 'battle') {
    $('#view').innerHTML = battleScreen();
    drawn = 'battle';
    if (nodes().length) playNode(nodes().length - 1, nodes().length > 1 ? nameOf(last().turn) : 'Leads', false);
    G.parked = true;
  } else {
    $('#view').querySelector('.stagewrap').outerHTML = battleScreen();
    if (player && nodes().length) { $('#field').replaceWith(player.box); player.box.id = 'field'; }
  }
  paintChoose();
  showAim();
}
function renderCase() {
  if (!D.case) return;
  $('#case').innerHTML = `<div class="card casebox"><details><summary>${esc(D.case.title)}</summary><ol>${D.case.look_for.map(l => `<li>${esc(l)}</li>`).join('')}</ol></details></div>`;
}
async function again() {
  G.seed += SEED_NEXT;
  await api('/api/play/new', {});
  G.game = null; drawn = null; resetTurn(); G.view = null; clearInterval(poll);
  render(); searchBring().then(render);
}
async function toTeams() {
  await api('/api/play/new', {});
  G.game = null; drawn = null; clearInterval(poll); render(); searchBring().then(render);
}

// ---- ratings: 👍 or 👎 and a why on any part ----
const KEY = 'newPageRatings';
try { G.ratings = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { G.ratings = {}; }
let rating = null;
try { G.rateOn = localStorage.getItem('newPageRateOn') === '1'; } catch (e) { G.rateOn = false; }
function paintRatings() {
  document.querySelectorAll('[data-rate]').forEach(el => {
    const r = G.rateOn ? G.ratings[el.dataset.rate] : null;
    el.classList.toggle('up', !!r && r.up); el.classList.toggle('down', !!r && !r.up);
  });
  const n = Object.keys(G.ratings).length;
  $('#rates').innerHTML = G.rateOn ? `${n ? `<span class="badge">${pointsText()}</span>` : ''}<button class="btn ghost sm" data-act="copy" ${n ? '' : 'disabled'}>Copy as Markdown</button><button class="btn ghost sm" data-act="clearrate" ${n ? '' : 'disabled'} title="Remove every saved point">Clear all</button>` : '';
}
let noteTimer = null;
const points = () => Object.keys(G.ratings).length;
const pointsText = () => `${points()} feedback point${points() === 1 ? '' : 's'}`;
function note(text, bad) {
  const el = $('#fbnote'); if (!el) return;
  el.textContent = text; el.classList.toggle('bad', !!bad);
  clearTimeout(noteTimer);
  if (!bad) noteTimer = setTimeout(() => { if ($('#fbnote')) $('#fbnote').textContent = G.rateOn ? pointsText() : ''; }, 3500);
}
async function saveRatings() {
  try { localStorage.setItem(KEY, JSON.stringify(G.ratings)); } catch (e) { /* no storage */ }
  paintRatings();
  try {
    await api('/api/feedback', {markdown: markdown(), state: G.ratings});
    note(`✓ Feedback saved · ${pointsText()}`);
  } catch (e) { note(`Not saved: ${e.message}`, true); }
}
const markdown = () => `# Play page ratings\n\n${Object.entries(G.ratings).map(([part, r]) => `- ${r.up ? '👍' : '👎'} **${part}**${r.why ? `: ${r.why}` : ''}`).join('\n')}\n`;
function showRate(el) {
  const box = $('#rate'), r = el.getBoundingClientRect();
  rating = el.dataset.rate;
  box.hidden = false;
  box.style.left = `${Math.max(4, Math.min(innerWidth - 300, r.right - 90))}px`; box.style.top = `${Math.max(4, r.top + 4)}px`;
  box.innerHTML = `<button data-vote="up" title="👍 ${esc(rating)}">👍</button><button data-vote="down" title="👎 ${esc(rating)}">👎</button>`;
}
document.addEventListener('mouseover', e => {
  const el = e.target.closest('[data-rate]');
  if (!G.rateOn || !el || $('#rate').contains(e.target) || $('#rate input')) return;
  if (el.dataset.rate !== rating || $('#rate').hidden) showRate(el);
});
$('#rate').addEventListener('click', e => {
  if (e.target.closest('[data-save]')) { finishRate(); return; }      // #rate itself carries data-vote, so look for the button
  const v = e.target.closest('button[data-vote]');
  if (!v) return;
  $('#rate').innerHTML = `<span>${v.dataset.vote === 'up' ? '👍' : '👎'}</span><input placeholder="why?" maxlength="300"><button data-save="1">Save</button>`;
  $('#rate').dataset.vote = v.dataset.vote;
  $('#rate input').focus();
  $('#rate input').addEventListener('keydown', ev => { ev.stopPropagation(); if (ev.key === 'Enter') finishRate(); if (ev.key === 'Escape') closeRate(); });
});
function closeRate() { $('#rate').hidden = true; $('#rate').innerHTML = ''; rating = null; }
function finishRate() {
  const why = ($('#rate input') || {}).value || '';
  G.ratings[rating] = {up: $('#rate').dataset.vote === 'up', why};
  closeRate(); saveRatings();
}

// ---- events ----
const act = {
  theme() { const t = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light'; document.documentElement.dataset.theme = t; try { localStorage.setItem('newPageTheme', t); } catch (e) { /* no storage */ } render(); },
  ratetoggle() { G.rateOn = !G.rateOn; try { localStorage.setItem('newPageRateOn', G.rateOn ? '1' : '0'); } catch (e) { /* no storage */ } if (!G.rateOn) closeRate(); render(); },
  start: begin, again, teams: toTeams, lock, hint, begin: begin2, unlock,
  opp({v}) { G.real = v === '1'; try { localStorage.setItem('newPageReal', v); } catch (e) { /* no storage */ } render(); },
  leadpick({i}) { const k = G.leads.indexOf(+i); if (k >= 0) G.leads.splice(k, 1); else if (G.leads.length < 2) G.leads.push(+i); render(); },
  recmega: d => recAct('recmega', d), recmegadone: d => recAct('recmegadone', d), recorder: d => recAct('recorder', d), recsay: d => recAct('recsay', d),
  recundo: d => recAct('recundo', d), recflip: d => recAct('recflip', d), receffect: d => recAct('receffect', d), recmore: d => recAct('recmore', d), recsend: d => recAct('recsend', d),
  recreveal: d => recAct('recreveal', d), recdone: recDone, recnext: d => recAct('recnext', d), recopen: d => recAct('recopen', d), recredo: d => recAct('recredo', d),
  recsel: d => recAct('recsel', d), recable: d => recAct('recable', d), recuse: d => recAct('recuse', d), recstatus: d => recAct('recstatus', d), recconfused: d => recAct('recconfused', d), recitem: d => recAct('recitem', d), recboost: d => recAct('recboost', d), mark: ({i}) => { G.view = +i === turns().length ? null : +i; render(); replayMark(+i); },
  mega({s}) { G.mega[+s] = !G.mega[+s]; render(); },
  tab({s, v}) { G.tab[+s] = v; render(); },
  move({gi}) { pickMove(current(), +gi); },
  aimat: ({key}) => aimAt(key),
  pivotto({k}) { pick(G.step.s, +k); },
  pick({k}) { pick(current(), +k); },
  cancel() { G.step = null; render(); },
  usepair: ({pair}) => usePair(pair),
  comesin: ({to}) => comesIn(to),
  change: ({s}) => change(+s),
  other() { otherSlot(); },
  async clearrate() { G.ratings = {}; closeRate(); await saveRatings(); note('✓ Cleared · 0 feedback points'); },
  copy: async () => { try { await navigator.clipboard.writeText(markdown()); } catch (e) { /* clipboard blocked */ } },
};
document.addEventListener('click', e => {
  const b = e.target.closest('[data-act]');
  if (b) { if (!b.disabled && act[b.dataset.act]) act[b.dataset.act]({...b.dataset}); return; }
  const slot = e.target.closest('.fslot.aim');
  if (slot && G.step) return aim(+slot.dataset.n);
  if (G.game) return;
  const bring = e.target.closest('[data-bring]');
  if (bring) return toggleBring(+bring.dataset.bring);
  const card = e.target.closest('.pvt[data-i]');
  if (card && !G.busy && card.dataset.s === '0') toggleBring(+card.dataset.i);
});
addEventListener('keydown', e => {
  if ((/INPUT|TEXTAREA|SELECT/.test(e.target.tagName) && e.target.type !== 'range') || e.metaKey || e.ctrlKey || e.altKey) return;
  if (!G.game) {
    if (/^[1-6]$/.test(e.key) && +e.key <= D.team.sets.length) toggleBring(+e.key - 1);
    else if (e.key === 'Enter' && G.bring.length === 4 && !G.busy && !D.team.problems.length) begin();
    return;
  }
  if (recKey(e)) return;                       // while I record, the arrows and letters belong to the card
  if (player && playerKey(player, e)) return;
  const k = e.key.toLowerCase();
  if (now().kind === 'over') { if (e.key === 'Enter') again(); return; }
  if (/^[1-9]$/.test(e.key)) { const b = [...document.querySelectorAll('#choose .opt:not(.no)')][+e.key - 1]; if (b) b.click(); }
  else if (e.key === 'Escape' || e.key === 'Backspace') { e.preventDefault(); back(); }
  else if (e.key === 'Enter') { const l = $('[data-act="lock"]'); if (l && !l.disabled) lock(); }
  else if (e.key === 'Tab') { e.preventDefault(); otherSlot(); }
  else if (k === 'f') { const s = current(); if (s != null) { G.tab[s] = 'fight'; G.step = null; render(); } }
  else if (k === 's') { const s = current(); if (s != null) { G.tab[s] = 'switch'; G.step = null; render(); } }
  else if (k === 'm') { const s = current(); if (s != null && canMega(s)) { G.mega[s] = !G.mega[s]; render(); } }
});
document.addEventListener('change', e => {            // an HP bar let go
  const el = e.target.closest('input.hpr'), step = el && openCard();
  if (!step) return;
  el.blur();
  G.rec.sel = el.dataset.ref; G.rec.typed = '';
  setHp(G.rec, step.card, el.dataset.ref, +el.value);
  recChanged();
});
document.addEventListener('input', e => {             // and while it is dragged, its number follows
  const el = e.target.closest('input.hpr');
  if (el) el.nextElementSibling.textContent = el.max === '100' ? `${el.value}%` : `${el.value}/${el.max}`;
});
addEventListener('resize', () => { if (player && player.relayout) player.relayout(); });

renderCase();
(async () => {
  try {
    const fb = await fetch('/api/feedback').then(r => r.json()).catch(() => null);
    if (fb) { G.ratings = fb.state || {}; try { localStorage.setItem(KEY, JSON.stringify(G.ratings)); } catch (e) { /* no storage */ } }   // the saved file is the truth: I clear what is done
  } catch (e) { /* nothing saved */ }
  render();
  if (G.game) syncLive(); else searchBring().then(render);
})();
