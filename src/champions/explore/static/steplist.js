// The turn log's rows, one per step.
import {D, PLAYER, esc, pct, sprite, typeColor} from './chips.js';
import {OUT, boostText} from './pose.js';
import {noteFor, hitNoteFor, abilityCalled} from './closed.js';
import {baseName} from './reader.js';

const first = n => D.names[n - 1].split(' ')[0];
const named = text => (D.names ? text.replace(/\(P([12])\)/g, (_, n) => `(${first(n)})`).replace(/\bP([12])'s\b/g, (_, n) => `${first(n)}'s`) : text);

const STAT = {'Attack': 'Atk', 'Defense': 'Def', 'Sp. Atk': 'SpA', 'Sp. Def': 'SpD', 'Speed': 'Spe', 'accuracy': 'Acc', 'evasiveness': 'Eva'};
// "Charizard (JoeUX9)'s Attack fell by 1 (stage -1)" reads "Charizard Atk −1"; the player in brackets goes
// a field effect going up is its name and how long: "Trick Room · 5 turns"
const brief = text => text
  .replace(/^.* twisted the dimensions! \(Trick Room, (\d+) turns\)$/, 'Trick Room · $1 turns')
  .replace(/^The weather turned to (?:a )?(.+)! \((\d+) turns\)$/, (_, w, k) => `${w[0].toUpperCase()}${w.slice(1)} · ${k} turns`)
  .replace(/^(.+) covers the battlefield! \((\d+) turns\)$/, '$1 · $2 turns').replace(/^(.+) is up on .+ \((\d+) turns\)$/, '$1 · $2 turns')
  .replace(/ \((?:P[12]|[^()]+)\)(?='s\b| )/g, '').replace(/^((?:.+ )?(?:transformed into|attack came for) .+) \([^()]+\)$/i, '$1')
  .replace(/'s (Attack|Defense|Sp\. Atk|Sp\. Def|Speed|accuracy|evasiveness) (rose|fell)(?: sharply| drastically| severely)? by (\d+)(?: \(stage [+-]?\d+\))?/g,
           (_, s, way, k) => ` ${STAT[s]} ${way === 'rose' ? '+' : '−'}${k}`)
  .replace(/ \(stage [+-]?\d+\)/g, '');
// ---- a row (045): who, the move, then each target in a box of its side's colour with what it took ----
// A partner's box is dashed and goes on a row of its own; a move on the user itself shows only what it did. Names are for the
// hover and for screen readers. What wasn't said, and what a closed sheet learned from it, waits in .det until the hover.
const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
const STATUS_WORD = [[/^was burned$|^is burned$/, 'burned'], [/^(is|was) paralyzed.*/, 'paralyzed'], [/^fell asleep.*/, 'asleep'], [/^(is|was) (badly )?poisoned.*/, 'poisoned']];
// What the move's own name, or the board, already says isn't said again (the owner, 2026-12-30): Protect's bracing, a stance changing
const IMPLIED = [/ braced behind Protect$/, / protected itself\b/, / changed to (Blade|Shield) Forme!$/, /'s perish count fell to [1-3]$/];
const HEARD = / is hearing Perish Song \(it faints in 3 turns\)$/;
const implied = text => IMPLIED.some(r => r.test(text));
const terse = t => t.replace(/^.*can't use [^:]+: (.*)$/, 'failed · $1').replace(/^and (.+) switched places$/, 'swapped places with $1')
  .replace(/Disguise took the hit and was busted/, 'Disguise busted').replace(/^Emergency Exit: it retreats$/, 'Emergency Exit');
const cause = why => abilityCalled(why) || why;      // "rough skin", as a cause is written, back to the ability's name
const isAt = (a, b) => !!a && !!b && a[0] === b[0] && a[1] === b[1];
const plainNote = st => !st.mega && !!st.text && !['move', 'switch', 'leads', 'ability', 'faint', 'cant', 'residual'].includes(st.k);
// a step whose row stays, unseen, for the player to count: one that only repeats its move, and a knock-out said on the hit that did it
export function unseen(steps, n) {
  const st = steps[n];
  if (st.k !== 'faint') return plainNote(st) && implied(st.text);
  const by = steps.slice(0, n).reverse().find(x => x.k !== 'faint');
  return !!by && by.k === 'move' && by.hits.some(h => h.ko && isAt(h.mon, st.mon) && !isAt(h.mon, by.user));
}
const short = t => { const x = terse(t.trim().replace(/[.!]$/, '')), hit = STATUS_WORD.find(([re]) => re.test(x)); return hit ? hit[1] : x; };
export function stepRow(T, st, n, more = '') {
  if (unseen(T.steps, n)) return `<div class="step lg" data-n="${n}" hidden></div>`;
  const S = T.boards[n], N = T.boards[n + 1], is = isAt;
  // the same Pokémon out on both sides: each is called by its side, as on the typed line (043)
  const name = ([s, i], bd = N) => (bd[1 - s].some(x => x.active && baseName(x.name) === baseName(bd[s][i].name)) ? `${s ? 'Opp' : 'My'} ` : '') + bd[s][i].name;
  const pic = (at, bd = N) => { const m = bd[at[0]][at[1]]; return `<span class="lp" title="${esc(name(at, bd))}">${m.species === '?' ? '<b>?</b>' : sprite(m.look || m.species)}<span class="sr">${esc(name(at, bd))} </span></span>`; };
  const who = (at, bd) => `<span class="lk k${at[0]}">${pic(at, bd)}</span>`;
  const share = ([s, i], v) => pct(v / N[s][i].max);
  const sub = list => (list.length ? `<span class="lsub">${list.map(t => esc(cap(t))).join(' · ')}</span>` : '');
  const val = (text, cls = '') => `<b class="lv ${cls}">${esc(text)}</b> `;
  const box = (at, value, subs, user) => `<span class="lt q${at[0]} ${user && user[0] === at[0] ? 'ally' : ''}">${pic(at)}<span class="lr">${value}${sub(subs)}</span></span>`;
  const mv = (text, type) => `<span class="lm ${type ? '' : 'dim'}" ${type ? `style="--ty:${typeColor(type)}"` : ''}>${esc(text)} </span>`;
  const row = (left, mid, right = '', det = '') => `<div class="step lg ${left ? '' : 'wide'}" data-n="${n}">${left}<span class="lmid">${mid}</span>${right ? `<span class="lts">${right}</span>` : ''}${det || more ? `<div class="det">${det}${more}</div>` : ''}</div>`;
  const lines = groups => groups.filter(g => g.length).map(g => `<span class="ltr">${g.join('')}</span>`).join('');
  if (st.k === 'move') {
    const mine = st.unmodeled ? ['not modeled'] : [], about = new Map(), hits = st.hits.filter(h => !is(h.mon, st.user));
    // each thing that happened goes to the one it happened to: under its box, or under the move for the user
    const tell = (at, text) => { if (is(at, st.user)) mine.push(text); else if (hits.some(h => is(h.mon, at))) { const k = String(at); about.set(k, [...(about.get(k) || []), text]); } else mine.push(at ? `${name(at)} ${text}` : text); };
    const all = [0, 1].flatMap(s => N[s].map((m, i) => [s, i]));
    const read = (text, at = null) => {
      const up = brief(text).match(/^(.+) · (\d+ turns)$/);
      if (up) return mine.push(up[1] === st.move.move ? up[2] : `${up[1]} · ${up[2]}`);
      const m = text.match(/^(.+?) \(P([12])\)('s)? ?(.*)$/), on = m && (all.find(([s, i]) => s === m[2] - 1 && [N[s][i].name, S[s][i].name].includes(m[1])) || null);
      const rest = m ? short(brief(`x${m[3] || ''} ${m[4]}`).replace(/^x(?:'s)? ?/, '')) : short(brief(named(text)));
      tell(on || at, on || !m ? rest : `${m[1]} ${rest}`);
    };
    const own = st.hits.find(h => is(h.mon, st.user));
    if (own && own.dmg) mine.push(`−${share(st.user, own.dmg)}`);
    if (own && own.heal) mine.push(`+${share(st.user, own.heal)}`);
    if (own && own.out !== 'hit') mine.push(OUT[own.out] || own.out);
    for (const e of st.self) mine.push(`${cause(e.why)} ${e.dmg ? '−' + share(st.user, e.dmg) : '+' + share(st.user, e.heal)}`);
    const heard = st.notes.filter(t => HEARD.test(t)), out = N.flat().filter(m => m.slot != null && m.hp > 0).length;      // Perish Song: said once, not for each (055)
    if (heard.length) mine.push(heard.length >= out ? 'Perish 3' : `Perish 3: ${heard.map(t => t.replace(HEARD, '').replace(/ \(P[12]\)$/, '')).join(', ')}`);
    for (const t of st.notes) if (!implied(t) && !HEARD.test(t)) read(t);
    for (const e of st.effects || []) read(e.text, e.mon);
    const boxes = hits.map(h => {
      const subs = [...(h.rolled && h.out === 'hit' ? ['hit'] : []), ...(h.crit ? ['crit'] : []), ...(h.why ? [cause(h.why)] : []), ...(about.get(String(h.mon)) || [])];
      const value = h.ko ? val('KO', 'ko') : h.out !== 'hit' ? val(OUT[h.out] || h.out, 'dim') : h.dmg ? val(`−${share(h.mon, h.dmg)}`) : h.heal ? val(`+${share(h.mon, h.heal)}`, 'up') : subs.length ? val(subs.shift(), 'dim') : '';
      return [h.mon[0] === st.user[0], box(h.mon, value, subs, st.user)];
    });
    const right = lines([boxes.filter(b => !b[0]).map(b => b[1]), boxes.filter(b => b[0]).map(b => b[1])]);
    const took = hits.filter(h => h.ko && h.dmg).map(h => `<div>${esc(name(h.mon))} took ${share(h.mon, h.dmg)}</div>`).join('');
    const notes = st.user[0] === 1 ? noteFor(N[1][st.user[1]].species, st.move.move) : hitNoteFor(st.move.move);
    return row(who(st.user), mv(st.move.move, st.move.type) + (right ? sub(mine) : ''), right || (mine.length ? `<span class="lown">${mine.map(t => esc(cap(t))).join(' · ')}</span>` : ''), took + notes);
  }
  if (st.k === 'switch') {
    const at = [st.side, st.in];
    return st.out != null && !st.replace ? row(who([st.side, st.out], S), mv('switch'), `<span class="lt">${pic(at)}<span class="lr">${val('in', 'dim')}</span></span>`) : row(who(at), mv('sent in'));
  }
  if (st.k === 'leads') return row('', [0, 1].map(s => `<span class="ltr">${mv(`${(D.names || PLAYER)[s]} led`)}${st.mons.filter(m => m[0] === s).map(m => who(m)).join('')}</span>`).join(''));
  if (st.k === 'ability') {
    const by = new Map();
    for (const [m, s, v] of st.boosts) by.set(String(m), {m, t: [...((by.get(String(m)) || {}).t || []), boostText(s, v)]});
    for (const m of st.blocked) by.set(String(m), {m, t: ['blocked']});
    const own = [...by.values()].filter(x => is(x.m, st.mon)).flatMap(x => x.t), rest = [...by.values()].filter(x => !is(x.m, st.mon));
    const boxes = side => rest.filter(x => (!!st.mon && x.m[0] === st.mon[0]) === side).map(x => box(x.m, val(x.t.join(' · ')), [], st.mon));
    return row(st.mon ? who(st.mon) : '', mv(st.ability), lines([boxes(false), boxes(true)]) + (own.length ? `<span class="lown">${own.map(esc).join(' · ')}</span>` : ''));
  }
  if (st.k === 'faint') return row(who(st.mon), mv('fainted'), val('KO', 'ko'));
  if (st.k === 'cant') return row(who(st.mon), mv("couldn't move"), `<span class="lown">${esc(st.why)}</span>`);
  if (st.k === 'residual') return row(who(st.mon), mv(cause(st.why)), val(st.dmg ? '−' + share(st.mon, st.dmg) : '+' + share(st.mon, st.heal), st.dmg ? '' : 'up'));
  if (st.mega && st.mon) return row(who(st.mon), mv('Mega Evolved'));
  const note = brief(named(/ turns\)$/.test(st.text) ? brief(st.text) : st.text).replace(/^.*? \((?:[^)]*)\)(?:'s(?= type is))? /, st.mon ? '' : '$&'));
  const own = st.mon ? `${N[st.mon[0]][st.mon[1]].name} ` : '';                     // its picture already says who ("Spe −1", not "Tyranitar Spe −1")
  return row(st.mon ? who(st.mon) : '', `<span class="lnote">${esc(cap(own && note.startsWith(own) ? note.slice(own.length) : note))}</span>`);
}
