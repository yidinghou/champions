// The editor's browser: the rows of what the selected slot can take, most used first. Only what the engine simulates
// can be picked; the rest is counted, and shown only on request.
import {esc, sprite, typeChip, moveChip} from './chips.js';
import {SP, SPECIES, USAGE, MOVES, ABILITIES, ITEMS, WARNINGS, usageOf, okMove, okAbility, okItem, ownItem, fits,
        abilityName, natureName, spreadText} from './usage.js';

const plain = s => String(s).toLowerCase().replace(/[^a-z0-9]/g, '');
const found = (s, query) => plain(s).includes(plain(query));
const accuracy = a => (a === true ? '&mdash;' : a + '%');
const share = (p, tip) => `<span class="use" title="${esc(tip)}">${p >= .005 ? `<i style="width:${Math.min(100, p * 100)}%"></i><b>${Math.round(p * 100)}%</b>` : ''}</span>`;
const percent = p => Math.round((p || 0) * 100);
const NOT_SIMULATED = '<span class="tag">not in the engine</span>';
const sorted = (list, sort, use, name) => list.sort(sort === 'common'
  ? (a, b) => (use(b) || 0) - (use(a) || 0) || name(a).localeCompare(name(b)) : (a, b) => name(a).localeCompare(name(b)));

export function usageSource(species) {
  const u = USAGE[species], age = (WARNINGS.join(' ').match(/(\d+) days old/) || [])[1];
  if (!u) return 'No usage data for this Pokémon.';
  return u.src === 'munchstats' ? `Usage: in-game Battle Data via MunchStats, ${String(u.as_of || '').split(' at ')[0]}${age ? ` (${age} days old)` : ''}.`
    : 'Usage: tournament teams via Pikalytics (MunchStats lacks this Pokémon); its move shares rank moves but run low.';
}

// each gives {rows: [{id, html, off (can't be picked), now (the current pick), cls}], hidden (how many were left out)}
// set: the draft set. name: its Pokémon's name. view: {q, cat, type, sort, all}
export function moveRows(set, name, k, {q, cat, type, sort, all}) {
  const use = usageOf(set.species).moves, taken = new Set(set.moves.filter((m, j) => m && j !== k));
  const match = SP[set.species].learn.filter(id => found(MOVES[id].move, q) && (!cat || MOVES[id].cat === cat) && (!type || MOVES[id].type === type));
  return {hidden: match.filter(id => !okMove(id)).length,
    rows: sorted(match.filter(id => all || okMove(id)), sort, id => use[id], id => MOVES[id].move).map(id => ({
      id, off: !okMove(id) || taken.has(id), now: id === set.moves[k], cls: 'mvrow',
      html: `${moveChip(MOVES[id])}${share(use[id], `on ${percent(use[id])}% of ${name} sets`)}<span class="num">${accuracy(MOVES[id].acc)
        }</span><span class="num">${MOVES[id].pp} PP</span><span class="desc">${esc(MOVES[id].desc)}</span>${
        !okMove(id) ? NOT_SIMULATED : taken.has(id) ? '<span class="tag">in the set</span>' : ''}`}))};
}
export function speciesRows(set, team, {q, sort}) {      // team: the other Pokémon on this side
  const taken = new Set(team), of = id => USAGE[id] || {};
  const list = sorted(SPECIES.filter(x => found(x.name, q)), sort,
    x => (of(x.id).use || 0) + (of(x.id).rank ? 1 / (1000 + of(x.id).rank) : 0), x => x.name);   // by team share, then rank
  return {hidden: 0, rows: list.map(x => ({id: x.id, off: taken.has(x.id), now: x.id === set.species, cls: 'sprow',
    html: `${x.icon ? sprite(x.id) : '<span></span>'}<b>${esc(x.name)}</b><span>${x.types.map(typeChip).join(' ')}</span>${
      share((of(x.id).use || 0) / 100, 'share of tournament teams (Pikalytics)')}<span class="num">${of(x.id).rank ? '#' + of(x.id).rank : ''
      }</span><span class="desc">${x.abilities.map(a => esc(abilityName(a))).join(' / ')}</span>${taken.has(x.id) ? '<span class="tag">on the team</span>' : ''}`}))};
}
export function abilityRows(set, name, {q, all}) {
  const use = usageOf(set.species).abilities;
  const match = [...SP[set.species].abilities, 'noability'].filter(id => found(abilityName(id), q));
  return {hidden: match.filter(id => !okAbility(id)).length,
    rows: sorted(match.filter(id => all || okAbility(id)), 'common', id => (use[id] || 0) - (id === 'noability'), abilityName).map(id => ({
      id, off: !okAbility(id), now: id === set.ability, cls: 'abrow',
      html: `<b>${esc(abilityName(id))}</b>${share(use[id], `on ${percent(use[id])}% of ${name} sets`)}<span class="desc">${
        esc((ABILITIES[id] || {}).desc || '')}</span>${okAbility(id) ? '' : NOT_SIMULATED}`}))};
}
export function itemRows(set, name, {q, sort, all}) {
  const use = usageOf(set.species).items, sp = set.species;
  const match = Object.keys(ITEMS).filter(id => ownItem(sp, id) && found(ITEMS[id].name, q));
  const list = sorted(match.filter(id => all || okItem(sp, id)), sort, id => use[id], id => ITEMS[id].name);
  if (!q || found('no item', q)) list.unshift('');       // "No item" comes first
  return {hidden: match.filter(id => !okItem(sp, id)).length, rows: list.map(id => ({
    id, off: !okItem(sp, id), now: id === (set.item || ''), cls: 'itrow',
    html: `<b>${id ? esc(ITEMS[id].name) : '<span class="none">No item</span>'}</b>${share(use[id], `held by ${percent(use[id])}% of ${name}`)
      }<span class="desc">${esc(id ? ITEMS[id].desc : '')}</span>${okItem(sp, id) ? '' : NOT_SIMULATED}`}))};
}
export const spreadRows = (set, name) => ({hidden: 0, rows: Object.entries(usageOf(set.species).spreads).map(([sp, p]) => ({
  id: sp, off: false, now: sp === set.sp, cls: 'sprd',
  html: `<b>${spreadText(sp)}</b>${share(p, `${percent(p)}% of ${name} spreads`)}<span class="desc">${
    fits(set.nature, sp) ? '' : `clashes with ${natureName(set.nature)}`}</span>`}))});

export const rowsHtml = (list, hi) => list.map((r, j) => `<div class="row ${r.cls} ${j === hi ? 'hi' : ''} ${r.off ? 'off' : ''} ${
  r.now ? 'now' : ''}" data-id="${esc(r.id)}">${r.html}</div>`).join('') || '<div class="empty">Nothing matches.</div>';
