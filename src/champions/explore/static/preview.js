// The preview window: one roll of a pairing. Watching and going to it are separate actions. It owns the window's state.
import {$, val, favours, pairText} from './chips.js';
import {Player} from './player.js';

export const newSeed = () => Math.floor(Math.random() * 2 ** 31);
let pv = null;          // {from, to, via, roll (a /api/step reply), own (roll is the child's), shown, player, busy, error}

export const previewPlayer = () => pv && pv.player;

// the player is rebuilt only when the roll changes, so a redraw never restarts it
function showRoll(p) {
  if (p.shown === p.roll) return;
  if (p.player) p.player.stop();
  p.shown = p.roll;
  $('#pv-body').innerHTML = '<div></div>';
  p.player = new Player($('#pv-body').firstChild, p.roll, [p.from, p.to], true);
}

function draw() {
  const p = pv, n = p.tries;
  $('#pv-title').innerHTML = `${p.from} &rarr; ${p.to} &middot; ${pairText(p.via)}`;
  $('#pv-sub').innerHTML = n ? `MCTS's average result for this pair over ${n} simulated game${n > 1 ? 's' : ''}: ${val(p.value)} &middot; ${favours(p.value)}.
      This is one roll of its luck (damage, crits, misses); re-roll to see others.`
    : 'MCTS never tried this pair, so its cell only holds the position\'s average. This is one roll of how it plays out.';
  $('#pv-seed').textContent = p.busy ? 'Playing the turn…' : p.roll ? `roll seed ${p.roll.seed}${p.roll.winner != null ? ' · ends the game' : ''}` : '';
  $('#pv-err').textContent = p.error;
  if (p.roll) showRoll(p);
  $('#pv-reroll').disabled = p.busy;
  $('#pv-go').disabled = p.busy || !p.roll;
  $('#pv-go').innerHTML = `Go to ${p.to} &rarr;`;
}

async function roll() {
  const p = pv;
  p.busy = true; p.error = ''; draw();
  try {
    const reply = await p.play(newSeed());
    Object.assign(p, {roll: reply, own: false});
  } catch (e) { p.error = e.message; }
  p.busy = false;
  if (pv === p) draw();
}

// from, to: state names. via: the pair. value, tries: its cell. child: the roll this pair already led to, or null.
// play(seed): a promise of a /api/step reply. go(roll, own): make it the next state.
export function openPreview({from, to, via, value, tries, child, play, go}) {
  pv = {from, to, via, value, tries, play, go, roll: child, own: !!child, shown: null, player: null, busy: false, error: ''};
  $('#preview').showModal();
  if (child) draw(); else roll();
}

$('#pv-x').addEventListener('click', () => $('#preview').close());
$('#pv-reroll').addEventListener('click', roll);
$('#pv-go').addEventListener('click', () => { const {go, roll: r, own} = pv; $('#preview').close(); go(r, own); });
$('#preview').addEventListener('close', () => {
  if (pv && pv.player) pv.player.stop();
  $('#pv-body').innerHTML = '';
  pv = null;
});
