// The timing of a turn: what every Pokémon looks like at a moment of it. It only moves between the boards the server
// sent (the board before the turn, then each step's) and works out no rule. Pokémon are [side, team index].
import {D, SIDE, clamp, typeColor, hpPercent} from './chips.js';

export const seg = (p, a, b) => clamp((p - a) / (b - a), 0, 1);
const ease = x => (x < .5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2);
const lerp = (a, b, x) => a + (b - a) * x;
const bump = (p, a, b) => Math.sin(Math.PI * seg(p, a, b));
export const hpColor = f => (f > .5 ? 'var(--good)' : f > .2 ? 'var(--warn)' : 'var(--bad)');
export const OUT = {protected: 'Protected', immune: 'Immune', missed: 'Missed', blocked: 'Blocked', failed: 'Failed'};
export const boostText = (stat, c) => `${D.stats[stat] || stat} ${c > 0 ? '+' : '−'}${Math.abs(c)}`;
export const key = ([s, i]) => s + ',' + i;
// the colour a step's row and scrub segment take: its side's, or neither when both sides' leads come in
export const stepClass = st => (st.k === 'leads' ? 'both' : SIDE[st.k === 'switch' ? st.side : (st.user || st.mon || [0])[0]]);

const DUR = {move: 1500, self: 950, leads: 1500, switch: 1500, ability: 1300, faint: 900, cant: 950, residual: 1050, note: 1000};
const DRAIN = {move: [.42, .72], residual: [.3, .65]};          // when HP moves within a step (others: .3 - .7)
const NO_ARENA = {weather: null, terrain: null};

// The wires a step draws: from its user or holder to everyone else it names. null if it draws none.
export function arrowsOf(st) {
  const away = (src, dst) => dst.filter(m => key(m) !== key(src));
  if (st.k === 'move') {
    const dst = away(st.user, st.hits.map(h => h.mon));
    return dst.length ? {src: st.user, dst, color: typeColor(st.move.type)} : null;
  }
  if (st.k === 'ability' && st.mon) {
    const dst = away(st.mon, [...st.boosts.map(b => b[0]), ...st.blocked]);
    return dst.length ? {src: st.mon, dst, color: '#8a8a84'} : null;
  }
  return null;
}

const slotsOf = bd => bd.map(team => { const a = []; team.forEach((m, i) => { if (m.slot != null) a[m.slot] = i; }); return a; });

// turn: {before, arena_before, steps}
export function prepTurn(turn) {
  const steps = turn.steps, boards = [turn.before, ...steps.map(s => s.board)];
  const arenas = [turn.arena_before || NO_ARENA, ...steps.map(s => s.arena)];
  const dur = steps.map(st => DUR[st.k === 'move' && !arrowsOf(st) ? 'self' : st.k] || 1000);
  const start = []; let total = 0;
  dur.forEach(d => { start.push(total); total += d; });
  const downAt = {};                                 // the board from which a Pokémon lies fainted
  boards[0].forEach((team, s) => team.forEach((m, i) => { if (m.hp <= 0) downAt[s + ',' + i] = 0; }));
  steps.forEach((st, k) => { if (st.k === 'faint' && !(key(st.mon) in downAt)) downAt[key(st.mon)] = k + 1; });
  return {steps, boards, arenas, slots: boards.map(slotsOf), dur, start, total, downAt};
}

// t (ms into the turn) -> step k at progress p; a boundary belongs to the step just finished, so a pause between
// steps still shows what the last one did
export function locate(T, t) {
  if (t <= 0) return {k: 0, p: 0};
  for (let k = 0; k < T.steps.length; k++) if (t <= T.start[k] + T.dur[k]) return {k, p: (t - T.start[k]) / T.dur[k]};
  return {k: T.steps.length - 1, p: 1};
}

// what every Pokémon looks like at (k, p), and the arena of that moment
export function pose(T, k, p) {
  const st = T.steps[k], S = T.boards[k], N = T.boards[k + 1];
  const P = {slots: p < .5 ? T.slots[k] : T.slots[k + 1], arena: p < .5 ? T.arenas[k] : T.arenas[k + 1], draw: 0};
  S.forEach((team, s) => team.forEach((m, i) => {
    const id = s + ',' + i, n = N[s][i], d = T.downAt[id];
    const q = P[id] = {m: p < .5 ? m : n, hp: m.hp, lag: m.hp, fade: d != null && d <= k ? 1 : 0, boosts: m.boosts,
      status: m.status, glow: 0, hop: 0, shake: 0, flash: 0, pop: null, leave: 0, enter: 1};
    if (n.hp !== m.hp) {
      const [a, b] = DRAIN[st.k] || [.3, .7];
      q.hp = lerp(m.hp, n.hp, ease(seg(p, a, b)));
      q.lag = lerp(m.hp, n.hp, ease(seg(p, a + .15, b + .2)));
    }
    if (p >= .45) { q.boosts = n.boosts; q.status = n.status; }
  }));
  const pop = (mon, text, cls, a) => { P[key(mon)].pop = {text, cls, o: seg(p, a, a + .08), y: ease(seg(p, a, a + .3))}; };
  const amount = (mon, v) => (D.pct ? `${hpPercent(v, N[mon[0]][mon[1]].max)}%` : v);       // a real game shows no HP numbers
  const hitFx = (mon, a) => Object.assign(P[key(mon)], {shake: bump(p, a, a + .2), flash: bump(p, a, a + .12)});
  const actor = mon => Object.assign(P[key(mon)], {glow: seg(p, 0, .1), hop: bump(p, 0, .22)});
  switch (st.k) {
    case 'move':
      actor(st.user); P.draw = seg(p, .1, .4);
      st.hits.forEach(h => {
        if (h.dmg) { hitFx(h.mon, .4); pop(h.mon, `−${amount(h.mon, h.dmg)}${h.crit ? ' crit!' : ''}`, 'dmg', .4); }
        else if (h.heal) pop(h.mon, `+${amount(h.mon, h.heal)}`, 'up', .4);
        else if (h.out !== 'hit') pop(h.mon, OUT[h.out] || h.out, 'out', .4);
      });
      st.self.forEach(e => pop(st.user, e.dmg ? `−${amount(st.user, e.dmg)} ${e.why}` : `+${amount(st.user, e.heal)} ${e.why}`, e.dmg ? 'dmg' : 'up', .62));
      break;
    case 'ability':
      if (st.mon) { actor(st.mon); pop(st.mon, st.ability, 'out', .05); }
      P.draw = seg(p, .15, .42);
      st.boosts.forEach(([mon, stat, c]) => pop(mon, boostText(stat, c), c > 0 ? 'up' : 'down', .42));
      st.blocked.forEach(mon => pop(mon, 'Blocked', 'out', .42));
      break;
    case 'leads':
      st.mons.forEach(mon => { P[key(mon)].enter = ease(seg(p, .4, 1)); });
      break;
    case 'switch': {
      P[st.side + ',' + st.in].enter = ease(seg(p, .4, 1));
      if (st.out != null) P[st.side + ',' + st.out].leave = ease(seg(p, 0, .45));
      break;
    }
    case 'faint':
      P[key(st.mon)].fade = ease(seg(p, 0, .8)); pop(st.mon, 'fainted', 'out', .05);
      break;
    case 'cant':
      Object.assign(P[key(st.mon)], {glow: seg(p, 0, .1), shake: bump(p, .1, .5) * .6}); pop(st.mon, st.why, 'out', .1);
      break;
    case 'residual':
      if (st.dmg) { hitFx(st.mon, .25); pop(st.mon, `−${amount(st.mon, st.dmg)} ${st.why}`, 'dmg', .25); }
      else pop(st.mon, `+${amount(st.mon, st.heal)} ${st.why}`, 'up', .25);
      break;
    case 'note':
      if (st.mon) actor(st.mon);
      break;
  }
  return P;
}
