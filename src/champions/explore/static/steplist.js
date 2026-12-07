// The list of a turn's steps beside the field, one row per step.
import {PLAYER, esc, pct, moveChip} from './chips.js';
import {OUT, boostText, hpColor, stepClass} from './pose.js';
import {chipOf} from './field.js';

export function stepRow(T, st, n) {
  const S = T.boards[n], N = T.boards[n + 1], c = (mon, bd = N) => chipOf(bd, mon, false), mini = mon => chipOf(N, mon);
  const tags = list => list.map(x => `<span class="tag">${esc(x)}</span>`).join('');
  let body, cls = stepClass(st);
  if (st.k === 'leads') {
    body = [0, 1].map(s => `<span class="target lead-line"><span class="tag">${PLAYER[s]} sends in</span>${
      st.mons.filter(m => m[0] === s).map(mini).join('')}</span>`).join('');
  } else if (st.k === 'move') {
    // a user that only "hit" itself (Protect, Sunny Day) is not a target worth listing
    const hits = st.hits.filter(h => !(h.out === 'hit' && !h.dmg && !h.heal && h.mon[0] === st.user[0] && h.mon[1] === st.user[1]));
    body = c(st.user) + moveChip(st.move, hits.length ? 'to' : '') + hits.map(h => {
      const m = N[h.mon[0]][h.mon[1]], f = m.hp / m.max;
      const r = `${
        h.dmg ? `<span class="dmg">&minus;${h.dmg} <small>${pct(h.dmg / m.max)}</small></span>` : ''}${
        h.heal ? `<span class="dmg up">+${h.heal}</span>` : ''}${
        h.out !== 'hit' ? `<span class="badge">${OUT[h.out] || esc(h.out)}${h.why ? ' &middot; ' + esc(h.why) : ''}</span>` : ''}${
        h.crit ? '<span class="badge crit">crit</span>' : ''}${h.ko ? '<span class="badge ko">KO</span>' : ''}`;
      return `<span class="target tcol">${mini(h.mon)}${r ? `<span class="res">${r}</span>` : ''}</span>`;
    }).join('');
    const after = tags(st.self.map(e => `${e.dmg ? '−' + e.dmg : '+' + e.heal} ${e.why}`)) + tags(st.notes);
    if (after) body += `<span class="after">${after}</span>`;
    const effects = (st.effects || []).map(e => `<span class="sub">${mini(e.mon)}<span class="tag">${esc(e.text.replace(/^.*? \(P\d\) /, ''))}</span>${
      e.heal ? `<span class="dmg up">+${e.heal} <small>${pct(e.heal / N[e.mon[0]][e.mon[1]].max)}</small></span>` : ''}${
      e.dmg ? `<span class="dmg">&minus;${e.dmg} <small>${pct(e.dmg / N[e.mon[0]][e.mon[1]].max)}</small></span>` : ''}</span>`).join('');
    if (effects) body += `<span class="subs">${effects}</span>`;
  } else if (st.k === 'switch') {
    const who = PLAYER[st.side], into = mini([st.side, st.in]);
    body = st.out != null && !st.replace ? `<span class="tag">${who} withdrew</span>${chipOf(S, [st.side, st.out])}<span class="tag">and sent in</span>${into}`
      : `<span class="tag">${who} sent in</span>${into}${st.out != null ? '<span class="tag">for the fainted Pokémon</span>' : ''}`;
  } else if (st.k === 'ability') {
    body = `${st.mon ? c(st.mon) : ''}<span class="mv" style="--ty:var(--muted)">${esc(st.ability)}</span><span class="tag">&rarr;</span>${
      st.boosts.map(([mon, s, v]) => `<span class="target">${mini(mon)}<span class="bs ${v > 0 ? 'up' : ''}">${boostText(s, v)}</span></span>`).join('')}${
      st.blocked.map(mon => `<span class="target">${mini(mon)}<span class="badge">Blocked</span></span>`).join('')}`;
  } else if (st.k === 'faint') {
    body = `${c(st.mon)}<span class="badge ko">fainted</span>`;
  } else if (st.k === 'cant') {
    body = `${c(st.mon)}<span class="tag">couldn't move &middot; ${esc(st.why)}</span>`;
  } else if (st.k === 'residual') {
    body = `${c(st.mon)}${st.dmg ? `<span class="dmg">&minus;${st.dmg}</span>` : `<span class="dmg up">+${st.heal}</span>`}<span class="tag">${esc(st.why)}</span>`;
  } else {
    body = `${st.mon ? mini(st.mon) : ''}<span class="tag">${esc(st.text)}</span>`;
    cls += ' note';
  }
  return `<div class="step ${cls}" data-n="${n}"><span class="num">${n + 1}</span>${body}</div>`;
}
