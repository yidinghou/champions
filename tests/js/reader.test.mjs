// The turn reader (040): one typed line per row of the owner's gap table. Run: node tests/js/reader.test.mjs
import {read, ready, score} from '../../src/champions/explore/static/reader.js';
import assert from 'node:assert/strict';

const mv = (id, name, x = {}) => ({id, name, single: true, ...x});
const mon = (side, slot, name, moves, x = {}) => ({side, slot, name, species: name, hp: 100, max: 100, moves, more: [], items: [], abilities: [], comers: [], megaOk: false, ...x});
const turn = (x = {}) => ({
  mons: [
    mon(0, 0, 'Charizard', [mv('heatwave', 'Heat Wave', {single: false, spread: 'foes'}), mv('overheat', 'Overheat'), mv('protect', 'Protect', {single: false, protect: true})], {megaOk: true, comers: [{name: 'Farigiraf', k: 4}], hp: 150, max: 160}),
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
check('1b a word of its own after a name, and mega before its move', () => {
  assert.equal(r('charizard o garch').move.id, 'overheat');
  const ev = r('zard mega overheat chomp');
  assert.equal(ev.mega, true); assert.equal(ev.move.id, 'overheat');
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
  assert.equal(r('grimm hititself').kind, 'stuck');
  assert.deepEqual(t(r('grimm psychic fari -10 confused'), 'Farigiraf').extras.map(x => x.what), ['confused']);
  assert.equal(r('grimm psychic fari failed').protect, 'failed');                      // Sucker Punch, Upper Hand (042)
});
check('042 a Mega whose stone nobody has seen, and which of two', () => {
  const stones = [{id: 'charizarditex', form: 'charizard-mega-x'}, {id: 'charizarditey', form: 'charizard-mega-y'}];
  const two = turn(); two.mons[0].stones = stones;
  const ev = read('zard mega y overheat chomp ', two);
  assert.equal(ev.mega, true); assert.equal(ev.stone.id, 'charizarditey'); assert.equal(ev.move.id, 'overheat');
  assert.equal(read('zard mega ', two).stone, undefined);                               // which one is asked when it's logged
  assert.deepEqual(read('zard me', two).offers.slice(0, 2).map(o => o.name), ['mega-x', 'mega-y']);
});
check('042 it was an Illusion, said of one that has already moved', () => {
  const x = turn({left: [[0, 0]]}); x.mons[2].foxOk = true;
  const ev = read('chomp illusion ', x);
  assert.equal(ev.kind, 'illusion'); assert.equal(ev.who.name, 'Garchomp'); assert.equal(ready(ev), '');
  assert.match(read('fari illusion ', x).refused, /no Zoroark/);
  assert.match(read('illusion ', x).refused, /after a name/);
});
check('10 Protect worked or failed', () => {
  assert.equal(r('grimm protect worked').protect, 'worked');
  assert.equal(r('grimm protect failed').protect, 'failed');
});
check('11 side words and mirrors', () => {
  const mirror = turn(); mirror.mons[3] = mon(1, 1, 'Charizard', [mv('heatwave', 'Heat Wave', {single: false, spread: 'foes'})]); mirror.left.push([1, 1]);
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
check('me and op say which side, and twins are named by theirs', () => {
  const two = () => { const x = turn(); x.mons[2] = {...x.mons[0], side: 1, slot: 0, megaOk: false}; return x; };
  const go = text => read(text + ' ', two());
  assert.equal(go('me char').who.side, 0);
  assert.equal(go('op char').who.side, 1);
  assert.equal(go('char').refused, '“char”: which side? My Charizard or Opp Charizard');
  // a target: said by side, else the one facing who moved
  assert.deepEqual(go('me grimm fake out op char').targets.map(z => z.side), [1]);
  assert.deepEqual(go('me grimm fake out me char').targets.map(z => z.side), [0]);
  assert.deepEqual(go('me grimm fake out char').targets.map(z => z.side), [1]);
  assert.deepEqual(go('op farig psychic char').targets.map(z => z.side), [0]);
  // "me" is still Mega after a name, or after a move with no one of mine named next
  assert.ok(go('me char me overheat op char').mega);
  assert.ok(go('me char overheat op char -20 me').mega);
  const ally = go('me char overheat me grimm');
  assert.equal(ally.mega, false); assert.deepEqual(ally.targets.map(z => z.name), ['Grimmsnarl']);
  // the menu: both named by side, a side word alone shows that side, and a pick carries its side
  assert.deepEqual(read('char', two()).offers.filter(o => o.what === 'who').map(o => o.label), ['My Charizard', 'Opp Charizard']);
  assert.deepEqual(read('op', two()).offers.filter(o => o.what === 'who').map(o => o.say || o.name), ['Opp Charizard', 'Farigiraf']);
  assert.equal(read('op ch', two()).offers[0].say, 'Charizard');
  assert.equal(read('gr', two()).offers[0].label, undefined);
  // a Mega is still the same Pokémon
  const m = two(); m.mons[1] = {...m.mons[1]}; m.mons[2].name = 'Mega Charizard Y';
  assert.match(read('char ', m).refused, /My Charizard or Opp Mega Charizard Y/);
  // the one that fainted isn't who is meant
  const f = two(); f.mons[2].hp = 0;
  assert.deepEqual(read('me grimm fake out char ', f).targets.map(z => z.side), [0]);
});
check('a plain Mega beside a Z', () => {
  const x = turn(); x.mons[0].stones = [{id: 'a', form: 'garchomp-mega'}, {id: 'z', form: 'garchomp-mega-z'}];
  assert.deepEqual(read('zard me', x).offers.slice(0, 2).map(o => o.name), ['mega', 'mega-z']);
  assert.equal(read('zard mega overheat ', x).stone.id, 'a');
  assert.equal(read('zard mega z overheat ', x).stone.id, 'z');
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
check('a spread move stubs a slot per target, in screen order, filled one at a time', () => {
  const ev = r('zard he');
  assert.deepEqual(ev.stubs.map(x => x.name), ['Garchomp', 'Farigiraf']);
  assert.equal(ev.stubAt, 0);
  assert.equal(ev.want, 'Garchomp −?');
  assert.equal(read('zard he -1', turn()).stubs[0].hp.v, 1);     // as it's typed
  const ev2 = r('zard he -10');
  assert.equal(ev2.stubs[0].hp.v, 10);
  assert.equal(ev2.want, 'Farigiraf −?');
  const ev3 = r('zard he fari -30');
  assert.equal(ev3.stubs[1].hp.v, 30);
  assert.equal(ev3.stubAt, 0);
  const ev4 = r('zard he m -30');
  assert.equal(ev4.stubs[0].extras[0].what, 'miss');
  assert.equal(ev4.stubs[1].hp.v, 30);
  assert.equal(ev4.stubAt, -1);
});
check('one target, none named: both foes offered; with one foe left, that one', () => {
  const ev = r('zard overheat');
  assert.equal(ev.want, 'whom?');
  assert.equal(ev.stubs.length, 2);
  const tn = turn(); tn.mons[3].hp = 0;
  const ev2 = read('zard overheat -40 ', tn);
  assert.equal(ev2.stubs.length, 1);
  assert.equal(ev2.stubs[0].hp.v, 40);
  assert.ok(ev2.targets[0].implicit);
});
check('a protected target takes -0 on its own, and a number passes it by', () => {
  const tn = turn(); tn.mons[2].protected = true;
  const ev = read('zard he ', tn);
  assert.equal(ev.stubs[0].hp.v, 0);
  assert.equal(ev.stubs[0].extras[0].what, 'protected');
  assert.equal(ev.stubAt, 1);
  const ev2 = read('zard he -30', tn);
  assert.equal(ev2.stubs[1].hp.v, 30);
  assert.equal(ev2.stubAt, -1);
});
check("all of a name's initials beat another's start: fo = Fake Out, not Focus Blast", () => {
  const tn = turn(); tn.mons[1].moves.unshift(mv('focusblast', 'Focus Blast'));
  assert.equal(read('grimm fo ', tn).move.id, 'fakeout');
  assert.equal(read('grimm foc ', tn).move.id, 'focusblast');
});
check('two short words are not one name with a slip: ga rs = Garchomp, Rock Slide', () => {
  const ev = r('ga rs');
  assert.equal(ev.who.name, 'Garchomp');
  assert.equal(ev.move.id, 'rockslide');
});
check("the mover's name again says nothing new, not its Mega Stone", () => {
  const tn = turn(); tn.mons[2].items.push({id: 'garchompitez', name: 'Garchompite Z'});
  const ev = read('garchomp ga rock ', tn);
  assert.equal(ev.move.id, 'rockslide');
  assert.equal(ev.reveals.length, 0);
  assert.equal(read('garchomp garchompite ', tn).reveals[0].id, 'garchompitez');
});
check('a status move asks for no number', () => {
  const tn = turn(); tn.mons[0].moves.push(mv('willowisp', 'Will-O-Wisp', {single: true, cat: 'status'}));
  const ev = read('zard willowisp chomp ', tn);
  assert.equal(ev.stubs.length, 1);
  assert.equal(ev.stubAt, -1);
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
