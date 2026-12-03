// Run: node --test src/lib/worklogPatterns.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { likelyJobs, daysLate } from './worklogPatterns.js';

const e = (work_date, description) => ({ work_date, description });

test('every past job is listed: recurring = likely, once = possible', () => {
  const jobs = likelyJobs([
    e('2026-10-31', 'Additional IPT Order 37 (1 Rake BF Coke from BSP to ISP)'),
    e('2026-09-28', 'Additional IPT Order 36 (BSP+CFP to ISP)'),
    e('2026-11-03', "IPT plan for Nov'26 issued"),
    e('2026-07-16', 'winget install tesseract'),
  ], '2026-12');
  assert.deepEqual(jobs.map((j) => [j.confidence, j.expectedDate]),
    [['possible', '2026-12-03'], ['possible', '2026-12-16'], ['likely', '2026-12-28']]);
  assert.deepEqual(jobs[2].months, ['2026-09', '2026-10']);
});

test('done this month is flagged; day clamps to month length', () => {
  const jobs = likelyJobs([
    e('2026-01-31', "Final OMI Publication Jan'26"),
    e('2026-02-10', "Final OMI Publication Feb'26"),
  ], '2026-02');
  assert.equal(jobs.length, 1);
  assert.equal(jobs[0].doneDate, '2026-02-10');
  assert.equal(jobs[0].expectedDate, '2026-02-28');
});

test('daysLate', () => {
  assert.equal(daysLate('2026-12-05', '2026-12-05'), 0);
  assert.equal(daysLate('2026-12-05', '2026-12-02'), -3);
  assert.equal(daysLate('2026-12-05', '2026-12-09'), 4);
});
