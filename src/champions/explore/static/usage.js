// The catalog the server sent (what can be picked, and how common it is), and drawing by it. A draw is only ever a
// proposal: it lands in the draft, and the server's preview says what it makes of it.
import {D} from './chips.js';

export const {usage: USAGE, moves: MOVES, abilities: ABILITIES, items: ITEMS, natures: NATURES, pool: POOL, warnings: WARNINGS} = D.catalog;
export const SPECIES = D.catalog.species;
export const SP = Object.fromEntries(SPECIES.map(s => [s.id, s]));
const CAN_MOVE = new Set(D.catalog.can.moves), CAN_ABILITY = new Set(D.catalog.can.abilities), CAN_ITEM = new Set(D.catalog.can.items);
const STONES = new Set(SPECIES.flatMap(s => Object.keys(s.stones)));
export const NO_SP = '0/0/0/0/0/0';
const STAT_ORDER = ['hp', 'atk', 'def', 'spa', 'spd', 'spe'];

export const speciesName = id => (SP[id] ? SP[id].name : id);
export const moveName = id => (MOVES[id] ? MOVES[id].move : id);
export const abilityName = id => (ABILITIES[id] ? ABILITIES[id].name : id);
export const itemName = id => (id ? (ITEMS[id] ? ITEMS[id].name : id) : null);
export const natureName = n => n[0].toUpperCase() + n.slice(1);
export const points = sp => String(sp || NO_SP).split('/').map(Number);
export const spreadText = sp => points(sp).map((v, j) => (v ? `${v} ${j ? D.stats[STAT_ORDER[j]] : 'HP'}` : ''))
  .filter(Boolean).join(' / ') || 'no stat points';

export const okMove = id => CAN_MOVE.has(id);
export const okAbility = id => CAN_ABILITY.has(id);
// a Mega Stone is offered only to its own species, and only if the engine takes the form it leads to
export const ownItem = (species, id) => !STONES.has(id) || id in SP[species].stones;
export const okItem = (species, id) => !id || CAN_ITEM.has(id) || SP[species].stones[id] === true;
export const learns = (species, id) => SP[species].learn.includes(id);
export const usageOf = species => USAGE[species] || {moves: {}, tail: {}, items: {}, abilities: {}, natures: {}, spreads: {}};

const weighted = pairs => {                        // one key of [[key, weight]], drawn in proportion to its weight
  let r = Math.random() * pairs.reduce((a, [, w]) => a + w, 0);
  for (const [x, w] of pairs) if ((r -= w) < 0) return x;
  return pairs.length ? pairs[pairs.length - 1][0] : undefined;
};
// where a drawn move comes from: its common moves, then Pikalytics' longer list, then anything it can learn
function movePool(species, skip) {
  const u = usageOf(species), fits = ([id]) => okMove(id) && learns(species, id) && !skip.includes(id);
  const any = SP[species].learn.map(id => [id, 1]).filter(fits);
  return [Object.entries(u.moves).filter(fits), Object.entries(u.tail).filter(fits), any].find(p => p.length) || [];
}
export const drawMove = (species, skip) => weighted(movePool(species, skip));
function drawMoves(species) {                      // 4 moves, drawn without replacement by how often they're run
  const out = [];
  for (let id = drawMove(species, out); id && out.length < 4; id = drawMove(species, out)) out.push(id);
  return out;
}
export function bestAbility(species, draw = false) {
  const used = Object.entries(usageOf(species).abilities).filter(([a]) => okAbility(a) && SP[species].abilities.includes(a));
  if (used.length) return draw ? weighted(used) : used[0][0];
  return SP[species].abilities.find(okAbility) || 'noability';
}
export const drawItem = species => weighted(Object.entries(usageOf(species).items)
  .filter(([i]) => okItem(species, i) && ownItem(species, i))) || null;
// the data lists natures and spreads separately, so a pair that clashes is drawn again: a nature lowering a stat that
// holds 20+ points, or raising an attacking stat with none while the other has 20+ (Modest on 32 Atk and no SpA)
export function fits(nature, sp) {
  const shift = NATURES[nature], v = points(sp);
  if (!shift) return true;
  const [up, down] = shift, other = {1: 3, 3: 1}[up];
  return v[down] < 20 && !(other && v[up] === 0 && v[other] >= 20);
}
export function drawSpread(species) {
  const u = usageOf(species), natures = Object.entries(u.natures), spreads = Object.entries(u.spreads);
  if (!spreads.length) return {nature: 'hardy', sp: NO_SP};
  for (let t = 0; t < 40; t++) {
    const nature = weighted(natures) || 'hardy', sp = weighted(spreads);
    if (fits(nature, sp)) return {nature, sp};
  }
  return {nature: 'hardy', sp: weighted(spreads)};
}
export const commonSet = species => ({species, moves: drawMoves(species), ability: bestAbility(species, true),
  item: drawItem(species), ...drawSpread(species)});
export const drawSpecies = skip => weighted(POOL.filter(([species]) => !skip.includes(species)));
