'use client';

import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useAuth } from '@/providers/AuthProvider';
import { EntryPage, ContextBar, Field, Status, Section, SaveButton, Loading, cellClass, entryStyles as es } from '../EntryUI';

const API = process.env.NEXT_PUBLIC_API_URL || '';

// One plant's special_steel_orders rows for every month of an FY, exactly as
// extracted and stored (no grade clubbing): product groups, grades down,
// months across, a sum row per product and a grand total. Editors can switch
// on Edit to correct any month's figure; Save writes each changed cell back
// to special_steel_order (backend api_special_steel_fy.py, PUT /cell).
// Not the same as /reports/special-steel-fy, which is plant-wise and read-only.
const MEASURES = [
  { id: 'order', label: 'Order' },
  { id: 'despatch', label: 'Despatch' },
];

const now = new Date();
const CURRENT_FY = now.getMonth() >= 3 ? now.getFullYear() : now.getFullYear() - 1;
const FY_LIST = [];
for (let y = CURRENT_FY + 1; y >= 2015; y--) FY_LIST.push(y);
const fyLabel = (y) => `${y}-${String((y + 1) % 100).padStart(2, '0')}`;

const str = (v) => (v === null || v === undefined ? '' : String(v));
function numOrNull(v) {
  const f = parseFloat(String(v).replace(/,/g, ''));
  return Number.isNaN(f) ? null : f;
}
function sum(vals) {
  const xs = vals.filter((x) => x != null);
  return xs.length ? xs.reduce((a, b) => a + b, 0) : null;
}
const rowKey = (r) => `${r.product}|${r.section}|${r.quality_grade}`;
const cellKey = (r, i) => `${rowKey(r)}|${i}`;

export default function SpecialSteelFyReport() {
  const { user } = useAuth();
  const canEdit = !!user && (user.role === 'editor' || user.role === 'admin');

  const [plants, setPlants] = useState([]);
  const [plant, setPlant] = useState('BSP');
  const [fy, setFy] = useState(CURRENT_FY);
  const [measure, setMeasure] = useState('order');
  const [decimals, setDecimals] = useState(0);
  const [data, setData] = useState(null);
  const [edits, setEdits] = useState({});    // cellKey -> string (edit mode only)
  const [editing, setEditing] = useState(false);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [downloading, setDownloading] = useState(null);
  const [status, setStatus] = useState(null);

  useEffect(() => {
    fetch(`${API}/api/special-steel-fy-report/plants`).then((r) => r.json())
      .then((d) => setPlants(d.plants || []))
      .catch((err) => setStatus({ type: 'error', text: `Plants load failed: ${err.message}` }));
  }, []);

  const query = `plant=${encodeURIComponent(plant)}&fy_start=${fy}&measure=${measure}`;

  const load = useCallback(async (q) => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/api/special-steel-fy-report?${q}`);
      if (!res.ok) throw new Error(await res.text());
      setData(await res.json());
      setEdits({});
    } catch (err) {
      setData(null);
      setStatus({ type: 'error', text: `Load failed: ${err.message}` });
    } finally {
      setLoading(false);
    }
  }, []);

  // Deferred a tick so the load's own state updates don't run synchronously
  // inside the effect (react-hooks/set-state-in-effect).
  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => { if (!cancelled) load(query); });
    return () => { cancelled = true; };
  }, [query, load]);

  const shown = (r, i) => {
    const k = cellKey(r, i);
    return k in edits ? numOrNull(edits[k]) : r.values[i];
  };
  const isChanged = (r, i) => {
    const k = cellKey(r, i);
    return k in edits && numOrNull(edits[k]) !== r.values[i];
  };

  const dirty = useMemo(() => {
    if (!data) return [];
    const out = [];
    data.groups.forEach((g) => g.rows.forEach((r) => data.months.forEach((m, i) => {
      const k = cellKey(r, i);
      if (k in edits && numOrNull(edits[k]) !== r.values[i]) out.push({ r, m, value: numOrNull(edits[k]) });
    })));
    return out;
  }, [data, edits]);

  const fmt = (v) => (v == null ? '' : v.toLocaleString('en-IN', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }));

  const confirmDiscard = () => !dirty.length || window.confirm('Discard unsaved changes?');
  const change = (setter) => (v) => { if (confirmDiscard()) { setStatus(null); setter(v); } };

  const save = async () => {
    setSaving(true);
    setStatus(null);
    let done = 0;
    try {
      for (const { r, m, value } of dirty) {
        const res = await fetch(`${API}/api/special-steel-fy-report/cell`, {
          method: 'PUT', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            plant: data.plant, month: m, product: r.product, quality_grade: r.quality_grade,
            section: r.section, measure: data.measure, value, sort_order: r.sort_order,
          }),
        });
        if (!res.ok) throw new Error(`${r.quality_grade} ${m}: ${await res.text()}`);
        done += 1;
      }
      setStatus({ type: 'success', text: `Saved ${done} cell${done === 1 ? '' : 's'} to the special steel table.` });
    } catch (err) {
      setStatus({ type: 'error', text: `Save failed after ${done} cell(s): ${err.message}` });
    } finally {
      await load(query);
      setSaving(false);
    }
  };

  const download = async (kind) => {
    setDownloading(kind);
    try {
      const res = await fetch(`${API}/api/special-steel-fy-report/${kind}?${query}&decimals=${decimals}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `SpecialSteel_${measure === 'order' ? 'Order' : 'Despatch'}_${plant}_FY${fyLabel(fy)}.${kind}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setStatus({ type: 'error', text: `Download failed: ${err.message}` });
    } finally {
      setDownloading(null);
    }
  };

  const toggleEdit = () => {
    if (editing && !confirmDiscard()) return;
    setEdits({});
    setEditing(!editing);
  };

  const hasSection = !!data?.has_section;
  const lead = hasSection ? 2 : 1;
  const nCols = lead + 13;
  const busy = downloading !== null || !data;

  const groupSums = (g) => data.months.map((_, i) => sum(g.rows.map((r) => shown(r, i))));
  const totalCells = (vals) => (
    <>
      {vals.map((v, i) => <td key={i} className={es.r} style={{ fontWeight: 700 }}>{fmt(v)}</td>)}
      <td className={es.r} style={{ fontWeight: 700 }}>{fmt(sum(vals))}</td>
    </>
  );

  return (
    <EntryPage
      maxWidth={1600}
      title="Special Steel Order / Despatch — FY Grade-wise"
      description={<>
        One plant&rsquo;s special steel order or despatch for every month of the financial year, grade by grade exactly
        as extracted and stored (no grade clubbing). A total row follows each product and the grand total is at the
        end. Unit: tonnes.{canEdit ? ' Switch on Edit to correct a figure; Save writes it back to the special steel table the reports read.' : ''}
      </>}
    >
      <ContextBar actions={
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => download('xlsx')}>
            {downloading === 'xlsx' ? 'Preparing…' : 'Download Excel'}
          </button>
          <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => download('pdf')}>
            {downloading === 'pdf' ? 'Preparing…' : 'Download PDF'}
          </button>
          {canEdit && (
            <button type="button" className="btn btn-secondary" disabled={!data || saving} onClick={toggleEdit}>
              {editing ? 'Stop editing' : 'Edit'}
            </button>
          )}
          {canEdit && editing && (
            <SaveButton dirty={dirty.length > 0} saving={saving} onClick={save}>
              Save{dirty.length ? ` (${dirty.length})` : ''}
            </SaveButton>
          )}
        </div>
      }>
        <Field label="Plant" htmlFor="ssfy-plant">
          <select id="ssfy-plant" className={es.control} value={plant} onChange={(e) => change(setPlant)(e.target.value)}>
            {(plants.length ? plants : [plant]).map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
        </Field>
        <Field label="Order / Despatch" htmlFor="ssfy-measure">
          <select id="ssfy-measure" className={es.control} value={measure} onChange={(e) => change(setMeasure)(e.target.value)}>
            {MEASURES.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
          </select>
        </Field>
        <Field label="Financial year" htmlFor="ssfy-fy">
          <select id="ssfy-fy" className={es.control} value={fy} onChange={(e) => change(setFy)(Number(e.target.value))}>
            {FY_LIST.map((y) => <option key={y} value={y}>{fyLabel(y)}</option>)}
          </select>
        </Field>
        <Field label="Decimals" htmlFor="ssfy-dec">
          <select id="ssfy-dec" className={es.control} value={decimals} onChange={(e) => setDecimals(Number(e.target.value))}>
            {[0, 1, 2, 3].map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </Field>
      </ContextBar>

      <Status status={status} />
      {editing && dirty.length > 0 && (
        <Status status={{ type: 'info', text: `${dirty.length} unsaved change${dirty.length === 1 ? '' : 's'}. Clearing a cell and saving removes its figure.` }} />
      )}

      {loading && <Loading />}

      {!loading && data && (
        <Section title={`${data.plant} — Special Steel ${data.measure_label}, FY ${data.fy_label}`}
                 sub={editing ? 'Edit mode: changed cells are highlighted until saved.' : 'Grades as stored, grouped by product.'}>
          <div style={{ overflowX: 'auto' }}>
            <table className={es.table}>
              <thead>
                <tr>
                  <th>Quality Grade</th>
                  {hasSection && <th>Section</th>}
                  {data.month_labels.map((m) => <th key={m} className={es.r}>{m}</th>)}
                  <th className={es.r}>FY Total</th>
                </tr>
              </thead>
              <tbody>
                {data.groups.map((g) => (
                  <React.Fragment key={g.product}>
                    <tr className={es.subRow}><td colSpan={nCols}>{g.product}</td></tr>
                    {g.rows.map((r) => (
                      <tr key={rowKey(r)}>
                        <td className={es.itemCell}>{r.quality_grade}</td>
                        {hasSection && <td>{r.section}</td>}
                        {data.months.map((m, i) => {
                          const k = cellKey(r, i);
                          const v = k in edits ? edits[k] : str(r.values[i]);
                          return (
                            <td key={m} className={es.r}>
                              {editing ? (
                                <input value={v} inputMode="decimal"
                                       onChange={(e) => setEdits((prev) => ({ ...prev, [k]: e.target.value }))}
                                       aria-label={`${r.quality_grade} ${data.month_labels[i]}`}
                                       className={cellClass({ changed: isChanged(r, i), filled: v !== '' })}
                                       style={{ width: 72 }} />
                              ) : fmt(r.values[i])}
                            </td>
                          );
                        })}
                        <td className={es.r} style={{ fontWeight: 600 }}>{fmt(sum(data.months.map((_, i) => shown(r, i))))}</td>
                      </tr>
                    ))}
                    <tr style={{ background: '#FEF3C7' }}>
                      <td className={es.itemCell} colSpan={lead} style={{ fontWeight: 700 }}>{g.product} Total</td>
                      {totalCells(groupSums(g))}
                    </tr>
                  </React.Fragment>
                ))}
                {data.groups.length > 0 && (
                  <tr style={{ background: '#C6EFCE' }}>
                    <td className={es.itemCell} colSpan={lead} style={{ fontWeight: 700 }}>Grand Total</td>
                    {totalCells(data.months.map((_, i) => sum(data.groups.map((g) => groupSums(g)[i]))))}
                  </tr>
                )}
                {data.groups.length === 0 && (
                  <tr><td colSpan={nCols}>No special steel data for {data.plant} in FY {data.fy_label}.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Section>
      )}
    </EntryPage>
  );
}
