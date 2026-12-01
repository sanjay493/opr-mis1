'use client';

import RequireEditor from '@/components/RequireEditor';
import React, { useState, useEffect, useCallback } from 'react';
import { EntryPage, ContextBar, Field, Status, Section, SaveButton, Loading, cellClass, entryStyles as es } from '../EntryUI';

const API = process.env.NEXT_PUBLIC_API_URL || '';

const thisMonth = () => new Date().toISOString().slice(0, 7);
const s = (v) => (v === null || v === undefined ? '' : String(v));
const numOrNull = (v) => {
  const f = parseFloat(v);
  return Number.isNaN(f) ? null : f;
};

// What MIS pages 40.1-40.3 print for one month: each plant's plan avg/day
// and its rakes by wagon type (backend api_rake_despatch.py /manual). The
// month's other Despatch Summary Report figures (slab, export, page-1
// slag / coke / sinter) are kept when the month was uploaded.
function RakeDespatchEntryInner() {
  const [reportMonth, setReportMonth] = useState(thisMonth());
  const [plants, setPlants] = useState([]);
  const [wagonTypes, setWagonTypes] = useState([]);
  const [plan, setPlan] = useState({});
  const [types, setTypes] = useState({});
  const [sourceFile, setSourceFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [status, setStatus] = useState(null);

  const fill = (d) => {
    setPlants(d.plants);
    setWagonTypes(d.wagon_types);
    setSourceFile(d.source_file);
    setPlan(Object.fromEntries(d.plants.map((p) => [p, s(d.plan_avg_day[p])])));
    setTypes(Object.fromEntries(d.plants.map((p) => [p, Object.fromEntries(
      d.wagon_types.map((w) => [w, s((d.types[p] || {})[w])]))])));
    setDirty(false);
  };

  const load = useCallback(async (month) => {
    setLoading(true);
    setStatus(null);
    try {
      const res = await fetch(`${API}/api/rake-despatch/manual?month=${encodeURIComponent(month)}`);
      if (!res.ok) throw new Error(await res.text());
      fill(await res.json());
    } catch (err) {
      setStatus({ type: 'error', text: `Load failed: ${err.message}` });
    } finally {
      setLoading(false);
    }
  }, []);

  // Deferred a tick so the load's own state updates don't run synchronously
  // inside the effect (react-hooks/set-state-in-effect).
  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => { if (!cancelled) load(reportMonth); });
    return () => { cancelled = true; };
  }, [reportMonth, load]);

  const setType = (p, w, v) => {
    setTypes((prev) => ({ ...prev, [p]: { ...prev[p], [w]: v } }));
    setDirty(true);
  };
  const setPlanValue = (p, v) => {
    setPlan((prev) => ({ ...prev, [p]: v }));
    setDirty(true);
  };

  const plantTotal = (p) => wagonTypes.reduce((a, w) => a + (numOrNull(types[p]?.[w]) || 0), 0);
  const typeTotal = (w) => plants.reduce((a, p) => a + (numOrNull(types[p]?.[w]) || 0), 0);

  const save = async () => {
    const badPlan = plants.find((p) => plan[p].trim() !== '' && !/^\d+(\.\d+)?$/.test(plan[p].trim()));
    const badType = plants.flatMap((p) => wagonTypes.map((w) => [p, w]))
      .find(([p, w]) => types[p][w].trim() !== '' && !/^\d+$/.test(types[p][w].trim()));
    if (badPlan || badType) {
      setStatus({ type: 'error', text: badPlan ? `${badPlan} plan avg/day: enter a number, 0 or more.`
        : `${badType[0]} ${badType[1]}: enter a whole number of rakes, 0 or more.` });
      return;
    }
    setSaving(true);
    setStatus(null);
    try {
      const res = await fetch(`${API}/api/rake-despatch/manual`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          report_month: reportMonth,
          plan_avg_day: Object.fromEntries(plants.map((p) => [p, numOrNull(plan[p])])),
          types: Object.fromEntries(plants.map((p) => [p, Object.fromEntries(wagonTypes.map((w) => [w, numOrNull(types[p][w])]))])),
        }),
      });
      if (!res.ok) {
        let text = await res.text();
        try { text = JSON.parse(text).detail || text; } catch { /* plain text */ }
        throw new Error(text);
      }
      fill(await res.json());
      setStatus({ type: 'success', text: 'Saved.' });
    } catch (err) {
      setStatus({ type: 'error', text: `Save failed: ${err.message}` });
    } finally {
      setSaving(false);
    }
  };

  return (
    <EntryPage
      maxWidth={1200}
      title="Steel Rake Despatch from Plants (Rail Logistics, pages 40.1-40.3)"
      description={<>
        For a month whose Despatch Summary Report PDF is not uploaded (Data Entry › Uploads): each plant&rsquo;s
        plan rakes per day and the rakes it despatched by wagon type. The month&rsquo;s total per plant (history,
        page 40.2) is the sum of its wagon types. Enter each month of the FY the same way for the FY-to-date figures.
        Saving replaces the month&rsquo;s wagon-type figures; an uploaded month keeps its other figures. A later
        PDF upload for the month replaces these again.
      </>}
    >
      <ContextBar actions={<SaveButton dirty={dirty && !loading} saving={saving} onClick={save}>Save</SaveButton>}>
        <Field label="Report month" htmlFor="rd-month">
          <input id="rd-month" type="month" className={es.control} value={reportMonth} onChange={(e) => setReportMonth(e.target.value)} />
        </Field>
        <span className={es.ctxNote}>
          {sourceFile ? (sourceFile === 'manual entry' ? 'Entered manually' : `Uploaded from ${sourceFile}`) : 'Nothing saved for this month yet'}
        </span>
      </ContextBar>

      <Status status={status} />

      {loading && <Loading />}

      {!loading && (
        <Section title={`Rakes despatched (${reportMonth})`} sub="plan in rakes per day; wagon types in rakes for the month">
          <div style={{ overflowX: 'auto' }}>
            <table className={es.table}>
              <thead>
                <tr>
                  <th>Plant</th>
                  <th className={es.r}>Plan avg/day</th>
                  {wagonTypes.map((w) => <th key={w} className={es.r}>{w}</th>)}
                  <th className={es.r}>Total</th>
                </tr>
              </thead>
              <tbody>
                {plants.map((p) => (
                  <tr key={p}>
                    <td className={es.itemCell} style={{ fontWeight: 700 }}>{p}</td>
                    <td className={es.r}>
                      <input value={plan[p] ?? ''} onChange={(e) => setPlanValue(p, e.target.value)} inputMode="decimal"
                             aria-label={`${p} plan avg/day`} className={cellClass({ filled: (plan[p] ?? '') !== '' })} style={{ width: 70 }} />
                    </td>
                    {wagonTypes.map((w) => (
                      <td key={w} className={es.r}>
                        <input value={types[p]?.[w] ?? ''} onChange={(e) => setType(p, w, e.target.value)} inputMode="numeric"
                               aria-label={`${p} ${w}`} className={cellClass({ filled: (types[p]?.[w] ?? '') !== '' })} style={{ width: 58 }} />
                      </td>
                    ))}
                    <td className={es.r} style={{ fontWeight: 700 }}>{plantTotal(p)}</td>
                  </tr>
                ))}
                <tr>
                  <td className={es.itemCell} style={{ fontWeight: 700 }}>SAIL</td>
                  <td className={es.r}>{Math.round(plants.reduce((a, p) => a + (numOrNull(plan[p]) || 0), 0) * 100) / 100}</td>
                  {wagonTypes.map((w) => <td key={w} className={es.r}>{typeTotal(w)}</td>)}
                  <td className={es.r} style={{ fontWeight: 700 }}>{plants.reduce((a, p) => a + plantTotal(p), 0)}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </Section>
      )}
    </EntryPage>
  );
}

export default function RakeDespatchEntryPage() {
  return (
    <RequireEditor>
      <RakeDespatchEntryInner />
    </RequireEditor>
  );
}
