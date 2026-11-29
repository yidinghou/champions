// The page: every state visited (a tree), the calls to the server, and what is on screen. The server keeps nothing.
import {$, D, esc, pairText, drawWires} from './chips.js';
import {matrixCard, bindMatrix, hidePopup, sizeGrids} from './matrix.js';
import {boardCard} from './board.js';
import {openPreview, previewPlayer, newSeed} from './preview.js';
import {Player, playerKey} from './player.js';
import {pathCard, bindPath, sizeTiles, hidePathPopup} from './path.js';
import {setsOf, setsFor, draftFor, keep, discard, edits, blockers, pendingBar, takeSet} from './draft.js';
import {openEditor} from './editor.js';
import {commonSet, drawSpecies} from './usage.js';

// A node: the server's state {state, board, field, before, winner, turn, steps, log}, plus parent, via (the pair that
// led here: row, col, both combos, both choice lists), children {"row,col": node index}, next, ahead, pin, analysis,
// seed and a roll id.
const nodes = [];
let cur = 0, busy = '', error = '', rolls = 0, budget = D.budget;

const fresh = extra => ({analysis: null, children: {}, next: null, ahead: null, pin: null, roll: ++rolls, ...extra});
const fromStep = (s, parent, via) => fresh({state: s.state, board: s.after, field: s.field, before: s.before, steps: s.steps,
  arena_before: s.arena_before, log: s.log, winner: s.winner, turn: s.turn, seed: s.seed, parent, via});
const asStep = n => ({state: n.state, before: n.before, after: n.board, field: n.field, steps: n.steps, arena_before: n.arena_before,
  log: n.log, winner: n.winner, turn: n.turn, seed: n.seed});
// a state is named by the turns played to reach it, with a prime per edit since: State 0, State 2, State 2′
const primes = k => (nodes[k].via && nodes[k].via.edit ? 1 + primes(nodes[k].parent) : 0);
const stateName = (k, more = 0) => `State ${nodes[k].turn}${'′'.repeat(primes(k) + more)}`;
const pinOf = node => node.pin || node.next || [0, 0];       // the user's pick, else the pair last played, else the tops

async function api(path, body) {
  const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const out = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(out.error || `${r.status} ${r.statusText}`);
  Object.assign(D.sprites, out.sprites || {});
  return out;
}
async function run(label, work) {
  busy = label; error = ''; render();
  try { await work(); } catch (e) { error = e.message; }
  busy = ''; render();
}
const step = (from, via, seed) => api('/api/step', {state: nodes[from].state, row: via.row, col: via.col, seed});

function analyze() {
  const node = nodes[cur];
  budget = Math.max(.2, +$('#budget').value || D.budget);
  run(`Analyzing (${budget} s)…`, async () => {
    node.analysis = await api('/api/analyze', {state: node.state, budget});
    Object.assign(node, {next: null, pin: null, ahead: null, children: {}});   // a new search can order its options differently
  });
}
function reroll() {
  const k = cur, node = nodes[k];
  run('Re-rolling…', async () => {
    const s = await step(node.parent, node.via, newSeed());
    Object.assign(node, fromStep(s, node.parent, node.via), {autoplay: true});   // the analysis and children belonged to the old roll
  });
}
function preview(i, j) {
  const from = cur, node = nodes[from], T = node.analysis, key = `${i},${j}`, child = node.children[key];
  const via = {i, j, rowCombo: T.options[i].combo, colCombo: T.table.cols[j].combo, row: T.options[i].choices, col: T.table.cols[j].choices};
  openPreview({
    from: stateName(from), to: `State ${node.turn + 1}`, via, value: T.table.cells[i][j], tries: T.table.tries[i][j],
    child: child == null ? null : asStep(nodes[child]),
    play: seed => step(from, via, seed),
    go(roll, own) {
      let to = node.children[key];
      if (to == null) { to = nodes.push(fromStep(roll, from, via)) - 1; node.children[key] = to; }
      else if (!own) Object.assign(nodes[to], fromStep(roll, from, via));      // a new roll replaces the old one
      node.next = [i, j]; node.ahead = to; cur = to; error = '';
      render();
    },
  });
}

const verdict = w => (w === 0 ? 'Player 1 won.' : w === 1 ? 'Player 2 won.' : w === -1 ? 'Draw.' : 'No winner (turn limit).');
const winnerText = w => `<span class="verdict ${w === 0 ? 'win' : w === 1 ? 'loss' : ''}">${verdict(w)}</span>`;
const over = node => node.winner != null || node.turn >= D.max_turns;

// a state's score for Player 1: its latest Analyze, else the result once the game is over
const scoreOf = node => (node.analysis ? node.analysis.value : !over(node) ? null : node.winner === 0 ? 1 : node.winner === 1 ? -1 : 0);
// the line you're on: back to the start, then on through each state's last-gone-to child
function line() {
  const ks = [];
  for (let k = cur; k >= 0; k = nodes[k].parent) ks.unshift(k);
  const at = ks.length - 1;
  for (let k = nodes[cur].ahead; k != null; k = nodes[k].ahead) ks.push(k);
  return {at, tiles: ks.map(k => ({k, name: stateName(k), score: scoreOf(nodes[k]), node: nodes[k]}))};
}
// ---- editing: the draft belongs to the state on screen until it is applied ----
const previewSets = node => sets => api('/api/edit', {state: node.state, teams: sets, preview: true});
function changeDraft(node, sets) {
  keep(node, sets, previewSets(node)).then(render, e => { error = e.message; render(); });
}
function openCard(s, i, part, k) {
  const node = nodes[cur], sets = setsFor(node);
  openEditor({s, card: node.board[s][i], set: sets[s][i], team: sets[s].filter((_, j) => j !== i).map(x => x.species),
    title: stateName(cur), part, k,
    async preview(set) {                      // this Pokémon's change alone, so the problems are its own
      const alone = setsOf(node.board);
      alone[s][i] = set;
      const reply = await previewSets(node)(alone);
      return {card: reply.board[s][i], problems: reply.problems};
    },
    done(set) {
      const next = setsFor(node);
      next[s][i] = set;
      changeDraft(node, next);
    }});
}
function undo({s, i}) {
  const node = nodes[cur], sets = setsFor(node);
  sets[s][i] = setsOf(node.board)[s][i];
  changeDraft(node, sets);
}
function apply() {
  const from = cur, node = nodes[from];
  if (!edits(node).length || blockers(node).length) return;
  const text = edits(node).map(e => e.text);
  const teams = setsFor(node).map(team => team.map(set => ({...set, moves: set.moves.filter(Boolean)})));
  run('Applying your changes…', async () => {
    const s = await api('/api/edit', {state: node.state, teams});
    const k = nodes.push(fresh({state: s.state, board: s.board, field: s.field, before: s.before, steps: s.steps,
      arena_before: s.arena_before, log: s.log, winner: s.winner, turn: s.turn, seed: null, parent: from, via: {edit: text},
      autoplay: s.turn === 0})) - 1;           // at turn 0 the new game's opening plays once
    node.ahead = k;
    discard();
    cur = k;
  });
}
// a new team is a new game, so it is always drawn at the start: the latest State 0 on the path
function random({s}) {
  let start = cur;
  while (nodes[start].turn !== 0) start = nodes[start].parent;
  if (start !== cur) {
    if (edits(nodes[cur]).length && !confirm(`Drop the changes you haven't applied to ${stateName(cur)}?`)) return;
    discard();
    cur = start;
  }
  const node = nodes[cur], sets = setsFor(node), was = setsOf(node.board), picked = [];
  sets[s].forEach((set, i) => {
    const species = drawSpecies(picked);
    picked.push(species);
    takeSet(set, was[+s][i], commonSet(species));
  });
  changeDraft(node, sets);
  render();
}
function go(k) {
  if (k !== cur) { cur = k; error = ''; render(); }
}

// "How we got here": rebuilt only when the state shown (or its roll) changes, so a re-render never restarts it.
// A state reached by a turn plays that turn; the start plays the opening, which has no pair and no re-roll.
const how = {key: null, player: null};
function howCard(node, opening) {
  const title = opening ? 'the leads' : `turn ${node.turn} from ${stateName(node.parent)}`;
  const pair = opening ? '' : `<div class="how"><span>${pairText(node.via)}</span><span class="tag">roll seed ${esc(node.seed)}</span>
    <span class="explore-bar"><button class="ghost" data-act="reroll">Re-roll this turn</button></span></div>`;
  return `<div class="card"><h2>How we got here &middot; ${title}</h2>${pair}<div class="turnbox"></div>
    <details><summary>raw battle log</summary><pre class="log">${esc(node.log.join('\n'))}</pre></details></div>`;
}
function showHow(node) {
  const opening = node.turn === 0 && node.steps.length > 0;     // the start, or an edit that started the game over
  const arrived = opening || (node.parent >= 0 && !node.via.edit);
  const key = arrived ? `${cur}:${node.roll}` : null;
  if (key !== how.key) {
    how.key = key;
    if (how.player) how.player.stop();
    how.player = null;
    $('#how').innerHTML = key ? howCard(node, opening) : '';
    if (key) {
      how.player = new Player($('#how .turnbox'), asStep(node), [opening ? 'Leads' : stateName(node.parent), stateName(cur)],
                              node.autoplay);
      node.autoplay = false;                                      // watched once; a revisit shows where it ended
    }
  }
  const again = $('#how [data-act="reroll"]');
  if (again) again.disabled = !!busy;
}

function render() {
  const node = nodes[cur];
  hidePopup();
  hidePathPopup();
  $('#path').innerHTML = pathCard(line());
  const ghosts = node.parent >= 0 && !node.via.edit ? node.before : null;
  showHow(node);
  const draft = draftFor(node), editable = !over(node) && !busy;
  let h = boardCard(node, {name: stateName(cur), ghosts, from: node.via && node.via.edit ? stateName(node.parent) : '', draft,
    bar: pendingBar(node, {over: over(node), busy, applyAs: stateName(cur, 1)}), editable, busy});
  if (over(node)) {
    h += `<div class="card"><h2>Result</h2><p>${winnerText(node.winner)}</p>${error ? `<p class="err">${esc(error)}</p>` : ''}</div>`;
  } else {
    h += `<div class="card explore-bar"><button data-act="analyze" ${busy ? 'disabled' : ''}>${node.analysis ? 'Analyze again' : 'Analyze'}</button>
      <label class="tag">MCTS for <input id="budget" type="number" min="0.2" step="0.5" value="${budget}"> s</label>
      <span class="tag">${busy ? esc(busy) : draft ? `You have changes that aren't applied: this is still ${stateName(cur)} as it was.`
        : node.analysis ? '' : 'Run MCTS on this state to see its matrix of pairings.'}</span>
      <span class="err">${esc(error)}</span></div>`;
    if (node.analysis) h += matrixCard(node.analysis, {played: node.next, clickable: !busy, pin: pinOf(node), teams: node.board});
  }
  $('#view').innerHTML = h;
  layout();
}
function layout() {
  drawWires(); sizeGrids(); sizeTiles($('#path'));
  for (const player of [how.player, previewPlayer()]) if (player) player.relayout();
}

bindPath($('#path'), {view: line, ending: node => (over(node) ? verdict(node.winner) : ''), onGo: go});
for (const box of ['#how', '#view']) {
  $(box).addEventListener('click', e => {
    const b = e.target.closest('[data-act]');
    if (b) {
      if (!b.disabled) ({analyze, reroll, apply, undo, random, discard: () => { discard(); render(); }})[b.dataset.act]({...b.dataset});
      return;
    }
    const card = e.target.closest('.mon-card.click');
    if (!card || busy) return;
    const part = e.target.closest('[data-part]');
    openCard(+card.dataset.s, +card.dataset.i, part && part.dataset.part, part ? +part.dataset.k : 0);
  });
}
// the keys drive the preview's player while it is open; they are ignored while typing in a field
// Shift+← / Shift+→ go to the previous and next state; going forward plays its turn.
addEventListener('keydown', e => {
  if ($('#ed').open || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
  const open = $('#preview').open;
  if (!e.shiftKey) { playerKey(open ? previewPlayer() : how.player, e); return; }
  if (open || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return;
  e.preventDefault();
  const back = e.key === 'ArrowLeft', k = back ? nodes[cur].parent : nodes[cur].ahead;
  if (k == null || k < 0) return;
  if (!back) nodes[k].autoplay = true;
  go(k);
});
$('#view').addEventListener('change', e => { if (e.target.id === 'budget') budget = +e.target.value || D.budget; });
bindMatrix($('#view'), {
  view: () => ({analysis: nodes[cur].analysis, pin: pinOf(nodes[cur]), teams: nodes[cur].board}),
  onPin(side, k) {
    const node = nodes[cur], pin = [...pinOf(node)];
    pin[side] = pin[side] === k ? null : k;
    node.pin = pin;
    render();
  },
  onCell: preview,
  rerender: render,
});
addEventListener('resize', layout);

nodes.push(fresh({...D.start, parent: -1, via: null, seed: null, autoplay: true}));   // the opening plays once
render();
