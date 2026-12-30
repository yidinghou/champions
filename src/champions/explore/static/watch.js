// A game's turn screen (040): the board (field.js, put in #board by the page), the logger under it, and the turn log down
// the right in its parts. It takes what new.js knows and only draws; watch.css styles it, under .w.
import {esc, sprite} from './chips.js';

// the turn log: the turns before as one line each, then this one in its three parts
function log(v) {
  const past = v.past.map(p => `<details class="w-past" ${p.open ? 'open' : ''} data-rate="turn log: a past turn"><summary><span class="w-tn">Turn ${p.turn}</span><span class="w-sps">${p.sprites.map(sprite).join('')}</span><span class="w-k">${p.count ?? p.lines.length} line${(p.count ?? p.lines.length) === 1 ? '' : 's'}</span></summary><div class="w-lines">${p.lines.join('')}</div></details>`).join('');
  const part = (name, lines, on) => `<div class="w-part ${on ? 'now' : ''}" data-rate="turn log: ${esc(name.toLowerCase())}"><div class="w-ph">${name}</div>${lines.length ? lines.join('') : '<div class="w-none">–</div>'}</div>`;
  const c = v.cur;
  const now = c ? `<div class="w-cur"><div class="w-ch">Turn ${c.turn} · open <b>${c.count}</b> line${c.count === 1 ? '' : 's'}</div>${
    c.parts.map(p => part(...p)).join('')}</div>` : '';
  return `<aside class="w-log" data-rate="turn log"><div class="w-lt">Turn log <span class="legend"><span class="ent">Pokémon</span><span class="act">action</span><span class="fxt st-note">status · effect</span></span></div>${past}${now}</aside>`;
}
export function watchScreen(v) {
  return `<div class="w ${v.mx ? 'mx' : ''}"><div class="w-main">
      <div id="board"></div>
      <section class="w-entry" data-rate="logger"><div id="choose" class="w-choose"></div></section>
      ${v.mxHtml || ''}
    </div>${log(v)}</div>`;
}
