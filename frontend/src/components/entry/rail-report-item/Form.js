'use client';

import RequireEditor from '@/components/RequireEditor';
import React, { useState, useEffect, useCallback } from 'react';
import { EntryPage, ContextBar, Field, Status, Section, SaveButton, Loading, cellClass, entryStyles as es } from '../EntryUI';

const API = process.env.NEXT_PUBLIC_API_URL || '';

const monthOf = (offset) => {
  const d = new Date();
  d.setDate(1);
  d.setMonth(d.getMonth() + offset);
  return d.toISOString().slice(0, 7);
};
const s = (v) => (v === null || v === undefined ? '' : String(v));
const numOrNull = (v) => {
  const f = parseFloat(v);
  return Number.isNaN(f) ? null : f;
};
const NUMBER = /^-?\d+(\.\d+)?$/;

async function errorText(res) {
  let text = await res.text();
  try { text = JSON.parse(text).detail || text; } catch { /* plain text */ }
  return text;
}

// One entered metric across a month range (backend /api/rail-report/item).
// Saving changes only this metric's months in the range; a blank month is
// removed. The By Month form (../rail-report) edits all metrics of one month.
function RailReportItemInner() {
  const [metric, setMetric] = useState('rsm_prod');
  const [from, setFrom] = useState(monthOf(-11));
  const [to, setTo] = useState(monthOf(0));
  const [metrics, setMetrics] = useState([]);
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [status, setStatus] = useState(null);

  const load = useCallback(async () => {
    if (!from || !to) return;
    setLoading(true);
    setStatus(null);
    try {
      const q = new URLSearchParams({ metric, from, to });
      const res = await fetch(`${API}/api/rail-report/item?${q}`);
      if (!res.ok) throw new Error(await errorText(res));
      const d = await res.json();
      setMetrics(d.metrics);
      setRows(d.months.map((m) => ({ month: m.month, value: s(m.value), note: s(m.note) })));
      setDirty(false);
    } catch (err) {
      setRows([]);
      setStatus({ type: 'error', text: `Load failed: ${err.message}` });
    } finally {
      setLoading(false);
    }
  }, [metric, from, to]);

  // Deferred a tick so the load's own state updates don't run synchronously
  // inside the effect (react-hooks/set-state-in-effect).
  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => { if (!cancelled) load(); });
    return () => { cancelled = true; };
  }, [load]);

  const setRow = (i, patch) => {
    setRows((prev) => prev.map((r, j) => (j === i ? { ...r, ...patch } : r)));
    setDirty(true);
  };

  const label = metrics.find((m) => m.code === metric)?.label || '';
  const hasNote = metric === 'r350ht_supplied';
  const filled = rows.filter((r) => r.value.trim() !== '');
  const total = filled.reduce((a, r) => a + (numOrNull(r.value) || 0), 0);

  const save = async () => {
    const bad = rows.find((r) => r.value.trim() !== '' && !NUMBER.test(r.value.trim()));
    if (bad) {
      setStatus({ type: 'error', text: `${bad.month}: the value must be a number.` });
      return;
    }
    setSaving(true);
    setStatus(null);
    try {
      const res = await fetch(`${API}/api/rail-report/item`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          metric,
          months: rows.map((r) => ({ month: r.month, value: numOrNull(r.value), note: hasNote ? r.note : '' })),
        }),
      });
      if (!res.ok) throw new Error(await errorText(res));
      await load();
      setStatus({ type: 'success', text: 'Saved.' });
    } catch (err) {
      setStatus({ type: 'error', text: `Save failed: ${err.message}` });
    } finally {
      setSaving(false);
    }
  };

  return (
    <EntryPage
      maxWidth={900}
      title="Rail Production & Dispatch — one item, many months (Page 18.5)"
      description={<>
        Pick one item and a month range, then fill that item&rsquo;s figure for each month (the month&rsquo;s own figure, not a
        cumulative). Saving changes only this item in these months; a month left blank is removed. The percentage rows of
        the report are worked out from the items entered here.
      </>}
    >
      <ContextBar actions={<SaveButton dirty={dirty && !loading} saving={saving} onClick={save}>Save</SaveButton>}>
        <Field label="Item" htmlFor="rri-metric">
          <select id="rri-metric" className={es.control} value={metric} onChange={(e) => setMetric(e.target.value)}>
            {(metrics.length ? metrics : [{ code: metric, label: metric }]).map((m) => <option key={m.code} value={m.code}>{m.label}</option>)}
          </select>
        </Field>
        <Field label="From" htmlFor="rri-from">
          <input id="rri-from" type="month" className={es.control} value={from} max={to} onChange={(e) => setFrom(e.target.value)} />
        </Field>
        <Field label="To" htmlFor="rri-to">
          <input id="rri-to" type="month" className={es.control} value={to} min={from} onChange={(e) => setTo(e.target.value)} />
        </Field>
      </ContextBar>

      <Status status={status} />

      {loading && <Loading />}

      {!loading && rows.length > 0 && (
        <Section title={label} sub={`${filled.length} of ${rows.length} months filled · sum ${Math.round(total * 1000) / 1000}`}>
          <table className={es.table}>
            <thead>
              <tr>
                <th>Month</th>
                <th className={es.r}>Value</th>
                {hasNote && <th>Note</th>}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={r.month}>
                  <td className={es.itemCell}>{r.month}</td>
                  <td className={es.r}>
                    <input value={r.value} onChange={(e) => setRow(i, { value: e.target.value })} inputMode="decimal"
                           aria-label={`${label} ${r.month}`} className={cellClass({ filled: r.value !== '' })} style={{ width: 120 }} />
                  </td>
                  {hasNote && (
                    <td>
                      <input value={r.note} onChange={(e) => setRow(i, { note: e.target.value })} aria-label={`${r.month} note`}
                             placeholder="e.g. 9 Rakes" className={cellClass({ text: true })} style={{ width: 220 }} />
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      )}
    </EntryPage>
  );
}

export default function RailReportItemPage() {
  return (
    <RequireEditor>
      <RailReportItemInner />
    </RequireEditor>
  );
}
