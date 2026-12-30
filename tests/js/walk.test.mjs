// A case that plays itself (043): what a check finds missing on the page. Run: node tests/js/walk.test.mjs
import assert from 'node:assert/strict';
import {missing} from '../../src/champions/explore/static/walk.js';
const read = area => ({line: 'who came in for incineroar', theirs: 'garchomp 100%'}[area] || '');
assert.deepEqual(missing({see: {line: 'Who  came in', theirs: ['Garchomp', '100%']}, not: {theirs: 'Atk −1'}}, read), []);
assert.deepEqual(missing({see: {theirs: ['Garchomp', 'Sylveon']}}, read), ['no “Sylveon” in theirs']);
assert.deepEqual(missing({not: {line: 'Incineroar'}}, read), ['“Incineroar” is still in line']);
console.log('walk: ok');
