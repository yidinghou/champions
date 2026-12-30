// Choosing against the engine (041): my own choices typed as whole lines, read by the same reader as a watched game's
// ("garg eq", "zard mega overheat chomp", "inc sw rilla"). Pure functions: the menu the server sent in, the line's data
// and the option it names out. Every rule (what can be chosen, at whom, who can come in) is the menu's.
const PROTECTS = /^(protect|detect|spikyshield|kingsshield|banefulbunker|silktrap|burningbulwark|obstruct|maxguard|allyswitch)$/;
const uniq = (list, key) => [...new Map(list.map(x => [key(x), x])).values()];
const at = t => (t ? `${t[0]},${t[1]}` : '');
const standing = (board, side) => board[side].filter(m => m.active && m.hp > 0);
const comer = (board, i) => ({name: board[0][i].name, species: board[0][i].species, i});

// the turn as reader.js takes it. said: the slots of mine already chosen for
export function chooseTurn({menu, unusable}, board, said, habits = {}) {
  const mine = menu.map((opts, s) => {
    const m = board[0][opts[0].view.user], uses = opts.filter(o => o.choice.move), moves = uniq(uses, o => o.choice.move).map(({choice, view}) => {
      const all = uses.filter(o => o.choice.move === choice.move);
      const aims = view.target ? uniq(all.map(o => o.choice.target).filter(Boolean), at).map(at) : [];
      const next = uniq(all.filter(o => o.choice.pivot_to != null), o => o.choice.pivot_to).map(o => comer(board, o.choice.pivot_to));
      return {id: choice.move, name: view.move, type: view.type, cat: view.cat, bp: view.bp, protect: PROTECTS.test(choice.move),
        single: aims.length > 1, at: aims.length > 1 ? aims : [], comers: next.length > 1 ? next : []};
    });
    const cant = m.moves.filter(x => !moves.some(y => y.id === x.id) && (unusable[s] || {})[x.id]).map(x => ({id: x.id, name: x.move, type: x.type, why: unusable[s][x.id]}));
    return {side: 0, slot: m.slot, pick: s, name: m.name, species: m.species, hp: m.hp, max: m.max, moves, more: [], cant, items: [], abilities: [],
      comers: uniq(opts.filter(o => o.choice.switch != null), o => o.choice.switch).map(o => comer(board, o.choice.switch)), megaOk: uses.some(o => o.view.mega)};
  });
  const theirs = standing(board, 1).map(m => ({side: 1, slot: m.slot, name: m.name, species: m.species, hp: m.hp, max: m.max, moves: [], more: [], items: [], abilities: [], comers: []}));
  return {choose: true, mons: [...mine, ...theirs], left: mine.filter(m => !said.includes(m.pick)).map(m => [0, m.slot]), habits: habits.words, users: habits.users};
}
// the menu's option a finished line names, as its index, or null
export function optionOf(ev, menu) {
  const same = o => {
    if (ev.kind === 'switch') return o.choice.switch === ev.comer.i;
    if (o.choice.move !== ev.move.id || !!o.view.mega !== !!ev.mega) return false;
    if (ev.move.single && !ev.targets.some(t => at(o.choice.target) === `${t.side},${t.slot}`)) return false;
    return !ev.move.comers.length || o.choice.pivot_to === ev.comer.i;
  };
  const k = menu[ev.who.pick].findIndex(same);
  return k < 0 ? null : k;
}

// who comes in after a faint: the replacements still open, one question for each empty place
const open = (options, chosen) => options.filter(o => chosen.every((c, i) => o.pick[i].switch === c));
export function replaceTurn({options}, board, chosen, habits = {}) {
  const left = open(options, chosen), k = chosen.length;
  if (k >= options[0].pick.length) return null;
  const view = left[0].view[k], down = board[0].find(m => m.name === view.mon) || {}, slot = left[0].pick[k].slot;
  const who = {side: 0, slot, name: view.mon, species: down.species || '', hp: 0, max: down.max, moves: [], more: [], items: [], abilities: [],
    comers: uniq(left, o => o.pick[k].switch).map(o => comer(board, o.pick[k].switch))};
  return {choose: true, sending: who, mons: [who], left: [], habits: habits.words};
}
export const replaceIndex = ({options}, chosen) => options.findIndex(o => o.pick.length === chosen.length && chosen.every((c, i) => o.pick[i].switch === c));
