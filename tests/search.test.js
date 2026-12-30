import test from 'node:test';
import assert from 'node:assert/strict';
import { components, byId } from '../src/data/index.js';
import { createSearch } from '../src/core/search.js';
import { scripture } from './helpers.js';

const search = createSearch(components, scripture), TAB = 'tabernacle', TMP = 'temple';

// [query, structure or null, ids that may come first]
const TABLE = [
  // plain names
  ['ark of the covenant', TAB, 'tab.ark'], ['high priest', TAB, 'tab.priest'], ['side chambers', null, 'tmp.chambers'], ['molten sea', null, 'tmp.sea'], ['altar of incense', TAB, 'tab.incense'], ['goat hair', null, 'tab.goat'], ['silver sockets', null, 'tab.sockets'],
  // Hebrew in Latin letters
  ['menorah', TAB, 'tab.lampstand'], ['parochet', TAB, 'tab.veil'], ['kiyor', TAB, 'tab.laver'], ['tachash', null, 'tab.tachash'], ['ulam', null, 'tmp.porch'], ['debir', null, 'tmp.debir'],
  // King James wording
  ['candlestick', TAB, 'tab.lampstand'], ['shewbread', TAB, 'tab.table'], ['badger skins', null, 'tab.tachash'], ['oracle', TMP, 'tmp.debir'], ['brazen altar', TAB, 'tab.altar'], ['breastplate', TAB, 'tab.priest'], ['tables of stone', TAB, 'tab.tablets'],
  // misspellings
  ['lampstnd', TAB, 'tab.lampstand'], ['jakhin', null, 'tmp.jachin'], ['cherubym', TMP, 'tmp.cherubim'],
  // features and questions
  ['twelve oxen', null, 'tmp.sea'], ['wheels', null, 'tmp.stands'], ['mercy seat', TAB, 'tab.ark'], ['how big was the bronze sea', null, 'tmp.sea'], ['holy of holies', TMP, 'tmp.debir'], ['size of the ark', TAB, 'tab.ark'],
  // references
  ['EXO 25:10', null, 'tab.ark'], ['Exodus 25:31', null, 'tab.lampstand'], ['1 Kings 7:23', null, 'tmp.sea'], ['1KI 7:21', null, 'tmp.jachin', 'tmp.boaz'], ['Exodus 26:36', null, 'tab.door'],
];

test('search puts the right component first', async (t) => {
  for (const [q, structure, ...want] of TABLE) await t.test(`${q}${structure ? ` (${structure})` : ''}`, (s) => {
    if (!want.some((id) => byId.has(id))) return s.skip(`${want.join(', ')} not in the registry yet`);
    const got = search(q, structure ? { structure } : {}).components.slice(0, 5);
    assert.ok(want.includes(got[0]?.id), `wanted ${want.join(' or ')}, got ${got.map((c) => `${c.id} ${c.score}`).join(', ') || 'nothing'}`);
  });
});

// Known gaps in src/core/search.js. Move a row into TABLE once it passes.
const TRICKY = [['1 Kgs 7:23', null, 'tmp.sea'], ['I Kings 7:23', null, 'tmp.sea'], ['size of the ark', null, 'tab.ark', 'tmp.ark'], ['altar', TAB, 'tab.altar']];
for (const [q, structure, ...want] of TRICKY) test(`${q}`, () => {
  assert.ok(want.includes(search(q, structure ? { structure } : {}).components[0]?.id));
});

test('search is well behaved at the edges', () => {
  assert.deepEqual(search('   ').components, []);
  assert.deepEqual(search('the of and').components, []);
  assert.deepEqual(search('zzzzqqq').components, []);
  assert.ok(search('altar', { structure: TMP }).components.every((c) => c.structure === TMP));
  assert.ok(search('gold', { limit: 3 }).components.length <= 3);
  assert.equal(search('Exodus 25:10').verses[0].ref, 'EXO 25:10');
  assert.ok(search('two and a half cubits').verses.length > 0);
});
