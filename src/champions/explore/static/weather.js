// Weather, terrain and Trick Room on the field (041). What stays while one lasts: a faint shower over the whole field, the
// middle line in the terrain's colour, a dashed frame for Trick Room. The middle line names each with its turns left. The
// names and turns come from the server.
import {esc} from './chips.js';

const SHAPES = {
  sun: '<circle cx="9" cy="9" r="3.6" fill="currentColor"/><path d="M9 1v2.6M9 14.4V17M1 9h2.6M14.4 9H17M3.3 3.3l1.9 1.9M12.8 12.8l1.9 1.9M14.7 3.3l-1.9 1.9M5.2 12.8l-1.9 1.9"/>',
  rain: '<path d="M9 2C12 7 14 9.4 14 11.8a5 5 0 0 1-10 0C4 9.4 6 7 9 2Z" fill="currentColor"/>',
  sand: '<path d="M1.5 5.5H11a2.2 2.2 0 1 0-2-3M1.5 9H14a2.4 2.4 0 1 1-2.2 3.2M1.5 12.5H8"/>',
  snow: '<path d="M9 1.5v15M2.5 5.25l13 7.5M2.5 12.75l13-7.5M6.8 2.8 9 5l2.2-2.2M6.8 15.2 9 13l2.2 2.2"/>',
  room: '<path d="M3 5l12-2v12L3 13Z M3 5v8M9 4v10"/>',
  terrain: '<path d="M2 13c2.5-4 4.5-4 7 0s4.5 4 7 0M2 8c2.5-4 4.5-4 7 0s4.5 4 7 0"/>',
};
export const arenaIcon = (id, x = '') => `<svg viewBox="0 0 18 18" width="18" height="18" ${x} fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round">${SHAPES[id] || SHAPES.terrain}</svg>`;

export const FIELD_COL = {sun: '#f09a00', rain: '#3a7fd0', sand: '#a8823f', snow: '#2fa9b8', electric: '#d1a400', grassy: '#3a9436',
  psychic: '#d93d72', misty: '#cf63c6', trickroom: '#d93d72',
  gravity: '#7a5cc4', magicroom: '#d93d72', wonderroom: '#d93d72', fairylock: '#cf63c6'};
export const STAYS = .22;                             // the shower that stays: as dense as the first, this faint (the owner's pick)
export const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const rnd = (a, b) => a + Math.random() * (b - a);

// the particles of one weather over a w by h field: {cls, x, y, css, ms, frames}
function drops(id, w, h) {
  const out = [], fall = (dx, turn = '') => [{transform: `translate(0, 0) ${turn}`}, {transform: `translate(${dx}px, ${h + 50}px) ${turn}`}];
  if (id === 'rain') for (let i = 0; i < 70; i++) out.push({cls: 'wxrain', x: rnd(0, w + h * .33), y: -24, ms: rnd(420, 620), frames: fall(-(h + 50) * .32, 'rotate(18deg)')});
  if (id === 'sand') for (let i = 0; i < 80; i++) { const z = rnd(2, 5);
    out.push({cls: 'wxgrain', x: -20, y: rnd(0, h), css: `width:${z * 2.4}px;height:${z}px`, ms: rnd(700, 1400), frames: [{transform: 'translate(0, 0)'}, {transform: `translate(${w + 50}px, ${rnd(-30, 30)}px)`}]}); }
  if (id === 'snow') for (let i = 0; i < 46; i++) { const d = rnd(-40, 40);
    out.push({cls: 'wxflake', x: rnd(0, w), y: -24, css: `font-size:${rnd(9, 18)}px`, ms: rnd(2600, 4600),
      frames: [{transform: 'translate(0, 0) rotate(0)'}, {transform: `translate(${d}px, ${h / 2}px) rotate(120deg)`}, {transform: `translate(0, ${h + 50}px) rotate(240deg)`}]}); }
  if (id === 'sun') for (let i = 0; i < 9; i++) out.push({cls: 'wxray', x: (i + rnd(.1, .7)) / 9 * w, y: -30, css: `height:${h * 1.35}px`, ms: rnd(2400, 4200),
    frames: [{transform: 'rotate(16deg)', opacity: .25}, {transform: 'rotate(12deg)', opacity: 1}, {transform: 'rotate(16deg)', opacity: .25}]});
  return out;
}

// a side's screens, Tailwind and hazards, under its name: what each is and its turns left (a hazard stays)
export const sideChips = (arena, s) => ((arena.sides || [])[s] || []).map(c =>
  `<span class="sidec" title="${esc(c.name)}${c.left == null ? '' : `: ${c.left} turn${c.left === 1 ? '' : 's'} left`}">${esc(c.name)}${c.left == null ? '' : ` &middot; <b>${c.left} left</b>`}</span>`).join('');
export const arenaLayers = '<div class="ambl"><div class="shower"></div><div class="ambframe"></div></div>';
export const middleLine = '<div class="mid"><span class="says"></span><span class="badges"></span></div>';

// fd: the field element holding both. air: the shower's opacity; frame: the dashed frame's; says: the middle line's words.
// It changes only what differs, so a frame is cheap and the shower never restarts.
export function drawArena(fd, arena, {air = STAYS, frame = 0, says = '', shown = (arena.weather || {}).id || ''} = {}) {
  const shower = fd.querySelector('.shower'), mid = fd.querySelector('.mid'), badges = mid.querySelector('.badges'), said = mid.querySelector('.says');
  const w = fd.clientWidth, h = fd.clientHeight;
  if (w && shower.dataset.id !== shown) {
    shower.dataset.id = shown;
    shower.style.setProperty('--tc', FIELD_COL[shown] || 'transparent');
    shower.innerHTML = shown ? '<i class="ambglow"></i>' : '';
    if (shown && !still()) for (const d of drops(shown, w, h)) {
      const e = document.createElement('i');
      e.className = d.cls; e.style.cssText = `left:${d.x}px;top:${d.y}px;${d.css || ''}`;
      if (d.cls === 'wxflake') e.textContent = '❄';
      shower.appendChild(e);
      e.animate(d.frames, {duration: d.ms, iterations: Infinity, delay: -rnd(0, d.ms), easing: 'linear'});    // each starts partway down
    }
  }
  shower.style.opacity = shown ? air : 0;
  fd.querySelector('.ambframe').style.opacity = frame;
  const t = (arena.terrain || {}).id || '';
  if (mid.dataset.id !== t) { mid.dataset.id = t; mid.classList.toggle('tinted', !!t); mid.style.setProperty('--terr', FIELD_COL[t] || 'transparent'); }
  if (said.textContent !== says) said.textContent = says;
  const html = [[arena.weather, ''], [arena.terrain, 'terrain'], [arena.room, 'room'], ...(arena.rooms || []).map(r => [r, 'room'])].filter(([c]) => c).map(([c, icon]) =>
    `<span class="badge-a" style="--tc:${FIELD_COL[c.id]}">${arenaIcon(icon || c.id)}${esc(c.name)} &middot; ${c.left} left</span>`).join('');
  if (badges._h !== html) { badges._h = html; badges.innerHTML = html; }
}
