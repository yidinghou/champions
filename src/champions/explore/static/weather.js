// Weather and terrain on the field: one even tint and faint icons over all of it, a border for the terrain, and a
// badge naming each with its turns left. The names and turns come from the server.
import {esc} from './chips.js';

const ROWS = 6, COLS = 12;
const SHAPES = {
  sun: '<circle cx="9" cy="9" r="3.6" fill="currentColor"/><path d="M9 1v2.6M9 14.4V17M1 9h2.6M14.4 9H17M3.3 3.3l1.9 1.9M12.8 12.8l1.9 1.9M14.7 3.3l-1.9 1.9M5.2 12.8l-1.9 1.9"/>',
  rain: '<path d="M9 2C12 7 14 9.4 14 11.8a5 5 0 0 1-10 0C4 9.4 6 7 9 2Z" fill="currentColor"/>',
  sand: '<path d="M1.5 5.5H11a2.2 2.2 0 1 0-2-3M1.5 9H14a2.4 2.4 0 1 1-2.2 3.2M1.5 12.5H8"/>',
  snow: '<path d="M9 1.5v15M2.5 5.25l13 7.5M2.5 12.75l13-7.5M6.8 2.8 9 5l2.2-2.2M6.8 15.2 9 13l2.2 2.2"/>',
  terrain: '<path d="M2 13c2.5-4 4.5-4 7 0s4.5 4 7 0M2 8c2.5-4 4.5-4 7 0s4.5 4 7 0"/>',
};
export const arenaIcon = (id, x = '') => `<svg viewBox="0 0 18 18" width="18" height="18" ${x} fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round">${SHAPES[id] || SHAPES.terrain}</svg>`;

function icons(id) {
  let out = '';
  for (let r = 0; r < ROWS; r++) {
    for (let c = 0; c < COLS; c++) {
      out += `<span style="left:${(c + .25 + (r % 2) * .5) / COLS * 100}%;top:${(r + .5) / ROWS * 100}%">${arenaIcon(id)}</span>`;
    }
  }
  return out;
}

export const arenaLayers = '<div class="wx"><i class="wx-tint"></i><div class="wx-icons"></div></div><div class="terr"></div><div class="badges"></div>';

// fd: the field element holding arenaLayers. It changes only what differs, so a frame is cheap and the icons' fade and
// the border's pulse don't restart.
export function drawArena(fd, arena) {
  const weather = arena.weather, terrain = arena.terrain;
  const wx = fd.querySelector('.wx'), terr = fd.querySelector('.terr'), badges = fd.querySelector('.badges');
  const w = weather ? weather.id : '', t = terrain ? terrain.id : '';
  if (wx.dataset.id !== w) {
    wx.dataset.id = w; wx.className = `wx ${w ? 'w-' + w : ''}`;
    wx.querySelector('.wx-icons').innerHTML = w ? icons(w) : '';
  }
  if (terr.dataset.id !== t) { terr.dataset.id = t; terr.className = `terr ${t ? 'on t-' + t : ''}`; }
  const html = [[weather, 'w-', w], [terrain, 't-', 'terrain']].filter(([c]) => c).map(([c, cls, icon]) =>
    `<span class="badge-a ${cls}${c.id}">${arenaIcon(icon)}${esc(c.name)} &middot; ${c.left} left</span>`).join('');
  if (badges._h !== html) { badges._h = html; badges.innerHTML = html; }
}
