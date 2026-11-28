'use client';

import RequireEditor from '@/components/RequireEditor';
import React, { useState, useEffect, useCallback } from 'react';
import { EntryPage, ContextBar, Field, Status, Section, SaveButton, Loading, cellClass, entryStyles as es, wb } from '../EntryUI';

const API = process.env.NEXT_PUBLIC_API_URL || '';

const thisMonth = () => new Date().toISOString().slice(0, 7);
const s = (v) => (v === null || v === undefined ? '' : String(v));
const num = (v) => {
  const f = parseFloat(v);
  return Number.isNaN(f) ? 0 : f;
};
const round2 = (v) => Math.round(v * 100) / 100;
const blankRow = () => ({ mine_code: '', wagon_code: '', lump_rakes: '', fines_rakes: '' });

// Typed rows for one month replace everything stored for it (backend
// api_iron_ore_rakes.py /month); a later u_rakes_rmg.csv upload holding the
// whole month replaces them again.
function IronOreRakesEntryInner() {
  const [reportMonth, setReportMonth] = useState(thisMonth());
  const [rows, setRows] = useState([]);
  const [mines, setMines] = useState([]);
  const [wagons, setWagons] = useState([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [status, setStatus] = useState(null);

  const fill = (d) => {
    setMines(d.mines);
    setWagons(d.wagons);
    setRows(d.rows.length ? d.rows.map((r) => ({ ...r, lump_rakes: s(r.lump_rakes), fines_rakes: s(r.fines_rakes) })) : [blankRow()]);
    setDirty(false);
  };

  const load = useCallback(async (month) => {
    setLoading(true);
    setStatus(null);
    try {
      const res = await fetch(`${API}/api/iron-ore-rakes/month?month=${encodeURIComponent(month)}`);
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

  const set = (i, key, v) => {
    setRows((prev) => prev.map((r, j) => (j === i ? { ...r, [key]: v } : r)));
    setDirty(true);
  };
  const addRow = () => { setRows((prev) => [...prev, blankRow()]); setDirty(true); };
  const removeRow = (i) => { setRows((prev) => prev.filter((_, j) => j !== i)); setDirty(true); };

  const groupOf = Object.fromEntries(mines.map((m) => [m.code, m.group]));
  const totals = { OGOM: 0, JGOM: 0, CGOM: 0 };
  rows.forEach((r) => {
    if (groupOf[r.mine_code]) totals[groupOf[r.mine_code]] += num(r.lump_rakes) + num(r.fines_rakes);
  });

  const save = async () => {
    const typed = rows.filter((r) => r.mine_code || r.wagon_code || r.lump_rakes.trim() || r.fines_rakes.trim());
    const bad = typed.find((r) => !r.mine_code || !r.wagon_code
      || [r.lump_rakes, r.fines_rakes].some((v) => v.trim() !== '' && !/^\d+(\.\d+)?$/.test(v.trim())));
    if (bad) {
      setStatus({ type: 'error', text: 'Each row needs a mine, a wagon type and rakes as numbers, 0 or more.' });
      return;
    }
    setSaving(true);
    setStatus(null);
    try {
      const res = await fetch(`${API}/api/iron-ore-rakes/month`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          report_month: reportMonth,
          rows: typed.map((r) => ({ ...r, lump_rakes: num(r.lump_rakes), fines_rakes: num(r.fines_rakes) })),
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
      maxWidth={820}
      title="Iron Ore Rake Loading from Mines (Rail Logistics, page 40.07)"
      description={<>
        Iron ore rakes loaded at each mine in one month, by wagon type, as lump and fines rakes (a rake of mixed
        wagons may be split, e.g. 0.4 + 0.6). Saving replaces everything stored for the month, including figures
        from the mines&rsquo; rake file (Data Entry › Uploads); destinations are not kept. A later upload of the
        rake file that holds the whole month replaces these figures again. OGOM and JGOM also feed page 40.05.
      </>}
    >
      <ContextBar actions={<SaveButton dirty={dirty && !loading} saving={saving} onClick={save}>Save</SaveButton>}>
        <Field label="Report month" htmlFor="ior-month">
          <input id="ior-month" type="month" className={es.control} value={reportMonth} onChange={(e) => setReportMonth(e.target.value)} />
        </Field>
      </ContextBar>

      <Status status={status} />

      {loading && <Loading />}

      {!loading && (
        <Section title={`Rakes loaded (${reportMonth})`}
                 sub={`OGOM ${round2(totals.OGOM)} · JGOM ${round2(totals.JGOM)} · EGOM ${round2(totals.OGOM + totals.JGOM)} · CGOM ${round2(totals.CGOM)} · Total ${round2(totals.OGOM + totals.JGOM + totals.CGOM)}`}
                 actions={<button type="button" className={`${wb.btn} ${wb.btnSm}`} onClick={addRow}>+ Add row</button>}>
          <table className={es.table}>
            <thead>
              <tr>
                <th>Mine</th>
                <th>Wagon type</th>
                <th className={es.r}>Lump rakes</th>
                <th className={es.r}>Fines rakes</th>
                <th className={es.r}>Rakes</th>
                <th aria-label="Remove" />
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  <td>
                    <select className={wb.select} value={r.mine_code} aria-label="Mine" onChange={(e) => set(i, 'mine_code', e.target.value)}>
                      <option value="">—</option>
                      {mines.map((m) => <option key={m.code} value={m.code}>{m.code} ({m.group})</option>)}
                    </select>
                  </td>
                  <td>
                    <select className={wb.select} value={r.wagon_code} aria-label="Wagon type" onChange={(e) => set(i, 'wagon_code', e.target.value)}>
                      <option value="">—</option>
                      {wagons.map((w) => <option key={w.code} value={w.code}>{w.name} ({w.code})</option>)}
                    </select>
                  </td>
                  {['lump_rakes', 'fines_rakes'].map((k) => (
                    <td key={k} className={es.r}>
                      <input value={r[k]} onChange={(e) => set(i, k, e.target.value)} inputMode="decimal"
                             aria-label={k === 'lump_rakes' ? 'Lump rakes' : 'Fines rakes'}
                             className={cellClass({ filled: r[k] !== '' })} style={{ width: 90 }} />
                    </td>
                  ))}
                  <td className={es.r}>{round2(num(r.lump_rakes) + num(r.fines_rakes))}</td>
                  <td>
                    <button type="button" className={`${wb.btn} ${wb.btnSm}`} onClick={() => removeRow(i)} aria-label="Remove row">✕</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      )}
    </EntryPage>
  );
}

export default function IronOreRakesEntryPage() {
  return (
    <RequireEditor>
      <IronOreRakesEntryInner />
    </RequireEditor>
  );
}
