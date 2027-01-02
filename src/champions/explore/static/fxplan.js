// The effects of one step (041), as cues on a clock: {kind, at, len, ...} in ms from the step's start. Pure: it reads the
// step and the boards on each side of it and works out no battle rule. pose.js reads the clock, fx.js draws the cues, so
// any moment can be drawn on its own and the scrub bar, pause and back all work.
const key = ([s, i]) => s + ',' + i;
const LUNGE = 276;                                    // ms, there and back: the hit lands halfway, at its peak
const FIXED = {leads: 1500, switch: 1500, faint: 900};

// the effects that fit on a Pokémon's one line of tags, `room` letters long, and the rest. The newest always shows (055)
export function fitted(effects, room) {
  const all = effects || [], long = some => some.reduce((n, e) => n + e.length + 3, 0);
  let from = 0;
  while (from < all.length - 1 && long(all.slice(from)) + (from ? 5 : 0) > room) from++;        // 5: the tag that counts the rest
  return {shown: all.slice(from), rest: all.slice(0, from)};
}

// st: the step. S, N: the boards before and after. A, B: the arenas before and after.
// -> {dur, cues, hp: {id: [{at, len, to}]}, statusAt: {id: ms}, boostsAt: {id: ms}, arenaAt: ms}
export function planStep(st, S, N, A, B) {
  const cues = [], hp = {}, statusAt = {}, boostsAt = {}, clock = {}, level = {};
  const on = mon => S[mon[0]][mon[1]], after = mon => N[mon[0]][mon[1]];
  const cue = (kind, at, len, more) => { cues.push({kind, at, len, ...more}); return at + len; };
  const now = (mon, t = 0) => (clock[key(mon)] = Math.max(clock[key(mon)] || 0, t));     // when this Pokémon is free
  const hold = (mon, t) => { clock[key(mon)] = t; return t; };
  // HP slides by `change`, with the shake and the number of a hit or the number of a heal
  const slide = (mon, change, at, {len = 480, crit = false, why = ''} = {}) => {
    const id = key(mon), from = level[id] ?? on(mon).hp, to = Math.max(0, Math.min(on(mon).max, from + change));
    level[id] = to;
    (hp[id] = hp[id] || []).push({at, len, to, late: 260});
    if (change < 0) cue('shake', at, Math.min(len, 380), {mon});
    cue('float', at, Math.max(len, 600), {mon, change, crit, why, cls: change < 0 ? 'dmg' : 'up'});
    return at + len;
  };
  const word = (mon, out, at) => cue('float', at, 800, {mon, out, cls: 'out'});
  const used = (mon, item, at, heal) => {
    cue('item', at, 900, {mon, item});
    return heal ? slide(mon, heal, at + 560, {why: ''}) : at + 900;
  };
  let arenaAt = 0;

  if (st.k === 'move') {
    const same = mon => key(mon) === key(st.user);
    const hits = st.hits.filter(h => !same(h.mon)), attack = st.move.cat !== 'status';
    cue('tag', 0, 1100, {mon: st.user, text: st.move.move, type: st.move.type});
    let land = 380;
    if (attack && hits.length) {                              // one lunge, between those across from it: they all take it at its peak
      const across = hits.filter(h => h.mon[0] !== st.user[0]);
      land = 160 + LUNGE / 2;
      cue('lunge', 160, LUNGE, {mon: st.user, to: (across.length ? across : hits).map(h => h.mon)});
    } else if (!st.guard) cue('hop', 60, 320, {mon: st.user});
    arenaAt = land;
    const eaten = (st.effects || []).filter(e => e.used), told = new Set();
    for (const h of hits) {
      let t = now(h.mon, land);
      if (h.out !== 'hit') {
        if (h.out === 'protected') cue('guardhit', t, 420, {mon: h.mon});
        word(h.mon, h.out, t);
        if (!h.dmg) { hold(h.mon, t + 500); if (!h.heal) continue; }
      }
      const parts = h.dmg ? h.each || [h.dmg] : [], len = parts.length > 1 ? 260 : 480;
      for (let n = 0; n <= parts.length; n++) {
        for (const e of eaten.filter(x => key(x.mon) === key(h.mon) && !told.has(x) && (x.after === n || n === parts.length))) {
          told.add(e);
          t = used(e.mon, e.used, t, e.heal);
        }
        if (n < parts.length) t = slide(h.mon, -parts[n], t, {len, crit: !!h.crit && n === parts.length - 1});
      }
      if (h.heal) t = slide(h.mon, h.heal, t);
      hold(h.mon, t);
    }
    const settled = Math.max(land, ...Object.values(clock));
    if (st.failed) word(st.user, 'failed', land);
    else if (st.guard) cue('guard', 200, 420, {mon: st.user});
    else if (st.aim) {
      const from = ['weather', 'terrain', 'room'].some(k => (A[k] || {}).id !== (B[k] || {}).id);
      if (!from) cue('wash', land, 900, {where: st.aim === 'side' ? st.user[0] : st.aim === 'foe' ? 1 - st.user[0] : 'field', type: st.move.type});
    }
    for (const h of st.hits.filter(x => same(x.mon))) {              // Recover: its own HP is the hit
      if (h.dmg) hold(st.user, slide(st.user, -h.dmg, now(st.user, land)));
      if (h.heal) hold(st.user, slide(st.user, h.heal, now(st.user, land)));
    }
    for (const e of eaten.filter(x => !told.has(x))) hold(e.mon, used(e.mon, e.used, now(e.mon, settled), e.heal));
    for (const e of (st.effects || []).filter(x => !x.used)) {
      if (e.dmg) hold(e.mon, slide(e.mon, -e.dmg, now(e.mon, settled)));
      if (e.heal) hold(e.mon, slide(e.mon, e.heal, now(e.mon, settled)));
    }
    for (const e of st.self) hold(st.user, slide(st.user, e.dmg ? -e.dmg : e.heal, now(st.user, settled), {why: e.why}));
  } else if (st.k === 'ability') {
    if (st.mon) cue('tag', 0, 1100, {mon: st.mon, text: st.ability, ability: true});
    st.blocked.forEach(mon => word(mon, 'blocked', 420));
    [...st.boosts.map(b => b[0]), ...st.blocked].forEach(mon => now(mon, 420));
  } else if (st.k === 'cant') {
    cue('shake', 100, 400, {mon: st.mon});
    cue('float', 100, 850, {mon: st.mon, text: st.why, cls: 'out'});
  } else if (st.k === 'residual') {
    hold(st.mon, slide(st.mon, st.dmg ? -st.dmg : st.heal, 220, {why: st.why}));
  } else if (st.k === 'faint') {
    cue('float', 40, 860, {mon: st.mon, text: 'fainted', cls: 'out'});
  } else if (st.k === 'note') {
    if (st.ability) { cue('tag', 0, 1100, {mon: st.mon, text: st.ability, ability: true}); arenaAt = 380; }
    if (st.over) cue('say', 0, 1500, {text: st.text});
    if (st.used) hold(st.mon, used(st.mon, st.used, 100));
    if (st.mega) cue('burst', 0, 900, {mon: st.mon});
  }

  // what the arena gained or lost
  const moved = kind => (A[kind] || {}).id !== (B[kind] || {}).id;
  if (moved('weather')) cue('weather', arenaAt, 1500, {from: (A.weather || {}).id, to: (B.weather || {}).id});
  if (moved('terrain') && B.terrain) cue('wash', arenaAt, 1000, {where: 'field', field: B.terrain.id});
  if (moved('room')) cue('twist', arenaAt, 900, {back: !B.room});

  // whatever else changed between the boards, on those who stayed on the field: a status lands, a stat's arrows rise or
  // fall, and HP no part of the step named slides too
  N.forEach((team, s) => team.forEach((m, i) => {
    const mon = [s, i], was = S[s][i], id = key(mon);
    if (m.slot == null || was.slot !== m.slot || st.k === 'switch' || st.k === 'leads') return;
    if (m.hp !== (level[id] ?? was.hp)) hold(mon, slide(mon, m.hp - (level[id] ?? was.hp), now(mon, 200)));
    if (m.hp <= 0) return;
    if (m.status !== was.status) {
      const at = now(mon, st.k === 'move' ? arenaAt : 100);
      if (m.status) {
        statusAt[id] = at + 800;                               // its chip takes over
        hold(mon, cue('status', at, 1100, {mon, status: m.status}));
      } else statusAt[id] = at;
    }
    const stats = [...new Set([...Object.keys(was.boosts || {}), ...Object.keys(m.boosts || {})])]
      .map(stat => [stat, ((m.boosts || {})[stat] || 0) - ((was.boosts || {})[stat] || 0)]).filter(([, c]) => c);
    for (const dir of [1, -1]) {
      const some = stats.filter(([, c]) => Math.sign(c) === dir);
      if (!some.length) continue;
      const at = now(mon, st.k === 'move' ? arenaAt : 200);
      boostsAt[id] = boostsAt[id] ?? at + 200;
      hold(mon, cue('arrows', at, 850, {mon, dir, n: Math.max(...some.map(([, c]) => Math.abs(c))), stats: some}));
    }
  }));
  const end = Math.max(0, ...cues.map(c => c.at + c.len));
  return {dur: Math.max(FIXED[st.k] || 0, end + 120, 900), cues, hp, statusAt, boostsAt, arenaAt};
}
