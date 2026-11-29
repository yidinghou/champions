// The preview window: one roll of a pairing. Watching and going to it are separate actions. It owns the window's state.
import {$, esc, val, favours, pairText, D} from './chips.js';

export const newSeed = () => Math.floor(Math.random() * 2 ** 31);
let pv = null;          // {request, via, roll (a /api/step reply), own (roll is the child's), busy, error}

export const turnLog = lines => `<pre class="turn-log">${lines.map(esc).join('\n')}</pre>`;

function draw() {
  const p = pv, n = p.tries;
  $('#pv-title').innerHTML = `${p.from} &rarr; ${p.to} &middot; ${pairText(p.via)}`;
  $('#pv-sub').innerHTML = n ? `MCTS's average result for this pair over ${n} simulated game${n > 1 ? 's' : ''}: ${val(p.value)} &middot; ${favours(p.value)}.
      This is one roll of its luck (damage, crits, misses); re-roll to see others.`
    : 'MCTS never tried this pair, so its cell only holds the position\'s average. This is one roll of how it plays out.';
  $('#pv-seed').textContent = p.busy ? 'Playing the turn…' : p.roll ? `roll seed ${p.roll.seed}${p.roll.winner != null ? ' · ends the game' : ''}` : '';
  $('#pv-err').textContent = p.error;
  $('#pv-body').innerHTML = p.roll ? turnLog(p.roll.log) : '';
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
  pv = {from, to, via, value, tries, play, go, roll: child, own: !!child, busy: false, error: ''};
  $('#preview').showModal();
  if (child) draw(); else roll();
}

$('#pv-x').addEventListener('click', () => $('#preview').close());
$('#pv-reroll').addEventListener('click', roll);
$('#pv-go').addEventListener('click', () => { const {go, roll: r, own} = pv; $('#preview').close(); go(r, own); });
$('#preview').addEventListener('close', () => { pv = null; });
