// The list of a turn's steps beside the field, one row per step.
import {D, PLAYER, esc, pct, moveChip, sprite, typeColor, ICON} from './chips.js';
import {OUT, boostText, hpColor, stepClass} from './pose.js';
import {chipOf} from './field.js';
import {noteFor, hitNoteFor} from './closed.js';

// A change in HP: the number with its share, or in a real game the share alone.
const change = (sign, amount, max) => (D.pct ? `${sign}${pct(amount / max)}` : `${sign}${amount} <small>${pct(amount / max)}</small>`);
const who_ = s => esc((D.names || PLAYER)[s]);
const first = n => D.names[n - 1].split(' ')[0];
const named = text => (D.names ? text.replace(/\(P([12])\)/g, (_, n) => `(${first(n)})`).replace(/\bP([12])'s\b/g, (_, n) => `${first(n)}'s`) : text);

// A real game's row: one line where it can be, the icon of its kind, then who did what, effects after a dot.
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
function lineRow(T, st, n) {
  const S = T.boards[n], N = T.boards[n + 1];
  const mon = ([s, i], bd = N) => { const m = bd[s][i]; return `<span class="ent side${s}">${sprite(m.species)}<span class="${s ? 'foename' : 'myname'}">${esc(m.name)}</span></span>`; };
  const share = ([s, i], v) => pct(v / N[s][i].max);
  const dots = list => (list.length ? `<span class="fxs">${list.map(fxt).join('')}</span>` : '');
  let body, kind = st.k;
  if (st.k === 'move') {
    const hits = st.hits.filter(h => !(h.out === 'hit' && !h.dmg && !h.heal && h.mon[0] === st.user[0] && h.mon[1] === st.user[1]));
    const tg = hits.map(h => `${mon(h.mon)}${h.dmg ? ` <b class="hpv">−${share(h.mon, h.dmg)}</b>` : ''}${h.heal ? ` <b class="hpv up">+${share(h.mon, h.heal)}</b>` : ''}${
      h.out !== 'hit' ? fxt(OUT[h.out] || h.out) : ''}${h.crit ? fxt('crit') : ''}`).join(' ');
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
    body = `${st.mon ? mon(st.mon) + "'s " : ''}${esc(st.ability)}${dots([...st.boosts.map(([m, s, v]) => `${N[m[0]][m[1]].name} ${boostText(s, v)}`),
                                                                       ...st.blocked.map(m => `${N[m[0]][m[1]].name} blocked`)])}`;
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

export function stepRow(T, st, n) {
  if (D.pct) return lineRow(T, st, n);                // a real game
  const S = T.boards[n], N = T.boards[n + 1], c = (mon, bd = N) => chipOf(bd, mon, false), mini = mon => chipOf(N, mon);
  const tags = list => list.map(x => `<span class="tag">${esc(x)}</span>`).join('');
  let body, cls = stepClass(st);
  if (st.k === 'leads') {
    body = [0, 1].map(s => `<span class="target lead-line"><span class="tag">${who_(s)} sends in</span>${
      st.mons.filter(m => m[0] === s).map(mini).join('')}</span>`).join('');
  } else if (st.k === 'move') {
    // a user that only "hit" itself (Protect, Sunny Day) is not a target worth listing
    const hits = st.hits.filter(h => !(h.out === 'hit' && !h.dmg && !h.heal && h.mon[0] === st.user[0] && h.mon[1] === st.user[1]));
    body = c(st.user) + moveChip(st.move, hits.length ? 'to' : '') + hits.map(h => {
      const m = N[h.mon[0]][h.mon[1]], f = m.hp / m.max;
      const r = `${
        h.dmg ? `<span class="dmg">${change('&minus;', h.dmg, m.max)}</span>` : ''}${
        h.heal ? `<span class="dmg up">${D.pct ? change('+', h.heal, m.max) : `+${h.heal}`}</span>` : ''}${
        h.out !== 'hit' ? `<span class="badge">${OUT[h.out] || esc(h.out)}${h.why ? ' &middot; ' + esc(h.why) : ''}</span>` : ''}${
        h.crit ? '<span class="badge crit">crit</span>' : ''}${h.ko ? '<span class="badge ko">KO</span>' : ''}`;
      return `<span class="target tcol">${mini(h.mon)}${r ? `<span class="res">${r}</span>` : ''}</span>`;
    }).join('');
    const mine = N[st.user[0]][st.user[1]].max, amount = v => (D.pct ? pct(v / mine) : v);
    const after = tags(st.self.map(e => `${e.dmg ? '−' + amount(e.dmg) : '+' + amount(e.heal)} ${e.why}`)) + tags(st.notes.map(named));
    if (after) body += `<span class="after">${after}</span>`;
    const effects = (st.effects || []).map(e => `<span class="sub">${mini(e.mon)}<span class="tag">${esc(e.text.replace(/^.*? \(P\d\) /, ''))}</span>${
      e.heal ? `<span class="dmg up">${change('+', e.heal, N[e.mon[0]][e.mon[1]].max)}</span>` : ''}${
      e.dmg ? `<span class="dmg">${change('&minus;', e.dmg, N[e.mon[0]][e.mon[1]].max)}</span>` : ''}</span>`).join('');
    if (effects) body += `<span class="subs">${effects}</span>`;
  } else if (st.k === 'switch') {
    const who = who_(st.side), into = mini([st.side, st.in]);
    body = ICON.switch + (st.out != null && !st.replace ? `<span class="tag">${who} withdrew</span>${chipOf(S, [st.side, st.out])}<span class="tag">and sent in</span>${into}`
      : `<span class="tag">${who} sent in</span>${into}${st.out != null ? '<span class="tag">for the fainted Pokémon</span>' : ''}`);
  } else if (st.k === 'ability') {
    body = `${st.mon ? c(st.mon) : ''}<span class="mv" style="--ty:var(--muted)">${esc(st.ability)}</span><span class="tag">&rarr;</span>${
      st.boosts.map(([mon, s, v]) => `<span class="target">${mini(mon)}<span class="bs ${v > 0 ? 'up' : ''}">${boostText(s, v)}</span></span>`).join('')}${
      st.blocked.map(mon => `<span class="target">${mini(mon)}<span class="badge">Blocked</span></span>`).join('')}`;
  } else if (st.k === 'faint') {
    body = `${c(st.mon)}<span class="badge ko">fainted</span>`;
  } else if (st.k === 'cant') {
    body = `${c(st.mon)}<span class="tag">couldn't move &middot; ${esc(st.why)}</span>`;
  } else if (st.k === 'residual') {
    const max = N[st.mon[0]][st.mon[1]].max, amount = v => (D.pct ? pct(v / max) : v);
    body = `${c(st.mon)}${st.dmg ? `<span class="dmg">&minus;${amount(st.dmg)}</span>` : `<span class="dmg up">+${amount(st.heal)}</span>`}<span class="tag">${esc(st.why)}</span>`;
  } else {
    body = `${st.mega ? ICON.mega : ''}${st.mon ? mini(st.mon) : ''}<span class="tag">${esc(named(st.text))}</span>`;
    cls += ' note';
  }
  return `<div class="step ${cls}" data-n="${n}"><span class="num">${n + 1}</span>${body}</div>`;
}
