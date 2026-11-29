'use client';

import RequireEditor from '@/components/RequireEditor';
import React, { useState, useEffect, useCallback } from 'react';
import { EntryPage, ContextBar, Field, Status, Section, SaveButton, Loading, cellClass, entryStyles as es } from '../EntryUI';

const API = process.env.NEXT_PUBLIC_API_URL || '';
const MON = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const monLabel = (m) => `${MON[parseInt(m.slice(5, 7), 10)]}'${m.slice(2, 4)}`;
const show = (v) => (v == null ? '' : String(Math.round(v * 1000) / 1000));
const keyOf = (r, m) => `${r.item}|${r.from_plant}|${r.to_plant}|${m}`;

function SpecialSteelIptActualInner() {
  const [fys, setFys] = useState([]);
  const [fy, setFy] = useState('');
  const [grid, setGrid] = useState(null);
  const [edits, setEdits] = useState({}); // key -> typed string
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState(null);

  useEffect(() => {
    fetch(`${API}/api/special-steel-ipt-requirement/fys`)
      .then((r) => r.json())
      .then((d) => { setFys(d.fys || []); if (d.fys?.length) setFy((p) => p || d.fys[0]); })
      .catch(() => {});
  }, []);

  const load = useCallback(async (f) => {
    if (!f) return;
    setLoading(true);
    setStatus(null);
    try {
      const res = await fetch(`${API}/api/special-steel-ipt-actual?fy=${encodeURIComponent(f)}`);
      if (!res.ok) throw new Error(await res.text());
      setGrid(await res.json());
      setEdits({});
    } catch (err) {
      setStatus({ type: 'error', text: `Load failed: ${err.message}` });
    } finally {
      setLoading(false);
    }
  }, []);

  // Deferred a tick so the load's own state updates don't run synchronously
  // inside the effect (react-hooks/set-state-in-effect).
  useEffect(() => {
    if (!fy) return undefined;
    let cancelled = false;
    Promise.resolve().then(() => { if (!cancelled) load(fy); });
    return () => { cancelled = true; };
  }, [fy, load]);

  const save = async () => {
    const entries = [];
    for (const r of grid.rows) {
      for (const m of grid.months) {
        const k = keyOf(r, m);
        if (!(k in edits)) continue;
        const typed = edits[k].trim();
        const cell = r.months[m];
        let v = typed === '' ? null : parseFloat(typed);
        if (typed !== '' && Number.isNaN(v)) {
          setStatus({ type: 'error', text: `Not a number: ${r.item} ${monLabel(m)} = "${typed}"` });
          return;
        }
        // Re-typing the auto value stores nothing, so later IPT Status corrections still flow through.
        if (v != null && cell.auto != null && show(v) === show(cell.auto)) v = null;
        if (v == null && cell.manual == null) continue;
        entries.push({ item: r.item, from_plant: r.from_plant, to_plant: r.to_plant, report_month: m, actual_kt: v });
      }
    }
    if (!entries.length) { setStatus({ type: 'info', text: 'No changes to save.' }); return; }
    setSaving(true);
    setStatus(null);
    try {
      const res = await fetch(`${API}/api/special-steel-ipt-actual/bulk`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'include',
        body: JSON.stringify({ entries }),
      });
      if (!res.ok) throw new Error(await res.text());
      const d = await res.json();
      setStatus({ type: 'success', text: `Saved ${d.saved} cell(s).` });
      await load(fy);
    } catch (err) {
      setStatus({ type: 'error', text: `Save failed: ${err.message}` });
    } finally {
      setSaving(false);
    }
  };

  const dirty = Object.keys(edits).length > 0;

  return (
    <EntryPage
      maxWidth={1500}
      title="Special Steel Plants — IPT Actuals Entry"
      description={<>
        Monthly actuals (’000 T) for the IPT requirement table on the Special Steel Plants Physical Performance page.
        Cells are auto-filled from the monthly IPT Status (same route, matching item); enter only what is missing or wrong.
        A typed value overrides the auto value; clear it to go back to the auto value.
      </>}
    >
      <ContextBar actions={<SaveButton dirty={dirty} saving={saving} onClick={save}>Save</SaveButton>}>
        <Field label="Financial year" htmlFor="ss-ipt-act-fy">
          <select id="ss-ipt-act-fy" className={es.control} style={{ minWidth: 120 }} value={fy} onChange={(e) => setFy(e.target.value)}>
            {fys.map((f) => <option key={f} value={f}>{f}</option>)}
          </select>
        </Field>
      </ContextBar>

      <Status status={status} />

      {loading || !grid ? <Loading /> : (
        <Section title={`IPT actuals — FY ${grid.fy}`}
                 sub="Tinted cells hold the auto value from IPT Status; bold cells are manual entries. Cleared cells fall back to IPT Status.">
          <table className={es.table}>
            <thead>
              <tr>
                <th>Item</th><th className={es.c}>From</th><th className={es.c}>To</th><th className={es.r}>Plan</th>
                {grid.months.map((m) => <th key={m} className={es.c}>{monLabel(m)}</th>)}
                <th className={es.r}>Cum.</th>
              </tr>
            </thead>
            <tbody>
              {grid.rows.map((r) => {
                let cum = 0;
                let any = false;
                return (
                  <tr key={`${r.item}|${r.from_plant}|${r.to_plant}`}>
                    <td style={{ whiteSpace: 'nowrap' }}>{r.item}</td>
                    <td className={es.c}>{r.from_plant}</td>
                    <td className={es.c}>{r.to_plant}</td>
                    <td className={es.r}>{r.plan_kt ?? ''}</td>
                    {grid.months.map((m) => {
                      const k = keyOf(r, m);
                      const cell = r.months[m];
                      const val = k in edits ? edits[k] : show(cell.value);
                      const n = parseFloat(val);
                      if (!Number.isNaN(n)) { cum += n; any = true; }
                      const isAuto = cell.auto != null && val === show(cell.auto);
                      return (
                        <td key={m} className={es.c}>
                          <input type="number" step="any" value={val} aria-label={`${r.item} ${r.from_plant}→${r.to_plant} ${monLabel(m)}`}
                                 title={cell.auto != null ? `IPT Status: ${show(cell.auto)}` : 'No IPT Status figure'}
                                 onChange={(e) => setEdits((p) => ({ ...p, [k]: e.target.value }))}
                                 className={cellClass({ filled: val !== '' })}
                                 style={{ width: 62, fontWeight: !isAuto && val !== '' ? 700 : 400,
                                          background: isAuto ? 'var(--ui-success-bg)' : undefined }} />
                        </td>
                      );
                    })}
                    <td className={es.r} style={{ fontWeight: 700 }}>{any ? cum.toFixed(1) : ''}</td>
                  </tr>
                );
              })}
              {!grid.rows.length && (
                <tr><td colSpan={17} className={es.c} style={{ padding: 30, color: 'var(--ui-text-secondary)' }}>
                  No IPT requirement rows for this FY. Add them on the IPT Requirement tab first.
                </td></tr>
              )}
            </tbody>
          </table>
        </Section>
      )}
    </EntryPage>
  );
}

export default function SpecialSteelIptActualPage() {
  return (
    <RequireEditor>
      <SpecialSteelIptActualInner />
    </RequireEditor>
  );
}
