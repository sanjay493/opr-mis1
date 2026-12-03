// Likely jobs for a month, guessed from the Daily Work Log: past entries are
// grouped by wording (month names, years, numbers and filler words ignored),
// and every group seen in any past month is expected again this month around
// the same day: "likely" if it recurred in 2+ months, else "possible".
//
// shortcut: word-overlap matching (Jaccard >= 0.5), not real text similarity;
// upgrade if differently-worded entries of the same job keep being missed.

const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
  'september', 'october', 'november', 'december'];
const STOP = new Set([
  ...MONTHS, ...MONTHS.map((m) => m.slice(0, 3)), 'sept',
  'a', 'an', 'the', 'of', 'for', 'to', 'and', 'in', 'on', 'from', 'by', 'with', 'as', 'per', 'at',
  'reg', 'month', 'till', 'fy', 'q', 'st', 'nd', 'rd', 'th',
]);

export function tokens(text) {
  return new Set(
    (text || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').split(' ')
      .filter((w) => w && !/\d/.test(w) && !STOP.has(w)),
  );
}

function similar(a, b) {
  if (!a.size || !b.size) return false;
  let inter = 0;
  a.forEach((w) => { if (b.has(w)) inter += 1; });
  return inter / (a.size + b.size - inter) >= 0.5;
}

/**
 * entries: [{ work_date: 'YYYY-MM-DD', description }], month: 'YYYY-MM'.
 * Returns [{ label, expectedDate, months, lastDate, confidence: 'likely'|'possible',
 *            doneDate|null }] sorted by expected date.
 */
export function likelyJobs(entries, month) {
  const groups = [];   // { toks, items: [entry] }
  for (const e of [...entries].sort((a, b) => b.work_date.localeCompare(a.work_date))) {
    const toks = tokens(e.description);
    if (!toks.size) continue;
    const g = groups.find((x) => similar(x.toks, toks));
    if (g) g.items.push(e);
    else groups.push({ toks, items: [e] });
  }

  const out = [];
  for (const g of groups) {
    const past = g.items.filter((e) => e.work_date.slice(0, 7) < month);
    const months = [...new Set(past.map((e) => e.work_date.slice(0, 7)))].sort();
    if (!months.length) continue;
    const confidence = months.length >= 2 ? 'likely' : 'possible';
    const days = past.map((e) => Number(e.work_date.slice(8, 10))).sort((a, b) => a - b);
    const [y, m] = month.split('-').map(Number);
    const day = Math.min(days[Math.floor((days.length - 1) / 2)], new Date(y, m, 0).getDate());
    const done = g.items.find((e) => e.work_date.slice(0, 7) === month);
    out.push({
      label: past[0].description,          // newest wording
      expectedDate: `${month}-${String(day).padStart(2, '0')}`,
      months,
      lastDate: past[0].work_date,
      confidence,
      doneDate: done ? done.work_date : null,
    });
  }
  return out.sort((a, b) => a.expectedDate.localeCompare(b.expectedDate) || a.label.localeCompare(b.label));
}

/** Days `doneDate` is after `expectedDate` (both 'YYYY-MM-DD'); 0 or less = on time. */
export function daysLate(expectedDate, doneDate) {
  return Math.round((Date.parse(doneDate) - Date.parse(expectedDate)) / 86400000);
}
