// The turn reader (040): one typed line per row of the owner's gap table. Run: node tests/js/reader.test.mjs
import {dropTerm, read, ready, score, speciesIn, staged, unread} from '../../src/champions/explore/static/reader.js';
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
check('078 who moved takes an HP of its own, after its target', () => {
  const ev = r('chomp rs zard 112 grimm -40 chomp 1');
  assert.deepEqual(ev.own.hp, {kind: 'pct', v: 1}); assert.equal(t(ev, 'Charizard').hp.v, 112); assert.equal(t(ev, 'Grimmsnarl').hp.v, 40);
  assert.deepEqual(ev.skipped, []); assert.equal(ready(ev), '');
  assert.equal(r('fari psychic grimm 100 fari ko').own.extras[0].what, 'ko');
  assert.deepEqual(r('zard overheat chomp 40 zard 120').own.hp, {kind: 'exact', v: 120});
  assert.match(ready(r('fari psychic grimm 100 fari')), /Farigiraf: what has it left/);
  assert.equal(r('fari psychic grimm 100').own, null);
  const loose = r('zard heat wave -10 -20 zard 50');                       // the numbers before it stay the targets'
  assert.deepEqual([loose.stubs.map(s => s.hp.v), loose.own.hp.v], [[10, 20], 50]);
});
check('078b with the same one on both sides, a bare name is still the target', () => {
  const both = turn(); both.mons[1] = mon(0, 1, 'Farigiraf', [mv('psychic', 'Psychic')]);
  const ev = read('opp fari psychic fari 50 opp fari 1 ', both);
  assert.deepEqual([ev.targets.map(x => [x.side, x.hp.v]), ev.own.side, ev.own.hp.v], [[[0, 50]], 1, 1]);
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
check('a move it hardly runs stands behind a likely one: ps = Psychic, not Power Swap', () => {
  const rare = turn(); rare.mons[3].more = [mv('powerswap', 'Power Swap', {rare: true}), mv('psyshock', 'Psyshock', {rare: true}), mv('protect', 'Protect')];
  assert.equal(read('fari ps', rare).offers[0].name, 'Psychic');
  assert.equal(read('fari ps ', rare).move.id, 'psychic');
  assert.equal(read('fari power swap ', rare).move.id, 'powerswap');
  assert.equal(read('fari psys ', rare).move.id, 'psyshock');              // its start, before a likely move with a slip
  rare.habits = {ps: {'Power Swap': 2}};
  assert.equal(read('fari ps ', rare).move.id, 'powerswap');               // the word I use for it
});
// a line in parts, as Enter stages them (new.js stage): what each part becomes, then the whole line
const inParts = (...parts) => parts.reduce((said, p) => { const all = `${said} ${p}`.trim(); return `${said} ${staged(r(all), p)}`.trim(); }, '');
check('staged: a number before its one target, then the target', () => {
  const some = r('zard overheat -10');
  assert.equal(some.want, 'whom?');                   // the target is still asked for
  assert.equal(some.loose[0].tok, '-10');
  const ev = r(inParts('zard overheat', '-10', 'fari'));
  assert.equal(t(ev, 'Farigiraf').hp.v, 10);
  assert.equal(ev.loose.length, 0);
  const crit = r(inParts('zard overheat', '-10', 'crit', 'fari'));
  assert.equal(t(crit, 'Farigiraf').hp.v, 10);
  assert.deepEqual(t(crit, 'Farigiraf').extras.map(x => x.what), ['crit']);
  assert.equal(crit.loose.length, 0);
  assert.deepEqual(t(r('zard overheat miss fari'), 'Farigiraf').extras.map(x => x.what), ['miss']);
});
check('staged: a spread move, a number keeps the slot it filled', () => {
  const line = inParts('zard he', '-10', 'fari -20'), ev = r(line);
  assert.equal(line, 'zard he garchomp: -10 fari -20');
  assert.deepEqual(ev.stubs.map(x => x.hp.v), [10, 20]);
  assert.deepEqual(r(inParts('zard he', 'fari -20', '-10')).stubs.map(x => x.hp.v), [10, 20]);
  assert.deepEqual(r(inParts('zard he', 'm', '-30 crit')).stubs.map(x => x.extras.map(e => e.what).join()), ['miss', 'crit']);
});
check('staged: a crit goes with the number before it', () => {
  assert.deepEqual(r('zard he -10 -30 crit').stubs.map(x => x.extras.length), [0, 1]);
  assert.deepEqual(r('zard he -10 crit -30').stubs.map(x => [x.hp.v, x.extras.length]), [[10, 1], [30, 0]]);
});
check('staged: the same Pokémon on both sides, and a word nothing matches', () => {
  const tn = turn(); tn.mons[2] = {...tn.mons[2], name: 'Mega Charizard Y', species: 'charizardmegay'};
  const ev = read('zard he ', {...tn, mons: tn.mons.map(m => ({...m}))});
  assert.ok(ev.refused);                               // which Charizard?
  const all = read('my zard he -10 ', tn), line = `my zard he ${staged(all, '-10')}`;
  assert.equal(line, 'my zard he opp charizardy: -10');
  assert.deepEqual(read(line + ' fari -20 ', tn).stubs.map(x => x.hp.v), [10, 20]);
  assert.equal(unread(r('zard overheat zzz'), 'zzz')[0].word, 'zzz');
});
check('staged: ko and ko, miss and miss: one each', () => {
  const each = (...parts) => r(inParts('zard he', ...parts)).stubs.map(x => [x.hp ? x.hp.v : null, x.extras.map(e => e.what).join()]);
  assert.deepEqual(each('ko', 'ko'), [[null, 'ko'], [null, 'ko']]);
  assert.deepEqual(each('m', 'immune'), [[null, 'miss'], [null, 'immune']]);
  assert.deepEqual(each('-10', 'ko'), [[10, ''], [null, 'ko']]);
  assert.deepEqual(each('fari ko', 'ko'), [[null, 'ko'], [null, 'ko']]);
  assert.deepEqual(each('ko', '-20 crit'), [[null, 'ko'], [20, 'crit']]);
  assert.deepEqual(each('fari -30 ko'), [[null, ''], [30, 'ko']]);          // named by me: all of it is Farigiraf's
});
check('044 hit, and l and r, are words', () => {
  const ev = r('zard overheat fari hit -30', {mons: turn().mons.map(m => (m.name === 'Farigiraf' ? {...m, items: [{id: 'whiteherb', name: 'White Herb'}]} : m))});
  assert.deepEqual(ev.reveals, []);
  assert.equal(t(ev, 'Farigiraf').hp.v, 30);
  assert.deepEqual(t(ev, 'Farigiraf').extras.map(x => x.what), ['hit']);
  assert.equal(r('zard overheat l').targets[0].name, 'Garchomp');
  assert.equal(r('zard overheat r').targets[0].name, 'Farigiraf');
  assert.equal(r('zard overheat my r').targets[0].name, 'Grimmsnarl');
  assert.equal(r('opp r psychic my l').who.name, 'Farigiraf');
  assert.equal(r('l psychic').skipped[0].why, 'left or right of which side? say my or opp');
  const two = r('zard he l -10 r -20');
  assert.deepEqual([t(two, 'Garchomp').hp.v, t(two, 'Farigiraf').hp.v], [10, 20]);
});
check('044 one knocked out before its line was said can still be named', () => {
  const mons = turn().mons.map(m => (m.name === 'Grimmsnarl' ? {...m, hp: 0} : m)), late = {mons, late: true, missed: [[0, 1]]};
  for (const x of [{left: [[1, 1]]}, {left: [], end: true}]) {
    const ev = r('grimm fake out fari -5', {...late, ...x});
    assert.equal(ev.who.name, 'Grimmsnarl'); assert.equal(ev.move.id, 'fakeout'); assert.equal(ev.late, true);
  }
  assert.equal(r('fari psychic zard', {...late, left: [[1, 1]]}).who.name, 'Farigiraf');
  assert.equal(r('fari -10', {...late, left: [], end: true}).targets[0].name, 'Farigiraf');
  // a target knocked out this turn: the page says whether the line can go before that
  const ev = r('fari psychic grimm', {...late, left: [[1, 1]]});
  assert.equal(ev.fell, 'Grimmsnarl'); assert.equal(ready(ev), '');
  assert.ok(r('fari psychic grimm', {mons, left: [[1, 1]]}).refused);
});
// ---- 052: what the owner typed and lost on 2027-01-01, and the rest of "log anything" ----
const ITEMS = [['sitrusberry', 'Sitrus Berry'], ['focussash', 'Focus Sash'], ['lifeorb', 'Life Orb'], ['leftovers', 'Leftovers'], ['kingsrock', "King's Rock"], ['charcoal', 'Charcoal'], ['redcard', 'Red Card']].map(([id, name]) => ({id, name}));
const any = (text, x = {}) => r(text, {allItems: ITEMS, ...x});
const over = {id: 'overdrive', name: 'Overdrive', spread: 'foes', single: false, unmodeled: true, cat: 'special'};
check('052 an item at the end of the turn', () => {
  const ev = any('garchomp focus sash', {end: true});
  assert.deepEqual(ev.skipped, []);
  assert.deepEqual([ev.reveals[0].id, ev.reveals[0].side, ev.reveals[0].slot], ['focussash', 1, 0]);
  assert.equal(any('garchomp foc', {end: true}).reveals[0].id, 'focussash');
  assert.match(any('focus sash', {end: true}).skipped[0].why, /whose item/);
});
check('052 any item, before a move or after it', () => {
  assert.equal(any('chomp leftovers').reveals[0].id, 'leftovers');
  const both = any('chomp leftovers rs -10 -20');
  assert.deepEqual([both.move.id, both.kind, both.reveals[0].id], ['rockslide', null, 'leftovers']);
  const ev = any('zard overheat chomp -30 red card');
  assert.deepEqual([ev.reveals[0].id, ev.reveals[0].side, t(ev, 'Garchomp').hp.v], ['redcard', 1, 30]);
  const orb = any('chomp rs -10 -20 life orb');                // it shows on the one who moved
  assert.deepEqual([orb.reveals[0].side, orb.reveals[0].slot, orb.skipped.length], [1, 0, 0]);
  assert.equal(any('zard overheat fari -30 life orb').reveals[0].side, 0);
});
check('052 an item gained, or gone', () => {
  const gone = any('grimm fo chomp -5 item gone');
  assert.deepEqual([gone.reveals[0].gone, gone.reveals[0].side, gone.reveals[0].slot], [true, 1, 0]);
  const now = any('grimm fo chomp -5 item leftovers');
  assert.deepEqual([now.reveals[0].id, now.reveals[0].set], ['leftovers', true]);
  assert.equal(any('chomp focus sash gone', {end: true}).reveals[0].gone, true);
});
check('052 two letters never pick an item that is not a likely one', () => {
  assert.deepEqual(any('chomp fo').reveals, []);
  assert.equal(any('fari si').reveals[0].id, 'sitrusberry');      // a likely one still
});
check('052 a move the engine does not have', () => {
  const x = turn({allItems: ITEMS}); x.mons[2].more.push(over);
  const ev = read('chomp overdrive zard 40 par grimm 100 ', x);
  assert.deepEqual([ev.move.id, ev.move.unmodeled, t(ev, 'Charizard').extras[0].status, ready(ev)], ['overdrive', true, 'par', '']);
  const failed = read('chomp overdrive failed ', x);
  assert.deepEqual([failed.protect, failed.want, failed.stubAt], ['failed', 'Enter logs it', -1]);
});
check('052 failed after any move needs no target, and something stands for a move with no name', () => {
  const ev = any('zard overheat failed');
  assert.deepEqual([ev.protect, ev.want, ready(ev)], ['failed', 'Enter logs it', '']);
  const un = any('chomp failed');
  assert.deepEqual([un.move.id, un.move.unmodeled, un.protect], [null, true, 'failed']);
  const some = any('chomp something zard 40 brn');
  assert.deepEqual([some.move.id, t(some, 'Charizard').hp.v, t(some, 'Charizard').extras[0].status], [null, 40, 'brn']);
});
check('052 the field after a move, and at the end', () => {
  const f = (text, x) => any(text, x).field.map(z => [z.kind, z.name, z.on, z.side]);
  assert.deepEqual(f('zard overheat chomp -30 rain'), [['weather', 'rain', true, undefined]]);
  assert.deepEqual(f('zard overheat chomp -30 tailwind'), [['side', 'tailwind', true, 0]]);
  assert.deepEqual(f('zard overheat chomp -30 stealth rock'), [['side', 'stealthrock', true, 1]]);
  assert.deepEqual(f('opp light screen gone trick room', {end: true}), [['side', 'lightscreen', false, 1], ['room', 'Trick Room', true, undefined]]);
  assert.deepEqual(f('chomp item gone rain'), [['weather', 'rain', true, undefined]]);      // after an item too
  assert.match(any('tailwind', {end: true}).refused, /whose side/);
  assert.equal(any('fari trick room').move.id, 'trickroom');       // before a move it is the move
});

check('052 “sand” is Sandaconda until it has been named, and the weather after that', () => {
  const base = turn(), mons = base.mons.map(m => (m.side === 1 && m.slot === 0 ? {...m, name: 'Sandaconda', species: 'sandaconda'} : m));
  const ev = any('zard overheat sand -30', {mons});
  assert.deepEqual([ev.field, t(ev, 'Sandaconda').hp.v, ready(ev)], [[], 30, '']);
  assert.equal(t(any('zard overheat -30 sand', {mons}), 'Sandaconda').hp.v, 30);
  for (const text of ['zard overheat sand -30 sand', 'zard overheat sand -30 sandstorm', 'zard overheat fari -30 sandstorm']) assert.deepEqual(any(text, {mons}).field.map(z => z.name), ['sand'], text);
  assert.deepEqual(any('zard overheat chomp -30 sand').field.map(z => z.name), ['sand']);
});
check('052 a form goes by its own entry, and by its species when it has none', () => {
  const list = [{id: 'ninetales'}, {id: 'ninetales-alola'}, {id: 'charizard'}];
  assert.deepEqual(['ninetales', 'ninetales-alola', 'charizard-mega-y', 'mew'].map(id => (speciesIn(list, id) || {}).id), ['ninetales', 'ninetales-alola', 'charizard', undefined]);
});

check('052 delete takes back the last term, all its words', () => {
  const drop = (text, x) => dropTerm(any(text.trim() + ' ', x), text);
  assert.equal(drop('chomp rock slide'), 'chomp ');
  assert.equal(drop('chomp rock slide '), 'chomp ');
  assert.equal(drop('chomp rock sl'), 'chomp ');
  assert.equal(drop('chomp rs -10 -20'), 'chomp rs -10 ');
  assert.equal(drop('chomp focus sash', {end: true}), 'chomp ');
  assert.equal(drop('chomp rs zzz'), 'chomp rs ');
  assert.equal(drop('chomp'), '');
});

const sat = {left: [[0, 0], [0, 1]], acted: [[1, 0]], idle: [[1, 1]]};      // Garchomp has moved; Farigiraf has no action this turn
check('054 one that has moved shows an item or ability, never a move', () => {
  const ev = r('chomp item sitrus berry', sat);
  assert.equal(ev.who.name, 'Garchomp'); assert.equal(ev.kind, 'reveal'); assert.equal(ev.reveals[0].id, 'sitrusberry'); assert.equal(ready(ev), '');
  assert.equal(r('chomp rough skin', sat).reveals[0].id, 'roughskin');
  const no = r('chomp rock slide', sat);
  assert.equal(no.move, null); assert.match(ready(no), /has moved/); assert.match(no.skipped[0].why, /has moved/);
  assert.deepEqual(r('chomp', sat).offers.map(o => o.what).filter(w => !['item', 'ability'].includes(w)), []);
  assert.deepEqual(read('cho', turn(sat)).offers.map(o => o.name), ['Garchomp']);
  assert.equal(r('zard overheat chomp -30', sat).move.id, 'overheat');      // one yet to move still moves
});
check('054 one with no action: what I saw is a note, its item still an item', () => {
  for (const end of [false, true]) {
    const x = {...sat, end, ...(end ? {left: [], acted: []} : {})}, ev = r('farigiraf failed', x);
    assert.equal(ev.kind, 'note'); assert.equal(ev.saw, 'failed'); assert.equal(ev.move, null); assert.equal(ready(ev), '');
    assert.equal(r('farigiraf psychic zard -20', x).saw, 'psychic zard -20');
  }
  assert.equal(r('farigiraf sitrus berry', sat).kind, 'reveal');
  assert.match(ready(r('farigiraf', sat)), /say what you saw/);
  assert.equal(r('farigiraf 80', {...sat, end: true, left: [], acted: []}).kind, 'end');      // the end of the turn still takes its HP
});
console.log(`reader: ${n} checks passed`);
