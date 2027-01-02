// What plays on the board: some of a turn's steps, once, at one speed, with no controls of its own (041). The page says
// which steps, and what to do when they are over; a click on a line of the turn log plays that step again.
import {locate, prepTurn, pose} from './pose.js';

export class Player {
  constructor(field) { Object.assign(this, {field, run: null, frame: 0}); this.onFrame = now => this.tick(now); }
  get playing() { return !!this.run; }
  // turn: {before, arena_before, steps}; its steps from `from` up to `to` are played. v: what field.js draws beside them.
  // hold: ms the last moment stays; rows(): the log's lines of that turn; done(): once, when it ends or is skipped
  play({turn, from = 0, to = turn.steps.length, v, hold = 0, rows = () => [], done = () => {}}) {
    this.stop();
    if (from >= to) { done(); return; }
    const T = prepTurn(turn);
    T.open = true;                                   // a shield stays up between the turn's steps
    this.run = {T, v, rows, done, t: T.start[from], end: T.start[to - 1] + T.dur[to - 1], hold, last: performance.now()};
    this.draw();
    this.frame = requestAnimationFrame(this.onFrame);
  }
  draw() {
    if (!this.run) return;
    const {T, v, rows, t} = this.run, {k, p} = t <= 0 ? {k: 0, p: 0} : locate(T, t);
    this.field.draw(v, pose(T, k, p), T, k);
    rows().forEach(e => { const i = +e.dataset.n; e.classList.toggle('cur', i === k); e.classList.toggle('future', i > k); });      // by its number: a turn's last rows can stand under the next (056)
  }
  tick(now) {
    const r = this.run;
    if (!r) return;
    const dt = Math.max(0, Math.min(64, now - r.last));
    r.last = now;
    if (r.t < r.end) { r.t = Math.min(r.end, r.t + dt); this.draw(); }
    else if ((r.hold -= dt) <= 0) return this.finish();
    this.frame = requestAnimationFrame(this.onFrame);
  }
  stop() {
    cancelAnimationFrame(this.frame);
    if (this.run) this.run.rows().forEach(e => e.classList.remove('cur', 'future'));
    this.run = null;
  }
  finish() { const r = this.run; this.stop(); if (r) r.done(); }       // at once: to where it leads
}
