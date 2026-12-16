'use client';

import React, { useEffect, useState } from 'react';
import { ReportPage, Empty } from '../ReportUI';

const API = process.env.NEXT_PUBLIC_API_URL || '';

// Every production (Actual / ABP / MoU) and techno (month / till month) figure
// stored for one plant and month, from GET /api/plant-month-data (backend
// api_plant_month_data.py). The page shows the endpoint URL to hand to other
// systems, a JSON download and a readable preview.
const now = new Date();
const LAST_MONTH = new Date(now.getFullYear(), now.getMonth() - 1, 1);
const DEFAULT_MONTH = `${LAST_MONTH.getFullYear()}-${String(LAST_MONTH.getMonth() + 1).padStart(2, '0')}`;

const selectStyle = { padding: '7px 10px', fontSize: 14, border: '1px solid #d1d5db', borderRadius: 4 };
const labelStyle = { fontSize: 13, fontWeight: 600, color: '#374151' };
const TH = { padding: '6px 10px', border: '1px solid #cbd5e1', background: '#1e3a5f', color: '#fff', fontSize: 13, textAlign: 'left' };
const TD = { padding: '4px 10px', border: '1px solid #e2e8f0', fontSize: 13 };
const NUM = { ...TD, textAlign: 'right', fontVariantNumeric: 'tabular-nums' };

const fmt = (v) => (v === null || v === undefined ? '' : typeof v === 'number' ? String(+v.toFixed(4)) : String(v));

export default function PlantMonthData() {
  const [plants, setPlants] = useState([]);
  const [plant, setPlant] = useState('BSP');
  const [month, setMonth] = useState(DEFAULT_MONTH);
  const [result, setResult] = useState({ path: null, data: null, error: null });
  const [plantsError, setPlantsError] = useState(null);

  const path = `/api/plant-month-data?plant=${plant}&month=${month}`;
  const fullUrl = typeof window === 'undefined' ? path : `${window.location.origin}${path}`;

  useEffect(() => {
    fetch(`${API}/api/plant-month-data/plants`).then((r) => r.json())
      .then((d) => setPlants(d.plants || []))
      .catch((err) => setPlantsError(`Plants load failed: ${err.message}`));
  }, []);

  useEffect(() => {
    if (!month) return;
    fetch(`${API}${path}`)
      .then(async (r) => {
        const d = await r.json();
        if (!r.ok) throw new Error(d.detail || r.statusText);
        setResult({ path, data: d, error: null });
      })
      .catch((err) => setResult({ path, data: null, error: err.message }));
  }, [path, month]);

  // Loading until the result on screen is the one for the current selection.
  const loading = !!month && result.path !== path;
  const data = loading ? null : result.data;
  const error = plantsError || (loading ? null : result.error);

  const download = () => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${plant}_${month}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  const prod = data?.production || {};
  const items = [...new Set(['actual', 'abp', 'mou'].flatMap((m) => Object.keys(prod[m] || {})))].sort();
  const units = Object.entries(data?.techno || {});

  return (
    <ReportPage
      maxWidth={1240}
      title="Plant Month Data (API)"
      description="All production and techno data of one plant for one month, as JSON or Excel."
    >
      <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap', marginBottom: 14, border: '1px solid #dadce0', borderRadius: 8, padding: '14px 18px' }}>
        <label style={labelStyle} htmlFor="pmd-plant">Plant</label>
        <select id="pmd-plant" value={plant} onChange={(e) => setPlant(e.target.value)} style={selectStyle}>
          {(plants.length ? plants : [plant]).map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
        <label style={{ ...labelStyle, marginLeft: 12 }} htmlFor="pmd-month">Month</label>
        <input id="pmd-month" type="month" value={month} onChange={(e) => setMonth(e.target.value)} style={selectStyle} />
        <button onClick={download} disabled={!data} style={{ marginLeft: 12, padding: '7px 16px', fontSize: 13, fontWeight: 600, borderRadius: 6, border: '1px solid #1a73e8', background: '#1a73e8', color: '#fff', cursor: data ? 'pointer' : 'not-allowed', opacity: data ? 1 : 0.5 }}>
          Download JSON
        </button>
        <a href={data ? `${API}/api/plant-month-data/xlsx?plant=${plant}&month=${month}` : undefined} aria-disabled={!data}
          style={{ padding: '7px 16px', fontSize: 13, fontWeight: 600, borderRadius: 6, border: '1px solid #188038', background: '#188038', color: '#fff', textDecoration: 'none', pointerEvents: data ? 'auto' : 'none', opacity: data ? 1 : 0.5 }}>
          Download Excel
        </a>
      </div>

      <div style={{ marginBottom: 18, fontSize: 13, background: '#e8f0fe', border: '1px solid #aecbfa', borderRadius: 8, padding: '14px 18px' }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: '#174ea6', marginBottom: 8 }}>🔗 API URLs for {plant}, {month}</div>
        {[['JSON', fullUrl], ['Excel', fullUrl.replace('/api/plant-month-data', '/api/plant-month-data/xlsx')]].map(([name, u]) => (
          <div key={name} style={{ marginBottom: 6 }}>
            <span style={{ ...labelStyle, display: 'inline-block', width: 52 }}>{name}</span>
            <a href={u} target="_blank" rel="noreferrer" style={{ fontFamily: 'monospace', wordBreak: 'break-all' }}>{u}</a>
            <button onClick={() => navigator.clipboard?.writeText(u)} style={{ marginLeft: 8, padding: '2px 10px', fontSize: 12, borderRadius: 4, border: '1px solid #d1d5db', background: '#fff', cursor: 'pointer' }}>Copy</button>
          </div>
        ))}
        <div style={{ marginTop: 6, color: '#4b5563' }}>
          Needs login. Outside systems send an API key (an administrator makes one on Admin &gt; API Keys) in the
          header <code>X-API-Key: &lt;key&gt;</code>, e.g. <code>curl -H &quot;X-API-Key: &lt;key&gt;&quot; &quot;{fullUrl}&quot;</code>
        </div>
      </div>

      {error && <Empty>{error}</Empty>}
      {loading && <Empty>Loading…</Empty>}

      {data && !loading && (
        <>
          <h3 style={{ fontSize: 15, margin: '6px 0' }}>Production ({items.length} items)</h3>
          {items.length ? (
            <table style={{ borderCollapse: 'collapse', marginBottom: 20 }}>
              <thead><tr><th style={TH}>Item</th><th style={TH}>Actual</th><th style={TH}>ABP</th><th style={TH}>MoU</th></tr></thead>
              <tbody>
                {items.map((it) => (
                  <tr key={it}>
                    <td style={TD}>{it}</td>
                    <td style={NUM}>{fmt(prod.actual?.[it])}</td>
                    <td style={NUM}>{fmt(prod.abp?.[it])}</td>
                    <td style={NUM}>{fmt(prod.mou?.[it])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <Empty>No production data for {plant} in {month}.</Empty>}

          <h3 style={{ fontSize: 15, margin: '6px 0' }}>Techno ({units.length} units)</h3>
          {units.length ? units.map(([unit, blob]) => {
            const keys = [...new Set([...Object.keys(blob?.month || {}), ...Object.keys(blob?.till_month || {})])];
            return (
              <details key={unit} style={{ marginBottom: 8 }}>
                <summary style={{ cursor: 'pointer', fontWeight: 600, fontSize: 14 }}>{unit} ({keys.length} parameters)</summary>
                <table style={{ borderCollapse: 'collapse', margin: '6px 0 10px' }}>
                  <thead><tr><th style={TH}>Parameter</th><th style={TH}>Month</th><th style={TH}>Till Month</th></tr></thead>
                  <tbody>
                    {keys.map((k) => (
                      <tr key={k}>
                        <td style={TD}>{k}</td>
                        <td style={NUM}>{fmt(blob?.month?.[k])}</td>
                        <td style={NUM}>{fmt(blob?.till_month?.[k])}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </details>
            );
          }) : <Empty>No techno data for {plant} in {month}.</Empty>}
        </>
      )}
    </ReportPage>
  );
}
