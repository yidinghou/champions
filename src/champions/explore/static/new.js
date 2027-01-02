// The play page at /. It draws what the server holds (GET /api/play) and sends my picks; it works out no battle rule:
// the menu, the legal pairs, how effective a move is, why one can't be chosen, who comes in, and what the engine did all
// come from the server.
import {$, D, monTile, esc, num, sprite, spriteSrc, moveChip, tyIcon, typeColor, ICON, hpPercent} from './chips.js';
import {monCard, DIE} from './board.js';
import {Player} from './player.js';
import {prepTurn, pose, rest} from './pose.js';
import {stepRow, unseen} from './steplist.js';
import {Field, usedIn} from './field.js';
import {fix, hitDraw, setDraw, flinchAt, critDraw, cardHtml, cardKey, edit, setHp, panes, results, switches, summary, extrasHtml} from './card.js';
import {pickKey, paintPicks} from './pick.js';
import {band, watchScreen as turnScreen, part, PARTS} from './watch.js';
import * as Closed from './closed.js';
import * as PlayOn from './playon.js';
import {startLog, newGameLog, logLine, hush} from './keylog.js';
import {startWalk} from './walk.js';
import {read as readLine, ready as lineReady, staged, unread, sayName, hpText, hpOf, stoneName, baseName, score, dropTerm, speciesIn} from './reader.js';
import {SWITCH, MEGA, END, placeAt, spots, moved} from './order.js';
import {chooseTurn, optionOf, replaceTurn, replaceIndex} from './choosing.js';

const SEED_NEXT = 1;
const G = {seed: D.seed, bring: [...D.team.bring], error: '', busy: '', game: D.game || null, vsBring: null, starting: false, knows: D.knows,
  picks: [], said: [], chosen: null, live: null, shown: null, view: null, ratings: {}, rec: null, exp: null, leads: [[], []], four: [], note: '', real: false, redo: null, ending: false, sends: {}, mxAt: {rows: 0, cols: 0}};
try { G.real = localStorage.getItem('newPageReal') === '1'; } catch (e) { /* no storage */ }
if (new URLSearchParams(location.search).get('sheet') === 'engine' || D.size === 2) G.real = false;     // a case with pre-played turns (042), two a side (048)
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
const sheetSwitch = () => D.size === 2 ? '' : segs(SHEETS, sheet(), 'sheet', 'sheet switch');
const lookSwitch = () => segs(LOOKS, document.documentElement.dataset.look || 'dusk', 'look', 'look');
function savedMenu(side) {                      // Load a team…: one of the files under teams/ as this side's six
  return `<select class="saved" data-saved="${side}" title="Load a team file as ${side ? 'their' : 'my'} six" ${G.busy ? 'disabled' : ''}>
    <option value="">Load a team…</option>${(D.saved || []).map(t => `<option value="${esc(t.path)}">${esc(t.name)}</option>`).join('')}${side ? enteredMenu() : ''}</select>`;
}
const enteredMenu = () => (D.closed_page && (D.entered || []).length ? `<optgroup label="Teams I entered">${D.entered.map((t, i) =>
  `<option value="entered:${i}">${esc(t.name)} · ${esc(t.species.join(', '))}${t.games > 1 ? ` · ${t.games} games` : ''}</option>`).join('')}</optgroup>` : '');
async function loadTeam(side, path) {
  unstart();
  if (!path) return;
  G.error = '';
  if (path.startsWith('entered:')) {               // 052: one of the sixes I met before; what it showed then isn't taken as known
    const t = D.entered[+path.slice(8)];
    G.closedForm = {name: t.name, species: [0, 1, 2, 3, 4, 5].map(i => t.species[i] || '')};
    G.note = `Loaded ${t.name}’s six.`; leadDrop(); render(); leadAuto(); return;
  }
  try {
    const out = await api('/api/play/team', {side, path});
    Object.assign(D, {team: out.team, vs: out.vs, saved: out.saved, closed: out.closed});
    if (side === 1 && D.closed_page) {          // the closed sheet: their name and six species, the sets still guessed
      const names = out.vs.cards.map(c => c.name).slice(0, 6);
      G.closedForm = {name: out.vs.name, species: [0, 1, 2, 3, 4, 5].map(i => names[i] || '')};
    }
    G.game = null; forgetRecord(); resetTurn(); G.view = null; leadDrop(); clearInterval(poll);
    G.bring = [...D.team.bring]; G.four = [];
    G.note = `Loaded ${side ? out.vs.name : out.team.name} as ${side ? 'their' : 'my'} six.`;
  } catch (e) { G.error = e.message; }
  render(); leadAuto();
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
  if (reply.entered) D.entered = reply.entered;    // the sixes I entered, for the next game's menu (052)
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
  else if (G.bring.length < D.size) G.bring.push(i);
  if (!unstart()) render();
}
// two a side, MCTS begins when I press Start (the owner, 2027-01-01): the game opens when it has chosen, or when I press again
const afterStart = () => D.size === 2 && D.vs.hidden && !G.real;
const tooSoon = () => afterStart() && !G.starting;
// the switch (072): MCTS is told my two, and answers them; off, it weighs every pair I could bring
const knowing = () => (afterStart() && G.knows ? {knows: true, bring: G.bring} : {});
function unstart() {                           // back to choosing mine: its search ends, and starts afresh on the next Start
  if (!G.starting || G.busy) return false;
  G.starting = false; G.vsBring = null; clearTimeout(bringPoll);
  api('/api/play/preview', {stop: true}).catch(() => {});
  render();
  return true;
}
async function searchBring() {                 // the engine chooses its four by search while I choose mine
  if (!D.vs.hidden || G.real || D.team.problems.length || D.team.sets.length < 4 || tooSoon()) return;
  try {
    const r = await api('/api/play/preview', knowing());
    if (tooSoon()) return;                     // I went back to choosing while it answered
    G.vsBring = r.done == null ? null : r;
  } catch (e) { G.error = e.message; G.vsBring = null; if (G.starting) { G.starting = false; render(); } }
  clearTimeout(bringPoll);
  if (G.starting && !G.busy && G.vsBring && G.vsBring.done >= 1) { begin(); return; }
  if (G.vsBring && G.vsBring.done < 1) bringPoll = setTimeout(async () => { if (!G.game && !G.busy) { await searchBring(); paintBring(); } }, 400);
}
let bringPoll = null;
// how far MCTS is with its bring, redrawn alone so that nothing else on the screen moves (069)
function bringHtml() {
  if (tooSoon()) {
    const side = (on, name, what) => `<button role="radio" aria-checked="${!!G.knows === on}" data-act="knows" data-on="${on ? 1 : ''}"><b>${name}</b><span>${what}</span></button>`;
    return `<div><p class="t-say">MCTS chooses its two when you press Start. Does it know yours?</p><div class="t-knows" role="radiogroup" aria-label="MCTS knows my two">${
      side(true, 'Knows my two', 'It answers the pair you picked')}${side(false, 'Doesn’t know', 'It weighs every pair you could bring')}</div></div>`;
  }
  const r = G.vsBring || {done: 0, games: 0}, pct = Math.floor(r.done * 100), two = SIZES[D.size], n = r.games.toLocaleString('en-US');
  const did = r.of ? `${n} of ${r.of.toLocaleString('en-US')} short searches` : `${n} games played out`;      // two a side it judges each pairing by searching it (071)
  return `<div class="t-how"><p class="t-say">${r.done < 1 ? `MCTS is choosing its ${two}${G.knows && afterStart() ? ', knowing yours' : ''}.` : `MCTS has chosen its ${two}.`}</p>
    <div class="t-bar" role="progressbar" aria-label="MCTS choosing its ${two}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${r.done * 100}%"></i></div>
    <p class="tag">${r.done < 1 ? `${pct}% · ${did}. ${G.starting ? 'Start now to go with what it has, or Esc to change yours.' : 'Start any time: it goes with what it has.'}` : `${did}.`}</p></div><div class="t-top">${topHtml(r)}</div>`;
}
// its three likeliest pairs as they stand: each one's share, and my mean result against it
function topHtml(r) {
  if (!r.top || !r.games) return '';
  const who = i => `${sprite(D.vs.cards[i].species)}${esc(D.vs.cards[i].name)}`;
  return `<p class="tag">Its top ${r.top.length} so far · how often it would play it · my result against it${G.knows ? ' with these two' : ''}, −1 to +1</p>${
    r.top.map(c => `<div><b>${Math.round(c.p * 100)}%</b><span>${c.bring.map(who).join(' + ')}</span><i>${c.value < 0 ? '−' : '+'}${Math.abs(c.value).toFixed(2)}</i></div>`).join('')}`;
}
function paintBring() {
  const box = $('#vsBring');
  if (!box) return;
  if (!box.querySelector('.t-bar')) { box.innerHTML = bringHtml(); return; }
  const next = document.createElement('div'); next.innerHTML = bringHtml();
  box.querySelector('.t-bar i').style.width = next.querySelector('.t-bar i').style.width;      // the same bar, so it glides
  box.querySelector('.t-bar').setAttribute('aria-valuenow', next.querySelector('.t-bar').getAttribute('aria-valuenow'));
  const now = next.querySelectorAll('.t-how p');
  box.querySelectorAll('.t-how p').forEach((p, k) => { p.textContent = now[k].textContent; });
  box.querySelector('.t-top').innerHTML = next.querySelector('.t-top').innerHTML;
}
const SIZES = {2: 'two', 4: 'four'};           // how many a side brings (048)
const STAT = ['HP', 'Attack', 'Defense', 'Sp. Atk', 'Sp. Def', 'Speed'];
function natureText(nature) {                  // the nature's name, then the stat it raises and the one it lowers
  const ud = D.catalog.natures[nature], st = k => ['HP', 'Atk', 'Def', 'SpA', 'SpD', 'Spe'][k];
  return `<span><em>${esc(nature)}</em>${ud ? ` +${st(ud[0])} −${st(ud[1])}` : ''}</span>`;
}
const teamTile = (m, opt) => monTile({name: m.name, species: m.species, types: m.types, ability: `<span>${esc(m.ability)}</span>`, nature: natureText(m.set.nature), megas: m.evolves ? [m.evolves] : [],
  items: m.item ? [{id: m.set.item || '', name: m.item}] : [], moves: m.moves.filter(Boolean).map(v => ({name: v.move, type: v.type, bad: v.bad}))}, opt);
function watchScreen() {                       // an open sheet (024): two other players, both sixes known
  return prevScreen(`<p class="t-say">Both sixes are known. Start, then name who led.</p>${noteHtml()}`, D.vs.cards.map(m => teamTile(m, {cls: 'foe'})).join(''), D.vs.cards.length);
}
const noteHtml = () => (G.note ? `<p class="tag">${esc(G.note)}</p>` : '');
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
const sameBring = (a, b) => !!a && !!b && a.join() === b.join();
function leadBox() {
  const L = G.lead, names = leadNames(), mine = D.team.cards, R = L && L.result;
  const searching = L && !L.error && L.done < 1, n = L ? L.searches.toLocaleString('en-US') : 0;
  const can = names.length >= 4 && names.length <= 6 && !searching && !G.busy;
  const btn = `<button class="btn ghost" data-act="leadsearch" ${can ? '' : 'disabled'} title="${names.length < 4 ? 'Put in four to six of theirs first' : 'Search my best bring against their six: shown from 15 s, and better for up to 90 s'}">${searching ? 'Searching…' : '★ Best four'}</button>`;
  if (!L || L.error) return `<div class="lbar">${btn}${L ? `<span class="err">${esc(L.error)}</span>` : ''}</div>`;
  const pct = Math.floor(L.part * 100);
  if (!R) return `<div class="lbar">${btn}<div class="t-bar" role="progressbar" aria-label="Searching my best four" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${L.part * 100}%"></i></div>
    <span class="tag">${L.searches ? `${pct}% · ${n} short searches` : `${pct}% · quick games, for a shortlist`}</span></div>`;
  const signed = v => `${v > 0 ? '+' : ''}${v.toFixed(2)}`;
  const row = b => `<button class="lrow ${sameBring(L.use, b.bring) ? 'on' : ''}" data-act="leaduse" data-bring="${b.bring}" title="${esc(b.bring.map(i => mine[i].name).join(', '))}: leads, then the back two in the order they come in">
      <span class="lmons">${b.bring.slice(0, 2).map(i => sprite(mine[i].species)).join('')}<i>|</i>${b.bring.slice(2).map(i => sprite(mine[i].species)).join('')}</span>
      <span class="lnum">${b.p == null ? '–' : pctText(b.p)}</span><span class="lnum ${b.value > 0 ? 'up' : 'down'}">${b.value == null ? '–' : signed(b.value)}</span></button>`;
  const rows = L.use && !R.mine.some(b => sameBring(L.use, b.bring)) ? [...R.mine, {bring: L.use, p: null, value: null}] : R.mine;      // mine stays listed once it is out of the top
  const pair = l => `<span class="lpair">${l.leads.map(i => esc(L.names[i])).join(' + ')} <i>${pctText(l.p)}</i></span>`;
  return `<div class="lbar">${btn}<span class="tag">${searching ? 'Still improving · ' : ''}${n} short searches · ${Math.round(R.seconds)} s</span></div>
    <div class="lres"><div class="lhead"><span>My bring: leads | back</span><span>share</span><span>value</span></div>
      ${rows.map(row).join('')}
      <div class="ltheirs"><span class="tag">Their likeliest leads</span>${R.theirs.map(pair).join('')}</div>
      <p class="tag">${L.use ? 'Its leads will be picked once the game starts.' : 'Click one to have its leads picked once the game starts.'}</p></div>`;
}
function paintLead() {
  const b = $('#leadbox');
  if (!b || b.matches(':active')) return;          // a press on a row would be lost if it were redrawn under the pointer
  const bar = b.querySelector('.t-bar'), next = document.createElement('div'); next.innerHTML = leadBox();
  const to = next.querySelector('.t-bar');
  if (bar && to) {                               // the same bar, so it glides
    bar.querySelector('i').style.width = to.querySelector('i').style.width;
    bar.setAttribute('aria-valuenow', to.getAttribute('aria-valuenow'));
    b.querySelector('.lbar .tag').textContent = next.querySelector('.lbar .tag').textContent;
    return;
  }
  const at = b.contains(document.activeElement) && document.activeElement.dataset.bring;
  b.innerHTML = next.innerHTML;
  const again = at && b.querySelector(`[data-bring="${at}"]`);      // the list moves on under me: keep my place by the bring
  if (again) again.focus({preventScroll: true});
}
async function leadSearch() {
  const names = leadNames(), key = names.join('|');
  const lead = G.lead = {key, names, done: 0, part: 0, searches: 0, result: null, error: '', use: null};
  paintLead();
  try {
    while (lead.done < 1) {
      const r = await api('/api/play/lead-search', {species: names});
      if (G.lead !== lead) return;                 // their six changed, or the game started: this search is gone
      Object.assign(lead, {done: r.done, part: r.part, searches: r.searches}, r.result ? {result: r.result} : {});
      paintLead();
      if (lead.done < 1) await new Promise(ok => setTimeout(ok, lead.result ? 1000 : 400));
      if (G.lead !== lead) return;
    }
  } catch (e) { if (G.lead === lead) { lead.error = e.message; paintLead(); } }
}
function leadAuto() {                            // their six are in: my best four is searched without a click (079)
  if (D.closed_page && !G.game && !G.lead && !theirsShort()) leadSearch();
}
function leadDrop() {                            // their six changed: what was searched no longer matches the slots
  if (!G.lead) return;
  if (G.lead.done < 1 && !G.lead.error) api('/api/play/lead-search', {stop: true}).catch(() => {});
  G.lead = null;
}
function closedScreen() {                      // /closed-sheet (033): theirs found in the middle, my four searched with ★ Best four (035)
  if (G.lead && G.lead.key !== leadNames().join('|')) leadDrop();
  Closed.loadPreviews(G.closedForm.species, api, keepFocus);
  const n = Closed.filled(G.closedForm);
  const mid = n < 6 ? Closed.picker(G.closedForm, D.closed_page.species) : `<div id="leadbox">${leadBox()}</div>${noteHtml()}`;      // their six are in: what's left to work out is my best four
  return prevScreen(mid, Closed.sixTiles(G.closedForm), n);
}
function closedPicked(what) {                  // after the picker changed something: redraw, and keep the search focused until the sixth is in
  if (!what) return false;
  if (G.error && G.error.startsWith('Name all six') && !theirsShort()) G.error = '';
  if (what === 'paint') { Closed.paintPicker(G.closedForm, D.closed_page.species); return true; }
  render();
  const box = $('[data-closed-search]');
  if (what === 'full') { if (document.activeElement) document.activeElement.blur(); leadAuto(); }
  else if (box) box.focus();
  return true;
}
// ---- team preview (040): my six | the middle | their six ----
function myTiles() {                           // mine: click to bring (vs Engine) or to name an optional four (a watched game)
  const four = G.real ? G.four : G.bring, full = four.length >= (G.real ? 4 : D.size);
  return D.team.cards.map((m, i) => {
    const n = four.indexOf(i) + 1;
    return teamTile(m, {badge: `<span class="t-n ${n ? 'on' : ''}">${n ? (n < 3 ? 'lead' : 'back') : i + 1}</span>`, cls: `me ${n ? 'in' : full ? 'out' : ''} ${m.broken ? 'brokenmon' : ''}`, attr: `data-s="0" data-i="${i}"`});
  }).join('');
}
function prevScreen(mid, theirs, count) {      // the console's screen: both sixes on the field, my four and the search in the message box
  const problems = D.team.problems.map(p => `<p class="err">${esc(p)}</p>`).join('');
  const early = D.closed_page && count >= 4 && count < 6 ? `<span id="leadbox">${leadBox()}</span>` : '';
  return `<div class="w s tp" data-rate="team screen"><div class="s-board">
      <div class="t-row foe"><div class="t-lab"><b>Their six</b><span class="tag">${count}/6</span>${D.closed_page ? Closed.nameBar(G.closedForm) : ''}${savedMenu(1)}</div>${theirs}</div>
      <div class="t-row me"><div class="t-lab"><b>My six</b><span class="tag">${D.team.cards.length}/6</span>${savedMenu(0)}</div>${myTiles()}</div></div>
    <section class="s-now w-log">${problems}${fourBox()}${early}</section>
    <section class="w-entry">${mid}</section>
    ${footHtml([['1–6', G.real ? 'my four, if I like' : `my ${SIZES[D.size]}`], ['↵', D.closed_page && count < 6 ? 'add' : 'start']], [['menu', G.menu, 'Menu', 'K']])}</div>`;
}
function fourBox() {                           // My four, as lead lead back back, and Start
  const four = G.real ? G.four : G.bring, opt = G.real, size = opt ? 4 : D.size;
  const slots = ['lead', 'lead', 'back', 'back'].slice(0, size).map((label, k) => {
    const m = D.team.cards[four[k]];
    return `<span class="t-slot ${m ? 'on' : ''}">${m ? sprite(m.species) : ''}<i>${label}</i></span>`;
  }).join('');
  const ready = !theirsShort() && (opt || (four.length === size && !D.team.problems.length && D.team.sets.length >= 4));
  const why = G.busy || (theirsShort() ? `${6 - theirsShort()} of their six named` : opt && four.length < 4 ? 'Pick my four, and MCTS knows who I can switch to' : opt || four.length === size ? '' : `Bring ${size - four.length} more`);
  return `<div class="t-four">${slots}<button class="btn" data-act="start" ${ready && !G.busy ? '' : 'disabled'}>${G.starting ? 'Start now' : 'Start'} ▸</button></div>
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
    const n = D.vs.hidden ? 0 : D.vs.bring.indexOf(i) + 1;
    return teamTile(m, {badge: n ? `<span class="t-n on">${n < 3 ? 'lead' : 'back'}</span>` : '', cls: `foe ${n || D.vs.hidden ? '' : 'out'}`});
  }).join('');
  const mid = `${D.vs.hidden ? `<div id="vsBring">${bringHtml()}</div>` : `<p class="t-say">${esc(D.vs.name)} brings the ${SIZES[D.size]} marked.</p>`}${noteHtml()}`;
  return prevScreen(mid, theirs, D.vs.cards.length);
}
// a closed sheet starts only with all six of theirs named (owner, 2026-12-29: starting with five was a bug)
const theirsShort = () => (D.closed_page ? 6 - Closed.filled(G.closedForm) : 0);
async function begin() {
  if (theirsShort()) { G.error = `Name all six of theirs first (${6 - theirsShort()}/6).`; render(); return; }
  G.error = '';
  if (afterStart() && !G.starting) { G.starting = true; G.vsBring = null; render(); searchBring().then(paintBring); return; }
  const tick = setInterval(() => { if (!G.game) render(); }, 1000);
  G.busy = 'Starting…'; render();
  try {
    const closed = D.closed_page ? {closed: {name: G.closedForm.name, species: G.closedForm.species.filter(Boolean)}} : {};
    const out = await api('/api/play/start', {bring: G.bring, seed: G.seed, real: G.real, ...knowing(), ...closed});
    if (out.vs) D.vs = out.vs;                  // a closed sheet: the six named, with the stand-ins the engine plays
    apply(out);
    G.busy = '';
    resetTurn();
    G.shown = null; G.leads = [[], []];
    const L = G.lead;                           // a closed sheet: the bring I chose from the lead search (035) has its leads picked
    if (D.closed_page && L && L.use) G.leads[0] = L.use.slice(0, 2);
    else if (G.real && G.four.length >= 2) G.leads[0] = G.four.slice(0, 2);       // my optional four: the first two lead (040)
    G.lead = null;
  } catch (e) { G.error = e.message; G.busy = ''; }
  G.starting = false;
  clearInterval(tick);
  if (G.game) shown = {nodes: 0, count: 0, sent: false};       // a new game: its leads are played
  render(); syncLive();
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
// ---- the turn screen: what its board and log show ----
const endText = t => t.replace(/ \(P[12]\)/g, '');      // the engine's side tags: the band and the log say whose by colour
const roster = {sides: [[], []], seen: [new Set(), new Set()]};       // the six of each side, and who has shown up so far
let recorded = null;                            // the turn being logged as last drawn: kept while the engine works out a new line
// -> {v: what field.js draws beside the board, P: the board at rest, cur: this turn's part of the log, count: its steps confirmed}
// who came in for the fainted opens the next turn (056): its rows, though the server keeps them with the turn before
// (the last steps of its turn, or its `replaced` when I was the one asked)
const sentAt = n => { const k = (n.steps || []).findIndex(st => st.k === 'switch' && st.replace); return k < 0 ? (n.steps || []).length : k; };
function sentRows(i) {
  const n = nodes()[i];
  if (!n) return '';
  const rows = (x, part, from) => {
    if (!x || !x.steps || from >= x.steps.length) return '';
    Closed.setTurn(n.turn);
    const T = prepTurn(x);
    return `<div class="sent" data-at="${i}" data-part="${part}">${T.steps.map((st, k) => (k < from ? '' : stepRow(T, st, k))).join('')}</div>`;
  };
  return rows(n, 'main', sentAt(n)) + rows(n.replaced, 'in', 0);
}
const sentBefore = i => (i > 0 ? sentRows(i - 1) : '');
const OPEN_ROWS = '.w-log .w-cur .step[data-n]:not(.sent *)';      // the open turn's own rows, not who came in before it
function screenData() {
  const sent = [sentRows(nodes().length - 1)].filter(Boolean);
  const kind = now().kind, r = G.rec, cards = s => (s ? D.vs : D.team).cards;
  if (kind === 'record' && r && G.exp && G.expStale && recorded && recorded.turn === now().turn) return {...recorded, count: null};
  let P, cur = null, marks = {}, gold = null, count = null;
  if (kind === 'record' && r && G.exp && !G.expStale) {
    count = confirmed();
    const ask = openTrace(), guess = ask && !ask.past ? G.exp.steps.findIndex(st => (st.text || '').startsWith(`${ask.name} `) && / traced /.test(st.text)) : -1;
    if (guess >= 0) count = Math.min(count, guess);              // from the Trace on it's the engine's guess, until I say whose it was
    const T = prepTurn({before: G.exp.before, arena_before: G.exp.arena_before, steps: G.exp.steps.slice(0, count)});
    T.open = !r.ended;
    P = count ? pose(T, count - 1, 1) : rest(G.exp.before, G.exp.arena_before);
    if (nodes().length === 1 && now().traces.length) P = rest(last().board.map(side => side.map(m => ({...m, boosts: {}}))), last().arena_before);      // what the leads' abilities did waits for my answer
    Closed.setTurn(now().turn);
    const lead = Math.min(leading(), count), more = [];
    let seen = lead;
    for (const o of [...r.order.slice(0, r.done), ...(r.ended ? ['end'] : [])]) {      // what I didn't say: the expected way, on the action's own row
      const key = o === 'end' ? 'end' : keyOf(o), to = uptoOf(key), text = expectedOf(cardOf(key));
      if (o !== 'end' && r.switched.includes(key)) continue;
      const own = T.steps.findIndex((st, i) => i >= seen && i < to && st.k === 'move'), at = own < 0 ? to - 1 : own;
      if (text && at >= seen) more[at] = `<div data-rate="expected roll">Not said, taken as expected: ${esc(text)}</div>`;
      seen = Math.max(seen, to);
    }
    const rows = T.steps.map((st, i) => stepRow(T, st, i, more[i]));
    const line = place => { const i = canPlace() ? place : -1; if (i < 0) return null; const [lo, hi] = spotsOf(i); return {id: r.placed[i].id, lo, hi, late: r.placed[i].late && hi > lo, held: G.held === r.placed[i].id}; };
    const mid = r.ended ? Math.max(lead, ...r.order.slice(0, r.done).map(o => uptoOf(keyOf(o)))) : count;
    // on the end of the turn's step, its part of the log is outlined and shows what the engine has happen, to confirm
    const endStep = !r.ended && recStep().ask === 'card' && !recStep().o, endCard = endStep ? cardOf('end') : null;
    const coming = endCard ? (endCard.lines || []).map(t => `<div class="w-line w-coming">${esc(endText(t))}</div>`) : [];
    // each line's own rows, held together, to drag (044)
    const placeOfKey = (key, kind) => (r.placed || []).findIndex(x => x.ev.who && lineKey(x) === key && kind(x.ev));
    const wrap = (html, l) => (!l ? html : `<div class="w-act ${l.hi > l.lo ? 'drags' : ''} ${l.late ? 'late' : ''} ${l.held ? 'held' : ''}" data-line="${l.id}" ${l.late ? 'title="Typed late: check its order"' : ''}>${l.hi > l.lo ? '<span class="w-grip" title="Drag to change the order · ⌥↑ ⌥↓">⠿</span>' : ''}${html}</div>`);
    const moveRows = () => {
      const out = [];
      let from = lead;
      for (const o of r.order.slice(0, r.done)) {
        const key = keyOf(o), to = Math.min(uptoOf(key), mid);
        if (r.switched.includes(key) || to <= from) continue;
        out.push(wrap(rows.slice(from, to).join(''), line(placeOfKey(key, ev => ev.move || ev.kind === 'stuck' || ev.kind === 'flinched'))));
        from = to;
      }
      return [...out, ...rows.slice(from, mid)];
    };
    const leadRows = () => {
      const out = [];
      let from = 0;
      for (const o of r.switched.map(k => k.split(',').map(Number))) {
        const to = Math.min(uptoOf(keyOf(o)), lead);
        if (to <= from) continue;
        out.push(wrap(rows.slice(from, to).join(''), line(placeOfKey(keyOf(o), ev => ev.kind === 'switch'))));
        from = to;
      }
      return [...out, ...rows.slice(from, lead)];
    };
    cur = {turn: now().turn, count: r.done + (r.ended ? 1 : 0), parts: [[PARTS[0], [...sent, ...leadRows()]], [PARTS[1], [...moveRows(), ...noteRows(r.notes), ...Closed.shownRows(now().turn, rows)]], [PARTS[2], [...rows.slice(mid), ...coming], endStep]]};
    r.order.slice(0, r.done).forEach(o => { marks[keyOf(o)] = 'went'; });
    const step = recStep();
    if (step.o) marks[keyOf(step.o)] = 'moving';
  } else if (kind === 'leads') {                  // the leads: mine as picked, theirs still to name
    P = rest([0, 1].map(s => G.leads[s].map((i, k) => ({species: cards(s)[i].species, name: cards(s)[i].name, hp: 1, max: 1, slot: k, nohp: true}))));
    gold = {};
    for (const s of [0, 1]) for (let k = G.leads[s].length; k < 2; k++) gold[`${s},${k}`] = `who led? (${s ? 'their' : 'my'} ${k ? 'right' : 'left'})`;
    cur = {turn: 0, count: 0, parts: [[PARTS[0], []], [PARTS[1], []], [PARTS[2], []]]};
  } else {
    const n = last(), end = part => part.steps[part.steps.length - 1];
    const at = n.replaced && n.replaced.steps.length ? end(n.replaced) : n.steps.length ? end(n) : {board: n.before, arena: n.arena_before};
    P = rest(n.board || at.board, at.arena);
    if (kind === 'choose') { const mine = menu().map((_, s) => (G.picks[s] == null ? '' : choiceLine(s, G.picks[s]))).filter(Boolean); cur = {turn: n.turn + 1, count: mine.length, parts: [...(sent.length ? [[PARTS[0], sent]] : []), ['My choices', mine]]}; }
    if (['sends', 'replace'].includes(kind)) cur = {turn: n.turn + 1, count: 0, parts: [[PARTS[0], sent, true], [PARTS[1], []], [PARTS[2], []]]};
  }
  const mine = !watching() ? P.board[0].map(m => m.species) : G.four.length ? G.four.map(i => cards(0)[i].species) : roster.sides[0];
  const back = board => [0, 1].map(s => {
    const team = board[s] || [], on = new Set(team.filter(m => m.slot != null).map(m => m.species));
    return (s ? roster.sides[1] : mine).filter(sp => !on.has(sp)).map(sp => {
      const m = team.find(x => x.species === sp), seen = s === 0 || roster.seen[1].has(sp);
      if (!seen && roster.seen[1].size >= D.size) return null;          // all they brought have shown: the rest stayed home
      return {species: sp, down: !!m && m.hp <= 0, unseen: !seen, label: (m || cards(s).find(c => c.species === sp) || {}).name || sp};
    }).filter(Boolean);
  });
  const v = {marks, gold, back, unseen: Math.max(0, D.size - roster.seen[1].size), used: usedBefore(nodes().length, count == null ? [] : G.exp.steps.slice(0, count))};      // the open turn's too (055)
  const out = {turn: now().turn, v, P, cur, count};
  recorded = count == null ? null : out;
  return out;
}
const usedBefore = (i, more = []) => usedIn([...nodes().slice(0, i).flatMap(n => [...(n.steps || []), ...(n.replaced ? n.replaced.steps : [])]), ...more]);
// a finished turn's rows in the log's three parts, in the order they happened
function inParts(steps, rows, shown, before) {
  const end = steps.findIndex(st => st.eot), post = end < 0 ? rows.length : end;
  let mid = steps.findIndex((st, i) => i < post && (st.k === 'move' || st.k === 'cant'));
  if (mid < 0) mid = post;
  const first = steps[mid], who = first && (first.user || first.mon), own = st => st.k === 'note' && !st.mega && !st.ability && st.mon && who && String(st.mon) === String(who);
  while (mid < post && mid > 0 && own(steps[mid - 1])) mid--;             // what the first mover did just before its move, as Stance Change
  return part(PARTS[0], [before, ...rows.slice(0, mid)].filter(Boolean)) + part(PARTS[1], [...rows.slice(mid, post), ...shown]) + part(PARTS[2], rows.slice(post));
}
// what MCTS drew its choice from that turn (050), shown once it has drawn again, or with the turn's lines
// how each move that can miss came out over the rerolls: of the times it was used on that target (075)
function rollsHtml(rolls) {
  if (!rolls || !rolls.length) return '';
  return '<p class="s-rolls">Moves that can miss</p>' + rolls.map(r => { const all = r.hit + r.missed; return `<div><span class="s-roll">${sprite(r.species[0])}${esc(r.move)} → ${sprite(r.species[1])}</span><i>hit ${r.hit} of ${all} · ${Math.round(r.hit / all * 100)}%</i></div>`; }).join('');
}
function mixOf(n, open) {
  if (!n.mix) return null;
  const {options, played} = n.mix, draws = options.reduce((k, o) => k + o.drawn, 0);
  const html = draws < 2 && !open ? '' : `<div class="s-mix" data-rate="turn log: its mix"><p>${options.length === 1 ? `MCTS had one choice worth playing${draws > 1 ? ` · rolled ${draws} times` : ''}` : `MCTS draws between ${options.length}${draws > 1 ? ` · drawn ${draws} times${G.same === n.turn ? ', the same choice again' : ''}` : ''}`}</p>${
    options.map((o, k) => `<div class="${k === played ? 'on' : ''}" title="${esc(rowText(o))}"><b>${Math.round(o.odds * 100)}%</b><span class="on-pair foe">${pics(o)}</span>${draws > 1 ? `<i title="Times drawn">${o.drawn}×</i>` : ''}</div>`).join('')}${draws > 1 ? rollsHtml(n.mix.rolls) : ''}</div>`;
  return {one: options.length === 1, html};
}
// 054: what I saw one with no action this turn do, as I wrote it
const noteRows = notes => (notes || []).map(x => `<div class="w-line w-saw" data-rate="note line">${sideSpan(x.side, x.name)} ${esc(x.text)} <span class="fxt st-miss">no action in the engine</span></div>`);
function pastTurns() {                          // every finished turn (and the leads), as the log's rows; a click on a line plays it again
  const rows = part => { const T = prepTurn(part); return T.steps.map((st, i) => stepRow(T, st, i)); };
  const stays = i => over() && i === nodes().length - 1;      // the game ended before a next turn: who came in stays with this one
  const out = nodes().map((n, i) => ({n, i})).filter(({n, i}) => (n.mine || !i) && n.steps).map(({n, i}) => {
    const open = G.openTurns.has(i), before = open ? sentBefore(i) : '', after = open && stays(i) ? sentRows(i) : '';
    Closed.setTurn(n.turn);
    const start = n.mine || !n.steps.length ? n.before : n.steps[n.steps.length - 1].board, mx = turns().indexOf(n);
    const all = open ? rows(n) : [], main = all.slice(0, sentAt(n)), then = open && n.replaced ? rows(n.replaced) : [];
    return {i, turn: n.turn, open, count: playParts(i).reduce((k, x) => { const all = partOf(x.i, x.part).steps; return k + all.filter((_, at) => at >= x.from && at < x.to && !unseen(all, at)).length; }, 0), mx: mx < 0 ? null : mx, mxOn: G.mx && G.view === mx, back: !watching() && !!n.mine && !n.preplayed, roll: mixOf(n, open),
      sprites: [1, 0].flatMap(s => start[s].filter(m => m.active).map(m => m.look || m.species)),
      lines: [`<div data-at="${i}" data-part="main">${open ? inParts(n.steps.slice(0, sentAt(n)), main, [...noteRows(n.notes), ...Closed.shownRows(n.turn, [...all, ...then])], before) : ''}</div>`, after]};
  });
  Closed.setTurn(now().turn ?? 0);
  return out;
}

// ---- what plays on the board ----
const field = new Field(), player = new Player(field);
let screen = null, shown = null, queue = [], turnPlays = false;      // shown: how much of the game the board has played; null: take it as it stands
const partOf = (i, part) => { const n = nodes()[i], x = part === 'in' ? n.replaced : n; return {before: x.before, arena_before: x.arena_before, steps: x.steps}; };
const viewOf = i => ({...screen.v, marks: {}, gold: null, used: usedBefore(i)});
const rowsOf = (i, part) => () => [...document.querySelectorAll('.w-log [data-at] .step')].filter(e => { const at = e.closest('[data-at]').dataset; return +at.at === i && at.part === part; });
const waiting4turn = () => turnPlays && !watching();         // against the engine my choices wait for the turn; a watched game's logger never does
function drawBoard() { if (player.playing) player.draw(); else if (screen) field.draw(screen.v, screen.P); }
function nextPlay() {
  const x = queue.shift();
  if (x) return player.play({...x, done: nextPlay});
  const waited = waiting4turn();
  turnPlays = false;
  if (waited) render(); else drawBoard();
}
function skipPlay() { queue = []; player.finish(); }
function standStill() { player.stop(); queue = []; turnPlays = false; shown = null; }      // gone back: the board as it stands, nothing plays again
// The steps the board hasn't played yet: a turn that came back, who came in after a faint, or the lines I just logged.
function playNew() {
  const L = nodes().length, n = last(), sent = !!(n && n.replaced), count = screen.count;
  if (watching() && now().kind === 'record' && openTrace()) { player.stop(); queue = []; return; }       // it plays once I've said whose ability it was
  if (!shown || L < shown.nodes) { shown = {nodes: L, sent, count}; return; }        // the page was opened, or a turn is redone
  const add = [];
  if (L > shown.nodes) {
    add.push({turn: partOf(L - 1, 'main'), from: watching() ? shown.count || 0 : 0, v: viewOf(L - 1), rows: rowsOf(L - 1, 'main')});
    if (sent) add.push({turn: partOf(L - 1, 'in'), v: viewOf(L), rows: rowsOf(L - 1, 'in')});
    shown = {nodes: L, sent, count: 0};
  } else if (sent && !shown.sent) { shown.sent = true; add.push({turn: partOf(L - 1, 'in'), v: viewOf(L), rows: rowsOf(L - 1, 'in')}); }
  if (count != null) {
    if (shown.count != null && count > shown.count) add.push({turn: {before: G.exp.before, arena_before: G.exp.arena_before, steps: G.exp.steps.slice(0, count)}, from: shown.count, v: screen.v,
      rows: () => document.querySelectorAll(OPEN_ROWS)});
    shown.count = count;
  }
  const some = add.filter(x => (x.from || 0) < x.turn.steps.length);
  if (!some.length) return;
  if (G.still) { player.stop(); queue = []; turnPlays = false; return; }        // animations off: the board goes straight to how it ends
  player.stop(); queue = some; turnPlays = true;
  nextPlay();
}
function replay(i, part, n) {                    // a line of the log, or a whole turn: played again, then the board as it stands
  if (!nodes()[i]) return;
  player.stop(); turnPlays = false;
  queue = [{turn: partOf(i, part), from: n || 0, to: n == null ? undefined : n + 1, v: viewOf(part === 'in' ? i + 1 : i), rows: rowsOf(i, part), hold: 700}];
  nextPlay();
}
// what a finished turn plays: who came in before it, then its own steps
const sentParts = i => { const n = nodes()[i]; return !n ? [] : [{i, part: 'main', from: sentAt(n), to: (n.steps || []).length}, ...(n.replaced ? [{i, part: 'in', from: 0, to: n.replaced.steps.length}] : [])].filter(x => x.from < x.to); };
const playParts = i => [...sentParts(i - 1), {i, part: 'main', from: 0, to: sentAt(nodes()[i])}, ...(over() && i === nodes().length - 1 ? sentParts(i) : [])];
function playTurn(i) {                           // a whole finished turn, and who came in to open it, again
  const n = nodes()[i];
  if (!n) return;
  player.stop(); turnPlays = false;
  queue = playParts(i).map((x, k, all) => ({turn: partOf(x.i, x.part), from: x.from, to: x.to, v: viewOf(x.part === 'in' ? x.i + 1 : x.i), rows: rowsOf(x.i, x.part), hold: k === all.length - 1 ? 700 : 0}));
  nextPlay();
}
function playOpen() {                            // the open turn's lines so far
  if (!G.exp || G.expStale || !screen.count) return;
  player.stop(); turnPlays = false;
  queue = [{turn: {before: G.exp.before, arena_before: G.exp.arena_before, steps: G.exp.steps.slice(0, screen.count)}, v: screen.v, hold: 700, rows: () => document.querySelectorAll(OPEN_ROWS)}];
  nextPlay();
}
async function changeLine(path, body) {                // an earlier turn, or a line set aside (050): the board as it stands there
  if (G.busy) return;
  G.busy = 'Going back'; G.error = ''; render();
  try {
    apply(await api(path, body));
    standStill(); resetTurn(); G.live = null; G.view = null; G.openTurns.clear();
  } catch (e) { G.error = e.message; }
  G.busy = ''; render(); syncLive();
}
async function reroll(turn) {                     // MCTS draws again, on new dice (050, 075): the board plays the turn from its start
  if (G.busy) return;
  G.busy = 'Rerolling'; G.error = '';
  try {
    const drew = () => nodes().find(n => n.mix && n.turn === turn).mix.played, was = drew();
    apply(await api('/api/play/reroll', {turn}));
    standStill(); resetTurn(); G.same = drew() === was ? turn : null; G.live = null; G.view = null;
    shown = {nodes: nodes().length - 1, sent: false, count: null};
  } catch (e) { G.error = e.message; }
  G.busy = ''; render(); syncLive();
}
function resetTurn() { Object.assign(G, {picks: [], said: [], chosen: null, box: null, error: '', same: null}); }

// ---- the thinking line and the open matrix ----
let poll = null, asked = 0;                     // asked: an answer about a search that was dropped meanwhile isn't shown
function syncLive() {
  const mine = ++asked;
  clearInterval(poll);
  G.live = null;
  const live = () => G.game && ['choose', 'record'].includes(now().kind);
  if (G.game && now().kind === 'sends') paintLive();
  if (!live()) return;
  const read = async () => {
    if (!live() || (G.busy && G.busy !== 'Locking in')) return;
    let now_;
    try { now_ = await api('/api/play/value', {live: true}); } catch (e) { return; }
    if (mine !== asked) return;
    G.live = now_;
    paintLive();
    if (G.live.stopped_by === 'fixed' || G.live.stopped_by === 'nodes' || G.live.stopped_by === 'budget') clearInterval(poll);
  };
  setTimeout(read, D.think.iterations ? 50 : D.think.floor * 1000 + 50);
  poll = setInterval(read, D.think.iterations ? 500 : 1000);
}
const valueNow = () => (over() ? ({0: 1, 1: -1}[now().winner] ?? 0) : G.live ? G.live.value : null);
function topBar() {
  const fb = `<button class="btn ghost sm ratetoggle ${G.rateOn ? 'on' : ''}" data-act="ratetoggle" title="Show 👍 / 👎 on parts of the page, to say what to change">👍👎 Feedback: ${G.rateOn ? 'on' : 'off'}</button><span class="fbnote" id="fbnote">${G.rateOn ? pointsText() : ''}</span>`;
  let title = `${esc(sideName(0))} <span class="vs">vs</span> ${esc(sideName(1))}`;
  if (G.game && watching()) title = `Watched game <span class="vs">· turn ${now().kind === 'leads' ? '0 · the leads' : esc(now().turn ?? '')}</span>`;
  const entry = G.game && watching() && now().kind === 'record' ? '<button class="btn ghost sm" data-act="nextturn" title="The turn is in: play it">⏭ Next turn</button>' : '';
  // the turn; the keys are along the foot, and the rest is behind ⌃K
  const end = G.game && watching() && ['record', 'sends'].includes(now().kind) && turns().length ? '<button class="btn ghost sm" data-act="endgame" title="A forfeit, or you stopped watching: save what is logged">End game</button>' : '';
  const restart = G.game ? '<button class="btn ghost sm restart" data-act="teams" title="Back to the team screen to start a new game">Restart</button>' : '';
  const about = D.case ? `<details class="s-case"><summary>${esc(D.case.title)}</summary><ol>${D.case.look_for.map(l => `<li>${esc(l)}</li>`).join('')}</ol></details>` : '';
  const file = G.game && played().length ? '<button class="btn ghost sm" data-act="download" title="Download the game so far as a file, with both teams in full">⤓ Game</button>' : '';
  const menu = G.menu ? `<div class="s-menu">${entry}${end}${file}${restart}<button class="btn ghost sm" data-act="animtoggle" title="Off: the board goes straight to how each line or turn ends. A click on a past line still plays it">▶ Animations: ${G.still ? 'off' : 'on'}</button><button class="btn ghost sm" data-act="notestoggle">✎ Entry notes: ${G.notesOn ? 'on' : 'off'}</button>${fb}<span class="looks">${lookSwitch()}</span>${about}</div>` : '';
  if (!G.game) return `<span class="title">${D.closed_page || G.real ? 'Watched game' : 'vs Engine'} <span class="vs">· team preview</span></span>${sheetSwitch()}${menu}`;
  return `<span class="title" data-rate="top bar">${title}</span>${menu}`;
}
function lookBack(by) {                         // the open matrix, a turn back or forward; past the last one is the turn I'm in
  const n = turns().length, to = Math.max(0, Math.min(n, (G.view ?? n) + by));
  G.view = to === n ? null : to; render(); toPlayed();
}
// the keys along the foot: what the plain keys do here, then what opens with ⌃
const footHtml = (tips, keys) => `<footer class="s-foot"><span class="s-tips">${tips.map(([k, what]) => `<span><kbd>${k}</kbd>${what}</span>`).join('')}</span>${
  keys.map(([act, on, name, k]) => `<button class="s-key ${on ? 'on' : ''}" data-act="${act}"><kbd>⌃${k}</kbd>${name}</button>`).join('')}</footer>`;
function thinkText() {
  if (!G.game) return '';
  if (over()) return `Game over · ${num(valueNow())}`;
  if (now().kind === 'replace') return 'MCTS paused: choose who comes in';
  if (now().kind === 'sends') return 'MCTS waits to hear who came in';
  if (D.think.iterations && !G.live) return `MCTS searching ${D.think.iterations.toLocaleString('en-US')} iterations…`;
  if (D.think.iterations && G.live.stopped_by === 'peek') return `MCTS searching · ${G.live.value == null ? 'no reading yet' : `reads ${num(G.live.value)} so far`}`;
  if (D.think.iterations) return `MCTS thought for ${D.think.iterations.toLocaleString('en-US')} iterations (this case fixes it)${G.live ? ` · reads ${num(G.live.value)}` : ''}`;
  if (!G.live) return 'MCTS thinking…';
  return `MCTS thinking · ${Math.round(G.live.seconds)} s · ${G.live.iterations.toLocaleString('en-US')} iterations · reads ${num(G.live.value)}`;
}
// how far a fixed count has got (070): over the Matrix while I choose, and under 'Locked in' while I wait for it
function progressHtml(waiting) {
  const of = D.think.iterations, r = G.live;
  if (!of || (r && r.stopped_by !== 'peek') || (!waiting && G.view != null) || !G.game || over()) return '';
  const at = r ? r.iterations : 0, pct = Math.floor(at / of * 100);
  return `<div class="t-bar" role="progressbar" aria-label="MCTS searching" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${at / of * 100}%"></i></div><p class="tag">${pct}% · ${at.toLocaleString('en-US')} of ${of.toLocaleString('en-US')} iterations</p>`;
}
function paintLive() {
  const t = $('#think'); if (t && G.view == null) t.textContent = thinkText();
  document.querySelectorAll('[data-progress]').forEach(el => {
    const next = document.createElement('div'); next.innerHTML = progressHtml(el.dataset.progress === 'lock');
    const was = el.querySelector('.t-bar i'), to = next.querySelector('.t-bar i');
    if (!was || !to) { el.replaceChildren(...next.childNodes); return; }
    was.style.width = to.style.width;            // the same bar, so it glides
    was.parentNode.setAttribute('aria-valuenow', to.parentNode.getAttribute('aria-valuenow'));
    el.querySelector('.tag').textContent = next.querySelector('.tag').textContent;
  });
  const mx = $('#mxbody'); if (mx && G.view == null && last()) mx.innerHTML = matrixBody();
}

// ---- choosing ----
const menu = s => (s == null ? now().menu : now().menu[s]);
const X = {0: '×0', .25: '×¼', .5: '×½', 1: '×1', 2: '×2', 4: '×4'};
const xText = x => X[x] ?? `×${x}`;
const ppOf = (user, id) => { const m = last().board[0][user].moves.find(x => x.id === id); return m ? `${m.pp}/${m.max}` : ''; };
function effChip(s, id) {
  const eff = now().eff[s][id];
  if (!eff) return '';
  const cls = x => (x === 0 ? 'zero' : x > 1 ? 'up' : x < 1 ? 'down' : '');
  return eff.map(e => {
    const f = last().board[1][e.i] || {};
    return `<span class="eff ${cls(e.x)}" title="${esc(f.name || '')}: ${xText(e.x)} damage">${f.species ? sprite(f.species) : esc(f.name || '')}${xText(e.x)}</span>`;
  }).join(' ');
}
let keyN = 0;
const keyed = html => { keyN++; return html.replace('<!--k-->', watching() ? '' : `<kbd class="key">${keyN}</kbd>`); };     // a watched game picks by name
// ---- choosing against the engine: the same typed line as a watched game's (041, choosing.js) ----
// I type a line for each of mine, "garg eq" or "zard mega overheat chomp"; Enter keeps it, and once both are in, Enter
// locks them in. After a faint the box asks who comes in. Esc on an empty box opens the last line again, as it was typed.
const choosing = () => !!G.game && !watching() && ['choose', 'replace'].includes(now().kind);
function chooseStep() {
  if (now().kind === 'replace') return {ask: 'send', line: `in|${last().turn}|${(G.chosen || []).length}`};
  const left = menu().filter((_, s) => G.picks[s] == null).length;
  return {ask: left ? 'choose' : 'lock', line: `my|${last().turn}|${(G.said || []).length}`};
}
const chooseData = () => (now().kind === 'replace' ? replaceTurn(now(), last().board, G.chosen || [], habits())
  : chooseTurn(now(), last().board, menu().map((_, s) => s).filter(s => G.picks[s] != null), habits()));
function choicePanel() {
  const step = chooseStep(), data = chooseData();
  if (!data || G.busy) return `<p class="tag">${esc(G.busy === 'Locking in' ? 'Locked in. MCTS is choosing…' : 'Sending in…')}</p>${G.busy === 'Locking in' ? `<div data-progress="lock">${progressHtml(true)}</div>` : ''}`;
  G.entryOn = true;
  const only = data.sending ? (data.sending.comers.length === 1 ? data.sending.comers[0] : null) : data.left.length === 1 ? data.mons.find(m => m.slot === data.left[0][1]) : null;
  step.start = only ? `${only.name.toLowerCase()} ` : '';                    // the last one left: put in the box, logged on Enter
  return entryPanel(step) + (G.error ? `<p class="err">${esc(G.error)}</p>` : '');
}
// my choices so far, as lines of the log
const choiceLine = (s, k) => { const v = menu(s)[k].view, ally = v.target_side === 0;
  const pill = (side, name, species) => `<span class="ent side${side}">${species ? sprite(species) : ''}${esc(name)}</span>`;
  return `<div class="step mychoice" data-act="unsay" data-s="${s}" title="Click to change it">${pill(0, v.mon, last().board[0][v.user].species)}${v.mega ? `<span class="act mega">${ICON.mega} Mega</span>` : ''}${
    v.switch ? `<span class="act">${ICON.switch} switch</span>${pill(0, v.switch, v.to)}` : `<span class="act cmv" style="--ty:${typeColor(v.type)}">${esc(v.move)}</span>`}${
    v.target ? `<span class="arr">→</span>${v.target_species ? pill(ally ? 0 : 1, v.target, v.target_species) : `<span>${esc(v.target)}</span>`}` : ''}${v.pivot ? `<span class="arr">then</span>${pill(0, v.pivot, last().board[0][v.pivot_to].species)}` : ''}</div>`; };
function chooseEnter() {
  const b = G.box, step = chooseStep(), all = fullText().trim();
  if (step.ask === 'lock') return lock();
  const ev = readLine(all + ' ', chooseData()), why = lineReady(ev);
  if (why && step.ask !== 'send' && stage(ev)) return;
  if (why) { b.msg = `✕ ${why}`; render(); return; }
  if (step.ask === 'send') { const line = keptLine(ev, all); (G.said ||= []).push(line); return comesIn(ev.comer.i); }
  const s = ev.who.pick, k = optionOf(ev, menu());
  if (k == null) { b.msg = `✕ ${ev.who.name} can’t do that now`; render(); return; }
  const picks = G.picks.slice(); picks[s] = k;
  const all_in = menu().every((_, i) => picks[i] != null), key = picks.join(',');
  if (all_in && !now().pairs.some(p => p.join(',') === key)) { b.msg = `✕ ${now().refused[key] || 'those two can’t be played together'}`; render(); return; }
  G.picks = picks;
  (G.said ||= []).push({s, ...keptLine(ev, all)});
  G.box = {next: ''};
  render();
}
function chooseBack(s) {                          // the last line opens again as it was typed (or the one of Pokémon s)
  const said = G.said || [], at = s == null ? said.length - 1 : said.findIndex(x => x.s === s);
  if (at < 0) return;
  const [line] = said.splice(at, 1);
  if (now().kind === 'replace') (G.chosen || []).pop(); else G.picks[line.s] = null;
  logLine('undone', line.text);
  G.error = ''; G.box = {next: line.text};
  render();
}
function showAim() {                             // at whom? The ones it can hit are outlined on the field: a click names one
  const box = $('.w-board'), ev = G.entryOn && choosing() && G.box && G.box.ev;
  if (!box) return;
  const on = new Set(ev && ev.want === 'whom?' ? ev.offers.filter(o => o.what === 'target').map(o => `${o.m.side},${o.m.slot}`) : []);
  box.querySelectorAll('.w-mon').forEach(e => e.classList.toggle('aim', on.has(`${e.dataset.s},${e.dataset.n}`)));
}
async function comesIn(to) {
  const chosen = G.chosen || (G.chosen = []), n = now();
  chosen.push(+to); G.box = {next: ''};
  const k = replaceIndex(n, chosen);
  if (k >= 0) return sendReplace(k);
  render();
}
async function sendReplace(index) {
  G.busy = 'Sending in…'; G.error = ''; render();
  try {
    apply(await api('/api/play/replace', {pick: index}));
    G.chosen = null; G.busy = '';
    resetTurn(); G.view = null;
  } catch (e) { G.busy = ''; G.error = e.message; G.chosen = null; G.said = []; G.box = null; }
  render(); syncLive();
}
// ---- a real game: who each side led with, then each turn as it happened ----
// The two ways to move: back rejects one thing, by its button alone (054), forward accepts (Shift Enter). Each button says what
// it will do. more: a turn that closed itself, opened for another line
const stepsBar = (back, fwd, more) => `<div class="steps">${back ? `<button data-back data-act="${back.act}" ${back.attrs || ''}>← Back: ${esc(back.label)}</button>` : ''}${
  more ? `<button data-act="${more.act}">+ ${esc(more.label)}</button>` : ''}${
  fwd ? `<button class="go" data-forward data-act="${fwd.act}" ${fwd.attrs || ''} ${fwd.off ? 'disabled' : ''}>${esc(fwd.label)} →<kbd>Shift Enter</kbd></button>` : ''}</div>`;
function leadsPanel() {
  keyN = 0;
  const side = G.leads[1].length < 2 ? 1 : 0, sets = side ? D.vs : D.team;       // player 2 picks first, as in the game
  const picked = [0, 1].map(s => G.leads[s].map(i => (s ? D.vs : D.team).cards[i].name).join(' + '));
  const done = G.leads[0].length === 2 && G.leads[1].length === 2;
  const chip = (s, i) => { const m = (s ? D.vs : D.team).cards[i]; return `<span class="mchip">${sprite(m.species)}${sideSpan(s, m.name)}</span>`; };
  const named = G.leads[side].map(i => chip(side, i)).join('');
  const left = 2 - G.leads[side].length, src = `<span class="ph-src" hidden data-line="leads|${side}|${G.leads[side].length}" data-ph="name ${side ? 'their' : 'my'} leads: a name, or part of"></span>`;
  return `<div class="sentence" data-rate="logger line"><span class="tn">Turn 0</span><span class="q">${side ? 'their' : 'my'} leads came in:</span>${named}${Array.from({length: left}, () => blank(`${side ? 'their' : 'my'} lead?`)).join('')}<span class="q">${left} to name</span></div>
    <div class="rbody"><div class="promptcol" data-rate="prompt">${src}</div><div class="optcol" data-rate="logger tiles"><p class="opthead">${side ? 'Their' : 'My'} six · who led?</p>
    <div class="cmd">${sets.cards.map((m, i) => keyed(`<button class="opt side${side} ${G.leads[side].includes(i) ? 'sel' : ''}" data-act="leadpick" data-side="${side}" data-i="${i}" ${G.leads[side].includes(i) ? 'disabled' : ''}><!--k-->${sprite(m.species)}<b>${esc(m.name)}</b></button>`)).join('')}</div></div></div>
    ${stepsBar((G.leads[0].length || G.leads[1].length) && {act: 'leadback', label: 'take one back'},
      {act: 'begin', label: 'Begin', off: !done || G.busy})}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
function leadBack() {                            // the last one named: theirs while theirs are asked
  const side = G.leads[1].length && (G.leads[1].length < 2 || !G.leads[0].length) ? 1 : 0;
  G.leads[side].pop();
  render();
}
async function begin2() {
  if (G.leads[0].some(i => !G.four.includes(i)) && G.four.length > 2) G.four = [];      // I led with another: my four wasn't what I picked
  G.busy = 'Starting…'; G.error = ''; render();
  try {
    apply(await api('/api/play/leads', {leads: G.leads, four: G.four}));      // my back two are known, so MCTS names my switches (077)
    G.busy = ''; G.leads = [[], []];
  } catch (e) { G.error = e.message; G.busy = ''; }
  render(); syncLive();
}
const actors = () => [0, 1].flatMap(side => last().board[side].filter(m => m.active && m.hp > 0).map(m => ({side, slot: m.slot, name: m.name, species: m.species})));
const same = (a, b) => a.side === b[0] && a.slot === b[1];
function recStart() {
  // said: each choice I gave, by "side,slot"; order: who acted, as said; done: cards I have confirmed; switched and hand:
  // which places came from a switch before anyone moved and which I picked myself. stage: the tab I'm on; draft: a switch
  // or Mega waiting in the game log for me to confirm it
  G.rec = {said: {}, mega: {}, stage: 'moves', logged: '', draft: null, entering: null, switched: [], order: [], hand: [], done: 0, ended: false, told: {}, fixes: {}, sends: {}, notes: [],
    sel: null, typed: '', pane: 0, more: false, asked: {}, using: null, stay: false, coming: null};      // coming: which of the card's switches I'm on
  G.exp = null;
}
const recBody = () => ({said: G.rec.said, mega: G.rec.mega, order: G.rec.order, told: G.rec.told, fixes: G.rec.fixes, sends: G.rec.sends, notes: G.rec.notes || []});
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
// Whose closed sheet its moves are on: one of theirs, its own. A Ditto that became another has that one's moves (053):
// mine shows me what theirs knows, and theirs has what I know already, so that is on no sheet.
function movesOf(a) {
  const m = last().board[a.side].find(x => x.active && x.slot === a.slot) || {};
  return m.became ? (a.side ? null : m.became) : a.side ? a.species : null;
}
const whose = o => sideSpan(o[0], `${short(o[0])}'s ${actorOf(o).name}`);
const voidOf = key => ((G.rec.fixes[key] || {}).move || null);      // 052: what it did is a move the engine doesn't have, or one that failed
const cardOf = key => G.exp && G.exp.cards.find(c => c.key === key);
function stateAfter(done) {                     // the field as my confirmed cards left it, or null at the turn's start
  for (let i = done - 1; i >= 0; i--) { const c = cardOf(keyOf(G.rec.order[i])); if (c) return c; }
  return null;
}
const monAt = (card, o) => card && card.mons.find(m => m.side === o[0] && m.slot === o[1]);
const downed = (card, o) => !!card && (!monAt(card, o) || monAt(card, o).hp <= 0);
// 054: no action this turn, so nothing to wait for: a Tatsugiri inside Dondozo as it began or since (036), or one recharging
const idle = a => !menuOf([a.side, a.slot]).length || doneCards().some(c => { const m = monAt(c, [a.side, a.slot]); return m && m.inside && m.species === a.species; });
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
    if (!r.said[keyOf(o)] && !voidOf(keyOf(o)) && !flinched && !downed(before, o) && menuOf(o).length) return {ask: 'move', o};
    if (r.coming != null && switches(card)[r.coming]) return {ask: 'comer', o, card, draw: switches(card)[r.coming]};
    return {ask: 'card', o, card};
  }
  // over only if what I have confirmed ended it: the stand-ins for those not yet asked may end it on their own
  const won = G.exp.winner != null && !!before && before === G.exp.cards[G.exp.cards.length - 1];
  // one switched out before its turn doesn't move, and nor does who took its place
  const left = won ? [] : actors().filter(a => !r.order.some(o => same(a, o)) && !downed(before, [a.side, a.slot]) && !leftBy(a) && !idle(a));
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
// a switch in a line already logged that nobody has named: an item shown later is what caused it (055)
const unnamed = () => doneCards().flatMap(switches).find(d => d.value == null);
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
function openAction(i) {                          // a click on a move in the list: go back to its card
  const r = G.rec;
  if (!r) return;
  if (i < leading()) return recAct('rectab', {v: G.exp.steps[i].k === 'switch' ? 'pre' : 'mega'});
  const at = r.order.slice(0, r.done).findIndex(o => i < uptoOf(keyOf(o)));
  if (at >= 0) recAct('recopen', {i: at}); else if (r.ended) recAct('recopen', {i: 'end'});
}
// ---- one step back from a turn with nothing logged (043): what came just before it, as the server says ----
async function stepBack() {
  const b = now().back;
  if (!b || G.busy) return;
  if (b.kind === 'turn') { G.redo = b.turn; render(); return; }          // a finished turn: asked first (054)
  try {
    G.error = '';
    const out = await api(...(b.kind === 'trace' ? ['/api/play/trace', {key: b.key, slot: null}] : [b.kind === 'send' ? '/api/play/unsend' : '/api/play/relead', {}]));
    apply(out);
    Object.assign(G, {rec: null, exp: null, box: null, view: null, sends: {}});
    if (out.leads) { G.leads = out.leads; G.leads[0].pop(); }       // the last one I named is asked again; Back once more, the one before it
    standStill();
    logLine('undone', b.label);
  } catch (e) { G.error = e.message; }
  render(); syncLive();
}
// ---- whose ability Trace copied, when either foe could have given it (043) ----
// As the turn opens: the leads' or a send-in's. During it: once the line that brought the holder in, or its Mega, is logged.
function openTrace() {
  const r = G.rec, before = (now().traces || [])[0];
  if (before) return {...before, past: true};
  if (!r || !G.exp || G.expStale || r.coming != null) return null;
  const done = [...r.order.slice(0, r.done).map(keyOf), ...(r.ended ? ['end'] : [])];
  return (G.exp.traces || []).find(t => !t.told && (done.some(k => (cardOf(k) || {draws: []}).draws.some(d => d.key === t.key))
    || actors().some(a => r.mega[`${a.side},${a.slot}`] && refOf(a) === t.user))) || null;
}
function tracePanel(t) {
  const known = o => t.side || !Closed.on() || ((G.game.closed.species[o.species] || {}).seen || {}).ability;      // theirs on a closed sheet is a guess
  const src = `<span class="ph-src" hidden data-line="trace|${esc(t.key)}|${G.undone || 0}" data-ph="whose: a name, or part of"></span>`;
  const back = t.past ? now().back && {act: 'stepback', label: now().back.label} : {act: 'traceback', label: lastLabel(G.rec)};
  return `<div class="sentence" data-rate="logger line"><span class="tn">Turn ${now().turn}</span><span class="mchip">${sprite(t.species)}${sideSpan(t.side, t.name)}</span><span class="q">traced the ability of</span>${blank('whose?')}</div>
    <div class="rbody"><div class="promptcol" data-rate="prompt">${src}</div><div class="optcol" data-rate="logger tiles"><p class="opthead">Whose ability did ${sideSpan(t.side, t.name)} trace?</p><div class="cmd">${t.options.map(o =>
      `<button class="opt side${1 - t.side}" data-act="tracepick" data-key="${esc(t.key)}" data-slot="${o.slot}">${sprite(o.species)}<b>${esc(o.name)}</b>${known(o) ? `<span class="sub2">${esc(o.ability)}</span>` : ''}</button>`).join('')}</div></div></div>
    ${stepsBar(back)}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
async function tracePick({key, slot}) {
  const t = openTrace();
  if (!t || t.key !== key || G.busy) return;
  const who = t.options.find(o => o.slot === +slot).name;
  logLine('logged', `${t.name} traced ${who}`);
  if (!t.past) { (G.rec.lines ||= []).push({snap: snapOf(G.rec), text: '', label: `whose ability ${t.name} traced`}); G.rec.told[key] = +slot; G.rec.logged = `${t.name} traced ${who}`; recChanged(); return; }
  try {
    G.error = '';
    apply(await api('/api/play/trace', {key, slot: +slot}));
    G.exp = null;
  } catch (e) { G.error = e.message; }
  render(); syncLive();
}
// ---- the game so far, as a file ----
async function download() {
  try {
    const out = await api('/api/play/download', {}), a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(out.data)], {type: 'application/json'}));
    a.download = out.name; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  } catch (e) { G.error = e.message; render(); }
}
// ---- going back a turn ----
// The lines I typed for each turn, kept in this tab: a turn that comes back has them again, to step back through.
const sorted = x => JSON.stringify(x, (k, v) => (v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort()) : v));
const TURN_LINES = 'turnLines', turnLines = () => { try { return JSON.parse(sessionStorage.getItem(TURN_LINES)) || {}; } catch { return {}; } };
function keepLines(turn, r) {
  const all = turnLines();
  all[turn] = {is: sorted([r.said, r.order, r.mega]), lines: r.lines || [], base: r.base, placed: r.placed};
  try { sessionStorage.setItem(TURN_LINES, JSON.stringify(all)); } catch { /* full: Back then goes by steps */ }
}
const linesOf = (turn, e) => { const x = turnLines()[turn]; return x && x.is === sorted([e.said, e.order, e.mega]) ? {lines: x.lines, base: x.base, placed: x.placed || null} : {lines: []}; };
const redoRow = () => {
  const done = turns().length;
  return done ? `<span class="redo">Redo ${Array.from({length: done}, (_, i) => `<button class="mini" data-act="redo" data-turn="${i + 1}">turn ${i + 1}</button>`).join('')}</span>` : '';
};
function redoAsk() {
  const done = turns().length, k = G.redo;
  return `<p class="tag">Redo turn ${k}? It comes back as you entered it${done > k ? `; turn${done > k + 1 ? 's' : ''} ${k + 1}${done > k + 1 ? ` to ${done}` : ''} will be dropped` : ''}.</p>
    ${stepsBar({act: 'redono', label: 'keep logging'}, {act: 'redoyes', label: `Redo turn ${k}`})}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
}
async function reopen(turn = G.redo) {
  try {
    const out = await api('/api/play/reopen', {turn});
    G.redo = null; G.error = ''; apply(out); G.sends = {};
    recStart();
    const r = G.rec, e = out.record;
    Object.assign(r, {said: e.said, mega: e.mega, order: e.order, told: e.told, fixes: e.fixes, sends: e.sends, notes: e.notes || [], stage: 'moves', ended: true});
    r.switched = e.order.map(keyOf).filter(k => r.said[k] && r.said[k].switch != null);
    r.hand = e.order.map(keyOf).filter(k => !r.switched.includes(k));
    r.done = r.order.length;
    for (const o of r.order) r.asked[keyOf(o)] = true;
    Object.assign(r, linesOf(turn, e), {kept: JSON.stringify(r.fixes)});                   // Back goes on through them, as while the turn was open
    standStill(); logLine('undone', `turn ${turn}`);
    G.view = null; shown = null;                  // the turn as I entered it: nothing plays again
  } catch (e) { G.error = e.message; }
  render(); syncLive();
}
// ---- who came in for the fainted: the next turn opens with it ----
const sendBack = async () => {                    // Back here: the one just named (of two), else the turn before, asked first
  const key = Object.keys(G.sends).pop();
  if (key) { delete G.sends[key]; await release(); } else { G.redo = turns().length; render(); }
};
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
  const head = `<div class="sentence" data-rate="logger line"><span class="tn">Turn ${n.turn}</span><span class="q">Who came in for</span><span class="mchip">${forSp ? sprite(forSp) : ''}${sideSpan(q0.side, q0.for)}</span>${blank('who came in?')}<span class="q">${open.length} to answer</span></div>`;
  const tiles = `<div class="cmd">${comers(q0).map(x =>
    keyed(`<button class="opt side${q0.side} ${x.to != null && G.sends[sendKey(q0)] === x.to ? 'picked' : ''}" data-act="sendin" data-q="${at0}" data-i="${q0.options.indexOf(x)}"><!--k-->${sprite(x.species || x.reveal)}<b>${esc(x.name)}</b>${x.reveal ? '<span class="sub2">first time out</span>' : ''}</button>`)).join('')}</div>`;
  const only = n.sends.findIndex(q => G.sends[sendKey(q)] == null && comers(q).length === 1);
  if (only >= 0 && !G.busy && !G.error) setTimeout(() => sendIn(only, n.sends[only].options.indexOf(comers(n.sends[only])[0])), 0);
  const src = `<span class="ph-src" hidden data-line="send|${n.turn}|${at0}" data-ph="who came in: a name, or part of"></span>`;
  return `${head}<div class="rbody"><div class="promptcol" data-rate="prompt">${src}</div><div class="optcol" data-rate="logger tiles"><p class="opthead">Who came in for ${sideSpan(q0.side, q0.for)}:</p>${tiles}</div></div>${stepsBar(turns().length && {act: 'sendback', label: Object.keys(G.sends).length ? 'who came in first' : `turn ${turns().length}`})}${G.error ? `<p class="err">${esc(G.error)}</p>` : ''}`;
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
      G.sends = {};
    }
  } catch (e) { G.busy = ''; G.sends = {}; G.error = e.message; }
  render(); syncLive();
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
    G.ending = false; G.rec = null; G.exp = null; G.error = '';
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
const PICKS = ['normal', 'any', 'adjacentFoe', 'randomNormal', 'adjacentAllyOrSelf'], SPREAD_FOES = ['allAdjacentFoes'];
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
// A move at its own ally (`odd`) is there to be typed or picked, but never makes the page ask when one foe is left to hit
const usual = opts => { const plain = opts.filter(([x]) => !x.odd); return plain.length ? plain : opts; };
// What it used: the move first, then, when it matters, at whom.
function usedButtons(o) {
  const r = G.rec, opts = usable(o);
  if (Closed.on() && !r.using && movesOf(actorOf(o))) return Closed.moveList(movesOf(actorOf(o)));       // theirs: the guess, and any move by typing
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
  if (step.ask === 'done') return '<span class="q">That’s the turn · Next turn plays it · Add a line opens it for something more</span>';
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
  const traced = openTrace();
  if (traced) { G.entryOn = false; return tracePanel(traced); }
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
  const logged = (r.logged ? `<p class="tag logged">Logged ${esc(r.logged)}</p>` : '') + (r.warn ? `<p class="nomatchmsg">⚠ ${esc(r.warn)}</p>` : '');
  const src = `<span class="ph-src" hidden data-line="${esc(line)}" data-ph="${esc(ph)}" data-typed="${esc(step.ask === 'card' ? (r.dmg ? r.dmg.text : r.typed || '') : '')}"></span>`;
  return `<div class="sentence" data-rate="logger line"><span class="tn">Turn ${n.turn}</span>${sentence(step)}</div>
    <div class="rbody"><div class="promptcol" data-rate="prompt">${src}${logged}</div>${body}</div>`
    + stepsBar(label && {act: 'recundo', label}, fwd, closedTurn() && {act: 'addline', label: 'Add a line'}) + (G.error ? `<p class="err">${esc(G.error)}</p>` : '');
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
  const aims = new Set(usual(opts).map(([x]) => aimOf(x.view)));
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
  const r = G.rec, redo = (now().back || {}).label;
  if (r.coming != null) return r.told[recStep().draw?.key] != null ? 'choose again' : 'what the move did';
  if (r.using) return 'which move';
  if (r.more) return 'close "something else"';
  if (r.draft) return r.draft.old ? 'discard this entry' : r.draft.kind === 'switch' ? 'who came in' : 'who Mega Evolved';
  if (r.entering) return 'who switched out';
  if (r.stage !== 'moves') return entered(r.stage) ? 'reopen last entry' : r.stage === 'mega' && hasTab('pre') ? 'Pre-move' : redo;
  if (r.ended && (r.lines || []).length) return lastLabel(r);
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
  if (r.after) return entryBack();                // lines wait behind this one (044): the whole line goes back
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
    else stepBack();                             // nothing left to take back
    return;
  }
  r.pane = 0; r.cardAt = null;                                // 040: the card opens on the HP; back goes to what it used
  if (r.ended && (r.lines || []).length) { entryBack(); return; }       // the last thing I submitted, in the box again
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
  stepBack();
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
// 042: can it Mega Evolve now? The menu says so when its stone is known; on a closed sheet a stone nobody has seen counts
// too, and saying it Mega Evolved puts the stone on its sheet
function megaOf(o, sh) {
  if (G.rec.mega[keyOf(o)] || evolved(o[0])) return {megaOk: false};
  if (menuOf(o).some(x => x.choice.mega) && !(sh && sh.stones.length > 1)) return {megaOk: true};
  const used = ((last().board || [])[o[0]] || []).some(m => m.mega);
  return used || !sh || !sh.stones.length ? {megaOk: false} : {megaOk: true, stones: sh.stones};
}
// and is there an Illusion on this side's six that isn't standing here as itself?
const foxIn = side => (side ? D.vs : D.team).cards.some(m => /^zoroark/.test(m.species) || m.ability === 'Illusion')
  || (side === 1 && Closed.on() && Object.keys(G.game.closed.species).some(s => /^zoroark/.test(s)));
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
    const on = movesOf(actorOf(o)), sh = sheetOf(on || '') || {seen: {moves: []}};
    if (!sh.seen.moves.includes(move)) {
      const out = await closedSeen({species: sh.slug || on, move});
      if (!out.playable) { G.error = `The engine can't play that move yet. It's on the sheet now: pick what it should play as.`; render(); return; }
      if (r.done) await recExpect();             // the cards so far say how it aims now (Grassy Surge before Expanding Force)
    }
    const opts = usable(o).filter(([x]) => x.choice.move === move);
    if (!opts.length) { G.error = 'That move is not open to it now.'; render(); return; }
    const aims = new Set(usual(opts).map(([x]) => `${x.view.target}|${x.view.target_side}`));
    if (aims.size > 1) { r.using = move; recChanged(); return; }
    await say(o, opts[0][0]);
  } catch (e) { G.error = e.message; render(); }
}
async function closedShown(species, kind, value) {
  try {
    const sh = G.game.closed.species[species];
    await closedSeen({species, [kind]: value, remove: sh && sh.seen[kind] === value});
    if (G.rec && now().kind === 'record') recChanged(); else render();
  } catch (e) { G.error = e.message; render(); }
}
// the closed sheet's start screen: one search fills their six (033)
document.addEventListener('input', e => { if (e.target.matches('[data-closed-search]')) closedPicked(Closed.pickerInput(e.target.value)); });
document.addEventListener('keydown', e => {
  if (!e.target.matches || !e.target.matches('[data-closed-search]')) return;
  if (/^[1-6]$/.test(e.key) && !e.target.value && !e.ctrlKey && !e.metaKey && +e.key <= D.team.cards.length) { e.preventDefault(); toggleFour(+e.key - 1); return; }      // nothing typed: my four, as anywhere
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
  else if (t.matches('[data-closed-other]') && t.value.trim()) {      // the nearest item by name, as the typed line reads it
    const hit = ALL_ITEMS.map(x => [score(t.value.trim(), x.name) ?? 99, x]).sort((a, b) => a[0] - b[0])[0];
    if (hit[0] < 99) closedShown(t.dataset.species, t.dataset.closedOther, hit[1].id); else { G.error = `no item is called “${t.value.trim()}”`; render(); }
  }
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
// A question with only one answer answers itself. Going back (Back, a click on a move) turns this off until I go on.
function onlyAnswer(step) {
  const r = G.rec;
  if (!step || r.stay || G.expStale || G.redo || G.busy || openTrace()) return null;
  const one = list => (list.length === 1 ? list[0] : null);
  if (step.ask === 'pre' || step.ask === 'mega') return stillOpen[step.ask]().length || Object.keys(r.mega).length || r.switched.length ? null : () => recAct('recstage', {v: after(step.ask)});
  if (step.ask === 'comesin') { const x = one(comersFor(step.o)); return x && (() => recAct('recsay', {k: x[1]})); }
  if (step.ask === 'move') {
    const used = usual(usable(step.o)).map(([y]) => y);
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
      else { r.pane = 0; r.coming = null; r.logged = step.o ? `${actorOf(step.o).name}’s line` : 'the end of turn'; logLine('logged', ($('#choose .sentence') || {}).innerText || r.logged); if (step.o) r.done++; else r.ended = true; if (r.after) return afterComer(); }
    }
    else if (name === 'recwhomove') {             // who and what at once: "dra" is Latios's Draco Meteor
      r.order.push(o); r.hand.push(keyOf(o)); r.sel = null;
      const opts = usable(o).filter(([x]) => x.choice.move === data.move);
      const aims = new Set(usual(opts).map(([x]) => `${x.view.target}|${x.view.target_side}`));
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
      else { r.pane = 0; r.coming = null; r.logged = step.o ? `${actorOf(step.o).name}’s line` : 'the end of turn'; logLine('logged', ($('#choose .sentence') || {}).innerText || r.logged); if (step.o) r.done++; else r.ended = true; if (r.after) return afterComer(); }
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
// way (the engine's TellingRng). The Back button opens the last line again, as it was typed.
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
document.body.insertAdjacentHTML('beforeend', `<datalist id="allitems">${Object.values(D.catalog.items).map(x => `<option>${esc(x.name)}</option>`).join('')}</datalist>`);
const PROTECTS = /^(protect|detect|spikyshield|kingsshield|banefulbunker|silktrap|burningbulwark|obstruct|maxguard|allyswitch)$/;
const sheetOf = sp => { const all = (G.game.closed || {}).species || {}; return all[sp] || all[Object.keys(all).find(k => sp.startsWith(k + '-'))] || null; };
function missedNow() {
  const r = G.rec, before = stateAfter(r.done);
  return canPlace() && movedYet() ? actors().filter(a => !r.order.some(o => same(a, o)) && downed(before, [a.side, a.slot]) && !leftBy(a) && !idle(a)).map(a => [a.side, a.slot]) : [];
}
// A turn whose end was quiet closed itself. Its button opens it again (054): one that was knocked out may have
// no line yet (044), or I saw an item or the field change (052)
const closedTurn = () => !!(G.rec && G.rec.ended && !G.applying && !G.busy && !G.redo && !G.ending && recStep().ask === 'done' && canPlace());
function addLine() {
  if (!closedTurn() || G.expStale) return;
  Object.assign(G.rec, {ended: false, stay: true}); G.box = null; render();
}
// 052: any Pokémon can hold any item, and can have used a move that isn't in the set I know: that one is logged as not modeled
const ALL_ITEMS = Object.entries(D.catalog.items).map(([id, x]) => ({id, name: x.name})), PLAYS_ITEM = new Set([...D.catalog.can.items, ...D.catalog.species.flatMap(s => Object.keys(s.stones))]);
const AIMS = {normal: 'one', any: 'one', adjacentFoe: 'one', allAdjacentFoes: 'foes', allAdjacent: 'all'};
const offSet = (species, seen) => ((speciesIn(D.catalog.species, species) || {}).learn || []).filter(id => !seen.has(id)).map(id => {
  const m = D.catalog.moves[id], aim = AIMS[m.target];
  return {id, name: m.move, rare: true, unmodeled: true, single: aim === 'one', spread: ['foes', 'all'].includes(aim) ? aim : null, type: m.type, cat: m.cat, bp: m.bp, protect: false};
});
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
    const has = Closed.on() && movesOf(a) ? sheetOf(movesOf(a)) : null;
    const more = has ? has.moves.filter(m => !seen.has(m.id)).map(m => ({id: m.id, name: m.name, closed: has.slug, rare: !m.seen && !(m.p >= Closed.LIKELY), single: m.aim === 'one', spread: ['foes', 'all'].includes(m.aim) ? m.aim : null,
      type: m.type, cat: m.cat, bp: m.bp, protect: PROTECTS.test(m.id), ...(m.engine ? {} : {unmodeled: true})})) : offSet(b.became || a.species, seen);
    const comers = menuOf(o).filter(x => x.view.switch && x.view.switch !== '?').map(x => ({name: x.view.switch, species: x.view.to || x.reveal || ''}));
    return {side: a.side, slot: a.slot, name: a.name, species: a.species, hp: c ? c.hp : b.hp, max: c ? c.max : b.max, moves, more, comers, protected: !!(c && c.protected),
      items: sh ? sh.items.filter(x => x.id) : ALL_ITEMS.filter(x => x.name === b.item), abilities: sh ? sh.abilities.filter(x => x.id) : [],
      ...megaOf(o, sh), foxOk: foxIn(a.side)};
  });
  // 044: knocked out before I said what it did: it may have moved first, so its line can still be typed
  const missed = missedNow();
  const at = a => [a.side, a.slot], left = step.ask === 'who' ? step.guess.map(at) : [];
  const spare = lineup.filter(a => (idle(a) || (monAt(before, at(a)) || {hp: 1}).hp > 0) && !left.some(o => same(a, o)));      // 054: not waited for, but a line can name them
  const down = [0, 1].flatMap(side => board[side].filter(m => m.hp <= 0).map(m => ({side, name: m.name})));
  return {mons, allItems: ALL_ITEMS, down, late: canPlace() && movedYet(), missed, left, idle: spare.filter(idle).map(at), acted: spare.filter(a => !idle(a)).map(at), end: step.ask === 'card' && !step.o, habits: h.words, users: h.users};
}
// what Enter would take the word being typed as: shown muted and in italics, in the box and as its chip on the line, until
// it is taken (the owner, 2026-12-30). Nothing when Enter would not take it, as with a name both sides have
const chosen = ev => (G.box.cur != null ? ev.offers[G.box.cur] : ev.word && ev.offers[0]) || null;      // the tile outlined: ↑ and ↓ move it (044)
const suggested = ev => (G.box.cur == null && ev.sideless ? null : chosen(ev));
const isPick = (o, t) => o.what === 'target' && o.m.side === t.side && o.m.slot === t.slot;
function suggestHtml(o, ev) {
  const mon = (m, side, name) => `<span class="mchip ent side${side} sugg">${m.species ? sprite(m.species) : ''}${sideSpan(side, name)}</span>`;
  if (['who', 'target', 'own'].includes(o.what)) return mon(o.m, o.m.side, ev.tag(o.m));
  if (o.what === 'comer') return mon(o.c, ev.who.side, o.name);
  if (o.what === 'move') return (ev.who ? '' : mon(o.m, o.m.side, ev.tag(o.m))) + moveChip({move: o.mv.name, type: o.mv.type, cat: o.mv.cat, bp: o.mv.bp}, 'act sugg');
  if (o.what === 'item') return `<span class="itm sugg">${Closed.itemIcon(o.x.id, o.x.name)}${esc(o.x.name)}</span>`;
  return o.what === 'ability' ? Closed.abilityTag(o.x.name, 'sugg') : `<span class="act sugg">${esc(o.label || o.name)}</span>`;
}
function suggestRest(ev) {                        // after the caret: the letters still to come, or the name it stands for
  const o = suggested(ev);
  if (!o || G.box.cur != null) return '';
  const name = o.name.toLowerCase(), rest = name.startsWith(ev.word) ? name.slice(ev.word.length) : ` → ${o.name}`;
  return rest ? `<em class="gh">${esc(rest)}</em>` : '';
}
const fieldText = f => (f.kind === 'side' ? `${f.side ? 'Opp' : 'My'} ${D.arenas.side[f.name]}` : f.kind === 'terrain' ? D.arenas.terrain[f.name] : f.kind === 'weather' ? D.arenas.weather[f.name] : f.name) + (f.on ? '' : ' over');
// an effect typed in full ("failed", "par", "rain") is on the line at once, not only after the space that ends it (052)
const WHOLE = new Set(['extra', 'field']);
function asTyped(ev, data) {
  const w = (ev.word || '').toLowerCase();
  if (w.length < 2 || choosing() || G.box.cur != null) return ev;
  const whole = readLine(fullText() + ' ', data), p = whole.parts[whole.parts.length - 1];
  return !whole.refused && p && p.word.toLowerCase().endsWith(w) && (WHOLE.has(p.what) || whole.protect === 'failed' && !ev.protect) ? Object.assign(whole, {mons0: ev.mons0, mons: ev.mons}) : ev;
}
function lineHtml(ev, step) {                     // the line above the box: what it reads as so far, then a gold blank
  const arrow = '<span class="arr">→</span>', res = t => `<span class="res">${esc(t)}</span>`;
  let out = '';                                   // the end of the turn has its band above
  if (ev.who) out += (ev.choose ? `<span class="mchip ent side0">${sprite(ev.who.species)}${sideSpan(0, ev.tag(ev.who))}</span>` : `<span class="mchip ent side${ev.who.side}">${sprite(ev.who.species)}${sideSpan(ev.who.side, ev.tag(ev.who))}</span>`) + (ev.guess ? '<span class="res dim">guess · ⌥⏎ the other</span>' : '');
  if (ev.mega) out += `<span class="act mega">${ICON.mega} Mega</span>`;
  if (ev.kind === 'switch') out += `<span class="act">${ICON.switch} switch</span>` + (ev.comer ? `<span class="ent side${ev.who.side}">${sprite(((last().board[ev.who.side] || []).find(m => m.name === ev.comer.name) || {}).species || '')}${esc(ev.comer.name)}</span>` : '');
  if (ev.kind === 'illusion') out += '<span class="act">was Zoroark</span>';
  if (ev.kind === 'mega') out += '<span class="act mega">Mega Evolves</span>';
  if (ev.kind === 'flinched') out += '<span class="fxt st-flinch">flinched</span>';
  if (ev.kind === 'stuck') out += '<span class="fxt st-miss">couldn\'t move</span>';
  if (ev.kind === 'note') out += (ev.saw ? `<span class="res">${esc(ev.saw)}</span>` : '') + '<span class="fxt st-miss">no action in the engine</span>';
  if (ev.move) out += moveChip({move: ev.move.name, type: ev.move.type, cat: ev.move.cat, bp: ev.move.bp}, 'act');
  if (ev.move && ev.move.unmodeled) out += '<span class="fxt st-miss" title="The engine plays it as doing nothing: what you type after it is what happened">not modeled</span>';
  if (ev.protect) out += `<span class="fxt ${ev.protect === 'failed' ? 'st-miss' : ''}">${ev.protect}</span>`;
  const tag = x => `<span class="fxt ${x.status ? `st-${x.status}` : x.stat ? 'st-stat' : `st-${x.what}`}">${esc(x.status || (x.stat ? x.what : x.what))}</span>`;
  if (ev.stubs && ev.stubs.length) {               // a slot for each target, filled one at a time
    out += arrow + ev.stubs.map((t, i) => `<span class="stub ent side${t.side} ${i === ev.stubAt ? 'now' : ''} ${suggested(ev) && isPick(suggested(ev), t) ? 'sugg' : ''} ${t.hp || t.extras.length ? 'filled' : ''}">${sprite(t.species)}<span class="nm">${esc(ev.tag(t))}</span>${
      t.hp ? `<b class="hpv">${esc(hpText(t.hp))}</b>` : i === ev.stubAt ? '<b class="hpv ask">−?</b>' : ''}${t.extras.map(tag).join('')}</span>`).join('');
    if (ev.want === 'whom?') out += ev.loose.map(l => (l.tok ? `<b class="hpv">${esc(hpText(hpOf(l.tok, ev.who.side === 1)) || l.tok)}</b>` : tag(l.x))).join('');
  } else {
    const each = ev.targets.map(t => res(`${ev.tag(t)}${t.hp ? ' ' + hpText(t.hp) : ''}${(t.extras || []).map(x => ' · ' + x.what).join('')}`));
    const loose = ev.loose.map(l => res(l.tok || (l.x && l.x.what)));
    if (each.length || loose.length) out += arrow + each.join('') + loose.join('');
  }
  if (ev.own) out += `<span class="stub ent side${ev.own.side} ${ev.own.hp || ev.own.extras.length ? 'filled' : 'now'}">${sprite(ev.own.species)}<span class="nm">${esc(ev.tag(ev.own))}</span>${ev.own.hp ? `<b class="hpv">${esc(hpText(ev.own.hp))}</b>` : ev.own.extras.length ? '' : '<b class="hpv ask">?</b>'}${ev.own.extras.map(tag).join('')}</span>`;
  if (ev.choose && ev.kind !== 'switch' && ev.comer) out += `${arrow}<span class="ent side0">${sprite(ev.comer.species)}${esc(ev.comer.name)}</span>`;
  const whoseGear = x => { if (ev.who && ev.who.side === x.side && ev.who.slot === x.slot) return ''; const m = (ev.mons0 || []).find(m => m.side === x.side && m.slot === x.slot); return m ? `${sprite(m.species)}` : ''; };
  out += ev.reveals.map(x => whoseGear(x) + (x.kind === 'ability' ? Closed.abilityTag(x.name) : `<span class="itm">${x.id ? Closed.itemIcon(x.id, x.name) : ''}${esc(x.name)}${x.gone ? ' gone' : x.set ? ' now' : ''}</span>`)).join('');
  out += (ev.field || []).map(f => res(fieldText(f))).join('');
  const pick = suggested(ev);
  if (pick) out += (ev.stubs || []).some(t => isPick(pick, t)) ? '' : suggestHtml(pick, ev);
  else if (ev.sideless) out += blank('my or opp?');
  else if (ev.want && (!(ev.stubs && ev.stubs.length) || ev.want === 'whom?')) out += blank(ev.want);
  return out;
}
// the open question, what can be said to it and the lines logged so far: a watched game's record, or my choices (041)
const entryStep = () => (choosing() ? chooseStep() : recStep());
const entryData = step => (choosing() ? chooseData() : turnData(step));
const entryLines = () => (choosing() ? G.said : G.rec.lines) || [];
function offerSub(o, ev) {                        // a move I can choose: how hard it hits each of theirs, and its PP
  if (!ev.choose || o.what !== 'move') return o.sub ? `<span class="sub2">${esc(o.sub)}</span>` : '';
  const m = o.m || ev.who;
  return `<span class="sub2 ${o.m ? '' : 'mvinfo'}">${o.m ? esc(ev.tag(m)) : `<span class="effs">${effChip(m.pick, o.mv.id)}</span><span>PP ${esc(ppOf(menu(m.pick)[0].view.user, o.mv.id))}</span>`}</span>`;
}
const SHOW = 12;                                 // choices shown at once, two by two
// a watched game's entry (the owner, 2026-12-30): a row for each Pokémon, with its items and ability beside it. Moves are one
// line under the box, four at most, once a Pokémon is named or something is typed; anything else can still be typed
const MOVES = 4;
function offerRows(ev, step) {
  const at = o => `data-act="entrypick" data-i="${ev.offers.indexOf(o)}"`, top = ev.word && ev.offers[0], same = (a, b) => a.side === b.side && a.slot === b.slot;
  const cur = o => (o === chosen(ev) ? 'cursor' : '');
  const pickOf = m => {
    if (top && ['item', 'ability'].includes(top.what) && same(top.m || ev.who, m)) return {...top.x, kind: top.what};
    const said = ev.reveals.filter(x => same(x, m)).pop();
    return said && said.id ? {...said, kind: said.kind} : null;
  };
  const gear = (m, side, pick) => {
    if (side && Closed.on()) return Closed.gearOf(m.species, pick);
    const b = last().board[side].find(x => x.species === m.species) || {};
    const now_ = (pick && pick.kind === 'item' && !pick.gone && pick) || (b.item && {name: b.item, id: (ALL_ITEMS.find(x => x.name === b.item) || {}).id});
    return now_ ? `<span class="${pick && pick.kind === 'item' ? 'hit' : ''}">${now_.id ? Closed.itemIcon(now_.id, now_.name) : ''}${esc(now_.name)}</span>` : '';
  };
  const row = (m, side, name, o, cls = '') => `<div class="monrow ${cls}">${o ? `<button class="opt k-mon side${side} ${cur(o)}" ${at(o)}>` : `<span class="opt k-mon side${side}">`}${sprite(m.species)}<b>${esc(name)}</b>${o ? '</button>' : '</span>'}<div class="gear">${gear(m, side, m.side == null ? null : pickOf(m))}</div></div>`;
  const mons = ev.offers.filter(o => ['who', 'target'].includes(o.what)), offered = m => mons.find(o => same(o.m, m));
  let rows, head = 'Who moved';
  if (ev.offers.some(o => o.what === 'comer')) { head = 'Who came in'; rows = ev.offers.filter(o => o.what === 'comer').map(o => row(o.c, ev.who.side, o.name, o)); }
  else if (step.ask === 'card' || !ev.who || ev.want === 'whom?') {
    const users = ev.offers.filter(o => o.what === 'move' && o.m && !offered(o.m)).map(o => o.m).filter((m, i, all) => all.indexOf(m) === i);      // a move typed first: who has it
    if (step.ask === 'card') head = mons.length ? 'If an HP was different' : ''; else if (ev.who) head = 'At whom';
    rows = [...mons.map(o => row(o.m, o.m.side, ev.tag(o.m), o)), ...users.map(m => row(m, m.side, ev.tag(m), null))];
  } else {                                        // the one the line is about first, the others dim
    const named = ev.stubs && (ev.stubs[ev.stubAt] || ev.stubs.filter(t => t.named).pop()), on = (top && top.m) || ev.own || named || ev.who;
    const all = ev.mons.filter(m => m.hp !== 0);
    head = 'On the field';
    rows = [...all.filter(m => same(m, on)), ...all.filter(m => !same(m, on))].map(m => row(m, m.side, ev.tag(m), offered(m), same(m, on) ? 'on' : 'dim'));
  }
  let moves = ev.offers.filter(o => o.what === 'move' && (ev.who || ev.word));
  const sh = !ev.word && ev.who && ev.who.side && Closed.on() && sheetOf(ev.who.species);
  if (sh) { const rank = o => { const i = sh.moves.findIndex(x => x.id === o.mv.id); return i < 0 ? 999 : i; }; moves.sort((a, b) => rank(a) - rank(b)); }      // theirs: seen, then the likeliest
  const words = ev.offers.filter(o => ['extra', 'switch', 'mega', 'flinch', 'stuck'].includes(o.what));
  const under = (moves.length ? `<p class="mvl">${moves.slice(0, MOVES).map(o => `<button class="${cur(o)}" ${at(o)} style="--ty:${typeColor(o.mv.type)}">${esc(o.name)}${ev.who ? '' : ` <small>${esc(ev.tag(o.m))}</small>`}</button>`).join('')}</p>` : '')
    + (words.length && (ev.who || ev.word) ? `<p class="orl">or type ${words.map(o => `<button class="${cur(o)}" ${at(o)}>${esc(o.name)}</button>`).join('')}</p>` : '');
  return {head, rows: rows.join(''), under};
}
function entryPanel(step) {
  const mine = choosing(), r = mine ? {} : G.rec, n = now(), line = step.line || `${n.turn}|${r.done}|${r.ended}|${r.coming}`, turnNo = n.turn ?? last().turn + (['choose', 'replace'].includes(n.kind) ? 1 : 0);
  // the last one left goes in the box, but not on a guess: a line just logged may have knocked it out, so wait for the engine
  const auto = step.start ?? (step.only && !G.expStale ? `${step.left[0].name.toLowerCase()} ` : '');
  if (!G.box || G.box.line !== line) G.box = {text: G.box && G.box.next ? G.box.next : auto, only: (G.box && G.box.next) || auto || null, auto, line, msg: G.box && G.box.keep || ''};
  else if (!G.expStale && G.box.auto !== auto) {                  // its answer is in: a box I haven't touched says what it now should
    if (G.box.text === G.box.auto && !openChips(G.box).length && !(G.box.locked || []).length) Object.assign(G.box, {text: auto, only: auto || null});
    G.box.auto = auto;
  }
  const data = entryData(step), ev = G.box.ev = readLine(fullText(), data);
  if (ev.word && ev.offers.length) {               // the first choice is the one Enter takes: of two with one name, the one it would read
    const as = readLine(fullText() + ' ', data), top = ev.offers[0], m = top.what === 'target' ? as.targets[as.targets.length - 1] : ev.who ? null : as.who;
    ev.sideless = /which side/.test(as.refused || '');
    const k = m ? ev.offers.findIndex(o => o.what === top.what && o.name === top.name && o.m && o.m.side === m.side && o.m.slot === m.slot) : 0;
    if (k > 0) ev.offers = [ev.offers[k], ...ev.offers.filter((_, i) => i !== k)];
  }
  const kept = G.box.flash && !G.still ? 'kept' : ''; G.box.flash = false;      // a part just staged: its chip lights up once
  ev.mons0 = data.mons;
  ev.mons = (step.ask === 'card' && !step.o) || mine ? [] : entryData(step).mons;
  const by = mine ? null : offerRows(ev, step), list = mine && !ev.who && !ev.word ? ev.offers.filter(o => o.what !== 'move') : ev.offers;      // my moves come once one of mine is named, or typed
  const tiles = by ? by.rows : list.slice(0, SHOW).map((o, i) => `<button class="opt ${o.what === 'move' ? 'k-move' : ['who', 'target', 'comer'].includes(o.what) ? 'k-mon' : 'k-word'} ${o.m ? `side${o.m.side}` : o.what === 'comer' ? `side${ev.who.side}` : ''} ${o === chosen(ev) ? 'cursor' : ''}"${o.mv && o.mv.type ? ` style="--ty:${typeColor(o.mv.type)}"` : ''} data-act="entrypick" data-i="${ev.offers.indexOf(o)}">${
    o.what === 'move' ? `${o.mv && o.mv.type ? `<span class="tico" style="--ty:${typeColor(o.mv.type)}">${tyIcon(o.mv.type)}</span>` : ''}<span class="mvn">${esc(o.name)}</span>`
      : `${o.m ? sprite(o.m.species) : o.c && o.c.species ? sprite(o.c.species) : ''}<b>${esc(o.label || o.name)}</b>`}${offerSub(o, ev)}</button>`).join('')
    + (mine && ev.who && ev.want === 'does what?' ? (ev.who.cant || []).map(c => `<button class="opt no" disabled title="${esc(c.why)}"><span class="mvn">${esc(c.name)}</span><span class="sub2">${esc(c.why)}</span></button>`).join('') : '')
    + (mine && (step.ask === 'lock' || !lineReady(ev)) ? `<button class="opt logit" data-act="entryenter"><span class="lb">${step.ask === 'lock' ? 'Lock in' : step.ask === 'send' ? 'send in' : 'keep it'}</span><span class="sub2">↵</span></button>` : '');
  const more = mine && list.length > SHOW ? `<p class="moretiles">+${list.length - SHOW} more · type on to narrow</p>` : '';
  const skipped = ev.skipped.map(x => `<span class="nomatchmsg">skipped “${esc(x.word)}” · ${esc(x.why)}</span>`).join('');
  const warn = !mine && r.warn && !fullText() ? `<span class="nomatchmsg" data-rate="skipped warning">⚠ ${esc(r.warn)}</span>` : '';
  const msg = G.box.msg ? `<span class="nomatchmsg">${esc(G.box.msg)}</span>` : '';
  // the end of the turn: nothing is left to enter. Enter logs it as shown; an HP is typed only if one was different
  const quiet = step.ask === 'card' && !((step.card || {}).lines || []).length;
  const ph = step.ask === 'lock' ? 'Enter locks both in · Back opens the last line again' : step.ask === 'send' ? 'who comes in: a name, or part of' : mine ? 'who, its move, and at whom · or “switch” and who comes in · Enter keeps it' : step.ask === 'card' ? (quiet ? 'nothing happened at the end of the turn · Enter logs it' : 'Enter logs it as shown · a name and its HP only if one was different') : 'the whole line: who, the move, then each target and what it took · Enter logs it';
  const logged = r.logged ? `<p class="tag logged">Logged ${esc(r.logged)}</p>` : '';
  // the keystroke tracker: this line so far, and the turn's logged lines
  const b = G.box, lines = entryLines(), sum = k => lines.reduce((n, l) => n + (l[k] || 0), 0);
  const per = lines.length ? Math.round(sum('keys') / lines.length) : 0;
  // the counts are kept in the key log and each entry note; on screen only while entry notes are on
  const tracker = !G.notesOn ? '' : `<p class="keytrack" data-rate="keystroke tracker">⌨ this line <b>${b.keys || 0}</b> keys${b.tabs ? ` · ${b.tabs} Tab` : ''}${b.dels ? ` · ${b.dels} ⌫` : ''}${b.clicks ? ` · ${b.clicks} click${b.clicks > 1 ? 's' : ''}` : ''}${
    lines.length ? ` · this turn <b>${sum('keys')}</b> keys over ${lines.length} line${lines.length > 1 ? 's' : ''} (${per} a line)` : ''}</p>`;
  // feedback mode: say what the turn entry should have done with this line (or the last one logged)
  // entry notes, apart from the page's 👍👎: what the reader should do with this line, or the last one logged
  const fb = `<div class="entrynotes"><button class="btn ghost sm ${G.notesOn ? 'on' : ''}" data-act="notestoggle">✎ Entry notes${G.notesOn ? ': on' : ''}</button>${
    G.notesOn ? `<div class="notebox"><input id="entrynote" placeholder="What should ${fullText().trim() ? 'this line' : 'the last line'} do? e.g. “ki should read as Kingambit”" value="${esc(G.noteDraft || '')}"><button class="btn sm" data-act="entrynote">Save · ⌘↵</button></div>${
      G.noteMsg ? `<p class="tag">${esc(G.noteMsg)}</p>` : ''}` : ''}</div>`;
  const head = step.ask === 'lock' ? 'Both are in:' : step.ask === 'send' ? `Who comes in for ${esc(ev.who.name)}?` : mine ? { 'who?': 'Who, or a move:', 'does what?': `${esc((ev.who || {}).name)} can:`, 'whom?': 'At whom? Or click one on the field:' }[ev.want] || esc(ev.want || 'Enter keeps it') : step.ask === 'card' ? (quiet ? 'Nothing left to enter' : 'Nothing left to enter · if an HP was different:') : esc(by.head);
  const endLines = step.ask === 'card' ? ((step.card || {}).lines || []) : [];
  const band = step.ask !== 'card' ? '' : `<div class="endband" data-rate="end of turn band"><b>End of turn ${n.turn}</b><span class="endwhat">${
    endLines.length ? endLines.map(t => `<span>${esc(endText(t))}</span>`).join('') : '<span class="dim">nothing happens</span>'}</span><span class="endkey">Enter logs it</span></div>`;
  return `${band}<div class="sentence ${kept}" data-rate="logger line"><span class="tn">Turn ${turnNo}</span>${step.ask === 'lock' ? menu().map((_, s) => choiceLine(s, G.picks[s]).replace('class="step mychoice"', 'class="mychoice"')).join('') : lineHtml(asTyped(ev, data), step)}</div>
    <div class="rbody"><div class="promptcol entry" data-rate="prompt"><div class="typebar"><div class="prompt"><span class="gt">&gt;</span><span class="typed">${openChips(G.box).map(l => l.how === 'space' ? `<span class="lk sp">${esc(l.typed)}</span>` : `<span class="lk" title="typed “${esc(l.typed)}”">${esc(l.meant)}</span>`).join('')}${esc(G.box.text)}<i></i>${suggestRest(ev)}</span>${
      G.box.text || openChips(G.box).length ? '' : `<span class="ph">${esc(fullText() ? nextPart(ev) : ph)}</span>`}</div><div class="reads">${skipped}${msg}${warn}</div></div>${by ? by.under : ''}${tracker}${G.applying ? '<p class="tag">Logging…</p>' : logged}${fb}</div>
    <div class="optcol" data-what="entry" data-rate="logger tiles"><p class="opthead">${head}</p><div class="cmd ${by ? 'mrows' : ''}">${tiles}</div>${more}</div></div>${G.applying ? '' : lineBack(r)}`;
}
// one step back from the typed line, by its button alone (054): the last line, else what came before the turn (043)
const lastLabel = r => { const l = (r.lines || []).slice(-1)[0]; return l ? l.label || (l.text ? `“${l.text}”` : 'the end of turn') : 'the last line'; };
function lineBack(r) {
  const part = G.entryOn && !G.box.text && !openChips(G.box).length && (G.box.locked || []).slice(-1)[0];
  if (choosing()) { const l = (G.said || []).slice(-1)[0]; return stepsBar((part || l) && {act: 'lineback', label: `“${part ? part.typed || part.meant : l.text}”`}); }
  const label = part ? `“${part.typed || part.meant}”` : (r.lines || []).length ? lastLabel(r) : backLabel();
  return stepsBar(label && {act: 'lineback', label}) + (G.error ? `<p class="err">${esc(G.error)}</p>` : '');
}
// an entry note: the line it's about, what the reader made of it word by word, the keys it took, and what I want
async function saveEntryNote() {
  const el = $('#entrynote'), want = el && el.value.trim();
  if (!want) { G.noteMsg = 'Say what it should do first'; render(); return; }
  const b = G.box, last = entryLines().slice(-1)[0], typed = fullText().trim() || (last ? last.text : '');
  const typing = !!fullText().trim(), from = typing ? b : last || {};
  const ev = typing ? readLine(typed + ' ', entryData(entryStep())) : null;      // the last line: as it was read when logged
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
// Space keeps a word open, in the box as typed. ⌫ takes back the last term, whichever way it went in (052).
const fullText = (b = G.box) => {                 // locked words are whole words: a space after them
  const head = (b.locked || []).map(l => l.how === 'space' ? l.text || l.typed : l.meant.toLowerCase()).join(' ');
  return (head ? `${head} ${b.text}` : b.text).replace(/ {2,}/g, ' ');
};
// Enter on a line that isn't whole yet stages what I typed: it shows on the line above, the box empties for the next
// part, in any order ("bl fl", "-10", then "char"), and the line logs once nothing is left to say. False: nothing to stage.
const openChips = b => (b.locked || []).filter(l => !l.staged);
function stage(ev, alt) {
  const b = G.box, typed = b.text.trim();
  if (ev.refused || !ev.who || (!typed && !openChips(b).length) || (b.only != null && b.text === b.only)) return false;
  const no = unread(ev, typed)[0];
  if (no) { b.msg = `✕ “${no.word}” · ${no.why}`; logLine('refused', fullText().trim(), fullText().trim(), b.msg); render(); return true; }
  if (ev.move && ev.move.single && ev.loose.filter(l => l.tok).length > 1) { b.msg = `✕ one number: ${ev.move.name} hits one target`; render(); return true; }
  b.locked ||= [];
  if (typed) b.locked.push({typed, text: staged(ev, typed, alt ? ev.alt : null), how: 'space', ...(b.redo ? {was: b.redo.meant} : {})});
  for (const l of b.locked) l.staged = true;
  b.text = ''; b.msg = ''; b.redo = null; b.flash = true;
  logLine('part', fullText().trim(), typed, ev.want); render(); return true;
}
function unstage() {                              // the last part (or chip) opens again, as typed
  const b = G.box, l = (b.locked || []).pop();
  if (!l) return false;
  b.text = l.typed; if (l.how !== 'space') b.redo = {typed: l.typed, meant: l.meant};
  logLine('unlock', l.typed, l.typed, l.meant || ''); b.msg = ''; render(); return true;
}
// ⌫: the last term goes, a move or an item with all its words. From an empty box it is the last chip's, or the last of the part staged
function dropLast() {
  const b = G.box;
  if (!b.text.trim()) {
    const l = (b.locked || []).pop();
    b.text = '';
    if (!l) return false;
    if (l.how !== 'space') { Object.assign(b, {redo: {typed: l.typed, meant: l.meant}, msg: ''}); render(); return true; }
    b.text = l.typed;
  }
  b.text = dropTerm(readLine(fullText().trim() + ' ', entryData(entryStep())), b.text); b.msg = ''; render(); return true;
}
// with a part staged, what the empty box waits for
function nextPart(ev) {
  const names = ev.offers.filter(o => ['target', 'comer'].includes(o.what)).map(o => o.label || o.name).join(' or ');
  if (ev.want === 'whom?') return `at whom? ${names}${ev.choose || ev.loose.length || ev.move.cat === 'status' ? '' : ' · or what it took first: -10'}`;
  if (ev.stubs && ev.stubAt >= 0) return `${ev.tag(ev.stubs[ev.stubAt])} −? · a number, -0 if it took nothing, or m for a miss`;
  if (/did what|does what/.test(ev.want)) return `what ${ev.who.name} ${ev.choose ? 'does' : 'did'}`;
  return ev.want || 'Enter logs it';
}
function entryComplete(o, how = 'tab') {
  const b = G.box, t = b.text, cut = t.endsWith(' ') ? t : t.slice(0, t.lastIndexOf(' ') + 1), typed = t.slice(cut.length);
  b.locked ||= [];
  if (cut.trim()) b.locked.push({typed: cut.trim(), how: 'space'});
  b.locked.push({typed: typed || '', meant: o.say || o.name, how, what: o.what, ...(b.redo ? {was: b.redo.meant} : {})});
  b.redo = null; b.text = ''; b.msg = ''; b.cur = null; b.cut = null;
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
  if (!G.entryOn || G.applying || G.busy) return false;
  const b = G.box;
  if (choosing() && e.key === ' ' && !fullText()) return false;               // nothing typed: Space plays and pauses the field
  if (!['Shift', 'Alt', 'Control', 'Meta'].includes(e.key)) { b.born ||= Date.now(); b.keys = (b.keys || 0) + 1; if (e.key === 'Tab') b.tabs = (b.tabs || 0) + 1; if (e.key === 'Backspace') b.dels = (b.dels || 0) + 1; }
  const ctrl = e.ctrlKey && !e.metaKey && !e.altKey && e.key.toLowerCase();
  if (ctrl === 'u') {                               // ^U: the box; Esc right after brings it back
    if (fullText().trim()) b.cut = {text: b.text, locked: b.locked || []};
    Object.assign(b, {text: '', locked: [], redo: null, msg: '', cur: null}); render(); return true;
  }
  if (ctrl === 'w') {                               // ^W: the last word, or the last chip
    if (b.text.trim()) b.text = b.text.trimEnd().replace(/\S+$/, ''); else { b.text = ''; (b.locked || []).pop(); }
    Object.assign(b, {redo: null, msg: '', cur: null}); render(); return true;
  }
  const step = ctrl === 'n' || (!e.ctrlKey && !e.altKey && !e.shiftKey && e.key === 'ArrowDown') ? 1 : ctrl === 'p' || (!e.ctrlKey && !e.altKey && !e.shiftKey && e.key === 'ArrowUp') ? -1 : 0;
  if (step) {                                       // through the tiles; Enter or Tab then takes the outlined one
    const shown = [...document.querySelectorAll('#choose [data-act="entrypick"]')].map(x => +x.dataset.i), n = shown.length;
    const from = b.cur ?? (b.ev && b.ev.word ? 0 : -1), at = shown.includes(from) ? shown.indexOf(from) : step > 0 ? -1 : 0;
    if (n) { b.cur = shown[(at + step + n) % n]; render(); }
    return true;
  }
  if (e.metaKey || e.ctrlKey) return false;
  if (['Enter', 'Tab'].includes(e.key) && b.cur != null && b.ev.offers[b.cur]) { entryComplete(b.ev.offers[b.cur], 'arrow'); return true; }
  if (e.key === 'Escape' && b.cur != null) { b.cur = null; render(); return true; }
  if (e.key === 'Escape' && b.cut && !fullText().trim()) { Object.assign(b, b.cut, {cut: null}); render(); return true; }
  if (!['Shift', 'Alt', 'Control', 'Meta'].includes(e.key)) { b.cur = null; b.cut = null; }
  if (e.key === 'Enter') { entryEnter(e.altKey); return true; }
  if (e.key === 'Tab') { const o = b.ev && b.ev.word && b.ev.offers[0]; if (o) entryComplete(o); return true; }
  if (e.key === 'Backspace' && e.shiftKey && b.text) { b.text = b.text.slice(0, -1); b.msg = ''; render(); return true; }      // one letter
  if (e.key === 'Backspace' && dropLast()) return true;
  if (e.key === 'Escape' && !b.text && !openChips(b).length && unstage()) return true;       // a staged part: one step back is that part
  if (e.key === 'Escape' || e.key === 'Backspace') return true;       // never past the line being typed (054)
  if (e.key.length === 1 && !e.altKey) { if (e.key === ' ' && (!b.text || b.text.endsWith(' '))) return true; b.text += e.key.toLowerCase(); b.msg = ''; render(); return true; }
  return false;
}
async function entryBack() {                            // the Back button: the last line opens again, as it was typed
  if (G.entryOn && G.box && !G.box.text && !openChips(G.box).length && unstage()) return;
  if (choosing()) return chooseBack();
  const r = G.rec, last = (r.lines || []).pop();
  if (!last) { recUndo(); render(); return; }
  Object.assign(r, JSON.parse(last.snap)); G.undone = (G.undone || 0) + 1;
  r.logged = r.warn = ''; logLine('undone', last.text);
  G.box = {next: last.text};
  await unshow(last);                             // what the line said it showed goes too
  recChanged();
}
function entryEnter(alt) {
  if (choosing()) return chooseEnter();
  const b = G.box, step = recStep(), all = fullText().trim(), ev = readLine(all + ' ', turnData(step));      // the last word too
  if (!all && step.ask === 'who') { b.msg = '✕ type who moved, or a move'; render(); return; }
  if (alt && ev.alt) ev.who = ev.alt;
  const why = lineReady(ev) || (ev.kind === 'end' && ev.skipped.length && !ev.targets.length && !ev.field.length ? `“${ev.skipped.map(x => x.word).join(' ')}” says nothing about the end of the turn` : '');
  // 040: every target is said, and what it took: nothing is logged with one left open (the owner: "always be explicit")
  const open = !ev.refused && (why || ev.want === 'whom?' || (ev.stubs && ev.stubAt >= 0));
  if (open && stage(ev, alt && ev.alt)) return;
  if (why || open) { logLine('refused', all, all, why || ev.want); b.msg = `✕ ${why || (ev.want === 'whom?' ? `whom? ${ev.offers.filter(o => o.what === 'target').map(o => o.label || o.name).join(' or ')}` : `${ev.tag(ev.stubs[ev.stubAt])}: what did it take?`)}`; render(); return; }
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
const FIELDS = ['said', 'mega', 'order', 'hand', 'told', 'fixes', 'done', 'ended', 'switched', 'asked', 'stage', 'coming', 'sends', 'placed', 'kept', 'after', 'notes'];
const snapOf = r => JSON.stringify(Object.fromEntries(FIELDS.map(k => [k, r[k] ?? null])));
class Refused extends Error {}
class AskOwn extends Refused {}                  // who moved would be knocked out by its own move, and that rests on a guess (078)
const refuse = why => { throw new Refused(why); };
// 052: what a line says of an item beyond the sheet: one it holds now, one it lost, or, where the set is known, another one.
// It goes on the card, with what the field looks like after it
function gearAndField(ev, card) {
  const r = G.rec;
  for (const x of ev.reveals) {
    if (x.kind !== 'item') continue;
    const m = card.mons.find(y => y.side === x.side && y.out === x.slot && y.species === x.species) || card.mons.find(y => y.side === x.side && y.slot === x.slot), onSheet = Closed.on() && x.side === 1 && !x.set;
    if (!m || (onSheet && !x.gone)) continue;
    if (x.gone) { if (m.item) fix(r, card, m.ref, 'item', false); continue; }
    if (!PLAYS_ITEM.has(x.id)) refuse(`the engine can't play ${x.name} yet`);
    if (!x.set && m.was.item === x.id) continue;        // it showed as it was used up: “item …” says it still holds it
    if (m.item !== x.id) fix(r, card, m.ref, 'item', x.id);
  }
  for (const f of ev.field) {
    const said = ((r.fixes[card.key] ||= {}).field ||= {});
    if (f.kind === 'side') ((said.sides ||= [{}, {}])[f.side])[f.name] = f.on;
    else said[f.kind] = f.kind === 'room' ? f.on : f.on ? f.name : null;
  }
}
// what a line shows of theirs goes on its sheet, once, before the line finds its place; ev.showed: what Back puts back
async function sheetSays(ev) {
  if (ev.mega && ev.who.stones) {                    // its stone, and it evolves with it
    const stone = ev.stone || (ev.who.stones.length === 1 ? ev.who.stones[0] : null);
    if (!stone) refuse(`which Mega? say ${ev.who.stones.map(s => stoneName(s).replace('-', ' ')).join(' or ')}`);
    await closedSeen({species: ev.who.species, item: stone.id}); await recExpect();
  }
  for (const x of ev.reveals) if (Closed.on() && x.side === 1 && x.id && !x.set) {
    const sh = sheetOf(x.species), was = sh ? sh.seen[x.kind] : null;
    if (was === x.id) continue;
    await closedSeen({species: x.species, [x.kind]: x.id}); (ev.showed ||= []).push({species: x.species, kind: x.kind, id: x.id, was});
    await recExpect();
  }
}
async function unshow(ev) {                          // back to what was known before the line
  try { for (const x of ev.showed || []) await closedSeen(x.was ? {species: x.species, [x.kind]: x.was} : {species: x.species, [x.kind]: x.id, remove: true}); }
  catch (e) { G.error = e.message; }
}
async function applyLine(ev, text, step) {
  const r = G.rec, snap = snapOf(r);
  G.applying = true; G.lastEntry = null; render();
  try {
    if (ev.kind === 'illusion') {                       // it was Zoroark: its whole stay is logged again as Zoroark's
      const name = ev.who.name, out = await api('/api/play/illusion', {side: ev.who.side, slot: ev.who.slot, record: recBody()});
      apply(out); G.exp = null; syncLive();
      Object.assign(r, out.record, {lines: [], placed: null, logged: ''});           // the lines before it name the other one: Back goes past them, and none of them moves
      await recExpect();
      keptLine(ev, text);
      r.logged = `${name} was Zoroark`; G.applying = false; G.box = {next: ''};
      recChanged(); return;
    }
    if (!(r.lines || []).length && !r.done && !r.ended) Object.assign(r, {base: snap, placed: [], kept: '{}'});        // the turn's first line
    const line = {id: Math.max(0, ...(r.placed || []).map(x => x.id)) + 1, ev: slim(ev), fresh: true};
    await sheetSays(ev);
    const at = await lateSpot(ev, line, step);
    if (at == null && ev.showed && unnamed()) {       // 055: its Red Card sent out one that had moved: that line is played again, and asks who came in
      if (!canPlace()) refuse(`that sent ${whoLeft(unnamed()).name} out: go Back to its line, and say it there`);
      await relay([...r.placed, line]);
    } else if (at == null) {
      if (ev.fell) refuse(`${ev.fell} has fainted`);
      await playLine(ev, line);
    } else { line.late = true; await relay([...r.placed.slice(0, at), line, ...r.placed.slice(at)]); }
    Object.assign(ev, {autoFlinch: line.flinched});
    lineDone(ev, text, snap, line);
  } catch (e) { await unshow(ev); await stopLine(e, snap); }
}
async function stopLine(e, snap) {
  if (!(e instanceof Refused)) console.error(e);
  logLine('refused', fullText().trim(), fullText().trim(), e.message);
  Object.assign(G.rec, JSON.parse(snap)); G.applying = false; G.rec.stay = true; await recExpect();      // stay: the reason is read before anything answers itself
  if (G.entryOn && G.box) {
    G.box.msg = `✕ ${e.message}`;
    if (e instanceof AskOwn) Object.assign(G.box, {text: `${G.box.text.trimEnd()} ${e.say} `.trimStart(), only: null});      // its name is in the box: a number or ko is all that's left to type
  } else G.error = `✕ ${e.message}`;
  render();
}
// ---- 044: the lines in the order they happened ----
// r.placed holds them so ({id, ev, rank, late}); r.lines, as I typed them, is what Back goes back through. A line typed late
// goes to its place (order.js), and I can drag one within its rank. Either way the turn is played again from its start
// with the lines in the new order: "-30" is off what the target had by then.
const slim = ev => {                             // what playing a line needs, without the menu it was read with
  const who = ev.who && {side: ev.who.side, slot: ev.who.slot, name: ev.who.name, species: ev.who.species, stones: ev.who.stones, tag: ev.tag(ev.who)};
  return JSON.parse(JSON.stringify({who, kind: ev.kind, move: ev.move, mega: ev.mega, stone: ev.stone, comer: ev.comer, targets: ev.targets, own: ev.own, loose: ev.loose, reveals: ev.reveals, field: ev.field || [], protect: ev.protect, saw: ev.saw}));
};
const lineKey = x => (x.ev.who ? keyOf([x.ev.who.side, x.ev.who.slot]) : 'end');
// every line of the turn is one I can place again, and nothing was changed by hand since
const canPlace = () => { const r = G.rec; return !!(r && r.base && r.placed && r.coming == null && !r.after && JSON.stringify(r.fixes) === r.kept); };
const movedYet = () => (G.rec.placed || []).some(x => x.ev.move);
// a move's priority as its own turn came, or null when it wasn't the same as the moves began (Grassy Glide after Grassy Surge)
function rankOf(key, move) {
  const cards = G.exp.cards.filter(c => c.key !== 'end' && !G.rec.switched.includes(c.key)), done = G.rec.order.slice(0, G.rec.done).map(keyOf);
  const at = c => ((c || {priority: {}}).priority[key] || {})[move];
  const first = at(cards[0]), now = at(done.includes(key) ? cardOf(key) : cards.find(c => !done.includes(c.key)));
  return first == null || (now != null && now !== first) ? null : first;
}
// where a line I just typed goes, when that isn't after all the others: null if it is
async function lateSpot(ev, line, step) {
  const r = G.rec, key = ev.who && keyOf([ev.who.side, ev.who.slot]);
  if (ev.kind === 'end') { line.rank = END; return null; }
  if (ev.kind === 'switch' || ev.kind === 'mega') line.rank = ev.kind === 'switch' ? SWITCH : MEGA;
  if (!canPlace()) return ev.kind === 'switch' && r.done > r.switched.length ? refuse('a switch goes before anyone moves: go Back to it') : null;
  if (ev.move && movedYet()) {
    if (ev.move.closed && !ev.move.unmodeled) {                          // what theirs used goes on its sheet first: then the engine knows its priority
      if (!(await closedSeen({species: ev.move.closed, move: ev.move.id})).playable) refuse(`the engine can't play ${ev.move.name} yet`);
      ev.move.closed = line.ev.move.closed = false;
      await recExpect();
    }
    if (ev.mega) { r.mega[key] = true; await recExpect(); }         // Mega Sableye's Prankster
    line.rank = rankOf(key, ev.move.id);
  }
  const ranks = r.placed.map(x => x.rank ?? null);
  let at = placeAt(ranks, line.rank ?? null);
  const fell = o => r.placed.findIndex(x => x.ev.who && downed(cardOf(lineKey(x)), o));
  if (ev.late) {                                     // it moved before the line that knocked it out
    const by = fell([ev.who.side, ev.who.slot]);
    if (by >= 0 && ranks[by] != null && line.rank != null && ranks[by] > line.rank) refuse(`${ev.who.name} had fainted by then: that move goes after ${lineName(r.placed[by])}`);
    if (by >= 0) at = Math.min(at, by);
  }
  if (ev.fell) {                                     // and so was one of its targets still up?
    const by = Math.min(...ev.targets.map(t => fell([t.side, t.slot])).filter(i => i >= 0));
    if (!(at <= by)) refuse(`${ev.fell} has fainted`);
  }
  return at < r.placed.length ? at : null;
}
const lineName = x => (x.ev.kind === 'end' ? 'the end of turn' : `${x.ev.who.tag || x.ev.who.name}’s ${x.ev.move ? x.ev.move.name : x.ev.kind === 'mega' ? 'Mega Evolution' : x.ev.kind === 'switch' ? 'switch' : 'line'}`);
// The turn from its start, with these lines in this order. Who came in and whose ability was traced stay as I said.
async function relay(list) {
  const r = G.rec, told = Object.fromEntries(Object.entries(r.told).filter(([k]) => /^(switch|trace)\|/.test(k)));
  Object.assign(r, JSON.parse(r.base), {placed: [], kept: '{}'});
  Object.assign(r.told, told);
  await recExpect();
  await playRest(list);
}
async function playRest(list) {
  const r = G.rec;
  r.after = null;
  for (let i = 0; i < list.length; i++) {
    const x = list[i], before = stateAfter(r.done);
    if (x.ev.who && x.ev.move && downed(before, [x.ev.who.side, x.ev.who.slot])) refuse(`not in that order: ${x.ev.who.name} has fainted by then`);
    if (x.ev.who && x.ev.move && r.order.some(o => keyOf(o) === lineKey(x))) refuse(`not in that order: ${x.ev.who.name} flinched before ${lineName(x)}`);
    const gone = x.ev.targets.find(t => { const m = before ? monAt(before, [t.side, t.slot]) : actors().find(m => same(m, [t.side, t.slot])); return x.ev.move && !t.implicit && (!m || m.hp <= 0 || baseName(m.name) !== baseName(t.name)); });
    if (gone) refuse(`not in that order: ${gone.name} isn't there for ${lineName(x)}`);
    try { await playLine(x.ev, x, true); await recExpect(); } catch (e) { throw e instanceof AskOwn ? e : e instanceof Refused ? new Refused(`not in that order: ${lineName(x)}: ${e.message}`) : e; }
    if (r.coming != null) {
      const open = switches(cardOf(lineKey(x))).findIndex(d => r.told[d.key] == null);
      if (open < 0) { r.coming = null; r.done++; } else { r.coming = open; r.after = list.slice(i + 1); break; }        // asked first, then the rest
    }
  }
  if (r.after && !r.after.length) r.after = null;
}
async function afterComer() {                        // who came in is said: the lines that wait behind it go on
  const r = G.rec;
  if (!r.after) return;
  const list = r.after, last = r.lines[r.lines.length - 1];
  G.applying = true; G.lastEntry = null; render();
  try { await recExpect(); await playRest(list); G.applying = false; recChanged(); }
  catch (e) { r.lines.pop(); await stopLine(e, last.snap); }
}
async function moveLine(id, to) {                    // dropped, or ⌥↑ ⌥↓
  const r = G.rec, from = r.placed.findIndex(x => x.id === id), snap = snapOf(r);
  if (from < 0 || from === to || G.applying || G.busy) return;
  const name = lineName(r.placed[from]);
  G.applying = true; G.error = ''; G.held = id; if (G.box) G.box.msg = ''; render();
  try {
    await relay(moved(r.placed.map(x => (x.id === id ? {...x, late: false} : x)), from, to));
    r.lines.push({snap, text: '', label: `the move of ${name}`});
    r.logged = `the new order: ${name} is ${r.placed.findIndex(x => x.id === id) + 1} of ${r.placed.length}`;
    logLine('moved', name, name, `${from} to ${to}`);
    G.applying = false; recChanged();
  } catch (e) { await stopLine(e, snap); }
}
const spotsOf = i => spots(G.rec.placed.map(x => x.rank ?? null), i);
function nudge(step) {                               // the line I moved last, else the one I typed last
  const r = G.rec;
  if (!canPlace() || G.expStale || !r.placed.length) return;
  const typed = Math.max(...r.placed.filter(x => x.rank !== END).map(x => x.id)), id = r.placed.some(x => x.id === G.held) ? G.held : typed, i = r.placed.findIndex(x => x.id === id);
  if (i < 0) return;
  const [lo, hi] = spotsOf(i), to = i + step;
  if (to < lo || to > hi) { const why = `${lineName(r.placed[i])} is ${step < 0 ? 'first' : 'last'} among the lines it can change places with`; if (G.entryOn && G.box) G.box.msg = why; else G.error = why; render(); return; }
  return moveLine(id, to);
}
// One line, played: what it said goes to the engine, and its card is confirmed. again: the turn is being played in a new order
async function playLine(ev, line, again = false) {
  const r = G.rec;
  let card;
  const told = (d, v) => { r.told[d.key] = v; };
  const kept = () => {                               // in its place, and its fixes are the lines' own
    if (r.placed) { if (ev.move && line.rank == null) line.rank = rankOf(keyOf([ev.who.side, ev.who.slot]), ev.move.id); r.placed.push(line); r.kept = JSON.stringify(r.fixes); }
  };
  if (ev.kind === 'note') { (r.notes ||= []).push({side: ev.who.side, slot: ev.who.slot, name: ev.who.name, text: ev.saw}); return kept(); }      // 054: kept, never played
  if (ev.kind !== 'end') {
    const o = [ev.who.side, ev.who.slot], key = keyOf(o), name = ev.who.name;
    if (ev.kind === 'switch') {
      const opt = menuOf(o).find(x => x.view.switch === ev.comer.name);
      if (!opt) refuse(`${ev.comer.name} can't come in for ${name}`);
      r.stage = 'pre'; await say(o, opt); r.stage = 'moves'; await recExpect();
      r.done = Math.max(r.done, r.switched.length);
    } else if (ev.kind === 'mega') {                  // "bl me": it Mega Evolves now; its move is a line of its own later
      r.mega[key] = true; await recExpect();
    } else if (ev.kind === 'flinched') {             // the flinch is on its own line; the roll that caused it is told
      if (!(monAt(stateAfter(r.done), o) || {}).flinched) {
        const ref = refAt(ev.who), cause = doneCards().flatMap(c => c.draws).find(d => d.after === 'Flinched' && d.on === ref);
        if (!cause) refuse(`nothing this turn could have made ${name} flinch`);
        told(cause, true); await recExpect();
      }
      r.order.push(o); r.hand.push(key); await recExpect();
      r.done++;
    } else if (ev.kind === 'stuck') {
      r.order.push(o); r.hand.push(key); r.asked[key] = true; await recExpect();
      const able = (cardOf(key) || {draws: []}).draws.find(d => d.key.startsWith('able|'));
      if (!able) refuse(`nothing stops ${name} moving this turn`);
      told(able, false); await recExpect();
      r.done++;
    } else if (ev.move && ev.move.unmodeled) {         // 052: nothing happens in the engine but what the line says
      if (ev.mega) r.mega[key] = true;
      r.order.push(o); r.hand.push(key); r.asked[key] = true;
      if (ev.move.closed && ev.move.id && !again && !sheetOf(ev.move.closed).seen.moves.includes(ev.move.id)) {
        await closedSeen({species: ev.move.closed, move: ev.move.id}); (ev.showed ||= []).push({species: ev.move.closed, kind: 'move', id: ev.move.id});
      }
      (r.fixes[key] ||= {}).move = {id: ev.move.id, ...(ev.protect === 'failed' ? {failed: true} : {})};
      await recExpect();
      card = cardOf(key);
      if (!card) refuse(`${name} didn't get to move`);
    } else if (ev.move) {
      if (ev.mega) r.mega[key] = true;
      r.order.push(o); r.hand.push(key); r.asked[key] = true;
      if (ev.move.closed && !again) {
        const out = await closedSeen({species: ev.move.closed, move: ev.move.id});
        if (!out.playable) refuse(`the engine can't play ${ev.move.name} yet`);
        await recExpect();
      }
      const opts = usable(o).filter(([x]) => x.choice.move === ev.move.id).map(([x]) => x);
      if (!opts.length) refuse(`${ev.move.name} isn't open to ${name} now`);
      let pick = opts[0];
      if (new Set(opts.map(x => `${x.view.target_side}|${x.view.target}`)).size > 1) {
        const named = ev.targets.find(t => opts.some(x => x.view.target_side === t.side && x.view.target === t.name));
        if (!named && ev.protect !== 'failed') refuse(`whom? ${opts.map(x => x.view.target).filter(Boolean).join(' or ')}`);
        if (named) pick = opts.find(x => x.view.target_side === named.side && x.view.target === named.name);
      }
      await say(o, pick); await recExpect();
      card = cardOf(key);
      if (!card) refuse(`${name} didn't get to move`);
      const able = card.draws.find(d => d.key.startsWith('able|'));
      if (able) told(able, true);                             // a move said: it moved
      const pd = card.draws.find(d => d.key.startsWith('protect'));
      const worked = card.draws.find(d => d.key.startsWith('works|'));
      if (worked) told(worked, ev.protect !== 'failed');      // Sucker Punch, Upper Hand: it worked unless I say it failed
      else if (ev.protect === 'failed' && !pd) {          // the engine has it work: I say it didn't (052)
        (r.fixes[key] ||= {}).move = {id: ev.move.id, failed: true}; await recExpect(); card = cardOf(key);
      }
      if (pd) { if (!ev.protect) refuse(`${name} used ${ev.move.name} again: say worked or failed`); told(pd, ev.protect === 'worked'); }
    }
    if (!ev.move) {
      if (ev.kind === 'reveal' && (ev.field.length || ev.reveals.some(x => x.kind === 'item' && (x.gone || x.set || !(Closed.on() && x.side === 1))))) {
        const last_ = r.done && cardOf(keyOf(r.order[r.done - 1]));      // it goes on what was logged last
        if (!last_) refuse(`say the ${ev.field.length ? 'field' : 'item'} with a move, or after one is logged`);
        gearAndField(ev, last_); await recExpect();
      }
      return kept();
    }
  } else card = cardOf('end');
  // who each said thing is about: named targets, then the rest in screen order (their row first, left to right)
  const nothing = ev.move && voidOf(keyOf([ev.who.side, ev.who.slot]));
  const standing = nothing && card.mons.filter(m => m.was.hp > 0 && !(m.side === ev.who.side && m.slot === ev.who.slot) && (ev.move.spread === 'all' || m.side !== ev.who.side)).sort((a, b) => b.side - a.side || a.slot - b.slot);
  const order = nothing ? standing : hitOrder({o: ev.kind === 'end' ? null : [ev.who.side, ev.who.slot], card});
  const named = ev.targets.filter(t => !t.implicit).map(t => [t, card.mons.find(m => m.side === t.side && m.out === t.slot && baseName(m.name) === baseName(t.name)) || card.mons.find(m => m.side === t.side && m.slot === t.slot)]);      // one taken as the only foe isn't named
  for (const [t, m] of named) if (!m || (again && baseName(m.name) !== baseName(t.name))) refuse(`${t.name} isn't there to hit`);
  const free = order.filter(m => !named.some(([, x]) => x === m) && !m.protected);      // a protected one took nothing: no number goes to it
  const loose = [];
  for (const l of ev.loose) {                         // "-10 -30 crit": a crit or a status goes with the number before it
    const onLast = l.x && (['crit', 'flinch', 'confused', 'snapped'].includes(l.x.what) || l.x.status || l.x.stat) && loose.length;
    const m = onLast ? loose[loose.length - 1].m : free.shift();
    if (!m) refuse(`more numbers than targets: “${l.tok || l.x.what}”`);
    loose.push({...l, m});
  }
  const said = [...named.map(([t, m]) => ({m, hp: t.hp, extras: t.extras || []})), ...loose.map(l => ({m: l.m, tok: l.tok, extras: l.x ? [l.x] : []}))];
  if (ev.own) { const m = card.mons.find(x => x.side === ev.own.side && x.slot === ev.own.slot); if (m) said.push({m, hp: ev.own.hp, extras: ev.own.extras}); }
  // the outcomes first: they change what the engine plays
  for (const s of said) for (const x of s.extras) {
    const ref = s.m.ref;
    if (x.what === 'hit') { const d = hitDraw(card, ref); if (d) told(d, true); }
    else if (x.what === 'miss') { const d = hitDraw(card, ref); if (d) told(d, false); else if (!nothing) refuse(`${ev.move ? ev.move.name : 'it'} can't miss ${s.m.name}`); }
    else if (x.what === 'crit') { const d = critDraw(card, ref); if (d) told(d, true); else if (!nothing) refuse(`no crit to roll on ${s.m.name}`); }
    else if (x.what === 'flinch') { const d = card.draws.find(d => d.after === 'Flinched' && d.on === `p${s.m.side + 1}:${s.m.species}`); if (d) told(d, true); else fix(r, card, ref, 'flinched', true); }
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
      if (x.what === 'confused' || x.what === 'snapped') fix(r, card, m.ref, 'confused', x.what === 'confused');
      if (x.stat) fix(r, card, m.ref, 'boosts', {[x.stat[0]]: Math.max(-6, Math.min(6, (m.was.boosts[x.stat[0]] || 0) + x.stat[1]))});
    }
  }
  gearAndField(ev, card);
  if (line.fresh && ev.move && !(ev.own && (ev.own.hp || ev.own.extras.some(x => x.what === 'ko'))) && ev.who.side === 1) await askOwn(ev);
  if (ev.kind === 'end') r.ended = true;
  else if (switches(card).length) r.coming = 0;           // U-turn and the like: who came in is asked next
  else {
    r.done++;
    // one this move made flinch, that hadn't moved yet (Fake Out), loses its turn: its line is logged without a word.
    // The engine leaves out a flinch on one that moved already or has Inner Focus
    line.flinched = [];
    for (const a of actors()) {
      const o = [a.side, a.slot], key = keyOf(o);
      if (r.order.some(x => keyOf(x) === key) || idle(a) || downed(stateAfter(r.done), o) || !(monAt(stateAfter(r.done), o) || {}).flinched) continue;
      r.order.push(o); r.hand.push(key); await recExpect(); r.done++;
      line.flinched.push(a.name);
    }
  }
  kept();
}
// Theirs, knocked out by its own recoil: its HP is a share of a guess, so a sliver left and none look the same. I say which
async function askOwn(ev) {
  await recExpect();
  const card = cardOf(keyOf([ev.who.side, ev.who.slot])), m = card && card.mons.find(x => x.side === ev.who.side && x.slot === ev.who.slot);
  if (!m || m.hp > 0 || m.was.hp <= 0 || !card.lines.some(l => l.startsWith(`${m.name} (P2) is down to 0%`))) return;
  const name = ev.who.tag || ev.tag(ev.who);
  throw Object.assign(new AskOwn(`its own move may have knocked ${name} out: type what % it has left, or ko`), {say: sayName(name)});
}
function keptLine(ev, text) {                     // a line logged: into the key log and the words I use; as it was read then, for an entry note later
  const b = G.box || {}, keys = {keys: b.keys || 0, tabs: b.tabs || 0, dels: b.dels || 0, clicks: b.clicks || 0}, words = wordsOf(b, ev);
  logLine('logged', text, text, JSON.stringify(ev.parts.map(p => [p.word, p.as, p.what])), {...keys, ...(b.born ? {secs: Math.round((Date.now() - b.born) / 100) / 10} : {}),
    ...(ev.skipped.length ? {skipped: ev.skipped.map(x => x.word).join(' ')} : {}), ...(ev.move && ev.move.unmodeled ? {unmodeled: ev.move.id || 'something'} : {})});
  logLine('words', text, text, JSON.stringify(words));
  if (!G.walking) fetch('/api/typed', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({line: {t: Date.now(), turn: now().turn ?? last().turn + 1, text, words}})}).catch(() => {});
  if (!G.walking) learn(ev);
  return {text, ...keys, read: ev.parts.filter(p => p.what !== 'skipped').map(p => `${p.word}→${p.as}`).join(', '), skipped: ev.skipped.map(x => `${x.word} (${x.why})`).join(', ')};
}
function lineDone(ev, text, snap, line) {
  const r = G.rec;
  (r.lines ||= []).push({snap, ...keptLine(ev, text), ...(ev.showed ? {showed: ev.showed} : {})});
  G.held = null; line.fresh = false;
  r.warn = ev.skipped.length ? `skipped ${ev.skipped.map(x => `“${x.word}” (${x.why})`).join(', ')} · Back takes the line back` : '';
  for (const x of r.placed || []) if (x.id === line.id) x.fresh = false;
  r.logged = ev.kind === 'mega' ? `${ev.tag(ev.who)}’s Mega Evolution` : ev.kind === 'end' ? 'the end of turn' : ev.kind === 'reveal' ? `${ev.tag(ev.who)}: ${ev.reveals.map(x => x.name).join(', ')}` : `${ev.tag(ev.who)}’s line`;
  if ((ev.autoFlinch || []).length) r.logged += ` · ${ev.autoFlinch.join(', ')} flinched`;
  if (line.late) {
    const i = r.placed.findIndex(x => x.id === line.id), [lo, hi] = spotsOf(i);
    r.logged += hi > lo ? ' · put in its place: check the order' : ' · put in its place';
  }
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
  const turn = now().turn, was = G.rec;
  try {
    apply(await api('/api/play/record', recBody()));
    keepLines(turn, was);
    G.busy = ''; G.rec = null; G.exp = null; G.view = null;
    resetTurn();
  } catch (e) { G.busy = ''; G.error = e.message; }
  render(); syncLive();
}

function choosePanel() {
  G.entryOn = false;
  if (!G.game) return '';
  if (waiting4turn()) return '<p class="tag">Playing the turn · type, or press Enter, to skip to its end</p>';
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
  return choicePanel();
}
async function lock() {
  G.busy = 'Locking in'; G.error = ''; render();
  try {
    apply(await api('/api/play/lock', {picks: G.picks}));
    G.busy = ''; G.view = null;
    resetTurn();
  } catch (e) { G.busy = ''; G.error = e.message; }
  render(); syncLive();
}
const rowText = r => comboText(r.view);
const mini = sp => `<img class="mini" src="${spriteSrc(sp)}" alt="">`;
const SPREAD = ['both foes', 'everyone else'];       // a spread move's targets go without saying in the matrix: the hover has them (046)
function slotPic(v) {
  if (v.switch) return `<span class="sl">${mini(v.species)}<em>⇄</em>${v.to ? mini(v.to) : '<em>?</em>'}</span>`;
  return `<span class="sl">${mini(v.species)}${v.mega ? '<sup>M</sup>' : ''}<b>${esc(v.move)}</b>${v.target_species ? `<em>→</em>${mini(v.target_species)}` : v.target && !SPREAD.includes(v.target) ? `<em>→ ${esc(v.target)}</em>` : ''}${
    v.charges ? '<em>?</em>' : ''}${v.pivot ? `<em>↩ ${esc(v.pivot)}</em>` : ''}</span>`;
}
const pics = r => r.view.map(slotPic).join('');
const shade = v => (v == null ? '' : `style="background:color-mix(in srgb, ${v >= 0 ? 'var(--good)' : 'var(--red)'} ${Math.round(Math.min(1, Math.abs(v)) * 55)}%, transparent)"`);
// the matrix shows six of each side's options at a time (048), biggest share first; my pick and its stay in sight on every page
const PAGE = 6, WAS = ' <i class="was">played</i>';
const pages = (all, at, kept) => {              // the numbers of the options on this page, and the played one if it's on another
  const n = Math.max(1, Math.ceil(all.length / PAGE)), p = Math.min(at, n - 1);
  const on = all.map((_, i) => i).slice(p * PAGE, (p + 1) * PAGE);
  return {n, p, on: kept == null || on.includes(kept) ? on : [kept, ...on]};          // first, so it's never under the fold
};
function pager(which, name, p, all, tried) {
  const from = p.p * PAGE + 1, to = Math.min(all.length, from + PAGE - 1), keys = which === 'rows' ? ['PgUp or ⇧Space', 'PgDn or Space', '▲', '▼'] : ['[', ']', '◀', '▶'];
  const step = (by, i, off) => `<button data-act="mxpage" data-which="${which}" data-by="${by}" ${off ? 'disabled' : ''} title="${by < 0 ? 'The six before' : 'The next six'} (${keys[i]})">${keys[i + 2]}</button>`;
  return `<span class="mxpage">${step(-1, 0, !p.p)}${step(1, 1, p.p >= p.n - 1)}<span title="${tried} tried so far, biggest share first${tried > all.length ? `; the first ${all.length} can be shown` : ''}">${name} ${from}–${to} of ${tried}</span></span>`;
}
function turnPage(which, by) {
  const t = openTable(); if (!t) return;
  const p = pages(t[which], G.mxAt[which], t.played[which === 'rows' ? 'row' : 'col']), to = Math.max(0, Math.min(p.n - 1, p.p + by));
  if (to === p.p) return;
  G.mxAt[which] = to;
  const box = $('#mxbody'); box.innerHTML = matrixBody(); box.scrollTo(which === 'rows' ? {top: 0} : {left: 0});
}
function matrixTable(all) {
  const r = pages(all.rows, G.mxAt.rows, all.played.row), c = pages(all.cols, G.mxAt.cols, all.played.col);
  const tried = all.tried || [all.rows.length, all.cols.length];
  const at = (on, i) => (i == null ? null : on.indexOf(i)), cut = grid => r.on.map(i => c.on.map(j => grid[i][j]));
  const t = {rows: r.on.map(i => all.rows[i]), cols: c.on.map(j => all.cols[j]), cells: cut(all.cells), tries: cut(all.tries), played: {row: at(r.on, all.played.row), col: at(c.on, all.played.col)}};
  const corner = pager('rows', 'Rows', r, all.rows, tried[0]) + pager('cols', 'Columns', c, all.cols, tried[1]);
  const {row, col} = t.played, r_ = i => r.on[i];      // which option a row on this page is
  // in a closed-sheet game, how often each of their choices was in the set the search drew (029)
  const theirs = c => (c.in_set ? c.view.map((v, k) => `${slotPic(v)}<span class="inset">${Math.round(c.in_set[k] * 100)}% in set</span>`).join('') : pics(c));
  const head = t.cols.map((c, j) => `<th class="${j === col ? 'played' : ''}" title="${esc(rowText(c))}"><b class="pct">${share(c.p)}${j === col ? WAS : ''}</b>${theirs(c)}</th>`).join('');
  const body = t.rows.map((r, i) => `<tr class="${i === row ? 'mine' : ''}"><th title="${esc(rowText(r))}"><b class="pct">${share(r.p)}${i === row ? WAS : ''}</b>${pics(r)}</th>${
    t.cells[i].map((v, j) => `<td class="${j === col ? 'played' : ''}" data-act="playon" data-r="${r_(i)}" data-c="${c.on[j]}" title="Play it on: what tends to follow" ${shade(v)}>${v == null ? '·' : num(v)}<i>${t.tries[i][j] || ''}</i></td>`).join('')}</tr>`).join('');
  return `<div class="mxwrap"><table class="mx" style="--cols:${t.cols.length}"><colgroup><col class="opt0">${t.cols.map(() => '<col>').join('')}</colgroup><thead><tr><th class="corner">${corner}</th>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}
function openTable() {                          // the matrix on screen: a past turn's, the last one's, or the running search's
  if (G.view != null) return turns()[G.view]?.analysis?.table;
  if (over()) return turns().at(-1)?.analysis?.table;
  return G.game.now.kind === 'sends' ? null : G.live?.table;
}
function playOn({r, c}) {                       // a cell clicked (049): what tends to follow that pair
  const t = openTable(), row = t && t.rows[r], col = t && t.cols[c];
  if (!row || !col) return;
  const view = G.view ?? (over() ? turns().length - 1 : null), k = view == null ? last().turn + 1 : turns()[view].turn;
  PlayOn.open({cell: {row, col, score: t.cells[r][c], tries: t.tries[r][c], view}, title: `What tends to follow · turn ${k}`, still: G.still, pics, ask: body => api('/api/play/play_on', body)});
}
function matrixBody() {
  const t = openTable();
  if (t) return matrixTable(t);
  if (G.view != null) return '<p class="tag">That state is the one you are choosing in.</p>';
  if (over()) return '';
  if (G.game.now.kind === 'sends') return '<p class="tag">MCTS waits to hear who came in.</p>';
  return `<p class="tag">MCTS is still thinking… ${D.think.iterations ? `Its top moves show here ${D.think.iterations > SHOW_FROM ? `from ${SHOW_FROM.toLocaleString('en-US')} iterations` : 'when it is done'}.` : ''}</p>`;
}
const SHOW_FROM = 100000;                      // as the server's (070)
const EARLY = '<p class="tag">Nothing to search yet: name all four leads first.</p>';
function matrixCard() {
  if (!G.game) return '';
  const early = !last();      // the leads aren't in: there is no position to search yet
  const k = G.view != null ? (turns()[G.view] || now()).turn ?? G.view + 1 : now().turn ?? (last() || {turn: 0}).turn + 1;
  const title = early ? 'What MCTS thinks' : G.view != null ? `What MCTS thought · turn ${k}` : over() ? 'What MCTS thought · last turn' : `What MCTS thinks · turn ${k} (searching)`;
  const who = watching() ? `<p class="tag">Rows: ${sideSpan(0, sideName(0))} · columns: ${sideSpan(1, sideName(1))} · values for ${esc(short(0))}</p>` : '';
  const n = turns().length, at = G.view ?? n;
  const flip = n ? `<span class="s-flip"><button data-act="mxturn" data-by="-1" ${at ? '' : 'disabled'} title="The turn before (⇧←)">←</button><button data-act="mxturn" data-by="1" ${at < n ? '' : 'disabled'} title="The turn after (⇧→)">→</button></span>` : '';
  return `<div class="card mxcard" data-rate="matrix panel"><div class="mxhead"><h2>${title}</h2>${flip}<span class="s-think" data-rate="thinking line" id="think">${G.view == null && !early ? thinkText() : ''}</span>${who}${G.view == null && !early && ['record', 'choose'].includes(now().kind) ? '<button class="btn ghost sm mxagain" data-act="research" title="Forget this search and think about the turn again from nothing">↻ Restart search</button>' : ''}<button class="btn sm mxclose" data-act="ask" title="Back to the game (Esc or ⌃M)">✕ Close</button></div>${early ? '' : `<div class="mxprog" data-progress="matrix">${progressHtml()}</div>`}<div id="mxbody">${early ? EARLY : matrixBody()}</div>${early ? '' : `<p class="mxkeys">${[...(G.game.real ? [] : [['Click', 'a square: what tends to follow']]), ['↑ ↓ ← →', 'scroll'], ['Space', 'next six rows'], ['⇧ Space', 'back'], ['[ ]', 'six columns back, on'], ...(n ? [['⇧← ⇧→', 'turn before, after']] : []), ['Esc', 'back to the game']].map(([k, what]) => `<span><kbd>${k}</kbd>${what}</span>`).join('')}</p>`}</div>`;
}
function thoughtLine(t) {
  if (t.stopped_by === 'fixed') return `MCTS thought for ${t.iterations.toLocaleString('en-US')} iterations (this case fixes it)`;
  const secs = `${t.seconds.toFixed(1)} s`;
  if (t.stopped_by === 'cap') return `MCTS thought for ${kilo(t.iterations)} iterations · stopped at its ${bytes(D.think.cap_mb)} cap after ${secs}`;
  return `MCTS thought for ${secs} · ${kilo(t.iterations)} iterations · ${bytes(t.tree_mb)} of tree`;
}

// ---- drawing ----
function setRoster() {                         // the six of each side, and who has shown up so far
  roster.sides = [D.team.sets.map(s => s.species), D.vs.sets.map(s => s.species)];
  D.pct = !!G.game.real;                         // a real game shows HP as percentages, and the players by name
  D.names = D.pct ? [sideName(0), sideName(1)] : null;
  roster.seen = [new Set(), new Set()];
  for (const n of nodes()) for (const b of [n.before, ...n.steps.map(st => st.board)]) [0, 1].forEach(s => b[s].forEach(m => { if (m.active) roster.seen[s].add(m.species); }));
}
function paintChoose() {                       // the logger, under the board
  const box = $('#choose');
  if (!box) return;
  const typing = document.activeElement && document.activeElement.id === 'entrynote';      // a redraw keeps my note
  box.innerHTML = G.game ? choosePanel() : '';
  if (typing && $('#entrynote')) { const el = $('#entrynote'); el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
  if (watching()) paintPicks();
  if (G.entryOn && G.box && G.box.ev && (G.box.ev.word || G.box.cur != null)) { const at = G.box.cur == null ? box.querySelector('.opt:not(:disabled)') : box.querySelector(`[data-act="entrypick"][data-i="${G.box.cur}"]`); if (at) at.classList.add('cursor'); }      // what Tab picks: paintPicks cleared it
  paintRatings();
}
function render() {
  $('#top').innerHTML = topBar();
  if (G.game) setRoster();
  document.body.classList.add('wv'); document.body.classList.remove('turn-odd', 'turn-even');
  if (!G.game) { player.stop(); queue = []; turnPlays = false; screen = shown = recorded = null; $('#view').innerHTML = teamScreen(); paintRatings();
    const find = $('[data-closed-search]'), at = document.activeElement;
    if (find && !G.menu && (!at || at === document.body)) find.focus();          // ready to type their next one
    return;
  }
  screen = screenData();
  document.body.classList.add(`turn-${band(screen.cur ? screen.cur.turn : last().turn)}`);      // the whole screen is the open turn's shade (056)
  const p = $('#mxbody'), kept = p && [p.scrollTop, p.scrollLeft];       // a key typed in the logger leaves the open panel where it was read to
  const was = $('.s-log'), read = was && was.scrollHeight - was.scrollTop - was.clientHeight > 30 ? was.scrollTop : null;      // and the log, if I scrolled up in it
  $('#view').innerHTML = turnScreen({past: pastTurns(), aside: G.game.lines, cur: screen.cur, mx: !!G.mx, mxHtml: G.mx ? matrixCard() : '', log: !G.noLog, canPlay: !!screen.count, foot: footHtml([['Tab', 'pick'], ['↵', watching() ? 'log' : 'keep'], ['esc', 'back']], [['ask', G.mx, 'Matrix', 'M'], ['turnlog', !G.noLog, 'Turns', 'L'], ['menu', G.menu, 'Menu', 'K']])});
  const log = $('.s-log'); if (log) log.scrollTop = read ?? log.scrollHeight;
  if (kept) { const el = $('#mxbody'); if (el) [el.scrollTop, el.scrollLeft] = kept; }
  $('#board').replaceWith(field.el);
  playNew();
  drawBoard();
  paintChoose();
  if (watching()) $('#view').querySelectorAll(OPEN_ROWS).forEach(e => e.addEventListener('click', () => openAction(+e.dataset.n)));
  showAim();
}
const forgetRecord = () => Object.assign(G, {mx: false, openTurns: new Set(), menu: false, rec: null, exp: null, redo: null, ending: false, leads: [[], []], sends: {}});
async function again() {
  G.seed += SEED_NEXT;
  newGameLog();
  await api('/api/play/new', {});
  G.game = G.vsBring = null; G.starting = false; G.bring = []; G.four = []; resetTurn(); forgetRecord(); G.view = null; clearInterval(poll);
  render(); searchBring().then(render);
}
async function toTeams() {
  newGameLog();                                 // a game's log ends with it: the next starts at its team screen
  if (D.size === 2 && !watching()) G.seed += SEED_NEXT;      // two a side, its bring is drawn afresh (071)
  await api('/api/play/new', {});
  G.game = G.vsBring = null; G.starting = false; G.bring = []; G.four = []; forgetRecord(); clearInterval(poll); render(); searchBring().then(render);
}

// ---- ratings: 👍 or 👎 and a why on any part ----
G.ratings = [];                                 // every point saved, in order: {part, up, why}; the server's file holds them
let rating = null;
try { G.rateOn = localStorage.getItem('newPageRateOn') === '1'; } catch (e) { G.rateOn = false; }
G.openTurns = new Set();
try { G.noLog = localStorage.getItem('turnLogHidden') === '1'; } catch (e) { G.noLog = false; }
try { G.still = localStorage.getItem('animationsOff') === '1'; } catch (e) { G.still = false; }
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

// ---- 044: dragging a line of the open turn within its own part of the order ----
// Kept on the document, by the line's id: the log can be drawn again under the pointer.
let drag = null;
const actEl = id => document.querySelector(`.w-act[data-line="${id}"]`);
document.addEventListener('pointerdown', e => {
  const el = e.button === 0 && e.target.closest('.w-act.drags');
  if (!el || G.applying || G.busy || !canPlace()) return;
  drag = {id: +el.dataset.line, y: e.clientY, on: false, to: null};
});
function dragMark() {
  document.querySelectorAll('.w-act').forEach(x => x.classList.remove('dragging', 'dropat', 'dropafter', 'cango'));
  if (!drag || !drag.on) return;
  const list = G.rec.placed, i = list.findIndex(x => x.id === drag.id), [lo, hi] = spotsOf(i);
  for (let k = lo; k <= hi; k++) actEl(list[k].id)?.classList.add('cango');
  actEl(drag.id)?.classList.add('dragging');
  if (drag.to != null && drag.to !== i) actEl(list[drag.to].id)?.classList.add(drag.to < i ? 'dropat' : 'dropafter');
}
document.addEventListener('pointermove', e => {
  if (!drag) return;
  if (!drag.on && Math.abs(e.clientY - drag.y) < 5) return;
  if (!canPlace()) { drag = null; dragMark(); return; }
  drag.on = true; document.body.classList.add('w-dragging');
  const list = G.rec.placed, i = list.findIndex(x => x.id === drag.id), [lo, hi] = spotsOf(i);
  let to = i;                                    // past the middle of a line, it takes that line's place
  for (let k = lo; k <= hi; k++) {
    const b = k !== i && actEl(list[k].id)?.getBoundingClientRect();
    if (b && k < i && e.clientY < b.top + b.height / 2) { to = k; break; }
    if (b && k > i && e.clientY > b.top + b.height / 2) to = k;
  }
  drag.to = to; dragMark();
});
const dropped = go => {
  const d = drag;
  drag = null; document.body.classList.remove('w-dragging'); dragMark();
  if (!d || !d.on) return;
  addEventListener('click', stopClick, true); setTimeout(() => removeEventListener('click', stopClick, true), 0);      // letting go isn't a click on the line
  if (go && d.to != null && canPlace()) moveLine(d.id, d.to);
};
const stopClick = e => { e.stopImmediatePropagation(); e.preventDefault(); };
document.addEventListener('pointerup', () => dropped(true));
document.addEventListener('pointercancel', () => dropped(false));
addEventListener('keydown', e => {
  if (e.key === 'Escape' && drag && drag.on) { e.preventDefault(); e.stopImmediatePropagation(); dropped(false); return; }
  if (!e.altKey || e.metaKey || e.ctrlKey || !['ArrowUp', 'ArrowDown'].includes(e.key) || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
  if (G.mx || !G.game || !watching() || now().kind !== 'record' || !G.rec || G.applying || G.busy) return;
  e.preventDefault(); e.stopImmediatePropagation(); nudge(e.key === 'ArrowUp' ? -1 : 1);
}, true);

// ---- events ----
const act = {
  knows: d => { G.knows = !!d.on; render(); }, reroll: d => reroll(+d.turn), goback: d => changeLine('/api/play/go_back', {turn: +d.turn}), takeline: d => changeLine('/api/play/take_line', {line: +d.k}),
  playon: d => (d.do ? PlayOn.act(d) : playOn(d)), mxturn: d => lookBack(+d.by), mxpage: d => turnPage(d.which, +d.by),
  async research() {                               // the search again, from nothing; the keys go back to the page
    document.activeElement.blur?.();
    clearInterval(poll); G.live = null; paintLive();
    try { await api('/api/play/research', {}); } catch (e) { G.error = e.message; render(); }
    syncLive();
  },
  ask: () => showMatrix(!G.mx), turnmx: d => showMatrix(!(G.mx && G.view === +d.i), G.mx && G.view === +d.i ? null : +d.i),
  playturn: d => playTurn(+d.i), playopen: playOpen, turnopen: d => { if (!G.openTurns.delete(+d.i)) G.openTurns.add(+d.i); render(); },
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
  turnlog: () => showLog(!!G.noLog), menu() { G.menu = !G.menu; render(); if (G.menu) { const b = $('.s-menu button'); if (b) b.focus(); } },
  ratetoggle() { G.rateOn = !G.rateOn; try { localStorage.setItem('newPageRateOn', G.rateOn ? '1' : '0'); } catch (e) { /* no storage */ } if (!G.rateOn) closeRate(); render(); },
  leadsearch: () => leadSearch(),
  leaduse({bring}) { if (G.lead) { const b = bring.split(',').map(Number), L = G.lead; L.use = sameBring(L.use, b) ? null : b; G.four = L.use ? [...b] : []; render(); } },
  start: begin, again, teams: toTeams, lock, begin: begin2, download, stepback: stepBack, sendback: sendBack, tracepick: tracePick, traceback: () => entryBack(), lineback: () => entryBack(), addline: addLine,
  closeduse: ({move}) => closedUse(move), closedshown: d => closedShown(d.species, d.kind, d.value),
  leadpick({side, i}) { const two = G.leads[+side], k = two.indexOf(+i); if (k >= 0) two.splice(k, 1); else if (two.length < 2) two.push(+i);
    if (G.leads[0].length === 2 && G.leads[1].length === 2 && !G.busy) return begin2();       // 040: the last lead named starts turn 1
    render(); },
  nextturn() {                                    // 040: only once every line is in
    if (openTrace()) { G.error = '✕ Say whose ability was traced first'; render(); return; }
    const step = recStep();
    if (step.ask === 'done') return recDone();
    const r = G.rec, open = actors().filter(a => !r.order.slice(0, r.done).some(o => same(a, o))).map(a => a.name);
    const and = l => l.length > 1 ? `${l.slice(0, -1).join(', ')} and ${l[l.length - 1]}` : l[0];
    G.error = open.length ? `✕ Not the end of the turn: ${and(open)} ${open.length > 1 ? 'have' : 'has'} no line yet` : '✕ Not the end of the turn: the end of turn is still open';
    render();
  },
  recsw: d => recAct('recsw', d), recmg: d => recAct('recmg', d), reccomer: d => recAct('reccomer', d), recmega: d => recAct('recmega', d), recstage: d => recAct('recstage', d), rectab: d => recAct('rectab', d), recconfirm: d => recAct('recconfirm', d), leadback: () => leadBack(), redo: ({turn}) => { G.redo = +turn; render(); }, redoyes: () => reopen(), redono() { G.redo = null; render(); }, endgame() { G.ending = true; G.error = ''; render(); }, endno() { G.ending = false; render(); },
  endwith: ({w}) => finish({winner: w === '' ? null : +w}), resume: () => finish({resume: true}), recswap: d => recAct('recswap', d), recorder: d => recAct('recorder', d), recsay: d => recAct('recsay', d),
  recundo: d => recAct('recundo', d), recflip: d => recAct('recflip', d), recmglog: d => recAct('recmglog', d), recfollow: d => recAct('recfollow', d), entrypick: d => { G.box.born ||= Date.now(); G.box.clicks = (G.box.clicks || 0) + 1; entryComplete(G.box.ev.offers[+d.i], 'click'); }, entrynote: () => saveEntryNote(), animtoggle() { G.still = !G.still; try { localStorage.setItem('animationsOff', G.still ? '1' : '0'); } catch (e) { /* no storage */ } if (G.still) skipPlay(); render(); }, notestoggle() { G.notesOn = !G.notesOn; try { localStorage.setItem('entryNotesOn', G.notesOn ? '1' : '0'); } catch (e) { /* no storage */ } render(); }, recwhomove: d => recAct('recwhomove', d), reclog: d => recAct('reclog', d), rechits: d => recAct('rechits', d), receffect: d => recAct('receffect', d), recmore: d => recAct('recmore', d), sendin: ({q, i}) => sendIn(+q, +i),
  recreveal: d => recAct('recreveal', d), recdone: recDone, recnext: d => recAct('recnext', d), recopen: d => recAct('recopen', d), recredo: d => recAct('recredo', d),
  recsel: d => recAct('recsel', d), recable: d => recAct('recable', d), recuse: d => recAct('recuse', d), recstatus: d => recAct('recstatus', d), recconfused: d => recAct('recconfused', d), recitem: d => recAct('recitem', d), recboost: d => recAct('recboost', d),
  entryenter: () => entryEnter(false), unsay: ({s}) => chooseBack(+s),
  async clearrate() { closeRate(); await saveRatings({clear: true}); note('✓ Cleared · 0 feedback points'); },
  copy: async () => { try { await navigator.clipboard.writeText(markdown()); } catch (e) { /* clipboard blocked */ } },
};
document.addEventListener('click', e => {
  const b = e.target.closest('[data-act]');
  if (b && b.closest('.s-menu') && b.dataset.act !== 'look') G.menu = false;
  if (b) { if (!b.disabled && act[b.dataset.act]) act[b.dataset.act]({...b.dataset}); return; }
  const slot = e.target.closest('.w-mon.aim');       // at whom? a click on the field names it, as its tile does
  if (slot && choosing()) {
    const o = G.box.ev.offers.find(x => x.m && x.m.side === +slot.dataset.s && x.m.slot === +slot.dataset.n);
    if (o) { G.box.clicks = (G.box.clicks || 0) + 1; entryComplete(o, 'click'); }
    return;
  }
  const row = e.target.closest('.w-log [data-at] .step[data-n]');
  if (row && G.game) return replay(+row.closest('[data-at]').dataset.at, row.closest('[data-at]').dataset.part, +row.dataset.n);
  if (G.game) return;
  const bring = e.target.closest('[data-bring]');
  if (bring) return toggleBring(+bring.dataset.bring);
  const card = e.target.closest('.t-mon[data-i]');
  if (card && !G.busy && card.dataset.s === '0') { if (G.real) toggleFour(+card.dataset.i); else toggleBring(+card.dataset.i); }
});
// ⌃M the matrix over the whole screen (Esc goes back), ⌃L the turn log on or off, ⌃K the menu. From anywhere
function showMatrix(on, view = null) { PlayOn.close(); if (!G.mx) G.mxAt = {rows: 0, cols: 0}; G.view = view; G.mx = on; render(); toPlayed(); field.fx.reset(); drawBoard(); }
function toPlayed() {                          // a past turn's matrix opens on the square that happened
  const box = $('#mxbody'), at = G.view != null && box && box.querySelector('tr.mine > td.played');
  if (at) at.scrollIntoView({block: 'nearest', inline: 'nearest'});
}
function showLog(on) { G.noLog = !on; try { localStorage.setItem('turnLogHidden', on ? '0' : '1'); } catch (e) { /* no storage */ } render(); field.fx.reset(); drawBoard(); }
addEventListener('keydown', e => {
  const take = () => { e.preventDefault(); e.stopImmediatePropagation(); };
  const k = e.key.toLowerCase(), ctrl = e.ctrlKey && !e.metaKey && !e.altKey, open = G.mx;
  if (ctrl && k === 'k') { take(); if (G.mx) showMatrix(false); G.menu = !G.menu; render(); if (G.menu) $('.s-menu button').focus(); return; }
  if (ctrl && G.game && (k === 'm' || k === 'l')) {
    take(); if (e.repeat) return;
    return k === 'm' ? showMatrix(!G.mx) : showLog(!!G.noLog);
  }
  if (PlayOn.isOpen()) {                           // on top of the matrix (049): its keys are its own; a button of it keeps Tab and Enter
    if (e.metaKey || e.ctrlKey || k === 'tab' || k === 'enter') return e.stopImmediatePropagation();
    take(); return PlayOn.key(e);
  }
  if (G.menu) { if (k === 'escape') { take(); G.menu = false; render(); } else if (['tab', 'enter', ' '].includes(k)) e.stopImmediatePropagation(); return; }      // Tab and Enter are the menu's
  if (!G.game || !open) return;
  if (k === 'escape') { take(); return showMatrix(false); }
  if (G.mx && turns().length && e.shiftKey && (k === 'arrowleft' || k === 'arrowright')) { take(); return lookBack(k === 'arrowleft' ? -1 : 1); }
  const by = {arrowdown: [0, 80], arrowup: [0, -80], arrowright: [160, 0], arrowleft: [-160, 0]}[k];
  if (by && !e.shiftKey) { take(); $('#mxbody').scrollBy(...by); return; }
  const page = {pagedown: ['rows', 1], pageup: ['rows', -1], ' ': ['rows', e.shiftKey ? -1 : 1], ']': ['cols', 1], '[': ['cols', -1]}[k];
  if (page && !e.metaKey && !e.ctrlKey && !e.altKey) { take(); return turnPage(...page); }
  if (e.metaKey || e.ctrlKey || e.target.closest?.('.s-panel button')) return;
  if (/^[a-z0-9-]$/i.test(e.key) && !e.altKey) showMatrix(false);      // it covers the entry: a letter goes back to it and starts my line
  else if (k !== 'shift') take();                                  // nothing is logged or moved where I can't see it
}, true);
addEventListener('keydown', e => {
  if (G.game && waiting4turn() && !e.metaKey && !e.ctrlKey && !e.altKey && !/INPUT|TEXTAREA|SELECT/.test(e.target.tagName) && (e.key.length === 1 || e.key === 'Enter' || e.key === 'Escape')) {
    skipPlay();                                  // a key while the turn plays: to its end, and a letter starts my line
    if (e.key.length > 1 || e.key === ' ') { e.preventDefault(); return; }
  }
  // the whole-line box first: it takes ^U and ⌥⏎ too
  if (G.game && G.entryOn && !e.metaKey && !/INPUT|TEXTAREA|SELECT/.test(e.target.tagName) && (choosing() || watching() && now().kind === 'record') && entryKey(e)) { e.preventDefault(); return; }
  if ((/INPUT|TEXTAREA|SELECT/.test(e.target.tagName) && e.target.type !== 'range') || e.metaKey || e.ctrlKey || e.altKey) return;
  if (!G.game) {
    if (G.real) { if (e.key === 'Enter' && !G.busy) begin(); else if (/^[1-6]$/.test(e.key) && +e.key <= D.team.cards.length) toggleFour(+e.key - 1); return; }
    if (/^[1-6]$/.test(e.key) && +e.key <= D.team.sets.length) toggleBring(+e.key - 1);
    else if (e.key === 'Escape') unstart();
    else if (e.key === 'Enter' && G.bring.length === D.size && !G.busy && !D.team.problems.length) begin();
    return;
  }
  if (watching() && e.shiftKey && e.key === 'Enter') {       // Enter alone picks; with Shift it goes on. Going back has no key (054)
    e.preventDefault();
    const b = $('#choose [data-forward]');
    if (b && !b.disabled) b.click();
    return;
  }
  if ((choosing() || watching() && now().kind === 'record') && entryKey(e)) { e.preventDefault(); return; }
  if (watching() && pickKey(e)) { e.preventDefault(); return; }
  if (recKey(e)) return;                       // while I record, the arrows and letters belong to the card
  const k = e.key.toLowerCase();
  if (now().kind === 'over') {
    if (G.redo) { if (e.key === 'Enter' && !watching()) reopen(); else if (e.key === 'Escape' || e.key === 'Backspace') { e.preventDefault(); G.redo = null; render(); } return; }
    if (e.key === 'Enter' && !watching()) again();
    return;
  }
  if (now().kind === 'sends' || now().kind === 'leads') {      // only a watched game: names and Shift with an arrow
    if (e.key === 'Escape' && (G.redo || G.ending)) { G.redo = null; G.ending = false; render(); return; }
    const b = G.redo && $(e.key === 'Enter' ? '#choose [data-forward]' : ['Escape', 'Backspace'].includes(e.key) ? '#choose [data-back]' : '#none');
    if (b && !b.disabled) { e.preventDefault(); b.click(); }
    return;
  }
});
document.addEventListener('input', e => { if (e.target.id === 'entrynote') { G.noteDraft = e.target.value; G.noteMsg = ''; } });
document.addEventListener('keydown', e => {              // ⌘↵ saves an entry note; Esc leaves the box
  if (e.target.id !== 'entrynote') return;
  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); saveEntryNote(); }
  else if (e.key === 'Escape') e.target.blur();
});
document.addEventListener('change', e => {            // Load a team… (040)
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
addEventListener('resize', () => { PlayOn.resized(); if (G.game && field.el.isConnected) { field.fx.reset(); drawBoard(); } });

(async () => {
  try {
    const fb = await fetch('/api/feedback').then(r => r.json()).catch(() => null);
    if (fb) G.ratings = fb.state || [];          // the saved file is the truth: I clear what is done
  } catch (e) { /* nothing saved */ }
  render();
  if (new URLSearchParams(location.search).has('walk') && D.case && D.case.walk.length) {      // 043: the case plays itself, from its start
    G.walking = true; hush(true);
    if (G.game) await toTeams(); else searchBring().then(render);
    const idle = () => !G.busy && !G.applying && !G.expStale && !G.expBusy && !expTimer && !answering && !player.run && !queue.length;
    startWalk(D.case.walk, {idle, over() { G.walking = false; hush(false); }});
    return;
  }
  if (G.game) syncLive(); else { leadAuto(); searchBring().then(render); }
})();
