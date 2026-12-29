// The turn reader (040): one typed line per row of the owner's gap table. Run: node tests/js/reader.test.mjs
import {read, ready, score} from '../../src/champions/explore/static/reader.js';
import assert from 'node:assert/strict';

const mv = (id, name, x = {}) => ({id, name, single: true, ...x});
const mon = (side, slot, name, moves, x = {}) => ({side, slot, name, species: name, hp: 100, max: 100, moves, more: [], items: [], abilities: [], comers: [], megaOk: false, ...x});
const turn = (x = {}) => ({
  mons: [
    mon(0, 0, 'Charizard', [mv('heatwave', 'Heat Wave', {single: false}), mv('overheat', 'Overheat'), mv('protect', 'Protect', {single: false, protect: true})], {megaOk: true, comers: [{name: 'Farigiraf', k: 4}], hp: 150, max: 160}),
    mon(0, 1, 'Grimmsnarl', [mv('fakeout', 'Fake Out'), mv('protect', 'Protect', {single: false, protect: true}), mv('psychic', 'Psychic')], {hp: 180, max: 190}),
    mon(1, 0, 'Garchomp', [mv('rockslide', 'Rock Slide', {single: false}), mv('earthquake', 'Earthquake', {single: false})],
      {more: [mv('swordsdance', 'Swords Dance', {single: false})], abilities: [{id: 'roughskin', name: 'Rough Skin'}], items: [{id: 'sitrusberry', name: 'Sitrus Berry'}]}),
    mon(1, 1, 'Farigiraf', [mv('psychic', 'Psychic'), mv('trickroom', 'Trick Room', {single: false})], {items: [{id: 'sitrusberry', name: 'Sitrus Berry'}]}),
  ],
  down: [], left: [[0, 0], [1, 0], [0, 1], [1, 1]], ...x});
const r = (text, x) => read(text + ' ', turn(x));
const t = (ev, name) => ev.targets.find(z => z.name === name) || {};
let n = 0;
const check = (name, fn) => { fn(); n++; };

check('1 slips', () => {
  assert.equal(r('grahcomp').who.name, 'Garchomp');
  const ev = r('chomp rok slide');
  assert.equal(ev.move.id, 'rockslide');
  assert.ok(score('grahcomp', 'Garchomp') != null);
  assert.equal(score('xyz', 'Garchomp'), null);
});
check('2 unknown word skipped, line still reads', () => {
  const ev = r('zard xyzzq overheat -30 chomp');
  assert.equal(ev.move.id, 'overheat');
  assert.deepEqual(ev.skipped.map(s => s.word), ['xyzzq']);
  assert.equal(t(ev, 'Garchomp').hp.kind, 'dmg');
  assert.equal(ready(ev), '');
});
check('3 my exact HP', () => {
  const ev = r('chomp rs zard 112 grimm -40');
  assert.deepEqual(t(ev, 'Charizard').hp, {kind: 'exact', v: 112});
  assert.deepEqual(t(ev, 'Grimmsnarl').hp, {kind: 'exactdmg', v: 40});
  assert.deepEqual(t(r('chomp rs zard 112/155'), 'Charizard').hp, {kind: 'exact', v: 112, of: 155});
  assert.equal(t(r('chomp rs zard full'), 'Charizard').hp.v, 100);
});
check('4 rough HP', () => {
  assert.equal(t(r('zard overheat fari half'), 'Farigiraf').hp.v, 50);
  assert.equal(t(r('zard overheat fari ~70'), 'Farigiraf').hp.v, 70);
  assert.equal(t(r('zard overheat fari 60-75'), 'Farigiraf').hp.v, 68);
  assert.equal(t(r('zard overheat fari 70+'), 'Farigiraf').hp.v, 85);
  assert.equal(t(r('zard overheat fari red'), 'Farigiraf').hp.v, 12);
});
check('5 a target is named, before or after its number', () => {
  const ev = r('zard he fari -30 chomp -10');
  assert.equal(t(ev, 'Farigiraf').hp.v, 30);
  assert.equal(t(ev, 'Garchomp').hp.v, 10);
  const ev2 = r('zard he -30 chomp');
  assert.equal(t(ev2, 'Garchomp').hp.v, 30);
  const ev3 = r('zard he -10 -30 crit');
  assert.equal(ev3.loose.length, 3);
});
check('7 extras on the line', () => {
  const ev = r('chomp rs zard 100 crit grimm miss');
  assert.deepEqual(t(ev, 'Charizard').extras.map(x => x.what), ['crit']);
  assert.deepEqual(t(ev, 'Grimmsnarl').extras.map(x => x.what), ['miss']);
  assert.equal(t(r('zard overheat fari -50 brn spd-1'), 'Farigiraf').extras.length, 2);
});
check('8 their item or ability on the line', () => {
  const ev = r('zard overheat fari -60 sitrus');
  assert.equal(ev.reveals[0].id, 'sitrusberry');
  const ev2 = r('chomp rough skin');
  assert.equal(ev2.kind, 'reveal');
  assert.equal(ev2.reveals[0].id, 'roughskin');
  assert.equal(ready(ev2), '');
});
check('9 action words', () => {
  assert.equal(r('grimm flinched').kind, 'flinched');
  assert.match(r('grimm confused').refused, /isn't in this engine yet/);
  assert.match(r('grimm psychic fari failed').refused, /failing/);
});
check('10 Protect worked or failed', () => {
  assert.equal(r('grimm protect worked').protect, 'worked');
  assert.equal(r('grimm protect failed').protect, 'failed');
});
check('11 side words and mirrors', () => {
  const mirror = turn(); mirror.mons[3] = mon(1, 1, 'Charizard', [mv('heatwave', 'Heat Wave', {single: false})]); mirror.left.push([1, 1]);
  assert.match(read('zard ', mirror).refused, /which side/);
  assert.equal(read('their zard ', mirror).who.side, 1);
  assert.equal(read('my zard ', mirror).who.side, 0);
});
check('12 a move two share: guessed, marked, with a second', () => {
  const ev = r('protect');
  assert.equal(ev.who.name, 'Charizard');
  assert.ok(ev.guess);
  assert.equal(ev.alt.name, 'Grimmsnarl');
  const habit = r('protect', {users: {protect: {'0:Grimmsnarl': 3}}});
  assert.equal(habit.who.name, 'Grimmsnarl');
});
check('14 moves off its four', () => assert.equal(r('chomp swords').move.id, 'swordsdance'));
check('15 habits rank a word', () => {
  const tn = turn(); tn.mons[2].moves.push(mv('rocktomb', 'Rock Tomb'));
  assert.equal(read('chomp ro ', tn).move.id, 'rockslide');
  tn.habits = {ro: {'Rock Tomb': 2}};
  assert.equal(read('chomp ro ', tn).move.id, 'rocktomb');
});
check('16 a fainted target is refused', () => {
  const tn = turn(); tn.mons[3].hp = 0;
  assert.match(read('zard overheat fari 50 ', tn).refused, /fainted/);
});
check('mega on the move line', () => {
  assert.ok(r('zard me heat wave').mega);
  assert.ok(r('zard heat wave -10 -20 me').mega);
  assert.equal(r('zard me heat wave').move.id, 'heatwave');
});
check('bl me alone is a Mega line of its own (an entry note)', () => {
  const ev = r('zard me');
  assert.equal(ev.kind, 'mega');
  assert.equal(ready(ev), '');
  assert.equal(r('zard me heat wave').kind, null);
});
check('switch', () => {
  const ev = r('zard sw fari');
  assert.equal(ev.kind, 'switch');
  assert.equal(ev.comer.name, 'Farigiraf');
});
check('the menu follows the word being typed', () => {
  const ev = read('zard ov', turn());
  assert.equal(ev.offers[0].name, 'Overheat');
  assert.equal(ev.want, 'did what?');
});
console.log(`reader: ${n} checks passed`);
