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
const blankRow = () => ({ mine_code: '', wagon_code: '', dest: '', rakes: '' });

// Typed rows for one month replace everything stored for it (backend
// api_iron_ore_rakes.py /month); a later u_rakes_rmg.csv upload holding the
// whole month replaces them again.
function IronOreRakesEntryInner() {
  const [reportMonth, setReportMonth] = useState(thisMonth());
  const [rows, setRows] = useState([]);
  const [mines, setMines] = useState([]);
  const [wagons, setWagons] = useState([]);
  const [dests, setDests] = useState([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [status, setStatus] = useState(null);
  // View filters only: they hide rows on screen, Save still sends every row.
  const [filter, setFilter] = useState({ group: '', mine_code: '', wagon_codes: [], dest: '' });

  const fill = (d) => {
    setMines(d.mines);
    setWagons(d.wagons);
    setDests(d.dests);
    setRows(d.rows.length ? d.rows.map((r) => ({ ...r, rakes: s(r.rakes) })) : [blankRow()]);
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
  // A new row starts with the active filters, so it does not vanish from view.
  const addRow = () => {
    setRows((prev) => [...prev, { ...blankRow(), mine_code: filter.mine_code, wagon_code: filter.wagon_codes.length === 1 ? filter.wagon_codes[0] : '', dest: filter.dest }]);
    setDirty(true);
  };
  const removeRow = (i) => { setRows((prev) => prev.filter((_, j) => j !== i)); setDirty(true); };

  const groupOf = Object.fromEntries(mines.map((m) => [m.code, m.group]));
  const totals = { OGOM: 0, JGOM: 0, CGOM: 0 };
  rows.forEach((r) => {
    if (groupOf[r.mine_code]) totals[groupOf[r.mine_code]] += num(r.rakes);
  });

  // Choosing a group drops a mine that is not in it.
  const setF = (key, v) => setFilter((prev) => ({
    ...prev,
    [key]: v,
    ...(key === 'group' && v && groupOf[prev.mine_code] !== v ? { mine_code: '' } : {}),
  }));
  const filtering = Object.values(filter).some((v) => (Array.isArray(v) ? v.length : v));
  const toggleWagon = (code) => setFilter((prev) => ({
    ...prev,
    wagon_codes: prev.wagon_codes.includes(code) ? prev.wagon_codes.filter((c) => c !== code) : [...prev.wagon_codes, code],
  }));
  const visible = rows.map((r, i) => ({ r, i })).filter(({ r }) => (
    (!filter.group || groupOf[r.mine_code] === filter.group)
    && (!filter.mine_code || r.mine_code === filter.mine_code)
    && (!filter.wagon_codes.length || filter.wagon_codes.includes(r.wagon_code))
    && (!filter.dest || r.dest === filter.dest)
  ));
  // Each dropdown offers only what the other filters leave: a group's own
  // mines, and the wagon types / destinations present in the matching rows
  // (a value already chosen stays listed so it can be cleared).
  const rowsFor = (skip) => rows.filter((r) => (
    (skip === 'group' || !filter.group || groupOf[r.mine_code] === filter.group)
    && (skip === 'mine_code' || !filter.mine_code || r.mine_code === filter.mine_code)
    && (skip === 'wagon_codes' || !filter.wagon_codes.length || filter.wagon_codes.includes(r.wagon_code))
    && (skip === 'dest' || !filter.dest || r.dest === filter.dest)
  ));
  const present = (skip, key) => new Set(rowsFor(skip).map((r) => r[key]));
  const mineOpts = mines.filter((m) => (!filter.group || m.group === filter.group)
    && (present('mine_code', 'mine_code').has(m.code) || m.code === filter.mine_code));
  const wagonOpts = wagons.filter((w) => present('wagon_codes', 'wagon_code').has(w.code) || filter.wagon_codes.includes(w.code));
  const destOpts = dests.filter((d) => present('dest', 'dest').has(d.code) || d.code === filter.dest);
  const shownTotal = visible.reduce((a, { r }) => a + num(r.rakes), 0);

  const save = async () => {
    const typed = rows.filter((r) => r.mine_code || r.wagon_code || r.dest || r.rakes.trim());
    const bad = typed.find((r) => !r.mine_code || !r.wagon_code || !r.dest
      || (r.rakes.trim() !== '' && !/^\d+(\.\d+)?$/.test(r.rakes.trim())));
    if (bad) {
      setStatus({ type: 'error', text: 'Each row needs a mine, a wagon type, a destination and rakes as numbers, 0 or more.' });
      return;
    }
    setSaving(true);
    setStatus(null);
    try {
      const res = await fetch(`${API}/api/iron-ore-rakes/month`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          report_month: reportMonth,
          rows: typed.map((r) => ({ ...r, rakes: num(r.rakes) })),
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
      maxWidth={1000}
      title="Iron Ore Rake Loading from Mines (Rail Logistics, page 40.07)"
      description={<>
        Iron ore rakes loaded at each mine in one month, by wagon type and destination (total rakes). Saving replaces everything stored for the month, including figures
        from the mines&rsquo; rake file (Data Entry › Uploads). Rows saved before destinations were asked for show none: choose
        one before saving the month again. A later upload of the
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
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', marginBottom: 10 }}>
            <select className={wb.select} aria-label="Filter by mines group" value={filter.group} onChange={(e) => setF('group', e.target.value)}>
              <option value="">All groups</option>
              {['OGOM', 'JGOM', 'CGOM'].map((g) => <option key={g} value={g}>{g}</option>)}
            </select>
            <select className={wb.select} aria-label="Filter by mine" value={filter.mine_code} onChange={(e) => setF('mine_code', e.target.value)}>
              <option value="">All mines</option>
              {mineOpts.map((m) => <option key={m.code} value={m.code}>{m.code} ({m.group})</option>)}
            </select>
            <details style={{ position: 'relative' }}>
              <summary className={wb.select} style={{ cursor: 'pointer', listStyle: 'none' }} aria-label="Filter by wagon types">
                {filter.wagon_codes.length ? `Wagon types (${filter.wagon_codes.length})` : 'All wagon types'} ▾
              </summary>
              <div style={{ position: 'absolute', zIndex: 5, background: 'var(--surface, #fff)', border: '1px solid #ccc', borderRadius: 4, padding: 8, minWidth: 220 }}>
                {wagonOpts.map((w) => (
                  <label key={w.code} style={{ display: 'block', whiteSpace: 'nowrap' }}>
                    <input type="checkbox" checked={filter.wagon_codes.includes(w.code)} onChange={() => toggleWagon(w.code)} /> {w.name} ({w.code})
                  </label>
                ))}
              </div>
            </details>
            <select className={wb.select} aria-label="Filter by destination" value={filter.dest} onChange={(e) => setF('dest', e.target.value)}>
              <option value="">All destinations</option>
              {destOpts.map((d) => <option key={d.code} value={d.code}>{d.name} ({d.code})</option>)}
            </select>
            {filtering && (
              <>
                <span>Showing {visible.length} of {rows.length} rows · {round2(shownTotal)} rakes</span>
                <button type="button" className={`${wb.btn} ${wb.btnSm}`}
                        onClick={() => setFilter({ group: '', mine_code: '', wagon_codes: [], dest: '' })}>Clear filters</button>
              </>
            )}
          </div>
          <table className={es.table}>
            <thead>
              <tr>
                <th>Mine</th>
                <th>Wagon type</th>
                <th>Destination</th>
                <th className={es.r}>Rakes</th>
                <th aria-label="Remove" />
              </tr>
            </thead>
            <tbody>
              {visible.map(({ r, i }) => (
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
                  <td>
                    <select className={wb.select} value={r.dest} aria-label="Destination" onChange={(e) => set(i, 'dest', e.target.value)}>
                      <option value="">—</option>
                      {dests.map((d) => <option key={d.code} value={d.code}>{d.name} ({d.code})</option>)}
                    </select>
                  </td>
                  <td className={es.r}>
                    <input value={r.rakes} onChange={(e) => set(i, 'rakes', e.target.value)} inputMode="decimal"
                           aria-label="Rakes" className={cellClass({ filled: r.rakes !== '' })} style={{ width: 90 }} />
                  </td>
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
