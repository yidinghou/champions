// The turn reader (040, rebuilt from the owner's other computer's 035/045/051/062/064/072): a whole line, read at once.
// "char he -10 -30 crit" → who, the move, each target and what it took, the extras. It touches no page: the turn is one
// data object (see read()), so the same code runs in Node for the tests.
//
// A word is read as the best name on offer for where it falls in the line: who, then what it did, then the targets and
// what happened to them. A name matches by its start ("gar"), word by word ("ge fl"), by its initials ("rs"), or with a
// slip or two (1 at 4-6 letters, 2 at 7+; a swap counts as one: "grahcomp"). A word nothing matches is skipped, and says
// why; the rest of the line still reads.

const letters = s => s.toLowerCase().replace(/^mega /, '').replace(/[^a-z0-9]/g, '');
const initials = s => s.toLowerCase().replace(/^mega /, '').split(/[\s-]+/).map(w => w[0] || '').join('');
const SIDE_WORDS = {my: 0, me: 0, mine: 0, their: 1, theirs: 1, op: 1, opp: 1, opps: 1, opponent: 1, foe: 1};
export const baseName = s => (/^mega /i.test(s) ? letters(s).replace(/[xyz]$/, '') : letters(s));      // Mega Charizard Y is still a Charizard

// a stone's Mega by its letter: "mega-x", or "mega" for one without (Garchompite beside Garchompite Z)
export const stoneName = s => (/-[xyz]$/.test(s.form) ? `mega-${s.form.slice(-1)}` : 'mega');

// Damerau-Levenshtein (a swap is one slip)
function slips(a, b) {
  const d = Array.from({length: a.length + 1}, (_, i) => [i, ...Array(b.length).fill(0)]);
  for (let j = 1; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    const c = a[i - 1] === b[j - 1] ? 0 : 1;
    d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c);
    if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
  }
  return d[a.length][b.length];
}
const allowed = n => (n >= 7 ? 2 : n >= 4 ? 1 : 0);
// How well a typed word matches a name: 0 exact, 0.5 all its initials ("fo" = Fake Out, before Focus Blast's start;
// "rs" = Rock Slide), 1 its start or word by word, 2 the start of its initials, 3+ with slips; null: no.
export function score(typed, name) {
  const t = letters(typed), n = letters(name);
  if (!t) return null;
  if (t === n) return 0;
  if (t.length > 1 && t === initials(name)) return 0.5;
  if (n.startsWith(t)) return 1;
  const ts = typed.toLowerCase().trim().split(/\s+/), ws = name.toLowerCase().replace(/^mega /, '').split(/[\s·-]+/).filter(Boolean);
  if (ts.length > 1 && ts.length <= ws.length && ts.every((x, i) => letters(ws[i]).startsWith(letters(x)))) return 1;
  if (t.length > 1 && initials(name).length > 1 && initials(name).startsWith(t)) return 2;
  if (t.length >= 3 && n.includes(t)) return 2;                  // the end of a name: "zard", "chomp"
  const most = allowed(t.length);
  if (!most) return null;
  let best = 99;                                   // against the name's start of about the same length, or the whole name
  for (let L = Math.max(1, t.length - most); L <= Math.min(n.length, t.length + most); L++) best = Math.min(best, slips(t, n.slice(0, L)));
  return best <= most ? 3 + best : null;
}

// ---- the words that aren't names ----
const STATUS = {brn: 'brn', burn: 'brn', burned: 'brn', par: 'par', para: 'par', paralyzed: 'par', slp: 'slp', sleep: 'slp', asleep: 'slp',
  frz: 'frz', frozen: 'frz', psn: 'psn', poison: 'psn', poisoned: 'psn', tox: 'tox', toxic: 'tox'};
const HPWORD = {full: 100, half: 50, green: 75, yellow: 35, red: 12};
const EXTRA = {hit: 'hit', m: 'miss', miss: 'miss', missed: 'miss', immune: 'immune', crit: 'crit', crits: 'crit', critical: 'crit', ko: 'ko', ko_d: 'ko',
  fainted: 'ko', faint: 'ko', fnt: 'ko', flinch: 'flinch', flinched: 'flinch', worked: 'worked', failed: 'failed', fail: 'failed',
  confused: 'confused', confusion: 'confused', snapped: 'snapped', snappedout: 'snapped', hititself: 'stuck',
  me: 'mega', mega: 'mega', sw: 'switch', switch: 'switch', switched: 'switch', stuck: 'stuck', cantmove: 'stuck', couldntmove: 'stuck'};
const GONE = /^(gone|lost|used|over|ended)$/;       // after an item or a field effect: it isn't there any more (052)
// the field as I saw it, whatever the engine makes of the move (052): [what, which]
const FIELD = {rain: ['weather', 'rain'], raining: ['weather', 'rain'], sun: ['weather', 'sun'], sunny: ['weather', 'sun'], sand: ['weather', 'sand'], sandstorm: ['weather', 'sand'],
  snow: ['weather', 'snow'], snowing: ['weather', 'snow'], electricterrain: ['terrain', 'electric'], grassyterrain: ['terrain', 'grassy'], mistyterrain: ['terrain', 'misty'],
  psychicterrain: ['terrain', 'psychic'], trickroom: ['room', 'Trick Room'], tailwind: ['side', 'tailwind'], reflect: ['side', 'reflect'], lightscreen: ['side', 'lightscreen'],
  auroraveil: ['side', 'auroraveil'], veil: ['side', 'auroraveil'], safeguard: ['side', 'safeguard'], stealthrock: ['side', 'stealthrock'], spikes: ['side', 'spikes'], toxicspikes: ['side', 'toxicspikes']};
const HAZARD = /^(stealthrock|spikes|toxicspikes)$/;
// items that show on the one who moves: after a move they're its own, not the target's
const MOVERS = new Set(['lifeorb', 'shellbell', 'expertbelt', 'choiceband', 'choicespecs', 'choicescarf', 'kingsrock', 'muscleband', 'wiseglasses']);
const SOMETHING = /^(something|unknown)$/;          // a move I can't name, or the engine has no name for
const unnamed = () => ({id: null, name: 'something', single: false, spread: null, cat: 'status', unmodeled: true});
const FOX = /^(illusion|disguised)$/;               // "chomp illusion": what looks like Garchomp is Zoroark (042)
const STAT = /^(atk|def|spa|spd|spe|acc|eva)([+-][1-6])$/;

// A number, read for the side it's about: mine in exact HP, theirs in %.
export function hpOf(tok, mine) {
  let m;
  if ((m = tok.match(/^-(\d+)(%?)$/))) return {kind: mine && !m[2] ? 'exactdmg' : 'dmg', v: +m[1]};
  if ((m = tok.match(/^(\d+)%$/))) return {kind: 'pct', v: +m[1]};
  if ((m = tok.match(/^(\d+)\/(\d+)$/))) return {kind: 'exact', v: +m[1], of: +m[2]};
  if ((m = tok.match(/^~(\d+)%?$/))) return {kind: 'pct', v: +m[1], rough: true};
  if ((m = tok.match(/^(\d+)-(\d+)%?$/))) return {kind: 'pct', v: Math.round((+m[1] + +m[2]) / 2), rough: true};
  if ((m = tok.match(/^(\d+)\+%?$/))) return {kind: 'pct', v: Math.round((+m[1] + 100) / 2), rough: true};
  if ((m = tok.match(/^(\d+)$/))) return mine ? {kind: 'exact', v: +m[1]} : {kind: 'pct', v: +m[1]};
  if (tok in HPWORD) return {kind: 'pct', v: HPWORD[tok], rough: tok !== 'full'};
  return null;
}
// a species' own entry, or the one its form goes by when the form has none ("charizard-mega-y"): its own first, since Alolan
// Ninetales comes after Ninetales and learns other moves
export const speciesIn = (list, id) => list.find(s => s.id === id) || list.filter(s => id.startsWith(`${s.id}-`)).sort((a, b) => b.id.length - a.id.length)[0] || null;
const ownSaid = o => !!o.hp || !!o.shown || o.extras.length > 0;
const isNumberish = tok => /^[-~]?\d/.test(tok) || tok in HPWORD;

// ---- the turn ----
// turn = {mons: [{side, slot, name, species, hp, max, moves: [{id, name, single}], more: [{id, name}], items, abilities,
//   comers: [{name, k}], megaOk}], allItems: [{id, name}] (any Pokémon can hold any, 052), down: [{side, name}], left: [[side, slot]] (fastest first),
//   acted and idle: those that have moved and those with no action this turn (054), end: bool,
//   habits: {word: {name: n}}, users: {moveId: {"side,slot": n}}}
// What it returns: {who, move, mega, comer, kind, targets, loose, extras, skipped, refused, parts, want, word, offers}
export function read(text, turn) {
  const ev = readOnce(text, turn), missed = (turn.missed || []).length ? turn.missed : null;
  if (!text.trim() || turn.choose) return ev;
  const spare = readSpare(text, turn, ev);
  if (spare) return spare;
  if (!missed) return ev;
  const at = ([s, l]) => turn.mons.find(m => m.side === s && m.slot === l), words = text.toLowerCase().trim().split(/\s+/), side = SIDE_WORDS[words[0]];
  const first = side == null ? words[0] : words[1] || '';
  const named = list => first.length > 1 && list.map(at).some(m => m && (side == null || m.side === side) && (score(first, m.name) ?? 9) <= 1);
  const standing = turn.end ? turn.mons.filter(m => m.hp !== 0).map(m => [m.side, m.slot]) : turn.left;
  if (!(named(missed) && !named(standing)) && (turn.end ? ev.targets.length : ev.who || ev.offers.length)) return ev;
  // 044: nobody left answers to it, but one knocked out before I said what it did does
  const late = readOnce(text, {...turn, end: false, left: missed});
  return late.who || (!turn.end && late.offers.length) ? Object.assign(late, {late: true}) : ev;
}
// 054: one that has moved can still show an item or an ability, and one with no action this turn (a Tatsugiri that was inside
// Dondozo) whatever I saw it do: kept as a note, which the engine doesn't play. One yet to move is named first
function readSpare(text, turn, ev) {
  const at = ([s, l]) => turn.mons.find(m => m.side === s && m.slot === l), words = text.toLowerCase().trim().split(/\s+/), side = SIDE_WORDS[words[0]];
  const first = side == null ? words[0] : words[1] || '', idle = turn.idle || [], acted = turn.end ? [] : turn.acted || [];
  const named = list => first.length > 1 && list.map(at).some(m => m && (side == null || m.side === side) && (score(first, m.name) ?? 9) <= 1);
  const isIdle = m => idle.some(([s, l]) => s === m.side && l === m.slot);
  // "chomp" is in Garchomp, not its start: taken when nobody yet to move answers to it
  const lost = turn.end || (ev.skipped[0] || {}).word === first || (!ev.who && !ev.offers.length);
  const like = lost && first.length > 2 && [...idle, ...acted].map(at).some(m => m && (side == null || m.side === side) && score(first, m.name) != null);
  if (!(named([...idle, ...acted]) || like) || named(turn.end ? turn.mons.filter(m => m.hp !== 0 && !isIdle(m)).map(m => [m.side, m.slot]) : turn.left || [])) return null;
  if (turn.end && !ev.skipped.length && !ev.refused) return null;      // the end of the turn says it all: its item, its HP
  const left = [...idle, ...acted], bare = m => (left.some(([s, l]) => s === m.side && l === m.slot) ? {...m, moves: [], more: [], comers: [], megaOk: false} : m);
  const out = readOnce(text, {...turn, mons: turn.mons.map(bare), end: false, left, spent: true});
  if (!out.who) return out.refused || out.offers.length ? out : null;      // its name, still being typed
  if (!isIdle(out.who)) return Object.assign(out, {spent: true, want: out.kind ? 'Enter logs it' : 'which item or ability?'});
  if (out.kind === 'reveal' && !out.skipped.length) return Object.assign(out, {want: 'Enter logs it'});
  const saw = out.parts.filter(p => !['who', 'side'].includes(p.what)).map(p => p.word).join(' ');
  return Object.assign(out, {kind: 'note', saw, targets: [], loose: [], reveals: [], field: [], skipped: [], refused: null, want: saw ? 'Enter logs it' : 'what did you see?'});
}
function readOnce(text, turn) {
  const toks = text.toLowerCase().replace(/\s+/g, ' ').trimStart().split(' ');
  let typing = toks[toks.length - 1];             // the word being typed ('' after a space)
  const done = toks.slice(0, -1).filter(Boolean);
  if (typing && /^[-~]?\d/.test(typing)) { done.push(typing); typing = ''; }      // a number fills its slot as it's typed
  const out = {who: null, guess: false, alt: null, move: null, mega: false, comer: null, kind: turn.end ? 'end' : null, targets: [], own: null, loose: [], extras: [],
    reveals: [], field: [], protect: null, skipped: [], refused: null, parts: [], want: turn.end ? 'Enter logs it' : 'who moved?'};
  const st = {side: null, current: null, pending: null, named: null, last: null, set: false};      // named: the last Pokémon after the move; last: the item or field effect “gone” is about; set: “item” was said
  // 041: choosing against the engine (choosing.js): only what I do is said, never what comes of it. sending: who fainted
  const mine = !!turn.choose, fox = !mine && toks.some(w => FOX.test(w));
  if (mine) { out.choose = true; out.want = 'who?'; }
  if (turn.sending) { out.who = turn.sending; out.kind = 'switch'; out.want = 'who comes in?'; }
  const field = turn.mons;
  const habit = (word, name) => ((turn.habits || {})[letters(word)] || {})[name] || 0;
  // a move it hardly ever runs (rare) stands behind its likely ones: "ps" is Psychic, not Power Swap by its initials. Its
  // whole name, or a word I have used for it before, still finds it first; and it comes before a likely move with a slip
  const rank = (word, e, s) => s + (e.what === 'item' && e.x.rare && s > 0 ? 1.6 : 0) + (e.what === 'move' && e.mv.rare && s > 0 && !habit(word, e.name) ? 1.6 : 0);
  // an item that isn't one of its likely ones takes three letters of its name, or a slip in a long word: never its initials
  const far = (word, e, s) => e.what === 'item' && e.x.rare && !st.set && (letters(word).length < 3 || !(s <= 1 && s !== 0.5 || (s === 4 && letters(word).length >= 6)));
  const best = (word, list) => {                     // [entry, score] best first: rank, then habit, then the list's order
    const scored = list.map((e, i) => [e, score(word, e.name), i]).filter(x => x[1] != null && !far(word, x[0], x[1]));
    scored.sort((a, b) => rank(word, a[0], a[1]) - rank(word, b[0], b[1]) || habit(word, b[0].name) - habit(word, a[0].name) || a[2] - b[2]);
    return scored;
  };
  // the same Pokémon on both sides: each is called by its side, "My Charizard" and "Opp Charizard"
  const twins = (a, b) => a.side !== b.side && baseName(a.name) === baseName(b.name);
  const tag = out.tag = m => (field.some(x => twins(x, m)) ? `${m.side ? 'Opp' : 'My'} ${m.name}` : m.name);
  const sideOk = m => st.side == null || m.side === st.side;
  const leftMons = () => fox ? field.filter(m => m.hp !== 0) : (turn.left || []).map(([s, l]) => field.find(m => m.side === s && m.slot === l)).filter(Boolean);
  const target = m => { let t = out.targets.find(x => x.side === m.side && x.slot === m.slot); if (!t) out.targets.push(t = {side: m.side, slot: m.slot, name: m.name, mine: m.side === 0}); return t; };

  // whose item or ability a word is about: the last Pokémon named, else who moved. After a move with targets to name, only
  // what shows on the mover is taken for its own
  const at = x => x && field.find(m => m.side === x.side && m.slot === x.slot);
  const holder = () => at(st.named) || (turn.end ? null : out.who);
  const gearOf = (m, user = false) => {
    if (!m || mine) return [];
    const likely = new Set(m.items.map(x => x.id)), all = [...m.items, ...(turn.allItems || []).filter(x => !likely.has(x.id)).map(x => ({...x, rare: true}))];
    return [...all.filter(x => !user || MOVERS.has(x.id)).map(x => ({name: x.name, what: 'item', x, m})), ...(user ? [] : m.abilities.map(x => ({name: x.name, what: 'ability', x, m})))];
  };
  const aims = () => !!out.move && (out.move.single || !!out.move.spread);
  const gear = () => {
    if (st.set) return gearOf(holder());
    if (!out.move || !aims()) return gearOf(holder());
    const own = st.named && st.named.side === out.who.side && st.named.slot === out.who.slot, on = at(st.named);
    return own ? gearOf(out.who) : [...gearOf(out.who, true), ...gearOf(on).filter(o => o.what !== 'item' || !MOVERS.has(o.x.id))];
  };
  // what can come next, as [{name, what, ...}], for the menu and for reading
  const megas = w => (w.stones || []).length > 1 ? w.stones.map(s => ({name: stoneName(s), what: 'mega', stone: s})) : [{name: 'mega', what: 'mega'}];
  function offers() {
    if (turn.end) return [...field.filter(sideOk).map(m => ({name: m.name, what: 'target', m})), ...gear()];
    if (!out.who) {
      const mons = leftMons().filter(sideOk).map(m => ({name: m.name, what: 'who', m}));
      const seen = new Set(), moves = [];
      for (const m of leftMons().filter(sideOk)) for (const mv of [...m.moves, ...(m.more || [])]) {
        if (seen.has(`${m.side},${m.slot}|${mv.id}`)) continue;
        seen.add(`${m.side},${m.slot}|${mv.id}`); moves.push({name: mv.name, what: 'move', mv, m, sub: tag(m)});
      }
      return [...mons, ...moves];
    }
    const w = out.who;
    if (!out.move && !out.comer && (!out.kind || out.kind === 'reveal')) {
      const acts = [...w.moves.map(mv => ({name: mv.name, what: 'move', mv})), ...(w.more || []).map(mv => ({name: mv.name, what: 'move', mv, sub: 'off its four'}))];
      if (w.comers.length) acts.push({name: 'switch', what: 'switch'});
      if (w.megaOk && !out.mega) acts.push(...megas(w));
      if (mine) return acts;
      if (turn.spent) return gear();
      return [...acts, ...gear(),
        {name: 'flinched', what: 'flinch'}, {name: 'stuck', what: 'stuck', sub: "couldn't move"}];
    }
    if (out.kind === 'switch' && !out.comer) return w.comers.map(c => ({name: c.name, what: 'comer', c}));
    if (out.move && mine) {
      const mv = out.move;
      if (mv.single && !out.targets.length) return field.filter(sideOk).filter(m => mv.at.includes(`${m.side},${m.slot}`)).sort((a, b) => b.side - a.side || a.slot - b.slot).map(m => ({name: m.name, what: 'target', m}));
      if (mv.comers.length && !out.comer) return mv.comers.map(c => ({name: c.name, what: 'comer', c}));
      return w.megaOk && !out.mega ? [{name: 'mega', what: 'mega'}] : [];
    }
    if (out.move) {
      const tg = field.filter(sideOk).filter(m => !(m.side === w.side && m.slot === w.slot) || out.move.self).map(m => ({name: m.name, what: 'target', m}));
      const reveal = gear();
      // who moved, once its target is said: what its recoil left it (078)
      const own = !out.move.self && sideOk(w) && !(out.move.single && !out.targets.length && field.filter(m => m.hp !== 0 && m.side !== w.side).length > 1) ? [{name: w.name, what: 'own', m: w}] : [];
      return [...tg, ...own, ...['miss', 'crit', 'immune', 'ko'].map(n => ({name: n, what: 'extra'})), ...(w.megaOk && !out.mega ? megas(w) : []), ...reveal];
    }
    return [];
  }

  function wantNow() {
    if (turn.end) return 'Enter logs it';
    if (mine) return !out.who ? 'who?' : out.kind === 'switch' ? (out.comer ? '' : 'who comes in?') : !out.move ? 'does what?'
      : out.move.single && !out.targets.length ? 'whom?' : out.move.comers.length && !out.comer ? (out.move.id === 'revivalblessing' ? 'bring back whom?' : 'then who comes in?') : '';
    if (!out.who) return 'who moved?';
    if (out.kind === 'switch' && !out.comer) return 'who came in?';
    if (!out.move && !out.kind) return 'did what?';
    if (out.move && out.move.single && !out.targets.length && out.protect !== 'failed') return 'whom?';
    if (out.stubs && out.stubAt >= 0) return `${tag(out.stubs[out.stubAt])} −?`;
    if (out.own && !ownSaid(out.own)) return `${tag(out.own)}: what’s left?`;
    return out.move ? 'Enter logs it' : '';
  }

  // "me" is Mega after a name ("bl me"). After a move it's my side when one of mine follows ("op char fake out me char")
  const meIsSide = next => {
    if (!out.who) return true;
    if (!out.move) return false;
    if (!out.who.megaOk || out.mega) return true;
    return !!next && field.some(m => m.side === 0 && !(m.side === out.who.side && m.slot === out.who.slot) && (score(next, m.name) ?? 9) <= 1);
  };
  const said = t => (t.extras || []).some(x => ['miss', 'ko', 'immune'].includes(x.what));
  const waiting = () => !!(out.move && out.move.spread) && field.some(m => m.hp !== 0 && !m.protected && !(m.side === out.who.side && m.slot === out.who.slot)
    && (out.move.spread === 'all' || m.side !== out.who.side) && !out.targets.some(t => t.side === m.side && t.slot === m.slot && (t.hp || said(t))));
  function aimAt(m) {                                // a target named: a number waiting is its own, else the next one is
    const t = target(m);
    st.named = t;
    if (st.pending && !t.hp) { const h = hpOf(st.pending.tok, t.mine); if (h) t.hp = h; st.pending = null; st.current = null; }
    else st.current = t;
    if (out.move && out.move.single) {               // what I said before naming its one target is about it: "bl fl -10 crit char"
      for (const l of out.loose) if (l.x) (t.extras ||= []).push(l.x);
      out.loose = out.loose.filter(l => !l.x);
    }
    return t;
  }
  function take(word, span, next) {                        // read one word (or a few, for a name in words); returns words used
    const raw = span.join(' '), one = span[0];
    if (span.length === 2 && EXTRA[one] === 'mega' && out.who && out.who.megaOk && !out.mega) {       // two stones: "zard mega x"
      const stone = (out.who.stones || []).length > 1 && out.who.stones.find(s => s.form.endsWith(`-${span[1]}`));
      if (stone) { out.mega = true; out.stone = stone; out.parts.push({word: raw, as: `Mega ${span[1].toUpperCase()}`, what: 'mega'}); return 2; }
    }
    if (span.length > 1 && EXTRA[one] === 'mega' && out.who && out.who.megaOk && !out.mega) return 0;       // “mega flash …”: mega is a word of its own
    if (span.length === 1) {
      if (one in SIDE_WORDS && (one !== 'me' || meIsSide(next))) { st.side = SIDE_WORDS[one]; out.parts.push({word: one, as: st.side ? 'Opp' : 'My', what: 'side'}); return 1; }
      if (/^(l|r)$/.test(one) && !turn.end && (out.move || !out.who)) {      // the left or right one, as the screen shows them
        if (st.current && !st.bySlot && st.side == null) return 1;              // "chomp l": it's named already
        const side = st.side ?? (out.who ? 1 - out.who.side : null), slot = one === 'l' ? 0 : 1;
        if (side == null) return skip(one, 'left or right of which side? say my or opp');
        const m = (out.who ? field : leftMons()).find(x => x.side === side && x.slot === slot);
        const word = `${side ? 'opp' : 'my'} ${slot ? 'right' : 'left'}`;
        if (!m) return skip(one, out.who ? `nobody is on the ${word}` : `the ${word} one isn't one yet to move`);
        if (!out.who) { out.who = m; out.parts.push({word: one, as: m.name, what: 'who'}); st.side = null; return 1; }
        if (mine && (!out.move.single || out.targets.length || !out.move.at.includes(`${side},${slot}`))) return skip(one, `not one ${out.move.name} can be aimed at`);
        aimAt(m); st.bySlot = true; out.parts.push({word: one, as: m.name, what: 'target'}); st.side = null; return 1;
      }
      if (FOX.test(one) && !mine) {
        if (!out.who || out.move || out.kind) { out.refused = '“illusion” goes after a name: “chomp illusion”, on a line of its own'; return 1; }
        if (!out.who.foxOk) { out.refused = `no Zoroark on ${out.who.side ? 'their' : 'my'} side`; return 1; }
        out.kind = 'illusion'; out.parts.push({word: one, as: 'was Zoroark', what: 'action'}); return 1;
      }
    }
    // 052: an item it holds now or lost, the field as I saw it, and a move the engine has no name for
    if (!mine && span.length === 1 && /^items?$/.test(one) && (out.who || turn.end)) {
      if (!holder()) return skip(one, 'whose item? name it first');
      st.set = true; st.last = null; out.parts.push({word: one, as: 'item', what: 'item'}); return 1;
    }
    if (!mine && span.length === 1 && GONE.test(one) && (st.set || st.last)) {
      if (st.set) {
        const m = holder();
        out.reveals.push({side: m.side, slot: m.slot, species: m.species, kind: 'item', id: null, name: 'item', gone: true}); st.set = false;
        if (out.own && st.named === out.own) out.own.shown = true;
        if (!out.move && !out.kind) out.kind = 'reveal';
      } else if (st.last.what === 'field') st.last.on = false; else st.last.gone = true;
      st.last = null; out.parts.push({word: one, as: 'gone', what: 'item'}); return 1;
    }
    // "sand" is Sandaconda too: the Pokémon while it can be named and hasn't been, the weather after that
    const named = span.length === 1 && offers().some(o => o.what === 'target' && o.m.hp !== 0 && (score(raw, o.name) ?? 9) <= 1 && !out.targets.some(t => t.side === o.m.side && t.slot === o.m.slot));
    const fx = !mine && !named && (out.move || turn.end || (out.kind === 'reveal' && !offers().some(o => o.what === 'move' && letters(o.name) === letters(raw)))) && FIELD[letters(raw)];
    if (fx) {
      const f = {what: 'field', kind: fx[0], name: fx[1], on: true};
      if (f.kind === 'side') {
        f.side = st.side ?? (out.who ? (HAZARD.test(f.name) ? 1 - out.who.side : out.who.side) : null);
        if (f.side == null) { out.refused = `“${raw}”: whose side? say my or opp before it`; return span.length; }
      }
      out.field.push(f); st.last = f; st.side = null; out.parts.push({word: raw, as: raw, what: 'field'}); return span.length;
    }
    if (!mine && !turn.spent && span.length === 1 && out.who && !out.move && !out.kind && (SOMETHING.test(one) || EXTRA[one] === 'failed')) {
      out.move = unnamed();
      if (EXTRA[one] === 'failed') out.protect = 'failed';
      out.parts.push({word: one, as: out.protect || 'something', what: 'move'}); return 1;
    }
    // numbers and HP words, once there's something to say them about
    if (span.length === 1 && isNumberish(one) && !mine && (out.move || turn.end)) {
      const cur = st.current;
      if (cur && !cur.hp) { const h = hpOf(one, cur.mine); if (!h) return skip(one, 'not a number I read'); cur.hp = h; st.current = null; out.parts.push({word: one, as: hpText(h), what: 'hp', on: cur.name}); return 1; }
      if (st.pending) out.loose.push(st.pending);
      st.pending = {tok: one, part: {word: one, as: one, what: 'hp'}};
      out.parts.push(st.pending.part);
      return 1;
    }
    if (span.length === 1) {
      const k = one.replace(/['’]/g, ''), ex = EXTRA[k], stat = one.match(STAT), status = STATUS[k];
      if (ex === 'mega' && out.who && out.who.megaOk && !out.mega) { out.mega = true; out.stone = (out.who.stones || []).find(s => stoneName(s) === 'mega'); out.parts.push({word: one, as: 'Mega', what: 'mega'}); return 1; }
      if (ex === 'switch' && out.who && !out.move && !out.kind) {
        if (!out.who.comers.length) return skip(one, 'no one to switch in');
        out.kind = 'switch'; out.parts.push({word: one, as: 'switch', what: 'switch'}); return 1;
      }
      if (mine && (ex || stat || status) && !['mega', 'switch'].includes(ex) && !best(one, offers()).length) return skip(one, 'the engine plays what comes of it');
      if (!mine && !turn.spent && out.who && !out.move && !out.kind && (ex === 'flinch' || ex === 'stuck')) { out.kind = ex === 'flinch' ? 'flinched' : 'stuck'; out.parts.push({word: one, as: ex === 'flinch' ? 'flinched' : "couldn't move", what: 'action'}); return 1; }
      if (!mine && out.move && (ex === 'worked' || ex === 'failed') && out.move.protect) { out.protect = ex; out.parts.push({word: one, as: ex, what: 'extra'}); return 1; }
      if (!mine && out.move && (ex === 'worked' || ex === 'failed')) { out.protect = ex; out.parts.push({word: one, as: ex, what: 'extra'}); return 1; }      // Sucker Punch, Upper Hand
      if (!mine && (out.move || turn.end) && (['hit', 'miss', 'crit', 'immune', 'ko', 'flinch', 'confused', 'snapped'].includes(ex) || stat || status)) {
        // about the last one named, unless a number typed since waits for its slot ("chomp -10 -30 crit"), or that one has its
        // outcome and another still waits: "ko", "ko" is one each
        const over = ['miss', 'ko', 'immune'].includes(ex), named = st.current || out.targets[out.targets.length - 1] || null;
        const tgt = !named || (st.pending && !st.current) || (over && (said(named) || (named.slotted && named.hp)) && waiting()) ? null : named;
        const what = ex || (stat ? `${stat[1]}${stat[2]}` : status);
        const x = {what, stat: stat ? [stat[1], +stat[2]] : null, status: status || null};
        if (ex === 'hit' && !tgt) { out.parts.push({word: one, as: 'hit', what: 'extra'}); return 1; }      // of nobody named: what the engine expects anyway
        if (tgt) { (tgt.extras ||= []).push(x); if (ex === 'ko' || ex === 'miss' || ex === 'immune') st.current = null; }
        const part = {word: one, as: what, what: 'extra', on: tgt && tgt.name};
        if (!tgt) { if (st.pending && (!out.move || !out.move.single || ex === 'ko')) { out.loose.push(st.pending); st.pending = null; } out.loose.push({x, part}); }
        out.parts.push(part);
        return 1;
      }
    }
    // the mover's own name again ("ga" with Garchomp already in the box) says nothing new: not its Mega Stone
    if (span.length === 1 && out.who && !out.move && !out.kind && score(one, out.who.name) != null && score(one, out.who.name) <= 1
      && !out.who.moves.some(m => (score(one, m.name) ?? 9) <= 1)) {                              // “heatran heat”: Heat Wave, though
      out.parts.push({word: one, as: out.who.name, what: 'who'}); return 1;
    }
    // names: the best on offer for where the line is
    const list = offers().filter(o => !['extra'].includes(o.what) || span.length === 1);
    const hits = best(raw, list);
    if (!hits.length) return 0;
    let [o, sc] = hits[0];
    if (span.length > 1 && one in SIDE_WORDS && sc > 1) return 0;           // "me garchomp" is a side and a name
    const both = st.side == null && ['who', 'target'].includes(o.what) ? hits.filter(([x, s]) => x === hits[0][0] || (x.what === hits[0][0].what && (s === sc || s <= 1) && twins(x.m, hits[0][0].m))) : [];
    if (both.length > 1) {                          // the same name on both sides, and no side said
      if (!out.who) { out.refused = `“${raw}”: which side? ${both.map(([x]) => x.m).sort((a, b) => a.side - b.side).map(tag).join(' or ')}`; return span.length; }
      const rank = ([x]) => (x.m.hp === 0 ? 4 : 0) + (out.targets.some(t => t.side === x.m.side && t.slot === x.m.slot) ? 2 : 0) + (x.m.side === out.who.side ? 1 : 0);
      [o, sc] = both.sort((a, b) => rank(a) - rank(b))[0];                  // a target: the one facing who moved, then the other
    }
    if (span.length > 1 && sc > 4) return 0;          // a name in words: one slip at most,
    if (span.length > 1 && sc >= 3 && span.some(x => letters(x).length < 3)) return 0;      // and only over whole words: "ga rs" is two
    if (o.what === 'who') {
      out.who = o.m; out.parts.push({word: raw, as: o.name, what: 'who'});
    } else if (o.what === 'move' && !out.who) {           // a move alone names who: the one I log it with most, then the fastest
      const users = hits.filter(([x, s]) => x.what === 'move' && s === sc && x.mv.id === o.mv.id).map(([x]) => x.m);
      const count = m => (((turn.users || {})[o.mv.id] || {})[`${m.side}:${m.species}`] || 0);
      users.sort((a, b) => count(b) - count(a));
      out.who = users[0]; out.move = o.mv;
      if (users.length > 1) { out.guess = true; out.alt = users[1]; }
      out.parts.push({word: raw, as: `${o.mv.name} (${users[0].name}${users.length > 1 ? '?' : ''})`, what: 'move'});
    } else if (o.what === 'move') { out.move = o.mv; if (out.kind === 'reveal') out.kind = null; out.parts.push({word: raw, as: o.name, what: 'move'}); }
    else if (o.what === 'switch') { out.kind = 'switch'; out.parts.push({word: raw, as: 'switch', what: 'switch'}); }
    else if (o.what === 'mega') { out.mega = true; if (o.stone) out.stone = o.stone; out.parts.push({word: raw, as: o.stone ? o.name.replace('mega', 'Mega') : 'Mega', what: 'mega'}); }
    else if (o.what === 'comer') { out.comer = o.c; out.parts.push({word: raw, as: o.name, what: 'comer'}); }
    else if (o.what === 'flinch' || o.what === 'stuck') { out.kind = o.what === 'flinch' ? 'flinched' : 'stuck'; out.parts.push({word: raw, as: o.name, what: 'action'}); }
    else if (o.what === 'item' || o.what === 'ability') {
      const on = o.m || out.who;
      const shown = {side: on.side, slot: on.slot, species: on.species, kind: o.what, id: o.x.id, name: o.x.name, ...(st.set && o.what === 'item' ? {set: true} : {})};
      out.reveals.push(shown); st.set = false; st.last = o.what === 'item' ? shown : null;
      if (out.own && on.side === out.own.side && on.slot === out.own.slot) out.own.shown = true;
      if (!out.move && !out.kind) out.kind = 'reveal';
      out.parts.push({word: raw, as: `${on.name}'s ${o.x.name}`, what: o.what});
    } else if (o.what === 'target') {
      const t = aimAt(o.m);
      st.bySlot = false;
      if (raw.endsWith(':')) t.slotted = true;
      out.parts.push({word: raw, as: o.name, what: 'target'});
    } else if (o.what === 'own') {
      if (st.pending) { out.loose.push(st.pending); st.pending = null; }      // a number before its name is a target's
      st.current = out.own ||= {side: o.m.side, slot: o.m.slot, name: o.m.name, species: o.m.species, mine: o.m.side === 0, hp: null, extras: []};
      st.named = out.own;
      out.parts.push({word: raw, as: o.name, what: 'own'});
    } else if (o.what === 'extra') return 0;
    st.side = null;
    return span.length;
  }
  // the menu for the word being typed. A side word alone ("op") shows that side's; each twin goes in with its side
  function menuNow() {
    const list = offers();
    let hits = typing ? best(typing, list).map(([o]) => o) : list;
    const sided = st.side != null;
    if (typing in SIDE_WORDS && (typing !== 'me' || !out.who || out.move)) {
      st.side = SIDE_WORDS[typing];
      hits = [...hits, ...offers().filter(o => ['who', 'target'].includes(o.what) && !hits.some(h => h.m === o.m && h.what === o.what))];
    }
    return hits.map(o => (['who', 'target'].includes(o.what) && tag(o.m) !== o.name ? {...o, label: tag(o.m), say: sided ? o.name : tag(o.m)} : o));
  }
  function skip(word, why) { out.skipped.push({word, why}); out.parts.push({word, as: '', what: 'skipped', why}); return 1; }

  for (let i = 0; i < done.length;) {
    if (out.refused) break;
    let used = 0;
    for (const n of [3, 2, 1]) {                     // a name in words first: "brave bird", "rough skin"
      if (i + n > done.length) continue;
      used = take(done[i], done.slice(i, i + n), done[i + 1] ?? typing);
      if (used) break;
    }
    if (!used) {
      const cant = mine && out.who && !out.move && (out.who.cant || []).find(c => (score(done[i], c.name) ?? 9) <= 2);
      const why = cant ? `${cant.name}: ${cant.why}` : mine ? (!out.who ? 'not one of mine still to choose' : !out.move && !out.kind ? `not something ${out.who.name} can do` : 'nothing more to say here')  : !out.who ? 'not one yet to move' : turn.spent ? `${out.who.name} has moved: only its item or ability can be added` : !out.move && !out.kind ? `not something ${out.who.name} can do` : out.move ? 'not a target, a number or an extra' : 'not read here';
      const item = !mine && letters(done[i]).length > 2 && !field.some(m => (score(done[i], m.name) ?? 9) <= 1) && (turn.allItems || []).some(x => (score(done[i], x.name) ?? 9) <= 1);
      used = skip(done[i], item ? 'whose item? name it first' : why);
    }
    i += used;
  }
  if (st.pending) out.loose.push(st.pending);
  if (!mine && out.who && out.mega && !out.move && !out.kind) out.kind = 'mega';     // "bl me" alone: the Mega Evolution, a line of its own
  // dead targets named: refused (062)
  for (const t of out.targets) if ((field.find(m => m.side === t.side && m.slot === t.slot) || {}).hp === 0) { if (turn.late && !mine) out.fell ||= tag(t); else out.refused ||= `${tag(t)} has fainted`; }      // 044: this turn: the line may go before it did
  for (const d of turn.down || []) if (done.some(w => score(w, d.name) != null && score(w, d.name) <= 1) && !field.some(m => m.name === d.name && m.hp > 0)) out.refused ||= `${d.name} has fainted`;
  // the targets as slots, in screen order (their row first, left to right), each filled in turn: a number typed loose
  // goes to the first slot still open; a named target fills its own
  if (out.move && !out.kind && !mine) {
    const w = out.who, same = (a, b) => a.side === b.side && a.slot === b.slot;
    const others = field.filter(m => m.hp !== 0 && !same(m, w)), foes = others.filter(m => m.side !== w.side);
    // one target, none named: with one foe standing it's that one; with two, both are offered (dashed) to name
    if (out.move.single && !out.targets.length && foes.length === 1 && out.protect !== 'failed') target(foes[0]).implicit = true;
    const failed = out.protect === 'failed', offered = out.move.single && !out.targets.length && !failed;
    const list = failed && !out.loose.length ? [] : out.move.spread === 'foes' ? foes : out.move.spread === 'all' ? others : offered ? [...foes] : [];
    for (const t of out.targets) { const m = field.find(x => same(x, t)); if (m && !list.includes(m)) list.push(m); }
    list.sort((a, b) => b.side - a.side || a.slot - b.slot);
    const stubs = list.map(m => { const t = out.targets.find(x => same(x, m));
      // a protected one took nothing: its slot is filled already, and a loose number passes it by
      if (m.protected && !(t && t.hp)) return {name: m.name, side: m.side, slot: m.slot, species: m.species, mine: m.side === 0, named: true, auto: true, hp: {kind: 'dmg', v: 0}, extras: [{what: 'protected'}]};
      return {name: m.name, side: m.side, slot: m.slot, species: m.species, mine: m.side === 0, named: !!t && !t.implicit, hp: (t && t.hp) || null, extras: t ? [...(t.extras || [])] : []}; });
    if (offered) { out.stubs = stubs; out.stubAt = -1; out.want = 'whom?'; out.word = typing; out.offers = menuNow(); return out; }
    let last = null;
    for (const l of out.loose) {
      const withLast = l.x && last && (['crit', 'flinch', 'confused', 'snapped'].includes(l.x.what) || l.x.status || l.x.stat);
      const s = withLast ? last : stubs.find(x => !x.named && !x.filled);
      if (!s) continue;
      if (l.tok) s.hp = hpOf(l.tok, s.mine); else s.extras.push(l.x);
      if (l.part && !withLast) l.part.of = tag(s);
      if (!withLast) s.filled = true;
      last = s;
    }
    out.stubs = stubs;
    // a status move does no damage: its slots take a miss or an effect, but don't wait for a number
    out.stubAt = out.move.cat === 'status' || failed ? -1 : stubs.findIndex(x => !x.hp && !x.extras.some(e => ['miss', 'ko', 'immune'].includes(e.what)));
  }
  out.want = wantNow();
  out.word = typing;
  out.offers = menuNow();
  return out;
}

// A part of a line, staged by Enter (the owner, 2026-12-30): the words just typed, with each loose number under the name of
// the slot it filled, so a name typed in a later part can't take it ("eq", "-10", then "fari -20"). The colon says the
// slot was named here, not by me: a ko after it is the next one's, but "fari -30 ko" is all Farigiraf's
export const sayName = t => { const [, side, name] = t.match(/^((?:my|opp) )?(.*)$/i); return (side || '').toLowerCase() + letters(name); };
const typedParts = (ev, typed) => {                // the parts those last words were read as, or null
  let n = typed.trim().split(/\s+/).filter(Boolean).length, i = ev.parts.length;
  while (n > 0 && i > 0) n -= ev.parts[--i].word.split(' ').length;
  return n ? null : ev.parts.slice(i);
};
// ⌫ takes back the last term, all its words: "drag dragon darts" leaves "drag " (052). ev: the line read with every word whole
export function dropTerm(ev, text) {
  const t = text.trimEnd(), p = ev.parts[ev.parts.length - 1], w = p && String(p.word).toLowerCase();
  return w && (t.toLowerCase() === w || t.toLowerCase().endsWith(` ${w}`)) ? t.slice(0, t.length - w.length) : t.replace(/\S+$/, '');
}
export const unread = (ev, typed) => (typedParts(ev, typed) || []).filter(p => p.what === 'skipped');
export function staged(ev, typed, who = null) {
  const parts = typedParts(ev, typed), text = parts ? parts.map(p => (p.of ? `${sayName(p.of)}: ` : '') + p.word).join(' ') : typed.trim();
  return who ? `${sayName(ev.tag(who))} ${text}` : text;
}

export function hpText(h) {
  if (!h) return '';
  if (h.kind === 'dmg') return `−${h.v}%`;
  if (h.kind === 'exactdmg') return `−${h.v} HP`;
  if (h.kind === 'exact') return `${h.v}${h.of ? `/${h.of}` : ''} HP`;
  return `${h.rough ? '~' : ''}${h.v}%`;
}
// Is the line ready to log? Why not, if it isn't.
export function ready(ev) {
  if (ev.refused) return ev.refused;
  if (ev.kind === 'end') return '';
  if (ev.choose) {
    if (!ev.who) return 'say who, and what it does';
    if (ev.want) return ev.want === 'whom?' ? `whom? ${ev.offers.map(o => o.label || o.name).join(' or ')}` : ev.want === 'does what?' ? `say what ${ev.who.name} does` : 'say who comes in';
    return '';
  }
  if (!ev.who) return 'say who moved';
  if (ev.kind === 'note') return ev.saw ? '' : `say what you saw ${ev.who.name} do`;
  if (ev.spent && !ev.kind) return `${ev.who.name} has moved: say an item or ability`;
  if (ev.kind === 'switch' && !ev.comer) return `say who came in for ${ev.who.name}`;
  if (['flinched', 'stuck', 'reveal', 'mega', 'illusion'].includes(ev.kind)) return '';
  if (!ev.move && !ev.kind) return `say what ${ev.who.name} did`;
  if (ev.own && !ownSaid(ev.own)) return `${ev.tag(ev.own)}: what has it left? a number, or ko`;
  return '';
}
