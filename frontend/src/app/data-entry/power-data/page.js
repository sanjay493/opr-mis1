'use client';

// Edit any month's "Plant Wise Power Data" (PDF page of that name): the
// power_monthly figures for every plant, month or cumulative snapshot, via
// GET/PUT /api/power-omi/month. A cleared cell is saved as empty (null).

import React, { useState, useCallback, useEffect } from 'react';
import RequireEditor from '@/components/RequireEditor';
import GlobalNavbar from '@/components/GlobalNavbar';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || '';

function defaultMonth() {
  const d = new Date();
  d.setMonth(d.getMonth() - 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

const th = { padding: '6px 8px', fontSize: '9pt', fontWeight: 700, color: '#5f6368', borderBottom: '1px solid #dadce0', whiteSpace: 'nowrap', backgroundColor: '#f8f9fa' };

function PowerDataEditor() {
  const [month, setMonth] = useState(defaultMonth);
  const [cum, setCum] = useState(false);
  const [layout, setLayout] = useState(null);
  const [values, setValues] = useState({});
  const [edits, setEdits] = useState({});
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState(null);

  const load = useCallback(async () => {
    if (!/^\d{4}-\d{2}$/.test(month)) return;
    setLoading(true);
    setEdits({});
    try {
      const res = await fetch(`${API_BASE_URL}/api/power-omi/month?month=${month}`);
      if (!res.ok) throw new Error(await res.text());
      const json = await res.json();
      setLayout(json);
      setValues(json.values);
    } catch (err) {
      setStatus({ type: 'error', text: `Load failed: ${err.message}` });
    } finally {
      setLoading(false);
    }
  }, [month]);

  useEffect(() => { load(); }, [load]);

  const key = (plant, item) => `${plant}|${cum ? `${item}_cum` : item}`;
  const stored = (plant, item) => {
    const v = values[plant]?.[cum ? `${item}_cum` : item];
    return v === null || v === undefined ? '' : String(v);
  };
  const current = (plant, item) => {
    const e = edits[key(plant, item)];
    return e !== undefined ? e : stored(plant, item);
  };
  const editCount = Object.keys(edits).length;

  const onChange = (plant, item, text) => {
    const k = key(plant, item);
    setEdits((prev) => {
      const next = { ...prev };
      if (text === stored(plant, item)) delete next[k]; else next[k] = text;
      return next;
    });
  };

  const save = async () => {
    const out = [];
    for (const [k, text] of Object.entries(edits)) {
      const [plant, item] = k.split('|');
      const t = text.trim();
      if (t !== '' && Number.isNaN(Number(t))) {
        setStatus({ type: 'error', text: `"${text}" is not a number (${plant} ${item}).` });
        return;
      }
      out.push({ plant, item, value: t === '' ? null : Number(t) });
    }
    setSaving(true);
    setStatus(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/power-omi/month`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ month, values: out }),
      });
      if (!res.ok) throw new Error(await res.text());
      setStatus({ type: 'success', text: `Saved ${out.length} value(s).` });
      await load();
    } catch (err) {
      setStatus({ type: 'error', text: `Save failed: ${err.message}` });
    } finally {
      setSaving(false);
    }
  };

  // Group header spans, in column order.
  const groups = [];
  (layout?.columns || []).forEach((c) => {
    const last = groups[groups.length - 1];
    if (last && last.name === c.group) last.span += 1; else groups.push({ name: c.group, span: 1 });
  });

  return (
    <div style={{ height: '100vh', display: 'flex', flexDirection: 'column', backgroundColor: '#ffffff' }}>
      <GlobalNavbar />
      <main style={{ flex: 1, overflow: 'auto', padding: '32px', width: '100%', boxSizing: 'border-box' }}>
        <h1 style={{ fontSize: '24px', fontWeight: 800, color: '#202124', marginBottom: '6px' }}>⚡ Plant Wise Power Data</h1>
        <p style={{ fontSize: '10pt', color: '#5f6368', margin: '0 0 16px' }}>
          Edit any month&apos;s power figures behind the PDF page &ldquo;Plant Wise Power Data&rdquo;. Clear a cell to remove its value.
        </p>

        <div style={{ display: 'flex', gap: '16px', alignItems: 'center', flexWrap: 'wrap', marginBottom: '14px', fontSize: '10pt' }}>
          <label>Month:{' '}
            <input type="month" value={month} onChange={(e) => e.target.value && setMonth(e.target.value)}
              style={{ padding: '4px 8px', border: '1px solid #dadce0', borderRadius: '4px' }} />
          </label>
          <label>Figures:{' '}
            <select value={cum ? 'cum' : 'month'} onChange={(e) => setCum(e.target.value === 'cum')}
              style={{ padding: '4px 8px', border: '1px solid #dadce0', borderRadius: '4px' }}>
              <option value="month">Month</option>
              <option value="cum">Cumulative (Cum. row)</option>
            </select>
          </label>
          <button onClick={save} disabled={saving || editCount === 0}
            style={{ padding: '6px 18px', borderRadius: '4px', border: 'none', fontWeight: 700, color: '#fff',
              backgroundColor: saving || editCount === 0 ? '#9aa0a6' : '#1a73e8', cursor: saving || editCount === 0 ? 'default' : 'pointer' }}>
            {saving ? 'Saving…' : `Save${editCount ? ` (${editCount})` : ''}`}
          </button>
          {editCount > 0 && <button onClick={() => setEdits({})} style={{ padding: '6px 12px', border: '1px solid #dadce0', borderRadius: '4px', background: '#fff', cursor: 'pointer' }}>Discard</button>}
        </div>

        {status && (
          <div style={{ marginBottom: '12px', padding: '8px 12px', borderRadius: '4px', fontSize: '10pt',
            backgroundColor: status.type === 'error' ? '#fce8e6' : '#e6f4ea', color: status.type === 'error' ? '#c5221f' : '#137333' }}>
            {status.text}
          </div>
        )}

        {loading || !layout ? (
          <div style={{ padding: '24px', color: '#5f6368' }}>Loading…</div>
        ) : (
          <div style={{ overflowX: 'auto', border: '1px solid #dadce0', borderRadius: '8px' }}>
            <table style={{ borderCollapse: 'collapse', fontSize: '9.5pt' }}>
              <thead>
                <tr>
                  <th style={th} rowSpan={2}>Plant</th>
                  {groups.map((g) => <th key={g.name} colSpan={g.span} style={{ ...th, textAlign: 'center' }}>{g.name}</th>)}
                </tr>
                <tr>{layout.columns.map((c) => <th key={c.item} style={{ ...th, textAlign: 'center' }}>{c.label}</th>)}</tr>
              </thead>
              <tbody>
                {layout.plants.map((plant, i) => (
                  <tr key={plant} style={{ backgroundColor: i % 2 ? '#f8f9fa' : '#fff' }}>
                    <td style={{ padding: '4px 10px', fontWeight: 700 }}>{plant}</td>
                    {layout.columns.map((c) => {
                      const edited = edits[key(plant, c.item)] !== undefined;
                      return (
                        <td key={c.item} style={{ padding: '2px 3px' }}>
                          <input value={current(plant, c.item)} inputMode="decimal"
                            onChange={(e) => onChange(plant, c.item, e.target.value)}
                            style={{ width: '82px', padding: '4px 6px', textAlign: 'right', border: '1px solid #dadce0',
                              borderRadius: '3px', backgroundColor: edited ? '#fef7e0' : '#fff' }} />
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  );
}

export default function PowerDataPage() {
  return (
    <RequireEditor>
      <PowerDataEditor />
    </RequireEditor>
  );
}
