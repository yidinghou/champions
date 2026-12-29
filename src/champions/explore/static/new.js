// The play page at /. It draws what the server holds (GET /api/play) and sends my picks; it works out no battle rule:
// the menu, the legal pairs, how effective a move is, why one can't be chosen, who comes in, and what the engine did all
// come from the server.
import {$, D, esc, num, sprite, spriteSrc, moveChip, tyIcon, typeColor, ICON, hpPercent} from './chips.js';
import {monCard, DIE} from './board.js';
import {Player, playerKey} from './player.js';
import {prepTurn} from './pose.js';
import {stepRow} from './steplist.js';
import {roster} from './field.js';
import {fix, hitDraw, setDraw, flinchAt, critDraw, cardHtml, cardKey, edit, setHp, panes, results, switches, summary, extrasHtml} from './card.js';
import {pickKey, paintPicks, clearTyped} from './pick.js';
import {watchScreen as turnScreen} from './watch.js';
import * as Closed from './closed.js';
import {startLog, newGameLog, logLine} from './keylog.js';
import {read as readLine, ready as lineReady, hpText, hpOf} from './reader.js';

const SEED_NEXT = 1;
const G = {seed: D.seed, bring: [...D.team.bring], error: '', busy: '', game: D.game || null, previewEnd: 0,
  picks: [], mega: [], tab: [], step: null, hint: null, live: null, shown: null, view: null, ratings: {}, rec: null, exp: null, leads: [[], []], four: [], note: '', real: false, redo: null, onField: null, ending: false, sends: {}, holding: null};
try { G.real = localStorage.getItem('newPageReal') === '1'; } catch (e) { /* no storage */ }
if (D.closed_page) G.real = true;              // /closed-sheet: a closed-sheet game (027), always a real one
// their six start empty at /closed-sheet; a case fills them from its opponent file unless it says blank (033)
const caseFills = D.case && !D.case.blank;
G.closedForm = {name: D.closed || (caseFills ? D.vs.name : D.players[1]) || '', species: [0, 1, 2, 3, 4, 5].map(i => (caseFills && D.vs.cards[i] ? D.vs.cards[i].name : ''))};

async function api(path, body) {
  const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  const out = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(out.error || `${r.status} ${r.statusText}`);
  Object.assign(D.sprites, out.sprites || {});
  return out;
}

// ---- the sheet, the Look and saved teams (040) ----
const sheet = () => (D.closed_page ? 'closed' : G.real ? 'open' : 'engine');
startLog(() => ({screen: G.game ? 'battle' : 'team', sheet: sheet()}));
const SHEETS = [['closed', 'Closed sheet', 'A game I watch where I know only their species: their sets are guessed'],
  ['open', 'Open sheet', 'A game I watch where both sixes are known'], ['engine', 'vs Engine', 'I play against MCTS']];
const LOOKS = [['classic', 'Classic'], ['soft', 'Soft paper'], ['dusk', 'Dusk']];
const segs = (rows, on, act, rate) => `<span class="oppos" data-rate="${rate}">${rows.map(([v, label, title]) =>
  `<button class="${v === on ? 'on' : ''}" data-act="${act}" data-v="${v}" ${title ? `title="${esc(title)}"` : ''}>${esc(label)}</button>`).join('')}</span>`;
const sheetSwitch = () => segs(SHEETS, sheet(), 'sheet', 'sheet switch');
const lookSwitch = () => segs(LOOKS, document.documentElement.dataset.look || 'dusk', 'look', 'look');
function savedMenu(side) {                      // Load a saved team…: one of the files under teams/ as this side's six
  return `<select class="saved" data-saved="${side}" title="Load a team file as ${side ? 'their' : 'my'} six" ${G.busy ? 'disabled' : ''}>
    <option value="">Load a saved team…</option>${(D.saved || []).map(t => `<option value="${esc(t.path)}">${esc(t.name)}</option>`).join('')}</select>`;
}
async function loadTeam(side, path) {
  if (!path) return;
  G.error = '';
  try {
    const out = await api('/api/play/team', {side, path});
    Object.assign(D, {team: out.team, vs: out.vs, saved: out.saved, closed: out.closed});
    if (side === 1 && D.closed_page) {          // the closed sheet: their name and six species, the sets still guessed
      const names = out.vs.cards.map(c => c.name).slice(0, 6);
      G.closedForm = {name: out.vs.name, species: [0, 1, 2, 3, 4, 5].map(i => names[i] || '')};
    }
    G.game = null; drawn = null; forgetRecord(); resetTurn(); G.view = null; G.lead = null; clearInterval(poll);
    G.bring = [...D.team.bring]; G.four = [];
    G.note = `Loaded ${side ? out.vs.name : out.team.name} as ${side ? 'their' : 'my'} six.`;
  } catch (e) { G.error = e.message; }
  render();
  searchBring().then(render);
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

const sideName = s => D.players[s];                // "Me" and "Opp", whatever the team files call them (019)
function short(s) {                              // a player's first name, unless both share it
  const first = sideName(s).split(' ')[0];
  return first === sideName(1 - s).split(' ')[0] ? sideName(s) : first;
}
const sideSpan = (s, text) => `<span class="${s ? 'foename' : 'myname'}">${esc(text)}</span>`;
const watching = () => !!(G.game ? G.game.real : G.real);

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
  Closed.closed.game = G.game;
};
Closed.closed.game = G.game;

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
  const st = k => (D.stats && D.stats[k]) || STAT[k];
  return `<span class="nat">${esc(nature)}<span class="ud"><b class="up">&#9650;${st(ud[0])}</b><b class="dn">&#9660;${st(ud[1])}</b></span></span>`;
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
function watchScreen() {                       // an open sheet (024): two other players, both sixes known
  const theirs = D.vs.cards.map(m => teamTile(m, '', 'foe')).join('');
  const mid = `<div class="phead"><b>Open sheet</b><span class="tag">both sixes known</span></div>
    <p class="tag">${esc(G.note || '')}</p><div class="pgrow"></div>
    <p class="tag">Start, and name who each side led with on turn 0 (or click my cards to bring up to four, the first two lead). The other two on each side stay ? until they come in.</p>
    ${fourBox(false)}`;
  return prevScreen(mid, theirs, D.vs.cards.length);
}
function keepFocus() {                         // redraw the start screen, and keep the box being typed in, and what it holds
  const a = document.activeElement, at = a && a.matches && a.matches('[data-closed-search], [data-closed-name]') ? a : null;
  const sel = at && (at.matches('[data-closed-search]') ? '[data-closed-search]' : '[data-closed-name]');
  const value = at && at.value, pos = at && at.selectionStart;
  render();
  const b = sel && document.querySelector(sel);
  if (b) { b.value = value; b.focus(); try { b.setSelectionRange(pos, pos); } catch (e) { /* not text */ } }
}
// ---- the lead search (035): my best bring against their six, run from the closed sheet's start screen ----
const leadNames = () => G.closedForm.species.filter(Boolean);
function leadBox() {
  const L = G.lead, names = leadNames(), mine = D.team.cards;
  const searching = L && !L.result && !L.error;
  const left = searching ? Math.max(0, Math.ceil((L.end - Date.now()) / 1000)) : 0;
  const can = names.length >= 4 && names.length <= 6 && !searching && !G.busy;
  const btn = `<button class="btn ghost" data-act="leadsearch" ${can ? '' : 'disabled'} title="${names.length < 4 ? 'Put in four to six of theirs first' : 'Search my best bring against their six, for 30 s'}">${searching ? `Searching… ${left} s` : '★ Best four'}</button>`;
  if (!L || !L.result) return `<div class="lbar">${btn}${L && L.error ? `<span class="err">${esc(L.error)}</span>` : ''}</div>`;
  const R = L.result, theirs = L.names;
  const signed = v => (v == null ? '–' : `${v > 0 ? '+' : ''}${v.toFixed(2)}`);
  const row = (b, k) => `<button class="lrow ${L.use === k ? 'on' : ''}" data-act="leaduse" data-k="${k}" title="${esc(b.bring.map(i => mine[i].name).join(', '))}: leads, then the back two in the order they come in">
      <span class="lmons">${b.bring.slice(0, 2).map(i => sprite(mine[i].species)).join('')}<i>|</i>${b.bring.slice(2).map(i => sprite(mine[i].species)).join('')}</span>
      <span class="lnum">${pctText(b.p)}</span><span class="lnum ${b.value > 0 ? 'up' : 'down'}">${signed(b.value)}</span></button>`;
  const pair = l => `<span class="lpair">${l.leads.map(i => esc(theirs[i])).join(' + ')} <i>${pctText(l.p)}</i></span>`;
  return `<div class="lbar">${btn}<span class="tag">${R.iterations.toLocaleString()} games · ${R.seconds} s</span></div>
    <div class="lres"><div class="lhead"><span>My bring: leads | back</span><span>share</span><span>value</span></div>
      ${R.mine.map(row).join('')}
      <div class="ltheirs"><span class="tag">Their likeliest leads</span>${R.theirs.map(pair).join('')}</div>
      <p class="tag">${L.use == null ? 'Click one to have its leads picked once the game starts.' : 'Its leads will be picked once the game starts.'}</p></div>`;
}
const paintLead = () => { const b = $('#leadbox'); if (b) b.innerHTML = leadBox(); };
async function leadSearch() {
  const names = leadNames(), key = names.join('|');
  const lead = G.lead = {key, names, end: Date.now() + 30000, result: null, error: '', use: null};
  paintLead();
  const tick = setInterval(() => (G.lead === lead ? paintLead() : clearInterval(tick)), 1000);
  try {
    for (;;) {
      const r = await api('/api/play/lead-search', {species: names});
      if (G.lead !== lead) return;                 // their six changed, or the game started: this search is gone
      if (r.result) { lead.result = r.result; break; }
      lead.end = Date.now() + r.left * 1000;
      await new Promise(ok => setTimeout(ok, 1000));
    }
  } catch (e) { if (G.lead === lead) lead.error = e.message; }
  clearInterval(tick);
  if (G.lead === lead) paintLead();
}
function leadDrop() {                            // their six changed: what was searched no longer matches the slots
  if (!G.lead) return;
  if (!G.lead.result && !G.lead.error) api('/api/play/lead-search', {stop: true}).catch(() => {});
  G.lead = null;
}
function closedScreen() {                      // /closed-sheet (033): theirs found in the middle, my four searched with ★ Best four (035)
  if (G.lead && G.lead.key !== leadNames().join('|')) leadDrop();
  Closed.loadPreviews(G.closedForm.species, api, keepFocus);
  const n = Closed.filled(G.closedForm);
  const mid = `<div class="phead"><b>Adding to</b><span class="oppos addto"><button disabled title="My six come from a saved team">My six · ${D.team.cards.length}/6</button><button class="on">Their six · ${n}/6</button></span></div>
    ${Closed.nameBar(G.closedForm)}${Closed.picker(G.closedForm, D.closed_page.species)}
    <p class="tag">${esc(G.note || '')}</p><div class="pgrow"></div>
    <p class="tag">My six are final: Start, and name the leads on turn 0 (or click my cards to bring up to four, the first two lead).</p>
    ${fourBox(true)}`;
  return prevScreen(mid, Closed.sixTiles(G.closedForm), n);
}
function closedPicked(what) {                  // after the picker changed something: redraw, and keep the search focused until the sixth is in
  if (!what) return false;
  if (G.error && G.error.startsWith('Name all six') && !theirsShort()) G.error = '';
  if (what === 'paint') { Closed.paintPicker(G.closedForm, D.closed_page.species); return true; }
  render();
  const box = $('[data-closed-search]');
  if (what === 'full') { if (document.activeElement) document.activeElement.blur(); }
  else if (box) box.focus();
  return true;
}
// ---- team preview (040): my six | the middle | their six ----
function myTiles() {                           // mine: click to bring (vs Engine) or to name an optional four (a watched game)
  const four = G.real ? G.four : G.bring, full = four.length >= 4;
  return D.team.cards.map((m, i) => {
    const n = four.indexOf(i) + 1;
    const badge = n ? `<span class="bnum on" title="click to take it out">${n}</span>` : G.real ? '' : `<span class="bnum off">${full ? 'not bringing' : 'bring'}</span>`;
    return teamTile(m, badge, `me ${n ? 'bringing' : full && !G.real ? 'out' : ''} ${m.broken ? 'brokenmon' : ''}`, `data-s="0" data-i="${i}"`);
  }).join('');
}
function prevScreen(mid, theirs, count) {
  const problems = D.team.problems.length ? `<div class="problems">${D.team.problems.map(p => `<div>${esc(p)}</div>`).join('')}</div>` : '';
  return `<div class="prev" data-rate="team screen">
    <div class="pcol me"><div class="phead"><b class="me">My six</b><span class="tag">${D.team.cards.length}/6 final</span>${savedMenu(0)}</div>${problems}<div class="psix">${myTiles()}</div></div>
    <div class="pmid">${mid}</div>
    <div class="pcol foe"><div class="phead"><b class="foe">Their six</b><span class="tag">${count}/6${D.closed_page ? '' : ' final'}</span>${savedMenu(1)}</div><div class="psix">${theirs}</div></div></div>`;
}
function fourBox(search) {                     // My four, as lead lead back back, and Start
  const four = G.real ? G.four : G.bring, opt = G.real;
  const slots = ['lead', 'lead', 'back', 'back'].map((label, k) => {
    const m = D.team.cards[four[k]];
    return `<span class="fslot4 ${m ? 'on' : ''}">${m ? sprite(m.species) : ''}<i>${label}</i></span>`;
  }).join('');
  const ready = !theirsShort() && (opt || (four.length === 4 && !D.team.problems.length && D.team.sets.length >= 4));
  const why = G.busy || (theirsShort() ? `Name all six of theirs first (${6 - theirsShort()}/6).` : opt ? 'Enter starts.' : four.length === 4 ? '1 and 2 lead · you choose who comes in when one faints · Enter starts.' : `Bring ${4 - four.length} more: click my Pokémon, or press 1 to 6, in order.`);
  return `<div class="pfour"><b class="me">My four${opt ? ' · optional' : ''}</b>${search ? `<span id="leadbox">${leadBox()}</span>` : ''}</div>
    <div class="pstart"><button class="btn" data-act="start" ${ready && !G.busy ? '' : 'disabled'}>Start ▸${esc(waiting())}</button><span class="four">${slots}</span></div>
    <p class="tag">${esc(why)}</p><p class="err">${esc(G.error)}</p>`;
}
function toggleFour(i) {
  const at = G.four.indexOf(i);
  if (at >= 0) G.four.splice(at, 1); else if (G.four.length < 4) G.four.push(i);
  if (G.lead) G.lead.use = null;
  render();
}
function teamScreen() {
  if (D.closed_page) return closedScreen();
  if (G.real) return watchScreen();
  const theirs = D.vs.cards.map((m, i) => {
    if (D.vs.hidden) return teamTile(m, '', 'foe');
    const n = D.vs.bring.indexOf(i) + 1;
    return teamTile(m, n ? `<span class="bnum foe on">${n}</span>` : '<span class="bnum foe off">not bringing</span>', `foe ${n ? 'foebring' : 'out'}`);
  }).join('');
  const names = D.vs.bring.map(i => D.vs.cards[i].name);
  const lead = names.length === 4 ? `${names[0]} and ${names[1]} to lead, then ${names[2]} and ${names[3]}` : joinNames(names);
  const mid = `<div class="phead"><b>vs Engine</b><span class="tag">MCTS · ${esc(D.vs.name)}</span></div>
    <p class="tag">${D.vs.hidden ? 'MCTS is choosing its four.' : `MCTS brings: <b>${esc(lead)}</b>`}</p>
    <p class="tag">${esc(G.note || '')}</p><div class="pgrow"></div>${fourBox(false)}`;
  return prevScreen(mid, theirs, D.vs.cards.length);
}
// a closed sheet starts only with all six of theirs named (owner, 2026-12-29: starting with five was a bug)
const theirsShort = () => (D.closed_page ? 6 - Closed.filled(G.closedForm) : 0);
async function begin() {
  if (theirsShort()) { G.error = `Name all six of theirs first (${6 - theirsShort()}/6).`; render(); return; }
  G.error = '';
  const tick = setInterval(() => { if (!G.game) render(); }, 1000);
  G.busy = 'Starting…'; render();
  try {
    const closed = D.closed_page ? {closed: {name: G.closedForm.name, species: G.closedForm.species.filter(Boolean)}} : {};
    const out = await api('/api/play/start', {bring: G.bring, seed: G.seed, real: G.real, ...closed});
    if (out.vs) D.vs = out.vs;                  // a closed sheet: the six named, with the stand-ins the engine plays
    apply(out);
    G.busy = '';
    resetTurn();
    G.shown = null; G.leads = [[], []];
    const L = G.lead;                           // a closed sheet: the bring I chose from the lead search (035) has its leads picked
    if (D.closed_page && L && L.result && L.use != null) G.leads[0] = L.result.mine[L.use].bring.slice(0, 2);
    else if (G.real && G.four.length >= 2) G.leads[0] = G.four.slice(0, 2);       // my optional four: the first two lead (040)
    G.lead = null;
  } catch (e) { G.error = e.message; G.busy = ''; }
  clearInterval(tick);
  render();                                     // the battle screen first: the leads play on its field
  if (G.game && nodes().length) playNode(nodes().length - 1, 'Leads', true);
  syncLive();
}

// What the engine took the likely way on a card, because the line didn't say it (its TellingRng): a hit, no crit, no
// extra effect, the usual damage roll.
function expectedOf(card) {
  if (!card) return '';
  const r = G.rec, name = ref => (card.mons.find(m => `p${m.side + 1}:${m.species}` === ref) || {}).name || '';
  const out = [];
  for (const d of card.draws) {
    if (d.told || !['chance', 'hits'].includes(d.kind)) continue;
    const base = d.key.split(/[:|]/)[0], who = name(d.target || d.on);
    if (base === 'accuracy') out.push(`${d.value ? 'hit' : 'missed'} ${who}`);
    else if (base === 'crit') { if (!out.includes('no crit')) out.push(d.value ? `crit on ${who}` : 'no crit'); }
    else if (base === 'protect') out.push(d.value ? 'Protect worked' : 'Protect failed');
    else if (base === 'able') out.push(d.value ? 'it could move' : "it couldn't move");
    else if (d.kind === 'hits') out.push(`${d.value} hits on ${who}`);
    else if (d.after === 'Flinched') { const t = d.value ? `${who} flinched` : 'no flinch'; if (!out.includes(t)) out.push(t); }
    else { const t = d.value ? `${d.after || 'its extra effect'}${who ? ` on ${who}` : ''}` : `no ${(d.after || 'extra effect').toLowerCase()}`; if (!out.includes(t)) out.push(t); }
  }
  const unsaid = card.mons.filter(m => m.hurt && !((r.fixes[card.key] || {})[m.ref] || {}).hp && ((r.fixes[card.key] || {})[m.ref] || {}).hp !== 0);
  if (unsaid.length) out.push(`${unsaid.map(m => m.name).join(', ')}'s damage: the usual roll`);
  return out.join(' · ');
}
// ---- 040: what the watched screen draws ----
const endText = t => t.replace(/ \(P[12]\)/g, '');      // the engine's side tags: the band and the log say whose by colour
function watchData() {
  const kind = now().kind, r = G.rec, cards = s => (s ? D.vs : D.team).cards;
  let board, arena, cur = null, marks = {}, gold = null;
  if (kind === 'record' && r && G.exp && !G.expStale) {
    const count = confirmed(), T = prepTurn({before: G.exp.before, arena_before: G.exp.arena_before, steps: G.exp.steps.slice(0, count)});
    board = T.boards[T.boards.length - 1]; arena = T.arenas[T.arenas.length - 1];
    Closed.setTurn(now().turn);
    const rows = T.steps.map((st, i) => stepRow(T, st, i)), lead = Math.min(leading(), count);
    for (const o of [...r.order.slice(0, r.done), ...(r.ended ? ['end'] : [])]) {      // what I didn't say: the expected way
      const key = o === 'end' ? 'end' : keyOf(o), at = uptoOf(key) - 1, text = expectedOf(cardOf(key));
      if (text && rows[at] != null) rows[at] += `<div class="expected" data-rate="expected roll">⚙ expected, not said: ${esc(text)}</div>`;
    }
    const mid = r.ended ? Math.max(lead, ...r.order.slice(0, r.done).map(o => uptoOf(keyOf(o)))) : count;
    // on the end of the turn's step, its part of the log is outlined and shows what the engine has happen, to confirm
    const endStep = !r.ended && recStep().ask === 'card' && !recStep().o, endCard = endStep ? cardOf('end') : null;
    const coming = endCard ? (endCard.lines || []).map(t => `<div class="w-line w-coming">${esc(endText(t))}</div>`) : [];
    cur = {turn: now().turn, count: r.done + (r.ended ? 1 : 0), before: rows.slice(0, lead), moves: rows.slice(lead, mid), end: [...rows.slice(mid), ...coming], endNow: endStep};
    r.order.slice(0, r.done).forEach(o => { marks[keyOf(o)] = 'went'; });
    const step = recStep();
    if (step.o) marks[keyOf(step.o)] = 'moving';
  } else if (kind === 'leads') {                  // the leads: mine as picked, theirs still to name
    board = [0, 1].map(s => G.leads[s].map((i, k) => ({species: cards(s)[i].species, name: cards(s)[i].name, hp: 1, max: 1, slot: k, nohp: true})));
    gold = {};
    for (const s of [0, 1]) for (let k = G.leads[s].length; k < 2; k++) gold[`${s},${k}`] = `who led? (${s ? 'their' : 'my'} ${k ? 'right' : 'left'})`;
    cur = {turn: 0, count: 0, before: [], moves: [], end: []};
  } else {
    const n = last();
    board = n.board || (n.steps.length ? n.steps[n.steps.length - 1].board : n.before);
    arena = n.steps.length ? n.steps[n.steps.length - 1].arena : n.arena_before;
  }
  const back = [0, 1].map(s => {
    const team = board[s] || [], on = new Set(team.filter(m => m.slot != null).map(m => m.species));
    const brought = s === 0 && G.four.length ? G.four.map(i => cards(0)[i].species) : roster.sides[s];
    return brought.filter(sp => !on.has(sp)).map(sp => {
      const m = team.find(x => x.species === sp), seen = s === 0 || roster.seen[1].has(sp);
      if (!seen && roster.seen[1].size >= 4) return null;          // four have shown: the rest stayed home
      return {species: sp, down: !!m && m.hp <= 0, unseen: !seen, label: (m || cards(s).find(c => c.species === sp) || {}).name || sp};
    }).filter(Boolean);
  });
  const past = turns().filter(n => n.turn >= 1 && n.steps && n.steps.length).map(n => {
    const T = prepTurn({before: n.before, arena_before: n.arena_before, steps: n.steps});
    Closed.setTurn(n.turn);
    const sprites = [1, 0].flatMap(s => n.before[s].filter(m => m.slot != null).map(m => m.species));
    return {turn: n.turn, sprites, lines: T.steps.map((st, i) => stepRow(T, st, i))};
  });
  if (G.game) Closed.setTurn(now().turn ?? 0);
  return {board, arena, marks, gold, back, unseen: Math.max(0, 4 - roster.seen[1].size), editing: kind === 'record',
    past, cur, mx: !!G.mx, mxHtml: G.mx ? matrixCard() : ''};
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
  Closed.setTurn(n.turn);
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
  if (G.game && now().kind === 'sends') paintLive();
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
const valueNow = () => (over() ? ({0: 1, 1: -1}[now().winner] ?? 0) : G.live ? G.live.value : null);
function arcMarks() {
  const out = turns().map(n => ({v: n.analysis.value, turn: n.turn}));
  const cur = valueNow();
  out.push({v: cur == null ? 0 : cur, turn: nodes().length, now: true, wait: cur == null});
  return out;
}
function topBar() {
  const fb = `<button class="btn ghost sm ratetoggle ${G.rateOn ? 'on' : ''}" data-act="ratetoggle" title="Show 👍 / 👎 on parts of the page, to say what to change">👍👎 Feedback: ${G.rateOn ? 'on' : 'off'}</button><span class="fbnote" id="fbnote">${G.rateOn ? pointsText() : ''}</span>`;
  let title = `${esc(sideName(0))} <span class="vs">vs</span> ${esc(sideName(1))}`;
  if (G.game && watching()) title = `Watched game <span class="vs">· turn ${now().kind === 'leads' ? '0 · the leads' : esc(now().turn ?? '')}</span>`;
  const entry = G.game && watching() && now().kind === 'record' ? '<button class="btn ghost sm" data-act="clearturn" title="Start this turn\'s lines again">↺ Clear turn</button><button class="btn ghost sm" data-act="nextturn" title="The turn is in: play it">⏭ Next turn</button>' : '';
  if (!G.game) return `<span class="title">${D.closed_page || G.real ? 'Watched game' : 'vs Engine'} <span class="vs">· team preview</span></span>${sheetSwitch()}<span class="looks">${lookSwitch()}</span>${fb}`;
  const marks = G.game && watching() ? [] : arcMarks();          // a watched game: no engine arc (the owner's rating)
  const arc = marks.map((m, i) => `<button class="${m.v > .05 ? 'pos' : m.v < -.05 ? 'neg' : ''} ${G.view === i ? 'sel' : ''}" data-act="mark" data-i="${i}"
    style="height:${Math.max(3, Math.round(Math.abs(m.v) * 24) + 4)}px" title="${m.wait ? 'waiting for the search' : `turn ${i + 1}: ${num(m.v)} for ${watching() ? esc(short(0)) : 'you'}`}"></button>`).join('');
  return `<span class="title" data-rate="top bar">${title}</span><span class="arc" data-rate="arc">${arc}</span><span class="think" data-rate="thinking line" id="think">${thinkText()}</span><button class="btn ghost sm ask ${G.mx ? 'on' : ''}" data-act="ask" title="Ask the engine: its Matrix in the board's place. Esc puts the board back">Ask the engine<span class="kb">⌃M</span></button>${entry}<span class="looks">${lookSwitch()}</span>${watching() && ['record', 'sends'].includes(now().kind) && turns().length ? '<button class="btn ghost sm" data-act="endgame" title="A forfeit, or you stopped watching: save what is logged">End game</button>' : ''}<button class="btn ghost sm restart" data-act="teams" title="Back to the team screen to start a new game">Restart</button>${fb}`;
}
function thinkText() {
  if (!G.game) return '';
  if (over()) return `Game over · ${num(valueNow())}`;
  if (now().kind === 'replace') return 'MCTS paused: choose who comes in';
  if (now().kind === 'sends') return 'MCTS waits to hear who came in';
  if (D.think.iterations) return `MCTS thought for ${D.think.iterations.toLocaleString('en-US')} iterations (this case fixes it)${G.live ? ` · reads ${num(G.live.value)}` : ''}`;
  if (!G.live) return 'MCTS thinking…';
  return `MCTS thinking · ${Math.round(G.live.seconds)} s · ${G.live.iterations.toLocaleString('en-US')} iterations · reads ${num(G.live.value)}`;
}
function evalBar() {
  const v = valueNow(), h = v == null ? 50 : Math.round((v + 1) * 50);
  return `<div class="evalbar" data-rate="evaluation bar" title="MCTS's value from ${watching() ? esc(short(0)) + "'s" : 'your'} side"><i style="height:${h}%"></i><b></b><span>${v == null ? '…' : num(v)}</span></div>`;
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
const keyed = html => { keyN++; return html.replace('<!--k-->', watching() ? '' : `<kbd class="key">${keyN}</kbd>`); };     // a watched game picks by name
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
// ---- a real game: who each side led with, then each turn as it happened ----
// The two ways to move: back rejects one thing (Shift ←), forward accepts (Shift Enter). Each button says what it will do.
const stepsBar = (back, fwd) => `<div class="steps">${back ? `<button data-back data-act="${back.act}" ${back.attrs || ''}>← Back: ${esc(back.label)}<kbd>Shift ←</kbd></button>` : ''}${
  fwd ? `<button class="go" data-forward data-act="${fwd.act}" ${fwd.attrs || ''} ${fwd.off ? 'disabled' : ''}>${esc(fwd.label)} →<kbd>Shift Enter</kbd></button>` : ''}</div>`;
function leadsPanel() {
  keyN = 0;
  const side = G.leads[1].length < 2 ? 1 : 0, sets = side ? D.vs : D.team;       // player 2 picks first, as in the game
  const picked = [0, 1].map(s => G.leads[s].map(i => (s ? D.vs : D.team).cards[i].name).join(' + '));
  const done = G.leads[0].length === 2;
  const named = G.leads[side].map(i => `<span class="mchip">${sprite(sets.cards[i].species)}${sideSpan(side, sets.cards[i].name)}</span>`).join('');
  const left = 2 - G.leads[side].length, src = `<span class="ph-src" hidden data-line="leads|${side}|${G.leads[side].length}" data-ph="name ${side ? 'their' : 'my'} leads: a name, or part of"></span>`;
  return `<div class="sentence" data-rate="logger line"><span class="tn">Turn 0</span><span class="q">${side ? 'their' : 'my'} leads came in:</span>${named}${Array.from({length: left}, () => blank(`${side ? 'their' : 'my'} lead?`)).join('')}<span class="q">${left} to name</span></div>
    <div class="rbody"><div class="promptcol" data-rate="prompt">${src}</div><div class="optcol" data-rate="logger tiles"><p class="opthead">${side ? 'Their' : 'My'} six · who led?</p>
    <div class="cmd">${sets.cards.map((m, i) => keyed(`<button class="opt side${side} ${G.leads[side].includes(i) ? 'sel' : ''}" data-act="leadpick" data-side="${side}" data-i="${i}" ${G.leads[side].includes(i) ? 'disabled' : ''}><!--k-->${sprite(m.species)}<b>${esc(m.name)}</b></button>`)).join('')}</div></div></div>
    ${stepsBar((G.leads[0].length || G.leads[1].length) && {act: 'leadback', label: 'take one back'},
      {act: 'begin', label: 'Begin', off: !done || G.busy})}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
function leadBack() {                            // the last one named: theirs while theirs are asked
  const side = G.leads[1].length && (G.leads[1].length < 2 || G.leads[0].length === 2) ? 1 : 0;
  G.leads[side].pop();
  render();
}
async function begin2() {
  G.busy = 'Starting…'; G.error = ''; render();
  try {
    apply(await api('/api/play/leads', {leads: G.leads}));
    G.busy = ''; G.leads = [[], []];
    playNode(nodes().length - 1, 'Leads', true);
  } catch (e) { G.error = e.message; G.busy = ''; }
  render(); syncLive();
}
const actors = () => [0, 1].flatMap(side => last().board[side].filter(m => m.active && m.hp > 0).map(m => ({side, slot: m.slot, name: m.name, species: m.species})));
const same = (a, b) => a.side === b[0] && a.slot === b[1];
function recStart() {
  // said: each choice I gave, by "side,slot"; order: who acted, as said; done: cards I have confirmed; switched and hand:
  // which places came from a switch before anyone moved and which I picked myself. stage: the tab I'm on; draft: a switch
  // or Mega waiting in the game log for me to confirm it
  G.rec = {said: {}, mega: {}, stage: 'moves', logged: '', draft: null, entering: null, switched: [], order: [], hand: [], done: 0, ended: false, told: {}, fixes: {}, sends: {},
    sel: null, typed: '', pane: 0, more: false, asked: {}, using: null, stay: false, coming: null};      // coming: which of the card's switches I'm on
  G.exp = null;
}
const recBody = () => ({said: G.rec.said, mega: G.rec.mega, order: G.rec.order, told: G.rec.told, fixes: G.rec.fixes, sends: G.rec.sends});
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
const keyOf = o => `${o[0]},${o[1]}`;
const menuOf = o => (now().menu[o[0]] || {})[o[1]] || [];
const actorOf = o => actors().find(a => same(a, o)) || {name: '?', species: ''};
const whose = o => sideSpan(o[0], `${short(o[0])}'s ${actorOf(o).name}`);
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
  if (r.megaLine) return {ask: 'megaline', o: r.megaLine};
  if (r.stage !== 'moves') {
    if (r.draft) return {ask: 'draft'};
    return r.entering ? {ask: 'comesin', o: r.entering} : {ask: r.stage};
  }
  if (!G.exp) return {ask: 'wait'};
  const before = stateAfter(r.done);
  if (r.done < r.order.length) {
    const o = r.order[r.done], flinched = (monAt(before, o) || {}).flinched;
    const card = cardOf(keyOf(o)), able = card && card.draws.find(d => d.key.startsWith('able|'));
    if (able && !r.asked[keyOf(o)]) return {ask: 'able', o, draw: able};            // before what it used: could it move?
    if (able && !able.value) return {ask: 'card', o, card, stuck: true};
    if (!r.said[keyOf(o)] && !flinched && !downed(before, o) && menuOf(o).length) return {ask: 'move', o};
    if (r.coming != null && switches(card)[r.coming]) return {ask: 'comer', o, card, draw: switches(card)[r.coming]};
    return {ask: 'card', o, card};
  }
  // over only if what I have confirmed ended it: the stand-ins for those not yet asked may end it on their own
  const won = G.exp.winner != null && !!before && before === G.exp.cards[G.exp.cards.length - 1];
  // one switched out before its turn doesn't move, and nor does who took its place
  const left = won ? [] : actors().filter(a => !r.order.some(o => same(a, o)) && !downed(before, [a.side, a.slot]) && !leftBy(a));
  if (left.length > 1) {                          // the engine's own order, by priority and Speed, is the suggestion
    const keys = G.exp.cards.map(c => c.key), rank = a => { const i = keys.indexOf(`${a.side},${a.slot}`); return i < 0 ? keys.length : i; };
    return {ask: 'who', left, guess: [...left].sort((a, b) => rank(a) - rank(b))};
  }
  if (left.length === 1) return {ask: 'who', left, guess: left, only: true};     // the last one left: put in the box, logged on Enter
  if (!r.ended && cardOf('end')) return {ask: 'card', o: null, card: cardOf('end')};
  return {ask: 'done'};
}
// ---- switches a move or item caused: U-turn, Parting Shot, Roar, Dragon Tail, Red Card, Eject Button ----
const refOf = a => `p${a.side + 1}:${a.species}`;
const doneCards = () => (G.exp ? G.rec.order.slice(0, G.rec.done).map(o => cardOf(keyOf(o))).filter(Boolean) : []);
const leftBy = a => doneCards().flatMap(switches).find(d => d.target === refOf(a));
const comerOf = d => d && d.value != null && d.options.find(x => x.to === d.value);
const whoLeft = d => actors().find(a => refOf(a) === d.target) || {name: '?', side: d.side, species: ''};
const switchLine = d => `${ICON.switch} ${sideSpan(d.side, whoLeft(d).name)} switched out, ${comerOf(d) ? sideSpan(d.side, comerOf(d).name) : '…'} came in`;
function comerButtons(d) {
  return `<p class="tag">Who came in for ${sideSpan(d.side, `${short(d.side)}'s ${whoLeft(d).name}`)}?</p>${row(d.options.map((x, i) =>
    `<button class="opt side${d.side} ${x.to != null && x.to === d.value ? 'picked' : ''}" data-act="reccomer" data-i="${i}"><span class="marked">${ICON.switch}</span>${sprite(x.species || x.reveal)}<b>${esc(x.name)}</b><span class="sub2 ${d.side ? 'foename' : 'myname'}">${esc(short(d.side))}</span>${x.reveal ? '<span class="sub2">first time out</span>' : ''}</button>`).join(''))}`;
}
// ---- the field while recording: each action I confirm joins the list on its right and plays ----
const uptoOf = key => (cardOf(key) || {}).upto || 0;
function confirmed() {                           // how many of the engine's steps I have confirmed
  const r = G.rec;
  if (r.stage === 'moves' && recStep().ask === 'done') return G.exp.steps.length;
  if (r.ended) return uptoOf('end');
  return Math.max(leading(), ...r.order.slice(0, r.done).map(o => uptoOf(keyOf(o))));
}
function leading() {                             // the engine's steps before anyone moves: my switches and Megas
  const r = G.rec;
  if (!r.switched.length && !Object.values(r.mega).some(Boolean)) return 0;
  const i = G.exp.steps.findIndex(st => !['switch', 'ability', 'note'].includes(st.k));
  return i < 0 ? G.exp.steps.length : i;
}
function showTurn() {
  if (!G.game || now().kind !== 'record' || G.parked === false || !G.rec || !G.exp || G.expStale || !$('#field')) return;
  if (G.holding && G.holding === player && player.playing) return;       // let those coming in finish arriving
  const turn = now().turn, count = confirmed();
  const start = {k: 'note', text: `Turn ${turn}`, board: G.exp.before, arena: G.exp.arena_before};
  const steps = [start, ...G.exp.steps.slice(0, count)], sig = JSON.stringify([turn, steps]);
  const was = G.onField;
  if (was && was.sig === sig && player && player.box === $('#field') && was.player === player) return;
  if (player) player.stop();
  Closed.setTurn(turn);
  player = new Player($('#field'), {before: G.exp.before, arena_before: G.exp.arena_before, steps}, [turn > 1 ? nameOf(turn - 1) : 'Leads', nameOf(turn)], false);
  G.onField = {sig, turn, count, player};
  pastLog(turn);
  player.box.querySelectorAll('.steplist > .step').forEach((e, i) => {        // the first step only holds the turn's start
    if (!i) e.hidden = true;
    else { e.querySelector('.num').textContent = i; e.addEventListener('click', () => openAction(i - 1)); }
  });
  player.box.querySelectorAll('.scrub .sg').forEach((e, i) => { if (!i) e.hidden = true; else e.querySelector('span').textContent = i; });
  if (was && was.turn === turn && count > was.count) { player.t = player.T.start[was.count + 1]; player.play(); }       // only what's new
  paintChoose();
}
function pastLog(turn) {                          // the turns already played stay above the one being entered, notes and all
  const list = player.box.querySelector('.steplist'), done = nodes().filter(n => n.turn >= 1 && n.turn < turn && n.steps && n.steps.length);
  if (!list || !done.length) return;
  const html = done.map(n => {
    const T = prepTurn({before: n.before, arena_before: n.arena_before, steps: n.steps});
    Closed.setTurn(n.turn);
    return `<div class="pastturn"><div class="turnhead">Turn ${n.turn}</div>${T.steps.map((st, i) => stepRow(T, st, i)).join('')}</div>`;
  }).join('');
  Closed.setTurn(turn);
  list.insertAdjacentHTML('afterbegin', `<div class="pastlog">${html}<div class="turnhead now">Turn ${turn}</div></div>`);
  list.scrollTop = list.scrollHeight;
}
function openAction(i) {                          // a click on a move in the list: go back to its card
  const r = G.rec;
  if (!r) return;
  if (i < leading()) return recAct('rectab', {v: G.exp.steps[i].k === 'switch' ? 'pre' : 'mega'});
  const at = r.order.slice(0, r.done).findIndex(o => i < uptoOf(keyOf(o)));
  if (at >= 0) recAct('recopen', {i: at}); else if (r.ended) recAct('recopen', {i: 'end'});
}
// ---- going back a turn ----
const redoRow = () => {
  const done = turns().length;
  return done ? `<span class="redo">Redo ${Array.from({length: done}, (_, i) => `<button class="mini" data-act="redo" data-turn="${i + 1}">turn ${i + 1}</button>`).join('')}</span>` : '';
};
function redoAsk() {
  const done = turns().length, k = G.redo;
  return `<p class="tag">Redo turn ${k}? It comes back as you entered it${done > k ? `; turn${done > k + 1 ? 's' : ''} ${k + 1}${done > k + 1 ? ` to ${done}` : ''} will be dropped` : ''}.</p>
    ${stepsBar({act: 'redono', label: 'keep logging'}, {act: 'redoyes', label: `Redo turn ${k}`})}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
async function reopen() {
  try {
    const out = await api('/api/play/reopen', {turn: G.redo});
    G.redo = null; G.error = ''; apply(out); G.sends = {}; G.holding = null;
    recStart();
    const r = G.rec, e = out.record;
    Object.assign(r, {said: e.said, mega: e.mega, order: e.order, told: e.told, fixes: e.fixes, sends: e.sends, stage: 'moves', ended: true});
    r.switched = e.order.map(keyOf).filter(k => r.said[k] && r.said[k].switch != null);
    r.hand = e.order.map(keyOf).filter(k => !r.switched.includes(k));
    r.done = r.order.length;
    for (const o of r.order) r.asked[keyOf(o)] = true;
    G.parked = true; G.view = null; G.onField = null;
  } catch (e) { G.error = e.message; }
  render(); syncLive();
}
// ---- who came in for the fainted: the next turn opens with it ----
const sendKey = q => `${q.side},${q.slot}`;
const comers = q => q.options.filter(x => x.to == null || !Object.entries(G.sends).some(([k, i]) => k !== sendKey(q) && +k[0] === q.side && i === x.to));
function sendsPanel() {
  keyN = 0;
  if (G.redo) return redoAsk();
  if (G.ending) return endAsk();
  const n = now();
  const open = n.sends.filter(q => G.sends[sendKey(q)] == null);
  const q0 = open[0] || n.sends[0], at0 = n.sends.indexOf(q0);          // 040: one at a time, as a line: "Who came in for Kingambit? [who came in?]"
  const forSp = (last().board[q0.side].find(m => m.name === q0.for) || {}).species;
  const head = `<div class="sentence" data-rate="logger line"><span class="tn">Turn ${n.turn}</span><span class="q">Who came in for</span><span class="mchip">${forSp ? sprite(forSp) : ''}${sideSpan(q0.side, q0.for)}</span>${blank('who came in?')}<span class="q">${open.length} to answer · then turn ${n.turn + 1} opens</span></div>`;
  const tiles = `<div class="cmd">${comers(q0).map(x =>
    keyed(`<button class="opt side${q0.side} ${x.to != null && G.sends[sendKey(q0)] === x.to ? 'picked' : ''}" data-act="sendin" data-q="${at0}" data-i="${q0.options.indexOf(x)}"><!--k-->${sprite(x.species || x.reveal)}<b>${esc(x.name)}</b>${x.reveal ? '<span class="sub2">first time out</span>' : ''}</button>`)).join('')}</div>`;
  const only = n.sends.findIndex(q => G.sends[sendKey(q)] == null && comers(q).length === 1);
  if (only >= 0 && !G.busy && !G.error) setTimeout(() => sendIn(only, n.sends[only].options.indexOf(comers(n.sends[only])[0])), 0);
  const src = `<span class="ph-src" hidden data-line="send|${n.turn}|${at0}" data-ph="who came in: a name, or part of"></span>`;
  return `${head}<div class="rbody"><div class="promptcol" data-rate="prompt">${src}</div><div class="optcol" data-rate="logger tiles"><p class="opthead">Who came in for ${sideSpan(q0.side, q0.for)}:</p>${tiles}</div></div>${stepsBar(turns().length && {act: 'redo', attrs: `data-turn="${turns().length}"`, label: `back to turn ${turns().length}`})}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
async function sendIn(at, i) {
  if (!G.game || now().kind !== 'sends' || G.busy) return;
  const q = now().sends[at], x = q.options[i], key = sendKey(q);
  try {
    G.error = '';
    if (x.to != null && G.sends[key] === x.to) { delete G.sends[key]; await release(); return; }      // pressed again: take it back
    G.busy = 'Sending in';
    G.sends[key] = x.reveal ? await showSpecies(q.side, x.reveal) : x.to;
    G.busy = '';
    if (now().sends.every(s => G.sends[sendKey(s)] != null)) {
      apply(await api('/api/play/send', {sends: G.sends}));
      G.sends = {}; G.onField = null;
      arrive();
    }
  } catch (e) { G.busy = ''; G.sends = {}; G.error = e.message; }
  render(); syncLive();
}
function arrive() {                              // play just those coming in, at the end of the turn they replaced in
  const n = last(), from = n.steps.findIndex(st => st.k === 'switch' && st.replace);
  if (from < 0 || !$('#field')) return;
  if (player) player.stop();
  Closed.setTurn(n.turn);
  player = new Player($('#field'), {before: n.before, arena_before: n.arena_before, steps: n.steps}, [nameOf(n.turn - 1), nameOf(n.turn)], false);
  player.t = player.T.start[from];
  player.play();
  G.holding = player;
  setTimeout(() => { G.holding = null; render(); }, (player.T.total - player.t) * 2 + 100);
}
// ---- ending a game that stopped before the last faint ----
function endAsk() {
  keyN = 0;
  const choice = (w, text, side) => keyed(`<button class="opt ${side}" data-act="endwith" data-w="${w}"><!--k--><b>${esc(text)}</b></button>`);
  return `<h3>How did it end?</h3><p class="tag">The ${turns().length} finished turn${turns().length === 1 ? '' : 's'} will be saved. Anything entered for turn ${now().turn} is not.</p>
    <div class="cmd">${choice(0, `${sideName(0)} won`, 'side0')}${choice(1, `${sideName(1)} won`, 'side1')}${choice('', 'No result', '')}</div>
    ${stepsBar({act: 'endno', label: 'keep logging'})}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
async function finish(body) {
  try {
    apply(await api('/api/play/finish', body));
    G.ending = false; G.rec = null; G.exp = null; G.error = ''; G.onField = null; G.parked = true;
  } catch (e) { G.error = e.message; }
  render(); syncLive();
}
function overPanel() {
  const w = now().winner, saved = G.game.saved, done = turns().length;
  return `<div class="over">${w === 0 || w === 1 ? `${esc(sideName(w))} wins` : now().early ? 'No result' : 'A draw'}</div>
    <p class="tag">${done} turn${done === 1 ? '' : 's'}${now().early ? ' · ended before the last faint' : ''}</p>
    ${saved ? `<p class="${saved.at ? 'tag' : 'err'}" data-rate="saved line">${saved.at ? `Saved to ${esc(saved.at)}` : esc(saved.error)}</p>` : ''}
    <p>${redoRow()}</p>
    ${now().early ? '<div class="cmd"><button class="btn ghost sm" data-act="resume">Back to the game</button></div>' : ''}${
      stepsBar(done && {act: 'redo', attrs: `data-turn="${done}"`, label: `turn ${done}`}, {act: 'again', label: 'New game'})}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
// a name I take back (an undone switch or send-in) is a guess again
async function release() {
  const r = G.rec, keep = [[], []];
  for (const c of Object.values(r ? r.said : {})) { const i = c.switch ?? c.pivot_to; if (i != null) keep[c.side].push(i); }
  for (const [key, i] of Object.entries(r ? r.told : {})) if (key.startsWith('switch|')) keep[+key.split('|')[1][1] - 1].push(i);
  for (const [key, i] of Object.entries(G.sends)) keep[+key[0]].push(i);
  try { apply(await api('/api/play/release', {keep})); } catch (e) { G.error = e.message; }
  if (now().kind === 'record') recChanged(); else render();
}
// ---- the three tabs: switches, then Megas, then the moves ----
const TABS = [['pre', 'Pre-move'], ['mega', 'Mega'], ['moves', 'Moves']];
const placeOf = a => [a.side, a.slot];
const switchers = () => actors().filter(a => menuOf(placeOf(a)).some(x => x.view.switch));
// who could Mega this turn: one that switched out can't
const evolvers = () => actors().filter(a => !G.rec.switched.includes(keyOf(placeOf(a))) && menuOf(placeOf(a)).some(x => x.choice.mega));
const evolved = side => Object.keys(G.rec.mega).some(k => G.rec.mega[k] && +k[0] === side);
const stillOpen = {                              // what that tab could still be asked
  pre: () => switchers().filter(a => !G.rec.switched.includes(keyOf(placeOf(a))) && comersFor(placeOf(a)).length),
  mega: () => evolvers().filter(a => !evolved(a.side)),                       // one a side
};
const hasTab = v => v === 'moves' || !!(v === 'pre' ? switchers() : evolvers()).length;
const after = v => (v === 'pre' && stillOpen.mega().length ? 'mega' : 'moves');
function goTo(stage) {
  const r = G.rec;
  Object.assign(r, {stage, draft: null, entering: null, using: null, pane: 0, more: false, sel: null, typed: ''});
  if (stage === 'moves') recChanged();
}
const reopened = () => { G.rec.done = 0; G.rec.ended = false; };            // a switch or Mega changed: the cards are asked again
const tabsHtml = () => '' && `<div class="rtabs">${TABS.map(([v, name]) => `<button class="${v === G.rec.stage ? 'on' : ''}" data-act="rectab" data-v="${v}" ${
  G.rec.draft || !hasTab(v) ? 'disabled' : ''}>${name}</button>`).join('')}</div>`;
// The four on the field, always in the same places on every tab: player 2's two, then player 1's, as the field reads.
const lineup = () => [1, 0].flatMap(s => actors().filter(a => a.side === s));
// Each Pokémon carries its own marks, on every tab: what has happened to it this turn, and, in `offer`, what a click on it
// would do here.
function monButton(a, attrs, cls = '', offer = '') {
  const r = G.rec, key = keyOf(placeOf(a)), forced = r.stage === 'moves' && leftBy(a), early = r.switched.includes(key), mega = !!r.mega[key];
  const into = early && menuOf(placeOf(a)).find(x => x.choice.switch === r.said[key].switch);
  const switched = early || !!forced, to = forced ? comerOf(forced)?.name : into && into.view.switch;
  const marks = (switched || offer === 'switch' ? ICON.switch : '') + (mega || offer === 'mega' ? ICON.mega : '');
  const did = `${switched ? `<span class="sub2">switched to ${esc(to || 'another')}</span>` : ''}${mega ? '<span class="sub2">Mega Evolved</span>' : ''}`;
  return `<button class="opt side${a.side} ${cls}" ${attrs}>${marks ? `<span class="marked">${marks}</span>` : ''}${sprite(a.species)}<b>${esc(a.name)}</b><span class="sub2 ${a.side ? 'foename' : 'myname'}">${esc(short(a.side))}</span>${did}</button>`;
}
const row = buttons => `<div class="cmd inorder">${buttons}</div>`;
// Only the Pokémon: a click starts what this tab is for, or takes back what it already has.
function monButtons() {
  const r = G.rec, pre = r.stage === 'pre';
  return `<p class="tag">${pre ? 'Who switched out?' : 'Who Mega Evolved?'}</p>${row(lineup().map(a => {
    const key = keyOf(placeOf(a)), done = pre ? r.switched.includes(key) : !!r.mega[key];
    const can = done || stillOpen[r.stage]().some(b => keyOf(placeOf(b)) === key);
    return monButton(a, `data-act="${pre ? 'recswap' : 'recmega'}" data-side="${a.side}" data-slot="${a.slot}" ${can ? '' : 'disabled'}`, done ? 'picked' : '', can ? (pre ? 'switch' : 'mega') : '');
  }).join(''))}`;
}
// The last switch or Mega entered, as a draft to look at again: kept by going on, discarded by going back.
function entered(stage) {
  const r = G.rec, key = stage === 'pre' ? r.switched[r.switched.length - 1] : Object.keys(r.mega).filter(k => r.mega[k]).pop();
  if (!key) return null;
  const o = key.split(',').map(Number);
  return {kind: stage === 'pre' ? 'switch' : 'mega', o, old: true, option: stage === 'pre' ? menuOf(o).find(x => x.choice.switch === r.said[key].switch) : null};
}
function toTab(stage) { G.rec.stage = stage; G.rec.draft = entered(stage); }
// The entry being written, at the foot of the game log.
function draftEntry() {
  const r = G.rec, step = recStep(), name = o => sideSpan(o[0], actorOf(o).name);
  if (r.draft) {
    const {kind, o, option} = r.draft;
    return kind === 'switch' ? `<div>${ICON.switch} ${name(o)} switched out, ${option ? sideSpan(o[0], option.view.switch) : 'another'} came in</div>`
      : `<div>${ICON.mega} ${name(o)} Mega Evolved</div>`;
  }
  if (step.ask === 'comesin') return `<div>${ICON.switch} ${name(step.o)} switched out, …</div>`;
  if (r.stage !== 'moves' || !['able', 'move', 'card', 'comer'].includes(step.ask) || !step.o || r.switched.includes(keyOf(step.o))) return '';
  const said = r.said[keyOf(step.o)];
  const used = said && (usable(step.o).find(([x]) => x.choice.move === said.move && String(x.choice.target) === String(said.target)) || [])[0];
  const lines = ['card', 'comer'].includes(step.ask) && step.card ? results(r, step.card) : [];
  const came = step.ask === 'comer' ? `<div class="tag">${switchLine(step.draw)}</div>` : '';
  return `<div>${name(step.o)} ${used ? `used <b>${esc(used.view.move)}</b>${used.view.target ? ` → ${esc(used.view.target)}` : ''}` : '…'}</div>${lines.map(t => `<div class="tag">${esc(t)}</div>`).join('')}${came}`;
}
function paintDraft() {
  document.querySelectorAll('.draftstep').forEach(e => e.remove());
  const list = $('#field .steplist');
  if (!list || !G.game || now().kind !== 'record' || !G.rec || G.redo || G.ending || (G.rec.stage === 'moves' && !G.exp)) return;
  const html = draftEntry();
  if (!html) return;
  list.insertAdjacentHTML('beforeend', `<div class="draftstep">${html}</div>`);
  if (G.rec.draft) list.lastElementChild.scrollIntoView({block: 'nearest'});
}
async function confirmDraft() {
  const r = G.rec, {kind, o, option, old} = r.draft, stage = r.stage;
  r.draft = null;
  if (!old) {                                    // one looked at again is already in
    reopened();
    if (kind === 'switch') await say(o, option); else { r.mega[keyOf(o)] = true; recChanged(); }
  }
  goTo('moves');                                 // 040: the line is in; who moved next
  render();
}
function comersFor(o) {                          // [option, its number in the menu] of each who could come in there
  const taken = Object.entries(G.rec.said).filter(([k]) => +k[0] === o[0]).map(([, c]) => c.switch);
  return menuOf(o).map((x, k) => [x, k]).filter(([x]) => x.view.switch && !(x.choice.switch != null && taken.includes(x.choice.switch)));
}
function comesInButtons(o) {
  return `<p class="tag">Who came in for ${whose(o)}?</p><div class="cmd">${comersFor(o)
    .map(([x, k]) => keyed(`<button class="opt side${o[0]}" data-act="recsay" data-k="${k}"><!--k-->${sprite(x.view.to)}<b>${esc(x.view.switch)}</b>${x.reveal ? '<span class="sub2">first time out</span>' : ''}</button>`)).join('')}</div>`;
}
// The moves it could have used, as [option, its number in the menu], as the field stands after what I've confirmed: a
// target is a place, so it is named by whoever stands there now, and a place whose Pokémon has fainted is left out
// while the move has another to go to.
// How a move aims on the field the confirmed cards left: Grassy Surge before it ends Psychic Terrain, so Expanding Force
// aims at one foe again; Psychic Surge before it makes it hit both. The menu's labels are from the turn's start.
const PICKS = ['normal', 'any', 'adjacentFoe', 'adjacentAllyOrSelf'], SPREAD_FOES = ['allAdjacentFoes', 'randomNormal'];
function aimedNow(field, o, x) {
  const kind = field && ((field.kinds || {})[keyOf(o)] || {})[x.choice.move];
  if (!kind || !x.choice.target) return x;
  const picked = !!x.view.target_species, spread = x.view.target === 'both foes';
  if (PICKS.includes(kind) && spread) {
    const m = monAt(field, x.choice.target);
    return m ? {...x, view: {...x.view, target: m.name, target_side: x.choice.target[0], target_species: m.species}} : x;
  }
  if (SPREAD_FOES.includes(kind) && picked && x.choice.target[0] !== o[0])
    return {...x, view: {...x.view, target: 'both foes', target_side: 1 - o[0], target_species: null}};
  return x;
}
function usable(o) {
  const menu = menuOf(o), mega = !!G.rec.mega[keyOf(o)], matching = menu.some(x => !!x.choice.mega === mega);
  const field = stateAfter(G.rec.done), picks = x => !!(x.choice.target && x.view.target_species);
  const opts = menu.map((x, k) => [aimedNow(field, o, x), k]).filter(([x]) => x.view.move && (!matching || !!x.choice.mega === mega));
  const up = x => !field || !picks(x) || !downed(field, x.choice.target);
  const alive = new Set(opts.filter(([x]) => up(x)).map(([x]) => x.choice.move));
  return opts.filter(([x]) => up(x) || !alive.has(x.choice.move)).map(([x, k]) => {
    const m = field && picks(x) && monAt(field, x.choice.target);
    return [m ? {...x, view: {...x.view, target: m.name, target_species: m.species}} : x, k];
  });
}
// What it used: the move first, then, when it matters, at whom.
function usedButtons(o) {
  const r = G.rec, opts = usable(o);
  if (Closed.on() && o[0] === 1 && !r.using) return Closed.moveList(actorOf(o).species);       // theirs: the guess, and any move by typing
  const chip = x => moveChip({move: x.view.move, type: x.view.type, cat: x.view.cat, bp: x.view.bp});
  // options that read the same (Helping Hand, a move on the user, a pivot's choices of who comes in) are one choice
  const distinct = (list, key) => [...new Map(list.map(x => [key(x[0].view), x])).values()];
  const aim = v => `${v.target}|${v.target_side}`;
  const used = opts.filter(([x]) => x.choice.move === r.using);
  if (used.length) {
    return `<p class="tag">At whom?</p><div class="cmd">${distinct(used, aim).map(([x, k]) => {
      const v = x.view, side = v.target_side == null ? '' : `side${v.target_side}`;
      return keyed(`<button class="opt ${side}" data-act="recsay" data-k="${k}"><!--k-->${v.target_species ? sprite(v.target_species) : ''}<b>${esc(v.target || 'no target')}</b>${
        side ? `<span class="sub2 ${v.target_side ? 'foename' : 'myname'}">${esc(short(v.target_side))}</span>` : ''}</button>`);
    }).join('')}</div>`;
  }
  const moves = new Map();
  for (const [x, k] of opts) {
    if (!moves.has(x.choice.move)) moves.set(x.choice.move, []);
    moves.get(x.choice.move).push([x, k]);
  }
  return `<div class="cmd">${[...moves.values()].map(list => {
    const [x, k] = list[0];
    const more = distinct(list, aim).length > 1;
    const act = more ? `data-act="recuse" data-move="${esc(x.choice.move)}"` : `data-act="recsay" data-k="${k}"`;
    return keyed(`<button class="opt" ${act}><!--k-->${chip(x)}${x.view.mega ? '<span class="sub2">(Mega)</span>' : ''}</button>`);
  }).join('')}</div>`;
}
// ---- 040: the line being written, as it reads, and the blank it waits for ----
const blank = t => `<span class="blank">${esc(t)}</span>`;
const monChip = o => `<span class="mchip ent side${o[0]}">${sprite(actorOf(o).species)}${sideSpan(o[0], actorOf(o).name)}</span>`;
function usedOf(o) {                             // the option it used, as the field stands now
  const said = G.rec.said[keyOf(o)];
  return said && (usable(o).find(([x]) => x.choice.move === said.move && String(x.choice.target) === String(said.target)) || [])[0];
}
const chipOf = v => moveChip({move: v.move, type: v.type, cat: v.cat, bp: v.bp});
function sentence(step) {
  const r = G.rec, o = step.o, arrow = '<span class="arr">→</span>';
  const tail = (lines, ask) => lines.map(t => `<span class="res">${esc(t)}</span>`).join('') + (ask ? blank(ask) : '');
  if (step.ask === 'who') return blank('who moved?');
  if (step.ask === 'able') return monChip(o) + blank('could it move?');
  if (step.ask === 'comesin') return `<span class="q">Who came in for</span>${monChip(o)}${blank('who came in?')}`;
  if (step.ask === 'comer') return `<span class="q">Who came in for</span><span class="mchip">${sprite(whoLeft(step.draw).species)}${sideSpan(step.draw.side, whoLeft(step.draw).name)}</span>${blank('who came in?')}`;
  if (step.ask === 'move') {
    const mega = r.mega[keyOf(o)] ? `<span class="res">${ICON.mega} Mega</span>` : '';
    const using = r.using && usable(o).find(([x]) => x.choice.move === r.using);
    return monChip(o) + mega + (using ? chipOf(using[0].view) + arrow + blank('whom?') : blank('did what?'));
  }
  if (step.ask === 'card') {
    const list = step.card && o ? hitOrder(step) : [], used = o && usedOf(o), d = r.dmg || {i: 0, v: []};
    const lines = !step.card ? [] : list.length ? [] : results(r, step.card);
    const each = list.map((m, i) => { const v = d.v[i];
      return v == null ? (i === d.i ? blank(`${m.name} −?`) : `<span class="res dim">${esc(m.name)} −?</span>`)
        : `<span class="res">${esc(m.name)} ${v === 'miss' ? 'missed' : v === 'ko' ? 'fainted' : `−${v}%`}</span>`; }).join('');
    const head = o ? monChip(o) + (r.switched.includes(keyOf(o)) ? `<span class="res">${ICON.switch} switch</span>` : used ? chipOf(used.view) + (used.view.target ? arrow + `<span class="res">${esc(used.view.target)}</span>` : '') : '') : '<span class="q">End of turn</span>';
    if (o && list.length && used) return monChip(o) + chipOf(used.view) + `<span class="arr">→</span>` + each;
    return head + (o && list.length ? `<span class="arr">→</span>` + each : tail(lines, ''));
  }
  if (step.ask === 'megaline') return monChip(o) + `<span class="res">${ICON.mega} Mega Evolve</span>`;
  if (step.ask === 'done') return '<span class="q">That’s the turn · Next turn plays it</span>';
  return '<span class="q">Working out what the engine has happen…</span>';
}
// the owner's rating: after a line is logged, what else happened to it is a line of its own: "Gengar flinched",
// "Kingambit crit". While I type on the next "who moved?", they're tiles.
function followOns() {
  const r = G.rec, o = r.order[r.done - 1], card = o && cardOf(keyOf(o));
  if (!card) return '';
  return card.mons.filter(m => m.hurt).flatMap(m => [
    critDraw(card, m.ref) && !critDraw(card, m.ref).value ? ['crit', 'crit'] : null,
    flinchAt(card, m.ref) >= 0 ? ['flinch', 'flinched'] : null].filter(Boolean).map(([k, word]) =>
    `<button class="opt late side${m.side}" data-act="recfollow" data-ref="${esc(m.ref)}" data-k="${k}"><b>${esc(m.name)} ${word}</b><span class="sub2">after ${esc(actorOf(o).name)}</span></button>`)).join('');
}
// 035: a move alone names who used it. While I type on "who moved?", the moves of those yet to act are tiles too, each
// with whose it is; a move two have shows once a side.
function moveFirst(left) {
  return left.map(a => {
    const o = [a.side, a.slot], seen = new Set();
    return usable(o).filter(([x]) => !seen.has(x.choice.move) && seen.add(x.choice.move)).map(([x]) =>
      `<button class="opt late side${a.side}" data-act="recwhomove" data-side="${a.side}" data-slot="${a.slot}" data-move="${esc(x.choice.move)}">${chipOf(x.view)}<span class="sub2">${esc(a.name)}</span></button>`).join('');
  }).join('');
}
const optHead = (t, body, what = '') => `<div class="optcol" data-what="${esc(what)}" data-rate="logger tiles"><p class="opthead">${t}</p>${body}</div>`;
function recordPanel() {
  keyN = 0;
  const n = now();
  if (!G.rec) recStart();
  const r = G.rec;
  if (!G.exp && !G.expBusy && !expTimer) recExpect();
  if (G.ending) return endAsk();
  if (G.redo) return `<h3>Turn ${n.turn} ${redoRow()}</h3>` + redoAsk();
  if (G.applying && G.lastEntry) return G.lastEntry;             // a line being logged: nothing answers on its own meanwhile
  const step = recStep();
  answerSoon(step);
  G.entryOn = !G.redo && !G.ending && (step.ask === 'who' || (step.ask === 'card' && !step.o));
  if (G.entryOn) return (G.lastEntry = entryPanel(step));
  let body = '', fwd = null, ph = 'type a name, a move, a target, then HP left';
  const who = o => sideSpan(o[0], actorOf(o).name);
  if (step.ask === 'pre' || step.ask === 'mega' || step.ask === 'draft') {
    body = optHead('One moment…', '');
  } else if (step.ask === 'comesin') {
    body = optHead(`${who(step.o)} switched · who came in?`, comesInButtons(step.o).replace(/^<p class="tag">.*?<\/p>/, ''), 'came in');
  } else if (step.ask === 'wait') body = optHead('Working out what the engine has happen…', '');
  else if (step.ask === 'who') {
    ph = 'who moved: a name, or part of';
    body = optHead('Who moved? Yet to act, fastest first:', row(step.guess.map((a, i) =>
      monButton(a, `data-act="recorder" data-side="${a.side}" data-slot="${a.slot}" ${i ? '' : 'data-enter="1"'}`, i ? '' : 'likely')).join('')
      + moveFirst(step.left) + followOns()), 'who');
    fwd = {act: 'recdone', label: `Next turn · ${step.left.length} still to move`, off: true};
  } else if (step.ask === 'able') {
    const button = (v, text, extra) => `<button class="opt side${step.o[0]} ${extra ? 'likely' : ''}" data-act="recable" data-v="${v}" ${extra}><b>${text}</b></button>`;
    const yes = step.draw.value;
    body = optHead(`Was ${who(step.o)} able to move?`, `<div class="cmd">${button(1, 'It moved', yes ? 'data-enter="1"' : '')}${button(0, "It couldn't move", yes ? '' : 'data-enter="1"')}</div>`);
  } else if (step.ask === 'move') {
    const o = step.o, key = keyOf(o), extras = [];
    if (!r.using && comersFor(o).length && !r.mega[key])
      extras.push(`<button class="opt extra" data-act="recsw"><b>switch</b><span class="sub2">${ICON.switch}</span></button>`);
    if (!r.using && !r.mega[key] && !evolved(o[0]) && menuOf(o).some(x => x.choice.mega))
      extras.push(`<button class="opt extra" data-act="recmg"><b>mega</b><span class="sub2">${ICON.mega}</span></button>`);
    const head = r.using ? `Whom ${esc((usable(o).find(([x]) => x.choice.move === r.using) || [[{view: {move: ''}}]])[0].view.move)} was aimed at:` : `${who(o)} can:`;
    body = optHead(head, (extras.length ? row(extras.join('')) : '') + usedButtons(o).replace(/^<p class="tag">At whom\?<\/p>/, ''), r.using ? 'target' : 'menu');      // switch and mega first: "bla me"
    ph = r.using ? 'at whom' : `what ${actorOf(o).name} did: a move, switch or mega`;
  } else if (step.ask === 'megaline') {
    body = optHead('Finished · log it:', '<div class="cmd"><button class="opt logit" data-forward data-act="recmglog"><b>log</b><span class="sub2">↵</span></button></div>', 'extra');
    ph = 'Enter logs the Mega Evolution';
  } else if (step.ask === 'comer') {
    body = optHead('Who came in:', besideList(step, comerButtons(step.draw).replace(/^<p class="tag">.*?<\/p>/, '')), 'came in');
    fwd = {act: 'recnext', label: 'Log it', off: G.expStale || !comerOf(step.draw)};
  } else if (step.ask === 'card') {             // the owner's rating: only what each target took, then log it
    const o = step.o, at = `${r.done}|${r.ended}`, list = step.card && o ? hitOrder(step) : [];
    if (r.cardAt !== at) { r.cardAt = at; r.dmg = null; }
    const d = r.dmg || {i: 0, v: []};
    const logBtn = '<div class="cmd"><button class="opt logit" data-forward data-act="reclog"><span class="lb">log</span><span class="sub2">↵</span></button></div>';
    if (!step.card) body = optHead(`${esc(actorOf(o).name)} didn't get to move.`, '');
    else if (list.length) body = optHead('What each took, left to right on the screen:', `<div class="dmgs">${list.map((m, i) => {
      const v = d.v[i], guess = Math.max(0, hpPercent(m.was.hp, m.max) - hpPercent(m.hp, m.max));
      return `<div class="dmg side${m.side} ${i === d.i ? 'on' : ''}">${sprite(m.species)}<b>${esc(m.name)}</b><span class="took">${
        v == null ? `<i>−${guess}%?</i>` : v === 'miss' ? 'missed' : v === 'ko' ? 'fainted' : `−${v}%`}</span></div>`; }).join('')}</div>` + logBtn, 'extra');
    else body = optHead('Finished · log it:', logBtn, 'extra');
    ph = '-10 -30 for each target in turn · m a miss · ko · Enter logs it';
    } else {
    const e = G.exp;
    body = optHead('That’s the turn. To change something, click it in the turn log.', e.first_out.map((f, n) => `<p class="tag">${sideSpan(f.side, short(f.side))} had one forced in: which is it?</p><div class="cmd">${f.options.map(x =>
      `<button class="opt side${f.side}" data-act="recreveal" data-q="${n}" data-species="${esc(x.species)}">${sprite(x.species)}<b>${esc(x.name)}</b></button>`).join('')}</div>`).join(''));
    fwd = {act: 'recdone', label: 'Next turn', off: G.busy || G.expStale};
  }
  const label = backLabel(), line = `${n.turn}|${r.done}|${r.ended}|${r.coming}|${r.logged}|${r.megaLine ? 'mega' : ''}`;
  const logged = r.logged ? `<p class="tag logged">Logged ${esc(r.logged)}</p>` : '';
  const src = `<span class="ph-src" hidden data-line="${esc(line)}" data-ph="${esc(ph)}" data-typed="${esc(step.ask === 'card' ? (r.dmg ? r.dmg.text : r.typed || '') : '')}"></span>`;
  return `<div class="sentence" data-rate="logger line"><span class="tn">Turn ${n.turn}</span>${sentence(step)}</div>
    <div class="rbody"><div class="promptcol" data-rate="prompt">${src}${logged}</div>${body}</div>`
    + stepsBar(label && {act: 'recundo', label}, fwd) + (G.error ? `<p class="err">${esc(G.error)}</p>` : '');
}
// ---- the checklist: once a move is picked, it names the move and each step it needs, ticked off as they're filled ----
const STEP_NAMES = {target: 'Target', before: 'Did it hit', damage: 'Damage', after: 'After effects', shown: 'Item or ability', came: 'Came in'};
const aimOf = v => `${v.target}|${v.target_side}`;
function moveSteps(step) {
  const r = G.rec, o = step.o;
  if (!o || r.switched.includes(keyOf(o)) || step.stuck) return null;
  const said = r.said[keyOf(o)], id = said ? said.move : step.ask === 'move' ? r.using : null;
  if (!id) return null;
  const opts = usable(o).filter(([x]) => x.choice.move === id), view = opts.length ? opts[0][0].view : null;
  if (!view) return null;
  const aims = new Set(opts.map(([x]) => aimOf(x.view)));
  const target = said ? (opts.find(([x]) => String(x.choice.target) === String(said.target)) || [])[0]?.view.target : null;
  const out = [];
  if (aims.size > 1) out.push({k: 'target', val: target ? esc(target) : ''});
  if (step.ask === 'move') return {view, out, at: 0};                       // the rest shows once the engine has played it
  const card = step.card;
  if (card) for (const p of panes(card)) if (p !== 'none') out.push({k: p, val: esc(summary(r, card, p))});
  if (card) for (const d of switches(card)) out.push({k: 'came', val: comerOf(d) ? esc(comerOf(d).name) : ''});
  const first = aims.size > 1 ? 1 : 0;
  const at = step.ask === 'comer' ? first + panes(card).filter(p => p !== 'none').length + r.coming : first + r.pane;
  return {view, out, at};
}
function checklist(step) {
  const c = moveSteps(step);
  if (!c) return '';
  const {view, out, at} = c, o = step.o;
  const rows = out.map((x, i) => {
    const state = i < at ? 'done' : i === at ? 'now' : 'todo';
    return `<div class="ck ${state}"><span class="ring">${i < at ? '✓' : ''}</span><span>${STEP_NAMES[x.k]}<span class="val">${i <= at ? x.val || (i === at ? 'now' : '') : ''}</span></span></div>`;
  }).join('');
  const ready = at >= out.length ? '<div class="ckready">✓ Ready · Shift Enter confirms</div>' : '';
  return `<div class="checklist" style="--ty:${typeColor(view.type)}">${moveChip({move: view.move, type: view.type, cat: view.cat, bp: view.bp})}
    <div class="ckby">by ${sideSpan(o[0], actorOf(o).name)} · ${esc(short(o[0]))}</div>${rows || '<div class="tag">Nothing to fill in.</div>'}${ready}</div>`;
}
const besideList = (step, body) => { const c = checklist(step); return c ? `<div class="withlist">${c}<div>${body}</div></div>` : body; };

// what going back would do now, in words; it follows recUndo
function backLabel() {
  if (G.rec.megaLine) return 'not a Mega';
  const r = G.rec, redo = turns().length ? `turn ${turns().length}` : null;
  if (r.coming != null) return r.told[recStep().draw?.key] != null ? 'choose again' : 'what the move did';
  if (r.using) return 'which move';
  if (r.more) return 'close "something else"';
  if (r.draft) return r.draft.old ? 'discard this entry' : r.draft.kind === 'switch' ? 'who came in' : 'who Mega Evolved';
  if (r.entering) return 'who switched out';
  if (r.stage !== 'moves') return entered(r.stage) ? 'reopen last entry' : r.stage === 'mega' && hasTab('pre') ? 'Pre-move' : redo;
  if (r.ended && cardOf('end')) return 'end of turn';
  const o = r.order[r.done], moving = o && !r.switched.includes(keyOf(o));
  if (moving && r.said[keyOf(o)]) return 'which move';
  if (moving && r.mega[keyOf(o)]) return 'the Mega';
  if (moving && r.asked[keyOf(o)]) return 'could it move';
  if (o && r.hand.includes(keyOf(o))) return 'who moved';
  if (r.done > r.switched.length) return 'reopen last entry';
  return Object.values(r.mega).some(Boolean) ? 'the Mega' : r.switched.length ? 'the switch' : redo;
}
function recUndo() {                             // one step back: the end, then a move said, a Pokémon placed, a card confirmed
  const r = G.rec;
  r.logged = '';
  if (r.megaLine) { const o = r.megaLine; r.megaLine = null; delete r.mega[keyOf(o)]; r.order.push(o); r.hand.push(keyOf(o)); recChanged(); return; }
  r.sel = null; r.typed = ''; r.stay = true;
  if (r.coming != null) {
    const key = recStep().draw?.key;
    if (key && r.told[key] != null) { delete r.told[key]; release(); } else r.coming = null;
    return;
  }
  if (r.using) { r.using = null; return; }
  if (r.more) { r.more = false; return; }
  if (r.draft) {
    const {kind, o, old} = r.draft, key = keyOf(o);
    r.draft = null;
    if (!old) { if (kind === 'switch') r.entering = o; return; }
    reopened();                                  // looked at again and rejected: it goes
    if (kind === 'mega') { delete r.mega[key]; recChanged(); return; }
    delete r.said[key]; r.switched = r.switched.filter(k => k !== key); r.order = r.order.filter(x => keyOf(x) !== key);
    release();
    return;
  }
  if (r.entering) { r.entering = null; return; }
  if (r.stage !== 'moves') {
    const last_ = entered(r.stage);
    if (last_) r.draft = last_;
    else if (r.stage === 'mega' && hasTab('pre')) toTab('pre');
    else if (turns().length) G.redo = turns().length;          // nothing left to take back
    return;
  }
  r.pane = 0; r.cardAt = null;                                // 040: the card opens on the HP; back goes to what it used
  if (r.ended) { r.ended = false; if (cardOf('end')) return; }
  const o = r.order[r.done], moving = o && !r.switched.includes(keyOf(o));
  if (moving && r.asked[keyOf(o)] && !r.said[keyOf(o)]) { delete r.asked[keyOf(o)]; return; }
  if (moving && r.said[keyOf(o)]) { delete r.said[keyOf(o)]; recChanged(); return; }
  if (moving && r.mega[keyOf(o)]) { delete r.mega[keyOf(o)]; recChanged(); return; }        // 040: "bla me" taken back
  if (o && r.hand.includes(keyOf(o))) { r.hand = r.hand.filter(k => k !== keyOf(o)); r.order.length = r.done; recChanged(); return; }
  if (r.done > r.switched.length) { r.order.length = r.done; r.done--; logLine('undone', actorOf(r.order[r.done]).name); return; }       // a switch's card holds nothing of mine
  r.order.length = r.switched.length;
  const megaKey = Object.keys(r.mega).filter(k => r.mega[k]).pop();
  if (megaKey) { r.megaLine = megaKey.split(',').map(Number); recChanged(); return; }       // the Mega's line opens again, to fix or take back
  const key = r.switched.pop();
  if (key) { delete r.said[key]; r.order = r.order.filter(x => keyOf(x) !== key); reopened(); release(); return; }
  if (turns().length) G.redo = turns().length;
}
// a species shows itself: the server puts it in a guess's place and starts the turn's search again; what I said stays
async function showSpecies(side, species, index) {
  const reply = await api('/api/play/reveal', {side, species, index});
  apply(reply);
  G.exp = null;
  syncLive();
  return reply.index;
}
// ---- a closed sheet: what theirs used, or showed, goes on its sheet; a move its stand-in lacks is put in first ----
async function closedSeen(body) {
  const out = await api('/api/play/seen', body);
  apply(out);
  G.exp = null; G.error = '';
  syncLive();
  return out;
}
async function closedUse(move) {
  const r = G.rec, step = recStep(), o = step.o;
  if (!o) return;
  try {
    const sh = G.game.closed.species[actorOf(o).species] || {seen: {moves: []}};
    if (!sh.seen.moves.includes(move)) {
      const out = await closedSeen({species: actorOf(o).species, move});
      if (!out.playable) { G.error = `The engine can't play that move yet. It's on the sheet now: pick what it should play as.`; render(); return; }
      if (r.done) await recExpect();             // the cards so far say how it aims now (Grassy Surge before Expanding Force)
    }
    const opts = usable(o).filter(([x]) => x.choice.move === move);
    if (!opts.length) { G.error = 'That move is not open to it now.'; render(); return; }
    const aims = new Set(opts.map(([x]) => `${x.view.target}|${x.view.target_side}`));
    if (aims.size > 1) { r.using = move; recChanged(); return; }
    await say(o, opts[0][0]);
  } catch (e) { G.error = e.message; render(); }
}
async function closedShown(species, kind, value) {
  try {
    const sh = G.game.closed.species[species];
    await closedSeen({species, [kind]: value, remove: sh && sh.seen[kind] === value});
    if (G.rec && now().kind === 'record') recChanged(); else render();
    paintPop();
  } catch (e) { G.error = e.message; render(); }
}
// their plate on the field opens Item and Ability, to confirm any time
let pop = null;                                 // {species, name, plate}
function paintPop() {
  let box = document.getElementById('cpop');
  if (!pop) { if (box) box.remove(); return; }
  if (!box) { box = Object.assign(document.createElement('div'), {id: 'cpop', className: 'cpop'}); document.body.appendChild(box); }
  box.className = `cpop ${pop.side ? '' : 'mine'}`;
  box.innerHTML = Closed.plateSheet(pop.species, pop.name, pop.side);
  const plate = document.querySelector(`.plate.cplate[data-side="${pop.side}"][data-species="${pop.species}"]`) || pop.plate, r = plate.getBoundingClientRect();
  const fd = (document.querySelector('#field .fd') || plate).getBoundingClientRect();   // it stays on the field: mine open up, theirs down
  box.style.maxHeight = `${fd.height - 12}px`;
  box.style.left = `${Math.max(fd.left + 6, Math.min(fd.right - box.offsetWidth - 6, r.left)) + scrollX}px`;
  const h = box.offsetHeight;
  const top = pop.side ? Math.min(r.bottom + 6, fd.bottom - h - 6) : Math.max(fd.top + 6, r.top - h - 6);
  box.style.top = `${top + scrollY}px`;
}
document.addEventListener('click', e => {
  const plate = e.target.closest('.plate.cplate');
  if (plate) {
    const side = +plate.dataset.side, same = pop && pop.species === plate.dataset.species && pop.side === side;
    pop = same ? null : {species: plate.dataset.species, name: plate.dataset.name, side, plate};
    paintPop(); return;
  }
  if (pop && !e.target.closest('#cpop')) { pop = null; paintPop(); }
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && pop) { pop = null; paintPop(); e.stopPropagation(); } }, true);
// the closed sheet's start screen: one search fills their six (033)
document.addEventListener('input', e => { if (e.target.matches('[data-closed-search]')) closedPicked(Closed.pickerInput(e.target.value)); });
document.addEventListener('keydown', e => {
  if (!e.target.matches || !e.target.matches('[data-closed-search]')) return;
  if (closedPicked(Closed.pickerKey(e, G.closedForm, D.closed_page.species))) { e.preventDefault(); e.stopPropagation(); }
});
document.addEventListener('click', e => {
  // the picker sits in the middle column now (040), their six on the right: answer either
  if (G.game || !D.closed_page || !e.target.closest('.copp, [data-closed-match], [data-closed-type], [data-closed-clear], [data-closed-remove], [data-closed-slot]')) return;
  if (e.detail > 1 && e.target.closest('[data-closed-match]')) return;      // a double-click adds once, not the next one too
  closedPicked(Closed.pickerClick(e.target, G.closedForm, D.closed_page.species));
});
document.addEventListener('change', e => {
  const t = e.target;
  if (t.matches('[data-closed-name]')) G.closedForm.name = t.value.trim();
  else if (t.matches('[data-closed-other]') && t.value.trim()) closedShown(t.dataset.species, t.dataset.closedOther, t.value.trim().toLowerCase().replace(/[^a-z0-9]/g, ''));
});
async function say(o, option) {
  const r = G.rec, key = keyOf(o);
  let choice = {...option.choice};
  if (!option.view.switch) delete choice.pivot_to;          // who a pivot brings in is asked once the move has landed
  if (option.reveal && option.view.switch) {
    const index = await showSpecies(o[0], option.reveal);
    choice.switch = index;
  }
  r.said[key] = choice; r.using = null; r.stay = false;
  if (r.stage === 'pre') {                       // a switch: it goes before every move
    delete r.mega[key]; delete r.fixes[key];
    if (!r.switched.includes(key)) r.switched.push(key);
    r.hand = r.hand.filter(k => k !== key);
    r.order = [...r.switched.map(k => k.split(',').map(Number)), ...r.order.filter(x => !r.switched.includes(keyOf(x)))];
  }
  recChanged();
}
// A question with only one answer answers itself. Going back (Esc, a click on a move) turns this off until I go on.
function onlyAnswer(step) {
  const r = G.rec;
  if (!step || r.stay || G.expStale || G.redo || G.busy) return null;
  const one = list => (list.length === 1 ? list[0] : null);
  if (step.ask === 'pre' || step.ask === 'mega') return stillOpen[step.ask]().length || Object.keys(r.mega).length || r.switched.length ? null : () => recAct('recstage', {v: after(step.ask)});
  if (step.ask === 'comesin') { const x = one(comersFor(step.o)); return x && (() => recAct('recsay', {k: x[1]})); }
  if (step.ask === 'move') {
    const used = usable(step.o).map(([y]) => y);
    const x = one([...new Map(used.map(y => [`${y.view.move}|${y.view.target}|${y.view.target_side}`, y])).values()]);
    return x && (() => say(step.o, x));
  }
  if (step.ask === 'card') return !step.card || panes(step.card)[0] === 'none' ? () => recAct('recnext', {}) : null;
  if (step.ask === 'comer') return step.draw.options.length === 1 && !comerOf(step.draw) ? () => recAct('reccomer', {i: 0}) : null;
  if (step.ask === 'done') {
    const f = G.exp.first_out.findIndex(x => x.options.length === 1);
    if (f >= 0) return () => recAct('recreveal', {q: f, species: G.exp.first_out[f].options[0].species});
  }
  return null;
}
let answering = null;
function answerSoon(step) {
  if (answering || !onlyAnswer(step)) return;
  answering = setTimeout(async () => {
    answering = null;
    const act = onlyAnswer(openStep());
    if (!act) return;
    try { await act(); } catch (e) { G.error = e.message; render(); }
  }, 0);
}
// the card on screen, if one is
function openStep() {
  return G.game && G.rec && now().kind === 'record' && (G.exp || G.rec.stage !== 'moves') ? recStep() : null;
}
function openCard() {
  const step = openStep();
  return step && step.ask === 'card' ? step : null;
}
async function recAct(name, data) {
  const r = G.rec, step = openStep();
  if (['recnext', 'recorder', 'recstage', 'recable'].includes(name)) r.stay = false;
  try {
    const o = [+data.side, +data.slot];
    if (name === 'recmega') {                     // a click on a Pokémon starts its entry; on one already entered, takes it back
      if (r.mega[keyOf(o)]) { delete r.mega[keyOf(o)]; reopened(); recChanged(); return; }
      r.draft = {kind: 'mega', o};
    } else if (name === 'recswap') {
      const key = keyOf(o);
      if (r.switched.includes(key)) {
        delete r.said[key]; r.switched = r.switched.filter(k => k !== key); r.order = r.order.filter(x => keyOf(x) !== key);
        reopened(); await release(); return;
      }
      r.entering = o;
    } else if (name === 'recconfirm') { if (r.draft) await confirmDraft(); return; }
    else if (name === 'recstage') { goTo(data.v); render(); return; }
    else if (name === 'rectab') { r.stay = true; goTo(data.v); }
    else if (name === 'recorder') { const o = [+data.side, +data.slot]; r.order.push(o); r.hand.push(keyOf(o)); r.sel = null; recChanged(); return; }
    else if (name === 'recable') { r.told[step.draw.key] = data.v === '1'; r.asked[keyOf(step.o)] = true; recChanged(); return; }
    else if (name === 'reccomer') {
      const d = step.draw, x = d.options[+data.i];
      r.told[d.key] = x.reveal ? await showSpecies(d.side, x.reveal) : x.to;
      recChanged(); return;
    } else if (name === 'recuse') r.using = data.move;
    else if (name === 'recsay') {
      if (r.stage !== 'pre') { await say(step.o, menuOf(step.o)[+data.k]); return; }
      r.draft = {kind: 'switch', o: step.o, option: menuOf(step.o)[+data.k]}; r.entering = null;
      r.logged = `${actorOf(step.o).name}’s line`;
      await confirmDraft(); return;
    }
    else if (name === 'recsw') {                  // 040: "did what?" ⇄ switch: it goes before every move
      const o = step.o;
      r.order.length = r.done; r.hand = r.hand.filter(k => k !== keyOf(o)); r.using = null;
      r.stage = 'pre'; r.entering = o;
    } else if (name === 'recmg') {                // 040: "bl me" is a line of its own, Blaziken · Mega Evolve, logged by Enter
      const o = step.o;
      r.mega[keyOf(o)] = true; r.using = null; r.megaLine = o;
      r.order.length = r.done; r.hand = r.hand.filter(k => k !== keyOf(o));      // its move is asked later, as its own line
      recChanged(); return;
    } else if (name === 'recfollow') {           // a follow-on to the line just logged
      const o = r.order[r.done - 1], card = cardOf(keyOf(o)), m = card.mons.find(x => x.ref === data.ref);
      if (data.k === 'crit') setDraw(r, critDraw(card, data.ref), true);
      else edit(r, card, 'receffect', {i: flinchAt(card, data.ref)});
      r.logged = `${m.name} ${data.k === 'crit' ? 'crit' : 'flinched'}`; logLine('logged', r.logged);
      recChanged(); return;
    } else if (name === 'recmglog') {
      const o = r.megaLine; r.megaLine = null;
      r.logged = `${actorOf(o).name}’s Mega Evolution`; logLine('logged', `${actorOf(o).name} Mega Evolve`);
    } else if (name === 'recmgundo') {
      const o = r.megaLine; r.megaLine = null; delete r.mega[keyOf(o)];
      r.order.push(o); r.hand.push(keyOf(o));                     // back to "Blaziken · did what?"
      recChanged(); return;
    }
    else if (name === 'reclog') {                 // 040: the line is done: what's left on the card stays as the engine has it
      if (G.expStale || !step || step.ask !== 'card') return;
      r.sel = null; r.typed = ''; r.more = false;
      if (step.card && switches(step.card).length) r.coming = 0;
      else { r.pane = 0; r.coming = null; r.logged = step.o ? `${actorOf(step.o).name}’s line` : 'the end of turn'; logLine('logged', ($('#choose .sentence') || {}).innerText || r.logged); if (step.o) r.done++; else r.ended = true; }
    }
    else if (name === 'recwhomove') {             // who and what at once: "dra" is Latios's Draco Meteor
      r.order.push(o); r.hand.push(keyOf(o)); r.sel = null;
      const opts = usable(o).filter(([x]) => x.choice.move === data.move);
      const aims = new Set(opts.map(([x]) => `${x.view.target}|${x.view.target_side}`));
      if (opts.length && aims.size === 1) { await say(o, opts[0][0]); return; }
      r.using = data.move; recChanged(); return;
    }
    else if (name === 'recredo') { r.pane = 0; r.more = false; delete r.said[keyOf(step.o)]; delete r.fixes[keyOf(step.o)]; await release(); return; }
    else if (name === 'recnext') {
      if (G.expStale) return;
      r.sel = null; r.typed = ''; r.more = false;
      const asks = switches(step.card).length;
      if (step.ask === 'card' && step.card && r.pane < panes(step.card).length - 1) r.pane++;
      else if (asks && (step.ask === 'card' ? 0 : r.coming + 1) < asks) r.coming = step.ask === 'card' ? 0 : r.coming + 1;
      else { r.pane = 0; r.coming = null; r.logged = step.o ? `${actorOf(step.o).name}’s line` : 'the end of turn'; logLine('logged', ($('#choose .sentence') || {}).innerText || r.logged); if (step.o) r.done++; else r.ended = true; }
    } else if (name === 'recopen') { r.stay = true; r.coming = null; r.stage = 'moves'; r.draft = null; r.entering = null; r.using = null; if (data.i !== 'end') r.done = +data.i; r.ended = false; r.sel = null; r.typed = ''; r.pane = 0; r.more = false; }
    else if (name === 'recmore') { r.more = !r.more; r.typed = ''; }
    else if (name === 'recundo') recUndo();
    else if (name === 'recsel') { if (r.sel === data.ref) return; r.sel = data.ref; r.typed = ''; }
    else if (name === 'recreveal') {
      const f = G.exp.first_out[+data.q];
      await showSpecies(f.side, data.species, f.team);
      recChanged(); return;
    } else if (step && step.ask === 'card' && step.card && edit(r, step.card, name, data)) { recChanged(150); return; }
  } catch (e) { G.error = e.message; }
  render();
}
function recKey(e) {                             // true when the key was the record's
  if (!G.game || !G.rec || now().kind !== 'record') return false;
  if (G.ending) {                                // only a name picked answers, so a stray Enter ends nothing
    e.preventDefault();
    if (e.key === 'Escape' || e.key === 'Backspace') { G.ending = false; render(); }
    return true;
  }
  if (G.redo && (e.key === 'Escape' || e.key === 'Backspace')) { e.preventDefault(); G.redo = null; render(); return true; }
  const enter = $('#choose [data-enter]');
  if (e.key === 'Enter') {                       // 040: with nothing to pick, Enter logs the line, as Shift Enter does
    e.preventDefault();
    const go = enter || $('#choose [data-forward]');
    if (go && !go.disabled) go.click();
    return true;
  }
  const step = G.redo ? null : openCard();
  if (step && step.card && dmgKey(step, e)) { e.preventDefault(); return true; }
  if (step && step.card) {
    const did = cardKey(G.rec, step.card, e);
    if (did) { e.preventDefault(); if (did === 'look') render(); else recChanged(did === 'edit' ? 250 : 0); return true; }
  }
  return true;
}
// ---- 040: the whole line, read at once (reader.js), as on the owner's other computer ----
// I type the line; Enter reads it and tells the engine what I said: who and what it used first, then each outcome I
// named (a miss, a crit, a burn, a flinch, Protect worked or failed), then each HP. What I didn't say is taken the likely
// way (the engine's TellingRng). Esc on an empty box opens the last line again, as it was typed.
const HABITS = 'turnHabits';
const habits = () => { try { return JSON.parse(localStorage.getItem(HABITS)) || {words: {}, users: {}}; } catch { return {words: {}, users: {}}; } };
function learn(ev) {                              // the words I used, and who I log each move with
  const h = habits(), word = w => w.toLowerCase().replace(/[^a-z0-9]/g, '');
  for (const p of ev.parts) {
    const name = p.what === 'move' ? ev.move && ev.move.name : ['who', 'target', 'comer'].includes(p.what) ? p.as : null;
    if (name && word(p.word)) { const w = (h.words[word(p.word)] ||= {}); w[name] = (w[name] || 0) + 1; }
  }
  if (ev.move && ev.who) { const u = (h.users[ev.move.id] ||= {}), k = `${ev.who.side}:${ev.who.species}`; u[k] = (u[k] || 0) + 1; }
  try { localStorage.setItem(HABITS, JSON.stringify(h)); } catch { /* full: habits are a nicety */ }
}
const PROTECTS = /^(protect|detect|spikyshield|kingsshield|banefulbunker|silktrap|burningbulwark|obstruct|maxguard)$/;
const sheetOf = sp => { const all = (G.game.closed || {}).species || {}; return all[sp] || all[Object.keys(all).find(k => sp.startsWith(k + '-'))] || null; };
function turnData(step) {
  const r = G.rec, before = stateAfter(r.done), board = last().board, h = habits();
  const lineup = before ? before.mons.filter(m => m.slot != null && m.species !== '?').map(m => ({side: m.side, slot: m.slot, name: m.name, species: m.species})) : actors();
  const mons = lineup.map(a => {
    const o = [a.side, a.slot], b = board[a.side].find(m => m.active && m.slot === a.slot) || {}, c = monAt(before, o);
    const seen = new Set(), moves = [], opts = usable(o);
    for (const [x] of opts) {
      if (x.view.switch || !x.choice.move || seen.has(x.choice.move)) continue;
      seen.add(x.choice.move);
      moves.push({id: x.choice.move, name: x.view.move, single: opts.filter(([y]) => y.choice.move === x.choice.move).length > 1, protect: PROTECTS.test(x.choice.move),
        spread: x.view.target === 'both foes' ? 'foes' : x.view.target === 'everyone else' ? 'all' : null, type: x.view.type, cat: x.view.cat, bp: x.view.bp});
    }
    const sh = Closed.on() && a.side === 1 ? sheetOf(a.species) : null;
    const more = sh ? sh.moves.filter(m => !seen.has(m.id)).map(m => ({id: m.id, name: m.name, closed: true, single: false, protect: PROTECTS.test(m.id)})) : [];
    const comers = menuOf(o).filter(x => x.view.switch && x.view.switch !== '?').map(x => ({name: x.view.switch, species: x.view.to || x.reveal || ''}));
    return {side: a.side, slot: a.slot, name: a.name, species: a.species, hp: c ? c.hp : b.hp, max: c ? c.max : b.max, moves, more, comers, protected: !!(c && c.protected),
      items: sh ? sh.items.filter(x => x.id) : [], abilities: sh ? sh.abilities.filter(x => x.id) : [],
      megaOk: !r.mega[keyOf(o)] && !evolved(a.side) && menuOf(o).some(x => x.choice.mega)};
  });
  const down = [0, 1].flatMap(side => board[side].filter(m => m.hp <= 0).map(m => ({side, name: m.name})));
  return {mons, down, left: step.ask === 'who' ? step.guess.map(a => [a.side, a.slot]) : [], end: step.ask === 'card' && !step.o, habits: h.words, users: h.users};
}
function lineHtml(ev, step) {                     // the line above the box: what it reads as so far, then a gold blank
  const arrow = '<span class="arr">→</span>', res = t => `<span class="res">${esc(t)}</span>`;
  let out = '';                                   // the end of the turn has its band above
  if (ev.who) out += monChip([ev.who.side, ev.who.slot]) + (ev.guess ? '<span class="res dim">guess · ⌥⏎ the other</span>' : '');
  if (ev.mega) out += `<span class="act mega">${ICON.mega} Mega</span>`;
  if (ev.kind === 'switch') out += `<span class="act">${ICON.switch} switch</span>` + (ev.comer ? `<span class="ent side${ev.who.side}">${sprite(((last().board[ev.who.side] || []).find(m => m.name === ev.comer.name) || {}).species || '')}${esc(ev.comer.name)}</span>` : '');
  if (ev.kind === 'mega') out += '<span class="act mega">Mega Evolves</span>';
  if (ev.kind === 'flinched') out += '<span class="fxt st-flinch">flinched</span>';
  if (ev.kind === 'stuck') out += '<span class="fxt st-miss">couldn\'t move</span>';
  if (ev.move) out += moveChip({move: ev.move.name, type: ev.move.type, cat: ev.move.cat, bp: ev.move.bp}, 'act');
  const tag = x => `<span class="fxt ${x.status ? `st-${x.status}` : x.stat ? 'st-stat' : `st-${x.what}`}">${esc(x.status || (x.stat ? x.what : x.what))}</span>`;
  if (ev.stubs && ev.stubs.length) {               // a slot for each target, filled one at a time
    out += arrow + ev.stubs.map((t, i) => `<span class="stub ent side${t.side} ${i === ev.stubAt ? 'now' : ''} ${t.hp || t.extras.length ? 'filled' : ''}">${sprite(t.species)}<span class="nm">${esc(t.name)}</span>${
      t.hp ? `<b class="hpv">${esc(hpText(t.hp))}</b>` : i === ev.stubAt ? '<b class="hpv ask">−?</b>' : ''}${t.extras.map(tag).join('')}</span>`).join('');
  } else {
    const each = ev.targets.map(t => res(`${t.name}${t.hp ? ' ' + hpText(t.hp) : ''}${(t.extras || []).map(x => ' · ' + x.what).join('')}`));
    const loose = ev.loose.map(l => res(l.tok || (l.x && l.x.what)));
    if (each.length || loose.length) out += arrow + each.join('') + loose.join('');
  }
  out += ev.reveals.map(x => `<span class="fxt st-item">${esc(x.name)}</span>`).join('');
  const pick = ev.word && ev.offers[0];
  if (pick) out += `<span class="blank ghost">${pick.mv && pick.mv.type ? `<span class="tico" style="--ty:${typeColor(pick.mv.type)}">${tyIcon(pick.mv.type)}</span>` : pick.m ? sprite(pick.m.species) : ''}${esc(pick.name)}${pick.sub ? ` · ${esc(pick.sub)}` : ''} · Tab</span>`;
  else if (ev.want && (!(ev.stubs && ev.stubs.length) || ev.want === 'whom?')) out += blank(ev.want);
  return out;
}
function entryPanel(step) {
  const r = G.rec, n = now(), line = `${n.turn}|${r.done}|${r.ended}|${r.coming}`;
  if (!G.box || G.box.line !== line) G.box = {text: G.box && G.box.next ? G.box.next : step.only ? `${step.left[0].name.toLowerCase()} ` : '', line, msg: G.box && G.box.keep || ''};
  const ev = G.box.ev = readLine(fullText(), turnData(step));
  const tiles = ev.offers.slice(0, 8).map((o, i) => `<button class="opt ${o.m ? `side${o.m.side}` : ''} ${i === 0 && ev.word ? 'cursor' : ''}" data-act="entrypick" data-i="${i}">${
    o.what === 'move' ? `${o.mv && o.mv.type ? `<span class="tico" style="--ty:${typeColor(o.mv.type)}">${tyIcon(o.mv.type)}</span>` : ''}<span class="mvn">${esc(o.name)}</span>`
      : `${o.m ? sprite(o.m.species) : o.c && o.c.species ? sprite(o.c.species) : ''}<b>${esc(o.name)}</b>`}${o.sub ? `<span class="sub2">${esc(o.sub)}</span>` : ''}</button>`).join('');
  const more = ev.offers.length > 8 ? `<p class="moretiles">+${ev.offers.length - 8} more · type on to narrow</p>` : '';
  const skipped = ev.skipped.map(x => `<span class="nomatchmsg">skipped “${esc(x.word)}” · ${esc(x.why)}</span>`).join('');
  const msg = G.box.msg ? `<span class="nomatchmsg">${esc(G.box.msg)}</span>` : '';
  // the end of the turn: nothing is left to enter. Enter logs it as shown; an HP is typed only if one was different
  const quiet = step.ask === 'card' && !((step.card || {}).lines || []).length;
  const ph = step.ask === 'card' ? (quiet ? 'nothing happened at the end of the turn · Enter logs it' : 'Enter logs it as shown · a name and its HP only if one was different') : 'the whole line: who, the move, then each target and what it took · Enter logs it';
  const logged = r.logged ? `<p class="tag logged">Logged ${esc(r.logged)}</p>` : '';
  // the keystroke tracker: this line so far, and the turn's logged lines
  const b = G.box, lines = r.lines || [], sum = k => lines.reduce((n, l) => n + (l[k] || 0), 0);
  const per = lines.length ? Math.round(sum('keys') / lines.length) : 0;
  // the counts are kept in the key log and each entry note; on screen only while entry notes are on
  const tracker = !G.notesOn ? '' : `<p class="keytrack" data-rate="keystroke tracker">⌨ this line <b>${b.keys || 0}</b> keys${b.tabs ? ` · ${b.tabs} Tab` : ''}${b.dels ? ` · ${b.dels} ⌫` : ''}${b.clicks ? ` · ${b.clicks} click${b.clicks > 1 ? 's' : ''}` : ''}${
    lines.length ? ` · this turn <b>${sum('keys')}</b> keys over ${lines.length} line${lines.length > 1 ? 's' : ''} (${per} a line)` : ''}</p>`;
  // feedback mode: say what the turn entry should have done with this line (or the last one logged)
  // entry notes, apart from the page's 👍👎: what the reader should do with this line, or the last one logged
  const fb = `<div class="entrynotes"><button class="btn ghost sm ${G.notesOn ? 'on' : ''}" data-act="notestoggle">✎ Entry notes${G.notesOn ? ': on' : ''}</button>${
    G.notesOn ? `<div class="notebox"><input id="entrynote" placeholder="What should ${fullText().trim() ? 'this line' : 'the last line'} do? e.g. “ki should read as Kingambit”" value="${esc(G.noteDraft || '')}"><button class="btn sm" data-act="entrynote">Save · ⌘↵</button></div>${
      G.noteMsg ? `<p class="tag">${esc(G.noteMsg)}</p>` : ''}` : ''}</div>`;
  const head = step.ask === 'card' ? (quiet ? 'Nothing left to enter' : 'Nothing left to enter · if an HP was different:') : ev.want === 'who moved?' ? 'Who moved? Yet to act, fastest first:' : `Next: ${esc(ev.want || 'Enter logs it')}`;
  const endLines = step.ask === 'card' ? ((step.card || {}).lines || []) : [];
  const band = step.ask !== 'card' ? '' : `<div class="endband" data-rate="end of turn band"><b>End of turn ${n.turn}</b><span class="endwhat">${
    endLines.length ? endLines.map(t => `<span>${esc(endText(t))}</span>`).join('') : '<span class="dim">nothing happens</span>'}</span><span class="endkey">Enter logs it</span></div>`;
  return `${band}<div class="sentence" data-rate="logger line"><span class="tn">Turn ${n.turn}</span>${lineHtml(ev, step)}</div>
    <div class="rbody"><div class="promptcol entry" data-rate="prompt"><div class="typebar"><div class="prompt"><span class="gt">&gt;</span><span class="typed">${(G.box.locked || []).map(l => l.how === 'space' ? `<span class="lk sp">${esc(l.typed)}</span>` : `<span class="lk" title="typed “${esc(l.typed)}”">${esc(l.meant)}</span>`).join('')}${esc(G.box.text)}<i></i></span>${
      fullText() ? '' : `<span class="ph">${esc(ph)}</span>`}</div><div class="reads">${skipped}${msg}</div></div>${tracker}${G.applying ? '<p class="tag">Logging…</p>' : logged}${fb}</div>
    <div class="optcol" data-what="entry" data-rate="logger tiles"><p class="opthead">${head}</p><div class="cmd">${tiles}</div>${more}</div></div>`;
}
// an entry note: the line it's about, what the reader made of it word by word, the keys it took, and what I want
async function saveEntryNote() {
  const el = $('#entrynote'), want = el && el.value.trim();
  if (!want) { G.noteMsg = 'Say what it should do first'; render(); return; }
  const b = G.box, last = (G.rec.lines || []).slice(-1)[0], typed = fullText().trim() || (last ? last.text : '');
  const typing = !!fullText().trim(), from = typing ? b : last || {};
  const ev = typing ? readLine(typed + ' ', turnData(recStep())) : null;      // the last line: as it was read when logged
  const note = {t: Date.now(), turn: now().turn, typed, last: !typing && !!last, want,
    read: ev ? ev.parts.filter(p => p.what !== 'skipped').map(p => `${p.word}→${p.as}`).join(', ') : from.read || '',
    skipped: ev ? ev.skipped.map(x => `${x.word} (${x.why})`).join(', ') : from.skipped || '', refused: (ev && (ev.refused || lineReady(ev))) || '',
    keys: from.keys || 0, tabs: from.tabs || 0, dels: from.dels || 0, clicks: from.clicks || 0};
  try {
    logLine('note', typed, typed, JSON.stringify(note));          // a copy in the key log: a note is never only in one file
    const out = await api('/api/entry-notes', {note});
    G.noteDraft = ''; G.noteMsg = `✓ Saved · ${out.count} entry note${out.count > 1 ? 's' : ''} in runs/feedback/entry.md`;
  } catch (e) { G.noteMsg = `Not saved: ${e.message}`; }
  render();
}
// 040: Tab (or a tile click) locks a word: it leaves the box for a chip, as the name it meant, and typed → meant is
// kept for the reader's long-term feedback (runs/feedback/typed.jsonl). Words typed before it are locked as typed.
// Space keeps a word open, in the box as typed. ⌫ on an empty box opens the last chip again as it was typed.
const fullText = (b = G.box) => {                 // locked words are whole words: a space after them
  const head = (b.locked || []).map(l => l.how === 'space' ? l.typed : l.meant.toLowerCase()).join(' ');
  return (head ? `${head} ${b.text}` : b.text).replace(/ {2,}/g, ' ');
};
function entryComplete(o, how = 'tab') {
  const b = G.box, t = b.text, cut = t.endsWith(' ') ? t : t.slice(0, t.lastIndexOf(' ') + 1), typed = t.slice(cut.length);
  b.locked ||= [];
  if (cut.trim()) b.locked.push({typed: cut.trim(), how: 'space'});
  b.locked.push({typed: typed || '', meant: o.name, how, what: o.what, ...(b.redo ? {was: b.redo.meant} : {})});
  b.redo = null; b.text = ''; b.msg = '';
  render();
}
function wordsOf(b, ev) {                         // each word of the line: typed → meant, and how it was settled
  const used = new Set(), meant = w => { const i = ev.parts.findIndex((p, j) => !used.has(j) && String(p.word).split(' ').includes(w)); if (i < 0) return null; used.add(i); return ev.parts[i].as; };
  const out = [];
  for (const l of b.locked || []) {
    if (l.how === 'space') for (const w of l.typed.split(' ').filter(Boolean)) out.push({typed: w, meant: meant(w), how: 'space'});
    else { meant(l.meant.toLowerCase().split(' ')[0]); out.push({typed: l.typed, meant: l.meant, how: l.how, ...(l.was ? {was: l.was} : {})}); }
  }
  const open = b.text.split(' ').filter(Boolean);
  open.forEach((w, i) => out.push({typed: w, meant: meant(w), how: 'space', ...(i === 0 && b.redo ? {was: b.redo.meant} : {})}));
  return out;
}
function entryKey(e) {
  if (!G.entryOn || G.applying) return false;
  const b = G.box;
  if (!['Shift', 'Alt', 'Control', 'Meta'].includes(e.key)) { b.keys = (b.keys || 0) + 1; if (e.key === 'Tab') b.tabs = (b.tabs || 0) + 1; if (e.key === 'Backspace') b.dels = (b.dels || 0) + 1; }
  if (e.ctrlKey && e.key.toLowerCase() === 'u') { b.text = ''; b.locked = []; b.redo = null; b.msg = ''; render(); return true; }     // ^U: the box
  if (e.metaKey || e.ctrlKey) return false;
  if (e.key === 'Enter') { entryEnter(e.altKey); return true; }
  if (e.key === 'Tab') { const o = b.ev && b.ev.word && b.ev.offers[0]; if (o) entryComplete(o); return true; }
  if (e.key === 'Backspace' && !b.text && (b.locked || []).length) {      // the last chip opens again, as typed
    const l = b.locked.pop(); b.text = l.typed; if (l.how !== 'space') b.redo = {typed: l.typed, meant: l.meant};
    logLine('unlock', l.typed, l.typed, l.meant || ''); b.msg = ''; render(); return true;
  }
  if (e.key === 'Escape' || (e.key === 'Backspace' && !b.text)) {
    if (b.text || (b.locked || []).length) return true;                                       // Esc with text typed does nothing: an extra Esc undoes no line
    entryBack(); return true;
  }
  if (e.key === 'Backspace') { b.text = b.text.slice(0, -1); b.msg = ''; render(); return true; }
  if (e.key.length === 1 && !e.altKey) { if (e.key === ' ' && (!b.text || b.text.endsWith(' '))) return true; b.text += e.key.toLowerCase(); b.msg = ''; render(); return true; }
  return false;
}
function entryBack() {                            // the last line opens again, as it was typed
  const r = G.rec, last = (r.lines || []).pop();
  if (!last) { const back = $('#choose [data-back]'); if (back && !back.disabled) back.click(); return; }
  Object.assign(r, JSON.parse(last.snap));
  r.logged = ''; logLine('undone', last.text);
  G.box = {next: last.text};
  recChanged();
}
function entryEnter(alt) {
  const b = G.box, step = recStep(), all = fullText().trim(), ev = readLine(all + ' ', turnData(step));      // the last word too
  if (!all && step.ask === 'who') { b.msg = '✕ type who moved, or a move'; render(); return; }
  if (alt && ev.alt) ev.who = ev.alt;
  const why = lineReady(ev);
  if (why) { b.msg = `✕ ${why}`; render(); return; }
  // 040: a line in parts. With a target's slot still open, Enter keeps what was typed (as typed) and asks for the next
  // one. Every target is said: nothing is logged with a slot left open (the owner: "always be explicit")
  if (ev.stubs && ev.stubAt >= 0) {
    const next = ev.stubs[ev.stubAt].name;
    if (b.text.trim()) { (b.locked ||= []).push({typed: b.text.trim(), how: 'space'}); b.text = ''; }
    b.msg = `↵ next: ${next} −? · a number, -0 if it took nothing, or m for a miss`;
    logLine('part', all, all, next); render(); return;
  }
  applyLine(ev, all, step);
}
const refAt = t => `p${t.side + 1}:${(actors().find(a => a.side === t.side && a.slot === t.slot) || {}).species}`;
function tookHp(card, m, h) {                     // a number said about one target, onto the card
  const r = G.rec, was = hpPercent(m.was.hp, m.max);
  if (h.kind === 'pct') setHp(r, card, m.ref, h.v);
  else if (h.kind === 'dmg') setHp(r, card, m.ref, was - h.v);
  else {
    const hp = h.kind === 'exact' ? h.v : m.was.hp - h.v;
    if (hp > m.max) throw new Error(`${m.name} has ${m.max} HP at most`);
    fix(r, card, m.ref, 'hp', Math.max(0, hp));
  }
}
async function applyLine(ev, text, step) {
  const r = G.rec, snap = JSON.stringify({said: r.said, mega: r.mega, order: r.order, hand: r.hand, told: r.told, fixes: r.fixes, done: r.done,
    ended: r.ended, switched: r.switched, asked: r.asked, stage: r.stage, coming: r.coming, sends: r.sends});
  G.applying = true; G.lastEntry = null; render();
  const stop = async why => { Object.assign(r, JSON.parse(snap)); G.applying = false; G.box.msg = `✕ ${why}`; await recExpect(); };
  try {
    let card;
    const told = (d, v) => { r.told[d.key] = v; };
    if (ev.kind !== 'end') {
      const o = [ev.who.side, ev.who.slot], key = keyOf(o), name = ev.who.name;
      for (const x of ev.reveals) if (Closed.on() && x.side === 1) await closedSeen({species: x.species, [x.kind]: x.id});
      if (ev.kind === 'switch') {
        if (r.done > r.switched.length) return stop('a switch goes before anyone moves: Esc back to it, or Clear turn');
        const opt = menuOf(o).find(x => x.view.switch === ev.comer.name);
        if (!opt) return stop(`${ev.comer.name} can't come in for ${name}`);
        r.stage = 'pre'; await say(o, opt); r.stage = 'moves'; await recExpect();
        r.done = Math.max(r.done, r.switched.length);
      } else if (ev.kind === 'mega') {                  // "bl me": it Mega Evolves now; its move is a line of its own later
        r.mega[key] = true; await recExpect();
      } else if (ev.kind === 'flinched') {             // the flinch is on its own line; the roll that caused it is told
        if (!(monAt(stateAfter(r.done), o) || {}).flinched) {
          const ref = refAt(ev.who), cause = doneCards().flatMap(c => c.draws).find(d => d.after === 'Flinched' && d.on === ref);
          if (!cause) return stop(`nothing this turn could have made ${name} flinch`);
          told(cause, true); await recExpect();
        }
        r.order.push(o); r.hand.push(key); await recExpect();
        r.done++;
      } else if (ev.kind === 'stuck') {
        r.order.push(o); r.hand.push(key); r.asked[key] = true; await recExpect();
        const able = (cardOf(key) || {draws: []}).draws.find(d => d.key.startsWith('able|'));
        if (!able) return stop(`nothing stops ${name} moving this turn`);
        told(able, false); await recExpect();
        r.done++;
      } else if (ev.move) {
        if (ev.mega) r.mega[key] = true;
        r.order.push(o); r.hand.push(key); r.asked[key] = true;
        if (ev.move.closed) {
          const out = await closedSeen({species: ev.who.species, move: ev.move.id});
          if (!out.playable) return stop(`the engine can't play ${ev.move.name} yet`);
          await recExpect();
        }
        const opts = usable(o).filter(([x]) => x.choice.move === ev.move.id).map(([x]) => x);
        if (!opts.length) return stop(`${ev.move.name} isn't open to ${name} now`);
        let pick = opts[0];
        if (new Set(opts.map(x => `${x.view.target_side}|${x.view.target}`)).size > 1) {
          const named = ev.targets.find(t => opts.some(x => x.view.target_side === t.side && x.view.target === t.name));
          if (!named) return stop(`whom? ${opts.map(x => x.view.target).filter(Boolean).join(' or ')}`);
          pick = opts.find(x => x.view.target_side === named.side && x.view.target === named.name);
        }
        await say(o, pick); await recExpect();
        card = cardOf(key);
        if (!card) return stop(`${name} didn't get to move`);
        const able = card.draws.find(d => d.key.startsWith('able|'));
        if (able) told(able, true);                             // a move said: it moved
        const pd = card.draws.find(d => d.key.startsWith('protect'));
        if (pd) { if (!ev.protect) return stop(`${name} used ${ev.move.name} again: say worked or failed`); told(pd, ev.protect === 'worked'); }
      }
      if (!ev.move) { lineDone(ev, text, snap); return; }
    } else card = step.card;
    // who each said thing is about: named targets, then the rest in screen order (their row first, left to right)
    const order = hitOrder({o: ev.kind === 'end' ? null : [ev.who.side, ev.who.slot], card});
    const named = ev.targets.filter(t => !t.implicit).map(t => [t, card.mons.find(m => m.side === t.side && m.slot === t.slot)]);      // one taken as the only foe isn't named
    for (const [t, m] of named) if (!m) return stop(`${t.name} isn't in this action`);
    const free = order.filter(m => !named.some(([, x]) => x === m) && !m.protected);      // a protected one took nothing: no number goes to it
    const loose = [];
    for (const l of ev.loose) {                         // "-10 -30 crit": a crit or a status goes with the number before it
      const onLast = l.x && (['crit', 'flinch'].includes(l.x.what) || l.x.status || l.x.stat) && loose.length;
      const m = onLast ? loose[loose.length - 1].m : free.shift();
      if (!m) return stop(`more numbers than targets: “${l.tok || l.x.what}”`);
      loose.push({...l, m});
    }
    const said = [...named.map(([t, m]) => ({m, hp: t.hp, extras: t.extras || []})), ...loose.map(l => ({m: l.m, tok: l.tok, extras: l.x ? [l.x] : []}))];
    // the outcomes first: they change what the engine plays
    for (const s of said) for (const x of s.extras) {
      const ref = s.m.ref;
      if (x.what === 'miss') { const d = hitDraw(card, ref); if (!d) return stop(`${ev.move ? ev.move.name : 'it'} can't miss ${s.m.name}`); told(d, false); }
      else if (x.what === 'crit') { const d = critDraw(card, ref); if (!d) return stop(`no crit to roll on ${s.m.name}`); told(d, true); }
      else if (x.what === 'flinch') { const d = card.draws.find(d => d.after === 'Flinched' && d.on === `p${s.m.side + 1}:${s.m.species}`); if (!d) return stop(`nothing here makes ${s.m.name} flinch`); told(d, true); }
      else if (x.status || x.stat) { const d = card.draws.find(d => d.key.startsWith('secondary') && !d.after && d.target === `p${s.m.side + 1}:${s.m.species}`); if (d) told(d, true); }
    }
    await recExpect();
    card = ev.kind === 'end' ? cardOf('end') : cardOf(keyOf([ev.who.side, ev.who.slot]));
    const at = m => card.mons.find(x => x.ref === m.ref);
    for (const s of said) {
      const m = at(s.m);
      if (!m) continue;
      const hp = s.hp || (s.tok ? hpOf(s.tok, m.side === 0) : null);
      if (hp) tookHp(card, m, hp);
      for (const x of s.extras) {
        if (x.what === 'ko') setHp(r, card, m.ref, 0);
        if (x.what === 'immune') setHp(r, card, m.ref, hpPercent(m.was.hp, m.max));
        if (x.status) fix(r, card, m.ref, 'status', x.status);
        if (x.stat) fix(r, card, m.ref, 'boosts', {[x.stat[0]]: Math.max(-6, Math.min(6, (m.was.boosts[x.stat[0]] || 0) + x.stat[1]))});
      }
    }
    if (ev.kind === 'end') r.ended = true;
    else if (switches(card).length) r.coming = 0;           // U-turn and the like: who came in is asked next
    else {
      r.done++;
      // one this move made flinch, that hadn't moved yet (Fake Out), loses its turn: its line is logged without a word.
      // The engine leaves out a flinch on one that moved already or has Inner Focus
      ev.autoFlinch = [];
      for (const a of actors()) {
        const o = [a.side, a.slot], key = keyOf(o);
        if (r.order.some(x => keyOf(x) === key) || downed(stateAfter(r.done), o) || !(monAt(stateAfter(r.done), o) || {}).flinched) continue;
        r.order.push(o); r.hand.push(key); await recExpect(); r.done++;
        ev.autoFlinch.push(a.name);
      }
    }
    lineDone(ev, text, snap);
  } catch (e) { console.error(e); await stop(e.message); }
}
function lineDone(ev, text, snap) {
  const r = G.rec;
  const b = G.box || {}, keys = {keys: b.keys || 0, tabs: b.tabs || 0, dels: b.dels || 0, clicks: b.clicks || 0};
  const readAs = {read: ev.parts.filter(p => p.what !== 'skipped').map(p => `${p.word}→${p.as}`).join(', '),
    skipped: ev.skipped.map(x => `${x.word} (${x.why})`).join(', ')};
  (r.lines ||= []).push({snap, text, ...keys, ...readAs});      // as it was read when logged, for an entry note later
  r.logged = ev.kind === 'mega' ? `${ev.who.name}’s Mega Evolution` : ev.kind === 'end' ? 'the end of turn' : ev.kind === 'reveal' ? `${ev.who.name}: ${ev.reveals.map(x => x.name).join(', ')}` : `${ev.who.name}’s line`;
  if ((ev.autoFlinch || []).length) r.logged += ` · ${ev.autoFlinch.join(', ')} flinched`;
  logLine('logged', text, text, JSON.stringify(ev.parts.map(p => [p.word, p.as, p.what])), keys);
  const words = wordsOf(b, ev);
  logLine('words', text, text, JSON.stringify(words));
  fetch('/api/typed', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({line: {t: Date.now(), turn: now().turn, text, words}})}).catch(() => {});
  learn(ev);
  G.applying = false; G.box = {next: ''};
  recChanged();
}
// 040: damage as the owner types it, "bl rs -10 -40": each "-N" is N% off a target, in the order they sit on the screen
// (their row first, then mine; left to right, so their right comes before their left). The user's own recoil isn't one.
function hitOrder(step) {
  const r = G.rec, o = step.o;
  const slotOf = m => (actors().find(a => a.side === m.side && a.species === m.species) || {slot: 9}).slot;
  const missed = m => { const d = hitDraw(step.card, m.ref); return d && d.value === false; };      // a miss stays in its place
  return step.card.mons.filter(m => (m.hurt || missed(m)) && !(o && m.side === o[0] && m.slot === o[1])).sort((a, b) => b.side - a.side || slotOf(a) - slotOf(b));
}
// the owner's rating: "-10 -30" per target, "m" (a miss) or "ko" in a number's place; nothing else on this step
function dmgKey(step, e) {
  const r = G.rec, list = hitOrder(step);
  r.dmg ??= {i: 0, s: '', text: '', v: []};
  const d = r.dmg, cur = list[d.i];
  const word = d.text.split(' ').pop();
  const nextTarget = () => { if (d.s || d.v[d.i] != null) { d.i++; d.s = ''; } };
  if (e.key === '-' && !/[a-z]$/.test(word)) { nextTarget(); d.text += (d.text && !d.text.endsWith(' ') ? ' ' : '') + '-'; render(); return true; }
  if (/^[0-9]$/.test(e.key) && (d.s + e.key).length <= 3) {
    if (!cur) return true;                                        // more numbers than targets: nothing takes it
    const left = !/^-/.test(d.text.endsWith('-') ? '-' : word);   // "50" is the HP left; "-50" is what it took
    if (!d.s && !d.text.endsWith('-')) { nextTarget(); d.text += d.text ? ' ' : ''; }
    const t = list[d.i];
    if (!t) return true;
    const hit = hitDraw(step.card, t.ref);
    if (hit && d.v[d.i] === 'miss') setDraw(r, hit, true);
    d.s += e.key; d.text += e.key;
    const was = hpPercent(t.was.hp, t.max), to = left ? Math.min(100, +d.s) : was - Math.min(100, +d.s);
    d.v[d.i] = Math.max(0, was - to);
    setHp(r, step.card, t.ref, to);
    r.sel = t.ref; recChanged(250); return true;
  }
  if (e.key === 'm' || e.key === 'k') {                           // a miss, or a KO, for this target
    nextTarget();
    const t = list[d.i];
    if (!t) return true;
    d.text += (d.text ? ' ' : '') + (e.key === 'm' ? 'miss' : 'ko');
    if (e.key === 'm') { const hit = hitDraw(step.card, t.ref); if (hit) setDraw(r, hit, false); d.v[d.i] = 'miss'; }
    else { setHp(r, step.card, t.ref, 0); d.v[d.i] = 'ko'; }
    d.i++; d.s = '';
    recChanged(150); return true;
  }
  if (e.key === ' ') { nextTarget(); render(); return true; }
  if (e.key === 'Backspace' && d.text) {                          // a whole entry at a time: "-40", "miss"
    const parts = d.text.split(' '); parts.pop(); d.text = parts.join(' ');
    if (!d.s && d.i) d.i--;
    const t = list[d.i], was = d.v[d.i];
    d.v.length = d.i; d.s = '';
    if (t && was === 'miss') { const hit = hitDraw(step.card, t.ref); if (hit) setDraw(r, hit, true); }
    else if (t) setHp(r, step.card, t.ref, hpPercent(t.was.hp, t.max));
    recChanged(150); return true;
  }
  return false;
}
async function recDone() {
  G.busy = 'Playing'; G.error = ''; render();
  try {
    apply(await api('/api/play/record', recBody()));
    G.busy = ''; G.rec = null; G.exp = null; G.view = null; G.parked = true;
    resetTurn();
  } catch (e) { G.busy = ''; G.error = e.message; }
  render(); syncLive();
}

function choosePanel() {
  if (!G.game) return '';
  if (G.parked === false) return '';           // the choices wait until the animation has ended
  const n = now();
  if (n.kind === 'leads') return leadsPanel();
  if (n.kind === 'record') return recordPanel();
  if (n.kind === 'sends') return sendsPanel();
  if (n.kind === 'over') {
    const w = n.winner;
    const won = w === 0 ? 'You win' : w === 1 ? 'MCTS wins' : w === -1 ? 'A draw' : 'No winner (turn limit)';
    if (G.redo) return redoAsk();
    if (watching()) return overPanel();
    return `<div class="over">${won}</div>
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
    G.busy = ''; G.chosen = null; G.view = null;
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
  if (v.switch) return `<span class="sl">${mini(v.species)}<em>⇄</em>${v.to ? mini(v.to) : '<em>?</em>'}</span>`;
  return `<span class="sl">${mini(v.species)}${v.mega ? '<sup>M</sup>' : ''}<b>${esc(v.move)}</b>${v.target_species ? `<em>→</em>${mini(v.target_species)}` : v.target ? `<em>→ ${esc(v.target)}</em>` : ''}${
    v.charges ? '<em>?</em>' : ''}${v.pivot ? `<em>↩ ${esc(v.pivot)}</em>` : ''}</span>`;
}
const pics = r => r.view.map(slotPic).join('');
const shade = v => (v == null ? '' : `style="background:color-mix(in srgb, ${v >= 0 ? 'var(--good)' : 'var(--red)'} ${Math.round(Math.min(1, Math.abs(v)) * 55)}%, transparent)"`);
function matrixTable(t) {
  const {row, col} = t.played;
  // in a closed-sheet game, how often each of their choices was in the set the search drew (029)
  const theirs = c => (c.in_set ? c.view.map((v, k) => `${slotPic(v)}<span class="inset">${Math.round(c.in_set[k] * 100)}% in set</span>`).join('') : pics(c));
  const head = t.cols.map((c, j) => `<th class="${j === col ? 'played' : ''}" title="${esc(rowText(c))}"><b class="pct">${share(c.p)}</b>${theirs(c)}</th>`).join('');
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
  if (G.game.now.kind === 'sends') return '<p class="tag">MCTS waits to hear who came in.</p>';
  if (!G.live) return '<p class="tag">MCTS is still thinking…</p>';
  return matrixTable(G.live.table);
}
function matrixCard() {
  if (!G.game) return '';
  const k = G.view != null ? G.view + 1 : turns().length + 1;
  const title = G.view != null ? `What MCTS thought · turn ${k}` : over() ? 'What MCTS thought · last turn' : `What MCTS thinks · turn ${k} (searching)`;
  const who = watching() ? `<p class="tag">Rows: ${sideSpan(0, sideName(0))} · columns: ${sideSpan(1, sideName(1))} · values for ${esc(short(0))}</p>` : '';
  return `<div class="card mxcard" data-rate="matrix panel"><h2>${title}</h2>${who}<div id="mxbody">${matrixBody()}</div></div>`;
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
  const keys = (watching() ? 'type a name, Enter picks it (arrows or Tab move between matches) · Shift Enter goes on · Shift ← goes back one step · Backspace and Esc edit what you typed' : 'a number presses what shows it · Esc or Backspace goes back · Tab, the other Pokémon · Enter locks in · F, S and M press Fight, Switch and Mega') + ' · ⌃M the Matrix, Esc back to the board';
  return `${caseBox}<div class="stagewrap"><div class="stagegrid"><div><div class="stage" data-rate="field">${evalBar()}<div id="field"></div></div>
    <p class="keys">Keys: ${keys}</p></div>
    </div>${matrixCard()}</div>`;
}
function setRoster() {                         // the six of each side, and who has shown up so far
  roster.sides = [D.team.sets.map(s => s.species), D.vs.sets.map(s => s.species)];
  D.pct = !!G.game.real;                         // a real game shows HP as percentages, and the players by name
  D.names = D.pct ? [sideName(0), sideName(1)] : null;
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
  const typing = document.activeElement && document.activeElement.id === 'entrynote';      // a redraw keeps my note
  box.innerHTML = G.game ? choosePanel() : '';
  if (typing && $('#entrynote')) { const el = $('#entrynote'); el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
  if (watching()) paintPicks();
  paintRatings();
}
let drawn = null;
function render() {
  $('#top').innerHTML = topBar();
  if (G.game) setRoster();
  document.body.classList.toggle('wv', !!G.game && watching());             // 040: a watched game: its own screen (watch.css), none of the old styles
  $('#view').classList.toggle('mxon', !!G.game && !!G.mx);            // the Matrix behind ⌃M (040)
  if (!G.game) { drawn = null; player = null; $('#view').innerHTML = teamScreen(); paintRatings(); return; }
  if (watching()) {                              // 040: a watched game has its own screen, drawn fresh each time
    if (player) { player.stop(); player = null; }
    $('#view').innerHTML = turnScreen(watchData());
    drawn = 'watch'; G.parked = true;
    paintChoose();
    $('#view').querySelectorAll('.w-cur .step[data-n]').forEach(e => e.addEventListener('click', () => openAction(+e.dataset.n)));
    return;
  }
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
  showTurn();
  paintDraft();
}
function renderCase() {
  if (!D.case) return;
  $('#case').innerHTML = `<div class="card casebox"><details><summary>${esc(D.case.title)}</summary><ol>${D.case.look_for.map(l => `<li>${esc(l)}</li>`).join('')}</ol></details></div>`;
}
const forgetRecord = () => Object.assign(G, {mx: false, rec: null, exp: null, redo: null, ending: false, onField: null, leads: [[], []], sends: {}, holding: null});
async function again() {
  G.seed += SEED_NEXT;
  newGameLog();
  await api('/api/play/new', {});
  G.game = null; drawn = null; resetTurn(); forgetRecord(); G.view = null; clearInterval(poll);
  render(); searchBring().then(render);
}
async function toTeams() {
  newGameLog();                                 // a game's log ends with it: the next starts at its team screen
  await api('/api/play/new', {});
  G.game = null; drawn = null; forgetRecord(); clearInterval(poll); render(); searchBring().then(render);
}

// ---- ratings: 👍 or 👎 and a why on any part ----
G.ratings = [];                                 // every point saved, in order: {part, up, why}; the server's file holds them
let rating = null;
try { G.rateOn = localStorage.getItem('newPageRateOn') === '1'; } catch (e) { G.rateOn = false; }
try { G.notesOn = localStorage.getItem('entryNotesOn') === '1'; } catch (e) { G.notesOn = false; }
function paintRatings() {
  document.querySelectorAll('[data-rate]').forEach(el => {
    const mine = G.rateOn ? G.ratings.filter(p => p.part === el.dataset.rate) : [], r = mine[mine.length - 1];
    el.classList.toggle('up', !!r && r.up); el.classList.toggle('down', !!r && !r.up);
  });
  const n = G.ratings.length;
  $('#rates').innerHTML = G.rateOn ? `${n ? `<span class="badge">${pointsText()}</span>` : ''}<button class="btn ghost sm" data-act="copy" ${n ? '' : 'disabled'}>Copy as Markdown</button><button class="btn ghost sm" data-act="clearrate" ${n ? '' : 'disabled'} title="Remove every saved point">Clear all</button>` : '';
}
let noteTimer = null;
const points = () => G.ratings.length;
const pointsText = () => `${points()} feedback point${points() === 1 ? '' : 's'}`;
function note(text, bad) {
  const el = $('#fbnote'); if (!el) return;
  el.textContent = text; el.classList.toggle('bad', !!bad);
  clearTimeout(noteTimer);
  if (!bad) noteTimer = setTimeout(() => { if ($('#fbnote')) $('#fbnote').textContent = G.rateOn ? pointsText() : ''; }, 3500);
}
async function saveRatings(body) {               // the server adds the point to its file and sends back all of them
  try {
    const out = await api('/api/feedback', body);
    G.ratings = out.state;
    paintRatings();
    note(`✓ Feedback saved · ${pointsText()}`);
  } catch (e) { note(`Not saved: ${e.message}`, true); }
}
const markdown = () => `# Play page ratings\n\n${G.ratings.map(r => `- ${r.up ? '👍' : '👎'} **${r.part}**${r.why ? `: ${r.why}` : ''}`).join('\n')}\n`;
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
  const point = {part: rating, up: $('#rate').dataset.vote === 'up', why};
  closeRate(); saveRatings({point});
}

// ---- events ----
const act = {
  ask() { G.mx = !G.mx; render(); },
  look({v}) {
    const el = document.documentElement; el.dataset.look = v; el.dataset.theme = v === 'dusk' ? 'dark' : 'light';
    try { localStorage.setItem('newPageLook', v); } catch (e) { /* no storage */ }
    render();
  },
  sheet({v}) {
    if (G.game || G.busy) return;                // the switch is only on the team screen
    if (v === 'closed') { if (!D.closed_page) location.href = '/'; return; }
    try { localStorage.setItem('newPageReal', v === 'open' ? '1' : '0'); } catch (e) { /* no storage */ }
    if (D.closed_page) { location.href = '/open'; return; }
    G.real = v === 'open'; G.error = ''; render(); searchBring().then(render);
  },
  ratetoggle() { G.rateOn = !G.rateOn; try { localStorage.setItem('newPageRateOn', G.rateOn ? '1' : '0'); } catch (e) { /* no storage */ } if (!G.rateOn) closeRate(); render(); },
  leadsearch: () => leadSearch(),
  leaduse({k}) { if (G.lead) { G.lead.use = G.lead.use === +k ? null : +k; G.four = G.lead.use == null ? [] : G.lead.result.mine[G.lead.use].bring.slice(); render(); } },
  start: begin, again, teams: toTeams, lock, hint, begin: begin2,
  closeduse: ({move}) => closedUse(move), closedshown: d => closedShown(d.species, d.kind, d.value), closedpopclose() { pop = null; paintPop(); },
  leadpick({side, i}) { const two = G.leads[+side], k = two.indexOf(+i); if (k >= 0) two.splice(k, 1); else if (two.length < 2) two.push(+i);
    if (G.leads[0].length === 2 && G.leads[1].length === 2 && !G.busy) return begin2();       // 040: the last lead named starts turn 1
    render(); },
  clearturn() { G.rec = null; G.exp = null; G.error = ''; recStart(); recChanged(); },
  nextturn() {                                    // 040: only once every line is in
    const step = recStep();
    if (step.ask === 'done') return recDone();
    const r = G.rec, open = actors().filter(a => !r.order.slice(0, r.done).some(o => same(a, o))).map(a => a.name);
    const and = l => l.length > 1 ? `${l.slice(0, -1).join(', ')} and ${l[l.length - 1]}` : l[0];
    G.error = open.length ? `✕ Not the end of the turn: ${and(open)} ${open.length > 1 ? 'have' : 'has'} no line yet` : '✕ Not the end of the turn: the end of turn is still open';
    render();
  },
  recsw: d => recAct('recsw', d), recmg: d => recAct('recmg', d), reccomer: d => recAct('reccomer', d), recmega: d => recAct('recmega', d), recstage: d => recAct('recstage', d), rectab: d => recAct('rectab', d), recconfirm: d => recAct('recconfirm', d), leadback: () => leadBack(), redo: ({turn}) => { G.redo = +turn; render(); }, redoyes: reopen, redono() { G.redo = null; render(); }, endgame() { G.ending = true; G.error = ''; render(); }, endno() { G.ending = false; render(); },
  endwith: ({w}) => finish({winner: w === '' ? null : +w}), resume: () => finish({resume: true}), recswap: d => recAct('recswap', d), recorder: d => recAct('recorder', d), recsay: d => recAct('recsay', d),
  recundo: d => recAct('recundo', d), recflip: d => recAct('recflip', d), recmglog: d => recAct('recmglog', d), recfollow: d => recAct('recfollow', d), entrypick: d => { G.box.clicks = (G.box.clicks || 0) + 1; entryComplete(G.box.ev.offers[+d.i], 'click'); }, entrynote: () => saveEntryNote(), notestoggle() { G.notesOn = !G.notesOn; try { localStorage.setItem('entryNotesOn', G.notesOn ? '1' : '0'); } catch (e) { /* no storage */ } render(); }, recwhomove: d => recAct('recwhomove', d), reclog: d => recAct('reclog', d), rechits: d => recAct('rechits', d), receffect: d => recAct('receffect', d), recmore: d => recAct('recmore', d), sendin: ({q, i}) => sendIn(+q, +i),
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
  async clearrate() { closeRate(); await saveRatings({clear: true}); note('✓ Cleared · 0 feedback points'); },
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
  if (card && !G.busy && card.dataset.s === '0') { if (G.real) toggleFour(+card.dataset.i); else toggleBring(+card.dataset.i); }
});
addEventListener('keydown', e => {                     // ⌃M: the Matrix in the board's place, and Esc back (040), from anywhere
  if (!G.game) return;
  const flip = e.ctrlKey && !e.metaKey && !e.altKey && e.key.toLowerCase() === 'm', close = e.key === 'Escape' && G.mx;
  if (!flip && !close) return;
  e.preventDefault(); e.stopImmediatePropagation();
  G.mx = flip ? !G.mx : false; render();
}, true);
addEventListener('keydown', e => {
  // the whole-line box first: it takes ^U and ⌥⏎ too
  if (G.game && G.entryOn && !e.metaKey && !/INPUT|TEXTAREA|SELECT/.test(e.target.tagName) && watching() && now().kind === 'record' && entryKey(e)) { e.preventDefault(); return; }
  if ((/INPUT|TEXTAREA|SELECT/.test(e.target.tagName) && e.target.type !== 'range') || e.metaKey || e.ctrlKey || e.altKey) return;
  if (!G.game) {
    if (G.real) { if (e.key === 'Enter' && !G.busy) begin(); else if (/^[1-6]$/.test(e.key) && +e.key <= D.team.cards.length) toggleFour(+e.key - 1); return; }
    if (/^[1-6]$/.test(e.key) && +e.key <= D.team.sets.length) toggleBring(+e.key - 1);
    else if (e.key === 'Enter' && G.bring.length === 4 && !G.busy && !D.team.problems.length) begin();
    return;
  }
  if (watching() && e.shiftKey && (e.key === 'ArrowLeft' || e.key === 'Enter')) {       // Enter alone picks; with Shift it goes on
    e.preventDefault();
    if (e.key === 'ArrowLeft' && clearTyped()) return;
    const b = $(e.key === 'ArrowLeft' ? '#choose [data-back]' : '#choose [data-forward]');
    if (b && !b.disabled) b.click();
    return;
  }
  if (watching() && now().kind === 'record' && entryKey(e)) { e.preventDefault(); return; }
  if (watching() && pickKey(e)) { e.preventDefault(); return; }
  if (recKey(e)) return;                       // while I record, the arrows and letters belong to the card
  if (player && playerKey(player, e)) return;
  const k = e.key.toLowerCase();
  if (now().kind === 'over') {
    if (G.redo) { if (e.key === 'Enter' && !watching()) reopen(); else if (e.key === 'Escape' || e.key === 'Backspace') { e.preventDefault(); G.redo = null; render(); } return; }
    if (e.key === 'Enter' && !watching()) again();
    return;
  }
  if (now().kind === 'sends' || now().kind === 'leads') {      // only a watched game: names and Shift with an arrow
    if (e.key === 'Escape' && (G.redo || G.ending)) { G.redo = null; G.ending = false; render(); }
    return;
  }
  if (/^[1-9]$/.test(e.key)) { const b = [...document.querySelectorAll('#choose .opt:not(.no)')][+e.key - 1]; if (b) b.click(); }
  else if (e.key === 'Escape' || e.key === 'Backspace') { e.preventDefault(); back(); }
  else if (e.key === 'Enter') { const l = $('[data-act="lock"]'); if (l && !l.disabled) lock(); }
  else if (e.key === 'Tab') { e.preventDefault(); otherSlot(); }
  else if (k === 'f') { const s = current(); if (s != null) { G.tab[s] = 'fight'; G.step = null; render(); } }
  else if (k === 's') { const s = current(); if (s != null) { G.tab[s] = 'switch'; G.step = null; render(); } }
  else if (k === 'm') { const s = current(); if (s != null && canMega(s)) { G.mega[s] = !G.mega[s]; render(); } }
});
document.addEventListener('input', e => { if (e.target.id === 'entrynote') { G.noteDraft = e.target.value; G.noteMsg = ''; } });
document.addEventListener('keydown', e => {              // ⌘↵ saves an entry note; Esc leaves the box
  if (e.target.id !== 'entrynote') return;
  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); saveEntryNote(); }
  else if (e.key === 'Escape') e.target.blur();
});
document.addEventListener('change', e => {            // Load a saved team… (040)
  const menu = e.target.closest('select[data-saved]');
  if (menu) loadTeam(+menu.dataset.saved, menu.value);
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
  if (el) el.nextElementSibling.textContent = `${el.value}%`;
});
addEventListener('resize', () => { if (player && player.relayout) player.relayout(); });

renderCase();
(async () => {
  try {
    const fb = await fetch('/api/feedback').then(r => r.json()).catch(() => null);
    if (fb) G.ratings = fb.state || [];          // the saved file is the truth: I clear what is done
  } catch (e) { /* nothing saved */ }
  render();
  if (G.game) syncLive(); else searchBring().then(render);
})();
