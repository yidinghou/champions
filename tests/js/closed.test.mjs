// The closed sheet's picker (056): it lists everyone who fits. Run: node tests/js/closed.test.mjs
import assert from 'node:assert/strict';
const data = {catalog: {species: []}, sprites: {}, typeicons: {}};
globalThis.document = {getElementById: () => ({textContent: JSON.stringify(data)}), querySelector: () => null};
const {pick, picker, pickerClick, pickerInput, pickerKey} = await import('../../src/champions/explore/static/closed.js');

const list = Array.from({length: 40}, (_, i) => ({id: `mon${i}`, name: `Mon${i}`, types: i < 30 ? (i % 15 ? ['fire'] : ['fire', 'flying']) : ['water'], use: 40 - i}));
const form = {name: '', species: ['', '', '', '', '', '']};
const shown = () => [...picker(form, list).matchAll(/data-closed-match="(\w+)"/g)].map(m => m[1]);
const click = type => pickerClick({closest: s => (s === '[data-closed-type]' ? {dataset: {closedType: type}} : null)}, form, list);

assert.equal(shown().length, 40);                       // no filter: the whole roster
click('fire');
assert.equal(shown().length, 30);                       // far more than twelve, and all there
assert.match(picker(form, list), /<b>30<\/b> fit/);
click('flying');
assert.deepEqual(shown(), ['mon0', 'mon15']);
pickerKey({key: 'ArrowDown'}, form, list);
pickerKey({key: 'Enter'}, form, list);
assert.equal(form.species[0], 'Mon15');                 // the lit one goes in, and the filter with it
assert.deepEqual(pick.types, []);
assert.equal(shown().length, 39);                       // it isn't offered twice
pickerInput('mon3');
assert.equal(shown().length, 11);                       // Mon3, Mon30 to Mon39
pickerInput('zzz');
assert.match(picker(form, list), /No species fits/);
console.log('closed: ok');
