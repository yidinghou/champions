// The field effects' plan (041), over recorded turns piped in as [{before, arena_before, steps}]: each step's cues are sound and its HP ends on the engine's board. Run by tests/test_field_effects.py.
import {fitted, planStep} from '../../src/champions/explore/static/fxplan.js';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

assert.deepEqual(fitted(undefined, 45), {shown: [], rest: []});
assert.deepEqual(fitted(['Taunted · 2 left', 'Confused'], 45), {shown: ['Taunted · 2 left', 'Confused'], rest: []});
assert.deepEqual(fitted(['Confused', 'Taunted · 2 left', 'Encore: Rock Slide · 3 left'], 45), {shown: ['Encore: Rock Slide · 3 left'], rest: ['Confused', 'Taunted · 2 left']});
assert.equal(fitted(['Encore: First Impression and then some · 2 left'], 20).shown.length, 1);

const turns = JSON.parse(readFileSync(0, 'utf8')), NONE = {weather: null, terrain: null, room: null}, seen = new Set();
let n = 0;
for (const T of turns) {
  let S = T.before, A = T.arena_before || NONE;
  for (const st of T.steps) {
    const plan = planStep(st, S, st.board, A, st.arena), where = JSON.stringify({...st, board: 0});
    assert.ok(plan.dur >= 900 && plan.dur < 12000, where);
    if (st.k === 'move' && st.move.cat !== 'status') {                       // a spread move is one lunge, and everyone it hits is hit together
      assert.ok(plan.cues.filter(c => c.kind === 'lunge').length <= 1, where);
    }
    for (const c of plan.cues) { seen.add(c.kind); assert.ok(c.at >= 0 && c.len > 0 && c.at + c.len <= plan.dur, where); }
    st.board.forEach((team, s) => team.forEach((m, i) => {
      if (m.slot == null || S[s][i].slot !== m.slot) return;
      const segs = plan.hp[`${s},${i}`];
      assert.equal(segs ? segs.at(-1).to : S[s][i].hp, m.hp, where);
      if (segs) segs.forEach((x, j) => assert.ok(!j || x.at >= segs[j - 1].at, where));
      n++;
    }));
    S = st.board; A = st.arena;
  }
}
console.log(`${n} checks passed; cues ${[...seen].sort().join(' ')}`);
