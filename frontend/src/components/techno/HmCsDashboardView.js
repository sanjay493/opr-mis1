'use client';

import React, { useState, useEffect } from 'react';
import { API_BASE, selStyle, th, cell, ErrorBox, EmptyState, MONTH_ABBR, ExportButtons, downloadFile } from './shared';
import { ReportPage } from '../reports/ReportUI';

const fyLabel = (fy) => `${fy}-${String((fy + 1) % 100).padStart(2, '0')}`;
const monthHead = (ym) => `${MONTH_ABBR[parseInt(ym.slice(5, 7), 10) - 1]}-${ym.slice(2, 4)}`;
const num = (v, d) => (v ?? 0).toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d });
const ratio = (v) => (v ?? 0).toFixed(3);

const ROWS = [
  { key: 'hm', label: 'HM' },
  { key: 'pcm', label: 'HM to PCM & Others' },
  { key: 'cs', label: 'CS' },
];

const wrap = { border: '1px solid #dadce0', borderRadius: '8px', overflowX: 'auto', marginBottom: '20px' };
const heading = { fontSize: '12pt', fontWeight: 700, margin: '4px 0 8px' };

export default function HmCsDashboardView() {
  const [fys, setFys] = useState([]);
  const [fy, setFy] = useState('');
  const [decimals, setDecimals] = useState(1);   // first table only
  const [data, setData] = useState(null);
  const [downloading, setDownloading] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetch(`${API_BASE}/api/hm-cs/fys`)
      .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then((d) => { setFys(d.fys || []); if (d.fys?.length) setFy(String(d.fys[0])); })
      .catch((e) => setError(`Failed to load financial years: ${e.message}`));
  }, []);

  useEffect(() => {
    if (!fy) return;
    let stale = false;
    fetch(`${API_BASE}/api/hm-cs?fy=${fy}`)
      .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then((d) => { if (!stale) { setData(d); setError(null); } })
      .catch((e) => { if (!stale) setError(`Failed to load data: ${e.message}`); });
    return () => { stale = true; };
  }, [fy]);

  const loading = !!fy && data?.fy !== Number(fy) && !error;
  const months = data?.months || [];

  // The two on-screen tables as one export table (two sections), formatted as shown.
  const handleDownload = async (kind) => {
    setDownloading(kind);
    setError(null);
    try {
      const body = {
        title: `HM & CS — FY ${data.fy_label}`,
        subtitle: "Production and HM transfer in '000 t; ratio = CS ÷ (HM − HM to PCM & Others)",
        sheet: 'HM & CS',
        text_cols: 2,
        columns: ['Plant', 'Item', ...months.map(monthHead), 'FY Total'],
        sections: [
          {
            title: "Production and HM transfer ('000 t)",
            rows: data.plants.flatMap((p) => ROWS.map((row) => ({
              cells: [p.plant, row.label, ...p[row.key].months.map((v) => num(v, decimals)), num(p[row.key].total, decimals)],
            }))),
          },
          {
            title: 'CS to HM ratio',
            rows: data.plants.map((p) => ({
              cells: [p.plant, 'CS ÷ net HM', ...p.ratio.months.map(ratio), ratio(p.ratio.total)],
            })),
          },
        ],
      };
      const ext = kind === 'excel' ? 'xlsx' : 'pdf';
      await downloadFile(`${API_BASE}/api/techno-table-export/${kind}`, body, `HM_CS_FY${data.fy_label}.${ext}`);
    } catch (e) {
      setError(`Download failed: ${e.message}`);
    } finally {
      setDownloading(null);
    }
  };
  const plantTh = th({ textAlign: 'left', minWidth: '70px' });
  const itemTh = th({ textAlign: 'left', minWidth: '150px' });
  const numTh = th({ minWidth: '72px' });
  const totalTh = th({ minWidth: '90px', backgroundColor: '#f9ab00', color: '#3c2f00' });

  return (
    <ReportPage
      maxWidth={1500}
      title="HM & CS Dashboard"
      description="Hot metal production, hot metal sent to PCM & others (Key Parameters manual entry) and crude steel for the 5 plants, with the CS to HM ratio. Figures in '000 t."
      actions={
        <>
          <label style={{ fontSize: '10.5pt', fontWeight: 600 }}>FY</label>
          <select value={fy} onChange={(e) => setFy(e.target.value)} style={selStyle} aria-label="Financial year">
            {fys.map((y) => <option key={y} value={y}>{fyLabel(y)}</option>)}
          </select>
          <label style={{ fontSize: '10.5pt', fontWeight: 600 }}>Decimals</label>
          <select value={decimals} onChange={(e) => setDecimals(Number(e.target.value))} style={selStyle} aria-label="Decimal places (production table)">
            {[0, 1, 2, 3].map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
          {data && data.plants.length > 0 && <ExportButtons onDownload={handleDownload} downloading={downloading} disabled={loading} />}
          {loading && <span style={{ color: '#5f6368', fontSize: '10pt' }}>Loading…</span>}
        </>
      }
    >
      <ErrorBox>{error}</ErrorBox>
      {data && data.plants.length === 0 && <EmptyState>No data.</EmptyState>}

      {data && data.plants.length > 0 && (
        <>
          <div style={heading}>Production and HM transfer (&apos;000 t) — FY {data.fy_label}</div>
          <div style={wrap}>
            <table style={{ borderCollapse: 'separate', borderSpacing: 0, width: '100%' }}>
              <thead>
                <tr>
                  <th style={plantTh}>Plant</th>
                  <th style={itemTh}>Item</th>
                  {months.map((m) => <th key={m} style={numTh}>{monthHead(m)}</th>)}
                  <th style={totalTh}>FY Total</th>
                </tr>
              </thead>
              <tbody>
                {data.plants.map((p, pi) => ROWS.map((row, ri) => (
                  <tr key={`${p.plant}-${row.key}`} style={{ backgroundColor: pi % 2 ? '#f8f9fa' : '#ffffff' }}>
                    {ri === 0 && <td rowSpan={ROWS.length} style={{ ...cell, fontWeight: 800, verticalAlign: 'middle', borderBottom: '2px solid #dadce0' }}>{p.plant}</td>}
                    <td style={{ ...cell, fontWeight: 600, ...(ri === ROWS.length - 1 ? { borderBottom: '2px solid #dadce0' } : {}) }}>{row.label}</td>
                    {p[row.key].months.map((v, i) => (
                      <td key={i} style={{ ...cell, textAlign: 'right', ...(ri === ROWS.length - 1 ? { borderBottom: '2px solid #dadce0' } : {}) }}>{num(v, decimals)}</td>
                    ))}
                    <td style={{ ...cell, textAlign: 'right', fontWeight: 700, backgroundColor: '#fef7e0', ...(ri === ROWS.length - 1 ? { borderBottom: '2px solid #dadce0' } : {}) }}>{num(p[row.key].total, decimals)}</td>
                  </tr>
                )))}
              </tbody>
            </table>
          </div>

          <div style={heading}>CS to HM ratio (CS ÷ (HM − HM to PCM & Others))</div>
          <div style={wrap}>
            <table style={{ borderCollapse: 'separate', borderSpacing: 0, width: '100%' }}>
              <thead>
                <tr>
                  <th style={plantTh}>Plant</th>
                  {months.map((m) => <th key={m} style={numTh}>{monthHead(m)}</th>)}
                  <th style={totalTh}>FY</th>
                </tr>
              </thead>
              <tbody>
                {data.plants.map((p, pi) => (
                  <tr key={p.plant} style={{ backgroundColor: pi % 2 ? '#f8f9fa' : '#ffffff' }}>
                    <td style={{ ...cell, fontWeight: 800 }}>{p.plant}</td>
                    {p.ratio.months.map((v, i) => <td key={i} style={{ ...cell, textAlign: 'right' }}>{ratio(v)}</td>)}
                    <td style={{ ...cell, textAlign: 'right', fontWeight: 700, backgroundColor: '#fef7e0' }}>{ratio(p.ratio.total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={{ fontSize: '9pt', color: '#5f6368' }}>
            HM and CS are the monthly production actuals; HM to PCM &amp; Others is the manual entry under Key Parameters.
            Ratio = CS ÷ (HM − HM to PCM &amp; Others); a month with no PCM entry counts as 0. FY ratio = CS total ÷ net HM total over the months that have both.
          </div>
        </>
      )}
    </ReportPage>
  );
}
