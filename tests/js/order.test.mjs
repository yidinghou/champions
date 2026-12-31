// Where a line belongs in its turn (044). Run: node tests/js/order.test.mjs
import {SWITCH, MEGA, END, placeAt, spots, moved} from '../../src/champions/explore/static/order.js';
import assert from 'node:assert/strict';

// as entered, unless the priority says otherwise
assert.equal(placeAt([], 0), 0);
assert.equal(placeAt([0, 0], 0), 2);
assert.equal(placeAt([0], 3), 0);                       // Fake Out after Earthquake
assert.equal(placeAt([3, 0, -7], 0), 2);                // before Trick Room
assert.equal(placeAt([MEGA, 0], SWITCH), 0);
assert.equal(placeAt([SWITCH, 0], SWITCH), 1);
assert.equal(placeAt([SWITCH, 3], MEGA), 1);
assert.equal(placeAt([0, END], 0), 1);
assert.equal(placeAt([null, 0], 3), 1);                 // a flinch could be anywhere: it isn't passed for nothing
assert.equal(placeAt([3, 0], null), 2);
assert.equal(placeAt([3, END], null), 1);
// dragged within its own
assert.deepEqual(spots([SWITCH, 3, 0, 0, 0, -7, END], 3), [2, 4]);
assert.deepEqual(spots([SWITCH, 3, 0, END], 1), [1, 1]);
assert.deepEqual(spots([SWITCH, SWITCH, 0], 0), [0, 1]);
assert.deepEqual(spots([SWITCH, 3, null, 0, END], 2), [1, 3]);
assert.deepEqual(spots([0, END], 1), [1, 1]);
assert.deepEqual(moved(['a', 'b', 'c'], 0, 2), ['b', 'c', 'a']);
assert.deepEqual(moved(['a', 'b', 'c'], 2, 0), ['c', 'a', 'b']);
console.log('order: ok');
