// The list of a turn's steps beside the field, one row per step.
import {D, PLAYER, esc, pct, sprite, typeColor} from './chips.js';
import {OUT, boostText, stepClass} from './pose.js';
import {noteFor, hitNoteFor} from './closed.js';
import {baseName} from './reader.js';

const who_ = s => esc((D.names || PLAYER)[s]);
const first = n => D.names[n - 1].split(' ')[0];
const named = text => (D.names ? text.replace(/\(P([12])\)/g, (_, n) => `(${first(n)})`).replace(/\bP([12])'s\b/g, (_, n) => `${first(n)}'s`) : text);

// A row: one line where it can be, the icon of its kind, then who did what, effects after a dot.
const GLYPH = {switch: '⇄', mega: 'M', faint: '✕', ability: '✦', residual: '◷', cant: '·', note: '', move: '', leads: ''};
const STAT = {'Attack': 'Atk', 'Defense': 'Def', 'Sp. Atk': 'SpA', 'Sp. Def': 'SpD', 'Speed': 'Spe', 'accuracy': 'Acc', 'evasiveness': 'Eva'};
// "Charizard (JoeUX9)'s Attack fell by 1 (stage -1)" reads "Charizard Atk −1"; the player in brackets goes
const brief = text => text
  .replace(/ \((?:P[12]|[^()]+)\)(?='s\b| )/g, '')
  .replace(/'s (Attack|Defense|Sp\. Atk|Sp\. Def|Speed|accuracy|evasiveness) (rose|fell)(?: sharply| drastically| severely)? by (\d+)(?: \(stage -?\d+\))?/g,
           (_, s, way, k) => ` ${STAT[s]} ${way === 'rose' ? '+' : '−'}${k}`)
  .replace(/ \(stage -?\d+\)/g, '');
// 040, the owner's shapes: a Pokémon is a round pill, an action a square chip, a status or effect a hexagon tag
export function fxClass(text) {
  const t = String(text).toLowerCase();
  return /burn/.test(t) ? 'st-brn' : /paraly/.test(t) ? 'st-par' : /poison|toxic/.test(t) ? 'st-psn' : /sleep|asleep/.test(t) ? 'st-slp'
    : /froze|freeze/.test(t) ? 'st-frz' : /confus/.test(t) ? 'st-confused' : /flinch/.test(t) ? 'st-flinch' : /crit/.test(t) ? 'st-crit'
    : /miss|immune|protect|fail|blocked/.test(t) ? 'st-miss' : /\b(atk|def|spa|spd|spe|acc|eva)\b|[+−-]\d/.test(t) ? 'st-stat'
    : /faint|ko\b/.test(t) ? 'st-ko' : /berry|item|ate|restored|leftovers|heal/.test(t) ? 'st-item' : 'st-note';
}
const fxt = text => `<span class="fxt ${fxClass(text)}">${esc(text)}</span>`;
export function stepRow(T, st, n) {
  const S = T.boards[n], N = T.boards[n + 1];
  // the same Pokémon out on both sides: each is called by its side, as on the typed line (043)
  const name = ([s, i], bd = N) => (bd[1 - s].some(x => x.active && baseName(x.name) === baseName(bd[s][i].name)) ? `${s ? 'Opp' : 'My'} ` : '') + bd[s][i].name;
  const mon = ([s, i], bd = N) => { const m = bd[s][i]; return `<span class="ent side${s}">${sprite(m.look || m.species)}<span class="${s ? 'foename' : 'myname'}">${esc(name([s, i], bd))}</span></span>`; };
  const share = ([s, i], v) => pct(v / N[s][i].max);
  const dots = list => (list.length ? `<span class="fxs">${list.map(fxt).join('')}</span>` : '');
  let body, kind = st.k;
  if (st.k === 'move') {
    const hits = st.hits.filter(h => !(h.out === 'hit' && !h.dmg && !h.heal && h.mon[0] === st.user[0] && h.mon[1] === st.user[1]));
    const tg = hits.map(h => `${mon(h.mon)}${h.dmg ? ` <b class="hpv">−${share(h.mon, h.dmg)}</b>` : ''}${h.heal ? ` <b class="hpv up">+${share(h.mon, h.heal)}</b>` : ''}${
      h.out !== 'hit' ? fxt((OUT[h.out] || h.out) + (h.why ? ` · ${h.why}` : '')) : ''}${h.crit ? fxt('crit') : ''}`).join(' ');
    const fx = [...st.self.map(e => `${e.dmg ? '−' + share(st.user, e.dmg) : '+' + share(st.user, e.heal)} ${e.why}`), ...st.notes.map(t => brief(named(t))),
                ...(st.effects || []).map(e => brief(named(e.text)))];
    // a yellow M, as in the MCTS table, on the move of one that Mega Evolved this turn
    const evolved = T.steps.slice(0, n).some(x => x.mega && x.mon && x.mon[0] === st.user[0] && x.mon[1] === st.user[1]);
    body = `${mon(st.user)} ${evolved ? '<sup class="mg">M</sup>' : ''}<span class="cmv act" style="--ty:${typeColor(st.move.type)}">${esc(st.move.move)}</span>${tg ? ` → ${tg}` : ''}${dots(fx)}${
      st.user[0] === 1 ? noteFor(N[1][st.user[1]].species, st.move.move) : hitNoteFor(st.move.move)}`;
  } else if (st.k === 'switch') {
    body = st.out != null && !st.replace ? `${who_(st.side)}: ${mon([st.side, st.out], S)} → <b>${mon([st.side, st.in])}</b>`
      : `${who_(st.side)} sent in <b>${mon([st.side, st.in])}</b>`;
  } else if (st.k === 'leads') {
    body = [0, 1].map(s => `${who_(s)} ${st.mons.filter(m => m[0] === s).map(m => mon(m)).join(' ')}`).join('<span class="fx"> · </span>');
  } else if (st.k === 'ability') {
    body = `${st.mon ? mon(st.mon) + "'s " : ''}${esc(st.ability)}${dots([...st.boosts.map(([m, s, v]) => `${name(m)} ${boostText(s, v)}`),
                                                                       ...st.blocked.map(m => `${name(m)} blocked`)])}`;
  } else if (st.k === 'faint') {
    body = `${mon(st.mon)}${fxt('fainted')}`;
  } else if (st.k === 'cant') {
    body = `${mon(st.mon)}${fxt("couldn't move")}${dots([st.why])}`;
  } else if (st.k === 'residual') {
    body = `${mon(st.mon)}${fxt(st.why)} <b class="hpv ${st.dmg ? '' : 'up'}">${st.dmg ? '−' + share(st.mon, st.dmg) : '+' + share(st.mon, st.heal)}</b>`;
  } else {
    kind = st.mega ? 'mega' : 'note';
    body = st.mega && st.mon ? `${mon(st.mon)}<span class="act mega">Mega Evolved</span>` : `${st.mon ? mon(st.mon) + ' ' : ''}<span class="${st.mon ? 'fx' : ''}">${esc(named(st.text).replace(/^.*? \((?:[^)]*)\) /, st.mon ? '' : '$&'))}</span>`;
  }
  return `<div class="step crow k-${kind} ${stepClass(st)}" data-n="${n}"><span class="num">${n + 1}</span><span class="ci">${GLYPH[kind]}</span><span class="cb">${body}</span></div>`;
}
