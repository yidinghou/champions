// Choosing against the engine (041): a typed line names one of the menu's options. Run: node tests/js/choosing.test.mjs
import {read, ready} from '../../src/champions/explore/static/reader.js';
import {chooseTurn, optionOf, replaceTurn, replaceIndex} from '../../src/champions/explore/static/choosing.js';
import assert from 'node:assert/strict';

const mon = (name, slot, moves = []) => ({name, species: name.toLowerCase(), slot, active: slot != null, hp: 100, max: 100, moves});
const board = [[mon('Heatran', 0, [{id: 'heatwave', move: 'Heat Wave'}, {id: 'flashcannon', move: 'Flash Cannon'}, {id: 'taunt', move: 'Taunt'}]), mon('Rillaboom', 1), mon('Garchomp', null), mon('Sneasler', null)],
  [mon('Charizard', 0), mon('Farigiraf', 1)]];
const use = (user, move, name, target, x = {}, v = {}) => ({choice: {move, target, pivot_to: null, ...x}, view: {mon: board[0][user].name, user, move: name, target: target ? board[target[0]][target[1]].name : null, mega: !!x.mega, ...v}});
const sw = (user, to) => ({choice: {switch: to}, view: {mon: board[0][user].name, user, switch: board[0][to].name}});
const uturn = [0, 1].flatMap(t => [2, 3].map(p => use(1, 'uturn', 'U-turn', [1, t], {pivot_to: p})));
const now = {menu: [
  [use(0, 'heatwave', 'Heat Wave', null, {}, {target: 'both foes'}), use(0, 'flashcannon', 'Flash Cannon', [1, 0]), use(0, 'flashcannon', 'Flash Cannon', [1, 1]),
    use(0, 'flashcannon', 'Flash Cannon', [0, 1]), use(0, 'flashcannon', 'Flash Cannon', [1, 0], {mega: true}), sw(0, 2), sw(0, 3)],
  [...uturn, use(1, 'protect', 'Protect', null), sw(1, 2), sw(1, 3)]], unusable: [{taunt: 'Assault Vest'}, {}]};
const line = (text, said = []) => read(text + ' ', chooseTurn(now, board, said));
const picked = text => { const ev = line(text); assert.equal(ready(ev), '', text); return [ev.who.pick, optionOf(ev, now.menu)]; };

assert.deepEqual(picked('heat hw'), [0, 0]);
assert.deepEqual(picked('heat flash zard'), [0, 1]);
assert.deepEqual(picked('heat flash fari'), [0, 2]);
assert.deepEqual(picked('heat flash rilla'), [0, 3]);                  // my own partner, when the menu has it
assert.deepEqual(picked('heat mega flash zard'), [0, 4]);
assert.deepEqual(picked('heat sw chomp'), [0, 5]);
assert.deepEqual(picked('flash fari'), [0, 2]);                        // a move alone names who
assert.deepEqual(picked('rillaboom u fari sneas'), [1, 3]);            // U-turn, at whom, then who comes in
assert.deepEqual(picked('heatran heat'), [0, 0]);                      // the start of its name is also its move's
assert.deepEqual(picked('rilla protect'), [1, 4]);
// what is still missing is asked, never guessed
assert.equal(ready(line('heat flash')), 'whom? Charizard or Farigiraf or Rillaboom');
assert.equal(ready(line('rilla u zard')), 'say who comes in');
assert.equal(ready(line('heat')), 'say what Heatran does');
assert.equal(ready(line('')), 'say who, and what it does');
// what comes of it isn't mine to say, and a move it can't choose says why
assert.deepEqual(line('heat hw crit').skipped, [{word: 'crit', why: 'the engine plays what comes of it'}]);
assert.equal(line('heat hw -30').skipped.length, 1);
assert.equal(line('heat taunt').skipped[0].why, 'Taunt: Assault Vest');
// one already chosen for is no longer on offer
assert.equal(line('heat hw', [0]).who, null);

// two empty places: one question each, and nobody comes in twice
const rep = {options: [[2, 3], [3, 2]].map(two => ({pick: two.map((to, slot) => ({slot, switch: to})), view: two.map((to, i) => ({mon: board[0][i].name, switch: board[0][to].name}))}))};
const first = replaceTurn(rep, board, []);
assert.deepEqual(first.sending.comers.map(c => c.name), ['Garchomp', 'Sneasler']);
const ev = read('sne ', first);
assert.equal(ready(ev), ''); assert.equal(ev.comer.i, 3);
assert.equal(ready(read('', first)), 'say who comes in');
assert.deepEqual(replaceTurn(rep, board, [3]).sending.comers.map(c => c.name), ['Garchomp']);
assert.equal(replaceIndex(rep, [3]), -1); assert.equal(replaceIndex(rep, [3, 2]), 1);
assert.equal(replaceTurn(rep, board, [3, 2]), null);
console.log('choosing: ok');
