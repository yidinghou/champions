// A turn player: the field, its controls and the step list, inside one box. The page has one ("How we got here") and
// the preview window another. The animation speed is the one thing the page saves.
import {esc, clamp} from './chips.js';
import {prepTurn, locate, pose, seg, stepClass} from './pose.js';
import {Field} from './field.js';
import {stepRow} from './steplist.js';

const SPEEDS = [.5, 1, 2], SAVED = 'exploreAnimSpeed';
let speed = 1;
try { const v = +localStorage.getItem(SAVED); if (SPEEDS.includes(v)) speed = v; } catch (e) { /* no storage: 1× */ }
function setSpeed(v) {
  speed = v;
  try { localStorage.setItem(SAVED, v); } catch (e) { /* no storage */ }
  document.querySelectorAll('.speeds button').forEach(b => b.classList.toggle('on', +b.dataset.v === v));
}

export class Player {
  // turn: {before, arena_before, steps}; ends: the names of the states it starts from and leads to; onEnd: called once
  // when the turn has been played to its end, by watching it or by skipping there (at once for a turn parked at its end)
  constructor(box, turn, ends, autoplay, onEnd = null) {
    const T = this.T = prepTurn(turn);
    Object.assign(this, {box, ends, t: 0, playing: false, stopAt: null, last: 0, field: null, onEnd, ended: false});
    if (!T.steps.length) { box.innerHTML = '<p class="tag">Nothing happened this turn.</p>'; queueMicrotask(() => this.finish()); return; }
    const short = name => esc(name.replace(/^State /, ''));
    box.innerHTML = `<div class="anim"><div><div class="fieldbox"></div><div class="choosehost"></div></div>
      <div class="logcol"><div class="player">
        <button class="ctl" data-a="first" title="${esc(ends[0])}">&#9198;</button>
        <button class="ctl" data-a="back" title="previous step (&larr;)">&#9664;&#9664;</button>
        <button class="ctl play" data-a="play" title="play / pause (space)">&#9654;</button>
        <button class="ctl" data-a="fwd" title="play the next step (&rarr;)">&#9654;&#9654;</button>
        <button class="ctl" data-a="last" title="${esc(ends[1])}">&#9197;</button>
        <span class="ends">${short(ends[0])}</span><div class="scrub">${T.steps.map((st, i) =>
          `<div class="sg ${stepClass(st)}" style="flex:${T.dur[i]}"><i></i><span>${i + 1}</span></div>`).join('')}</div><span class="ends">${short(ends[1])}</span>
        <span class="pos"></span>
        <span class="speeds">${SPEEDS.map(v => `<button data-v="${v}" class="${v === speed ? 'on' : ''}">${v}&times;</button>`).join('')}</span>
      </div>
      <div class="steplist" data-rate="turn log">${T.steps.map((st, i) => stepRow(T, st, i)).join('')}</div></div></div>`;
    this.field = new Field(box.querySelector('.fieldbox'));
    const act = {first: () => this.seek(0), back: () => this.back(), play: () => this.toggle(), fwd: () => this.forward(),
                 last: () => this.seek(T.total)};
    box.querySelectorAll('[data-a]').forEach(b => b.addEventListener('click', () => act[b.dataset.a]()));
    box.querySelectorAll('.speeds button').forEach(b => b.addEventListener('click', () => setSpeed(+b.dataset.v)));
    box.querySelectorAll('.steplist > .step').forEach(e => e.addEventListener('click', () => this.only(+e.dataset.n)));
    const scrub = box.querySelector('.scrub');
    const at = e => { const r = scrub.getBoundingClientRect(); this.seek(clamp((e.clientX - r.left) / r.width, 0, 1) * T.total); };
    scrub.addEventListener('pointerdown', e => { scrub.setPointerCapture(e.pointerId); at(e); });
    scrub.addEventListener('pointermove', e => { if (scrub.hasPointerCapture(e.pointerId)) at(e); });
    this.onFrame = now => this.tick(now);
    if (autoplay) this.play();
    else { this.t = T.total; this.draw(); queueMicrotask(() => this.finish()); }   // show where the turn ended
  }
  finish() {
    if (this.ended) return;
    this.ended = true;
    if (this.onEnd) this.onEnd();
  }
  draw() {
    if (!this.field) return;
    const T = this.T, box = this.box, {k, p} = locate(T, this.t);
    if (this.ended && !this.once && this.t < T.total) { this.ended = false; if (this.onReplay) this.onReplay(); }   // played again by hand
    this.field.draw(T, k, p, pose(T, k, p), this.t, this.ends);
    box.querySelectorAll('.steplist > .step').forEach((e, i) => {
      e.classList.toggle('cur', this.t > 0 && i === k);
      e.classList.toggle('future', this.t === 0 || i > k);
    });
    box.querySelectorAll('.scrub .sg i').forEach((e, i) => { e.style.width = seg(this.t, T.start[i], T.start[i] + T.dur[i]) * 100 + '%'; });
    const pos = this.t <= 0 ? this.ends[0] : this.t >= T.total ? this.ends[1] : `step ${k + 1} of ${T.steps.length}`;
    const posEl = box.querySelector('.pos'), play = box.querySelector('[data-a="play"]'), icon = this.playing ? '❚❚' : '▶';
    if (posEl.textContent !== pos) posEl.textContent = pos;
    if (play.textContent !== icon) play.textContent = icon;
  }
  tick(now) {
    if (!this.playing) return;
    this.t = Math.min(this.T.total, this.t + Math.max(0, Math.min(64, now - this.last)) * speed);
    this.last = now;
    if (this.stopAt != null && this.t >= this.stopAt) { this.t = this.stopAt; this.playing = false; this.stopAt = null; }
    if (this.t >= this.T.total) this.playing = false;
    this.draw();
    if (this.playing) this.frame = requestAnimationFrame(this.onFrame);
    else if (this.t >= this.T.total) this.finish();
  }
  play(until = null) {
    if (!this.field) return;
    this.stop();
    if (this.t >= this.T.total && until == null) this.t = 0;
    this.stopAt = until; this.playing = true; this.last = performance.now();
    this.frame = requestAnimationFrame(this.onFrame);
    this.draw();
  }
  stop() { this.playing = false; this.stopAt = null; cancelAnimationFrame(this.frame); }
  toggle() { if (this.playing) { this.stop(); this.draw(); } else this.play(); }
  seek(t) { if (!this.field) return; this.stop(); this.t = clamp(t, 0, this.T.total); this.draw(); if (this.t >= this.T.total) this.finish(); }
  stepEnds() { return [0, ...this.T.start.map((s, i) => s + this.T.dur[i])]; }
  back() { this.seek(Math.max(0, ...this.stepEnds().filter(b => b < this.t - 1))); }
  forward() { const next = this.stepEnds().find(b => b > this.t + 1); if (next != null) this.play(next); }
  only(n) { this.stop(); this.t = this.T.start[n]; this.play(this.T.start[n] + this.T.dur[n]); }
  relayout() { if (this.field) { this.field.key = null; this.draw(); } }
}

// Space plays or pauses, ← steps back and → plays the next step.
export function playerKey(player, e) {
  if (!player || !player.field) return false;
  if (e.key === ' ') player.toggle();
  else if (e.key === 'ArrowLeft') player.back();
  else if (e.key === 'ArrowRight') player.forward();
  else return false;
  e.preventDefault();
  return true;
}
