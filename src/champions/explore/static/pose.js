// The timing of a turn: what every Pokémon looks like at a moment of it, on fxplan.js's clock. It only moves between the boards the server
// sent (the board before the turn, then each step's) and works out no rule. Pokémon are [side, team index].
import {D, SIDE, clamp, hpPercent} from './chips.js';
import {planStep} from './fxplan.js';

export const seg = (p, a, b) => clamp((p - a) / (b - a), 0, 1);
const ease = x => (x < .5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2);
const lerp = (a, b, x) => a + (b - a) * x;
export const OUT = {protected: 'Protected', immune: 'Immune', missed: 'Missed', blocked: 'Blocked', failed: 'Failed'};
export const boostText = (stat, c) => `${D.stats[stat] || stat} ${c > 0 ? '+' : '−'}${Math.abs(c)}`;
export const key = ([s, i]) => s + ',' + i;
// the colour a step's row and scrub segment take: its side's, or neither when both sides' leads come in
export const stepClass = st => (st.k === 'leads' ? 'both' : SIDE[st.k === 'switch' ? st.side : (st.user || st.mon || [0])[0]]);

const NO_ARENA = {weather: null, terrain: null, room: null};
const slotsOf = bd => bd.map(team => { const a = []; team.forEach((m, i) => { if (m.slot != null) a[m.slot] = i; }); return a; });

// turn: {before, arena_before, steps}
export function prepTurn(turn) {
  const steps = turn.steps, boards = [turn.before, ...steps.map(s => s.board)];
  const arenas = [turn.arena_before || NO_ARENA, ...steps.map(s => s.arena || NO_ARENA)];
  const plans = steps.map((st, k) => planStep(st, boards[k], boards[k + 1], arenas[k], arenas[k + 1])), dur = plans.map(p => p.dur);
  const start = []; let total = 0;
  dur.forEach(d => { start.push(total); total += d; });
  const downAt = {};                                 // the board from which a Pokémon lies fainted
  boards[0].forEach((team, s) => team.forEach((m, i) => { if (m.hp <= 0) downAt[s + ',' + i] = 0; }));
  steps.forEach((st, k) => { if (st.k === 'faint' && !(key(st.mon) in downAt)) downAt[key(st.mon)] = k + 1; });
  const guards = {};                                 // who is behind a shield, from which step, until End of turn
  steps.forEach((st, k) => { if (st.guard && !st.failed) guards[key(st.user)] = k; });
  const eot = steps.findIndex(st => st.eot);
  return {steps, boards, arenas, slots: boards.map(slotsOf), plans, dur, start, total, downAt, guards, eot: eot < 0 ? steps.length : eot};
}

// t (ms into the turn) -> step k at progress p; a boundary belongs to the step just finished, so a pause between
// steps still shows what the last one did
export function locate(T, t) {
  if (t <= 0) return {k: 0, p: 0};
  for (let k = 0; k < T.steps.length; k++) if (t <= T.start[k] + T.dur[k]) return {k, p: (t - T.start[k]) / T.dur[k]};
  return {k: T.steps.length - 1, p: 1};
}

// a board at rest: nothing moving, and no turn behind it
export function rest(board, arena) {
  const P = {board, slots: slotsOf(board), arena: arena || NO_ARENA, ms: 0, cues: []};
  board.forEach((team, s) => team.forEach((m, i) => { P[s + ',' + i] = {m, hp: m.hp, lag: m.hp, fade: m.hp <= 0 ? 1 : 0, glow: 0, hop: 0, shake: 0, flash: 0, pop: null, leave: 0, enter: 1,
    x: 0, y: 0, ring: 0, ringhit: 0, status: m.status, boosts: m.boosts}; }));
  return P;
}

// what every Pokémon looks like at (k, p), the arena of that moment, and the clock its effects run on
export function pose(T, k, p) {
  const st = T.steps[k], S = T.boards[k], N = T.boards[k + 1], plan = T.plans[k], ms = p * plan.dur;
  const P = {board: p < .5 ? S : N, slots: p < .5 ? T.slots[k] : T.slots[k + 1], arena: (ms < plan.arenaAt || !p ? T.arenas[k] : T.arenas[k + 1]) || NO_ARENA, ms,
             cues: p > 0 && p < 1 ? plan.cues : []};
  S.forEach((team, s) => team.forEach((m, i) => {
    const id = s + ',' + i, n = N[s][i], d = T.downAt[id], g = T.guards[id];
    const q = P[id] = {m: p < .5 ? m : n, hp: m.hp, lag: m.hp, fade: d != null && d <= k ? 1 : 0, glow: 0, hop: 0, shake: 0, flash: 0,
      pop: null, leave: 0, enter: 1, x: 0, y: 0,
      ring: g != null && (g < k || (g === k && p === 1)) && k < T.eot && (T.open || !(k === T.steps.length - 1 && p === 1)) ? 1 : 0, ringhit: 0,
      status: ms >= (plan.statusAt[id] ?? .5 * plan.dur) ? n.status : m.status,
      boosts: ms >= (plan.boostsAt[id] ?? .5 * plan.dur) ? n.boosts : m.boosts};
    for (const {at, len, to, late} of plan.hp[id] || []) {
      q.hp = lerp(q.hp, to, ease(seg(ms, at, at + len)));
      q.lag = lerp(q.lag, to, ease(seg(ms, at + late, at + len + late)));
    }
    if (p >= 1) q.hp = q.lag = n.hp;
  }));
  const amount = (mon, v) => (mon[0] ? `${hpPercent(v, N[mon[0]][mon[1]].max)}%` : v);       // theirs in percent, as on the board
  const words = c => (c.change != null ? `${c.change < 0 ? '−' : '+'}${amount(c.mon, Math.abs(c.change))}${c.crit ? ' crit' : ''}${c.why ? ' ' + c.why : ''}`
    : c.text || OUT[c.out] || c.out);
  for (const c of P.cues) {
    const q = c.mon && P[key(c.mon)], x = seg(ms, c.at, c.at + c.len), live = ms >= c.at && ms <= c.at + c.len;
    if (c.kind === 'tag') { q.glow = seg(ms, 0, 120); q.tagged = live; }
    if (c.kind === 'guard') q.ring = Math.max(q.ring, x);
    if (!live) continue;
    if (c.kind === 'float') q.pop = {text: words(c), cls: c.cls, o: Math.min(1, x * 8, (1 - x) * 4), y: ease(Math.min(1, x * 2))};
    else if (c.kind === 'arrows') q.pop = {text: c.stats.map(([stat, v]) => boostText(stat, v)).join('  '), cls: c.dir > 0 ? 'up' : 'down', o: Math.min(1, x * 8, (1 - x) * 4), y: ease(Math.min(1, x * 2))};
    else if (c.kind === 'shake') q.shake = Math.sin(Math.PI * x);
    else if (c.kind === 'hop') q.hop = Math.sin(Math.PI * x);
    else if (c.kind === 'lunge') q.lunge = {to: c.to, reach: Math.sin(Math.PI * x)};
    else if (c.kind === 'guardhit') q.ringhit = Math.sin(Math.PI * x);
    else if (c.kind === 'burst') q.flash = Math.sin(Math.PI * x);
  }
  if (st.k === 'leads') st.mons.forEach(mon => { P[key(mon)].enter = ease(seg(p, .4, 1)); });
  if (st.k === 'switch') {
    P[st.side + ',' + st.in].enter = ease(seg(p, .4, 1));
    if (st.out != null) P[st.side + ',' + st.out].leave = ease(seg(p, 0, .45));
  }
  if (st.k === 'faint') P[key(st.mon)].fade = ease(seg(p, 0, .8));
  return P;
}
