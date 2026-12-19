// Run: node src/lib/dspHmToPcm.test.mjs
import assert from 'node:assert/strict';
import { dspHmToPcm } from './dspHmToPcm.js';

const data = {
  months: ['2026-04', '2026-05', '2026-06', '2026-07'],
  plants: [{ plant: 'DSP', items: [
    { item_name: 'Hot Metal to ASP', actual: { '2026-04': 2.486, '2026-05': 2.507, '2026-06': null, '2026-07': 5 } },
    { item_name: 'Hot Metal to PCM', actual: { '2026-04': 2.404, '2026-05': 0, '2026-06': 3.057, '2026-07': 4 } },
  ] }],
};
assert.deepEqual(dspHmToPcm(data, '2026-04'), { month: 4.89, till: 4.89 });
assert.deepEqual(dspHmToPcm(data, '2026-05'), { month: 2.507, till: 7.397 });   // 0 is a figure
assert.deepEqual(dspHmToPcm(data, '2026-06'), { month: null, till: null });     // ASP missing
assert.deepEqual(dspHmToPcm(data, '2026-07'), { month: 9, till: null });        // gap in June
assert.deepEqual(dspHmToPcm({ months: ['2026-04'], plants: [] }, '2026-04'), { month: null, till: null });
console.log('ok');
