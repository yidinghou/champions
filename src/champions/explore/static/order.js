// Where a line belongs in its turn (044). A line has a rank: a switch, then a Mega Evolution, then a move's priority, then
// the end of the turn. Lines of one rank stay in the order I entered them, and I drag them within it. null: a line that
// could be anywhere among the moves (a flinch, "stuck", a move whose priority changed during the turn).
export const SWITCH = 1000, MEGA = 900, END = -1000;
const outer = r => r === SWITCH || r === MEGA || r === END;

// where a new line goes: after everything of its own rank, before the first of a lower one
export function placeAt(ranks, rank) {
  const i = ranks.findIndex(r => (rank == null ? r === END : r != null && r < rank));
  return i < 0 ? ranks.length : i;
}
const passes = (a, b) => (a === b && a !== END) || ((a == null || b == null) && !outer(a) && !outer(b));
// the first and last place line i can be moved to, among lines that stay in their order
export function spots(ranks, i) {
  let lo = i, hi = i;
  while (lo > 0 && passes(ranks[i], ranks[lo - 1])) lo--;
  while (hi < ranks.length - 1 && passes(ranks[i], ranks[hi + 1])) hi++;
  return [lo, hi];
}
export function moved(list, from, to) {
  const out = [...list];
  out.splice(to, 0, ...out.splice(from, 1));
  return out;
}
