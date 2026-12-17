'use client';

import React, { useEffect, useState } from 'react';
import { ReportPage } from '../ReportUI';

const API = process.env.NEXT_PUBLIC_API_URL || '';

const MONTH_LABEL = {
  '01': 'Jan', '02': 'Feb', '03': 'Mar', '04': 'Apr', '05': 'May', '06': 'Jun',
  '07': 'Jul', '08': 'Aug', '09': 'Sep', '10': 'Oct', '11': 'Nov', '12': 'Dec',
};

const TH = {
  padding: '6px 8px', border: '1px solid #cbd5e1', fontWeight: 700,
  fontSize: 12, backgroundColor: '#1e3a5f', color: '#fff', whiteSpace: 'nowrap',
};
const SUB_TH = { ...TH, backgroundColor: '#3e6494', fontWeight: 500, fontSize: 10.5 };
const TD = {
  padding: '5px 8px', border: '1px solid #dadce0', fontSize: 12,
  textAlign: 'right', whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums',
};
const LBL_TD = { ...TD, textAlign: 'left' };
const SEP = '2px solid #94a3b8';

export default function CoalFluxMinesPage() {
  const [fys, setFys] = useState([]);
  const [fyStart, setFyStart] = useState(null);
  const [inTonnes, setInTonnes] = useState(false);
  const [data, setData] = useState(null);
  const [loadedFy, setLoadedFy] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const r = await fetch(`${API}/api/production-fys`);
        const d = await r.json();
        setFys(d.fys || []);
        if (d.fys?.length) setFyStart(d.fys[0].fy_start);
      } catch (e) {
        setError(`Could not load financial years: ${e.message}`);
      }
    })();
  }, []);

  // State is set only in the fetch callbacks; "loading" = the shown FY isn't the selected one yet.
  useEffect(() => {
    if (fyStart == null) return;
    let stale = false;
    (async () => {
      let next = null, err = null;
      try {
        const r = await fetch(`${API}/api/mines-group-wise/coal-flux?fy_start=${fyStart}`);
        if (!r.ok) throw new Error(await r.text());
        next = await r.json();
      } catch (e) {
        err = `Load failed: ${e.message}`;
      }
      if (stale) return;
      setData(next); setError(err); setLoadedFy(fyStart);
    })();
    return () => { stale = true; };
  }, [fyStart]);
  const loading = fyStart != null && loadedFy !== fyStart;

  const fmt = (v) => {
    if (v == null) return '—';
    return inTonnes ? Math.round(v * 1000).toLocaleString('en-IN') : v.toFixed(3);
  };
  const monthHeader = (m) => `${MONTH_LABEL[m.slice(5)]}'${m.slice(2, 4)}`;

  const hasAny = data?.rows.some((r) => r.fy_total.plan != null || r.fy_total.actual != null);

  // One table per block (Coal Mines / Flux Mines); the Item cell spans its rows.
  const renderBlock = (block) => {
    const rows = data.rows.filter((r) => r.block === block);
    const span = (i) => {
      if (i > 0 && rows[i - 1].measure === rows[i].measure) return 0;
      let n = 1;
      while (rows[i + n]?.measure === rows[i].measure) n += 1;
      return n;
    };
    return (
      <React.Fragment key={block}>
        <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: '#1e3a5f', margin: '4px 0 8px' }}>
          {block} ({inTonnes ? 'Tonnes' : "'000 T"})
        </h3>
        <div className="cfm-wrap" style={{ overflowX: 'auto', border: '1px solid #dadce0', borderRadius: 8, marginBottom: 26 }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr>
                <th rowSpan={2} style={{ ...TH, textAlign: 'left', verticalAlign: 'middle' }}>Item</th>
                <th rowSpan={2} style={{ ...TH, textAlign: 'left', verticalAlign: 'middle' }}>Mine / Commodity</th>
                {data.months.map((m) => (
                  <th key={m} colSpan={2} style={{ ...TH, textAlign: 'center', borderLeft: '2px solid #64748b' }}>{monthHeader(m)}</th>
                ))}
                <th colSpan={2} style={{ ...TH, textAlign: 'center', borderLeft: '2px solid #64748b' }}>FY Total</th>
              </tr>
              <tr>
                {[...data.months, 'fy'].map((m) => (
                  <React.Fragment key={m}>
                    <th style={{ ...SUB_TH, borderLeft: '2px solid #64748b' }}>App</th>
                    <th style={SUB_TH}>Act</th>
                  </React.Fragment>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => {
                const tot = r.is_total;
                const c = tot ? '#9a3412' : undefined;
                return (
                  <tr key={`${r.measure}-${r.label}`} style={tot ? { background: '#fef3c7' } : undefined}>
                    {span(i) > 0 && (
                      <td rowSpan={span(i)} style={{ ...LBL_TD, fontWeight: 700, verticalAlign: 'top', background: '#f8fafc' }}>
                        {r.measure}
                      </td>
                    )}
                    <td style={{ ...LBL_TD, fontWeight: tot ? 700 : 500, color: c }}>{r.label}</td>
                    {[...data.months.map((m) => r.months[m]), r.fy_total].map((cell, j) => (
                      <React.Fragment key={j}>
                        <td style={{ ...TD, color: c || '#6b7280', fontWeight: tot ? 600 : 400, borderLeft: SEP }}>{fmt(cell.plan)}</td>
                        <td style={{ ...TD, color: c, fontWeight: tot ? 700 : 500 }}>{fmt(cell.actual)}</td>
                      </React.Fragment>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </React.Fragment>
    );
  };

  const sel = { padding: '7px 10px', fontSize: 14, border: '1px solid #d1d5db', borderRadius: 4 };
  const lbl = { fontSize: 13, fontWeight: 600, color: '#374151' };

  return (
    <ReportPage
      maxWidth={1700}
      title={<>SAIL Coal &amp; Flux Mines — Month-wise</>}
      description={<>FY {data?.fy_label || ''} · Production &amp; Despatch · App (plan) vs Actual, month-wise</>}
    >
      <style>{`
        @media print {
          @page { size: A4 landscape; margin: 9mm; }
          .no-print { display: none !important; }
          .cfm-wrap { overflow: visible !important; border: none !important; }
          h3 { break-after: avoid; }
          tr { break-inside: avoid; }
        }
      `}</style>

      <div className="no-print" style={{
        display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap',
        marginBottom: 16, border: '1px solid #dadce0', borderRadius: 8, padding: '13px 16px',
      }}>
        <label style={lbl} htmlFor="cfm-fy">FY</label>
        <select id="cfm-fy" value={fyStart ?? ''} onChange={(e) => setFyStart(Number(e.target.value))} style={sel}>
          {fys.map((f) => <option key={f.fy_start} value={f.fy_start}>{f.label}</option>)}
        </select>

        <div style={{ display: 'flex', border: '1px solid #d1d5db', borderRadius: 6, overflow: 'hidden', marginLeft: 8 }}>
          {[{ on: false, t: "'000 T" }, { on: true, t: 'Tonnes' }].map(({ on, t }) => (
            <button key={t} type="button" onClick={() => setInTonnes(on)} style={{
              padding: '7px 13px', fontSize: 12.5, fontWeight: 600, border: 'none', cursor: 'pointer',
              background: inTonnes === on ? '#1a73e8' : '#fff', color: inTonnes === on ? '#fff' : '#374151',
            }}>{t}</button>
          ))}
        </div>

        <button type="button" onClick={() => window.print()} disabled={!hasAny} style={{
          marginLeft: 10, padding: '7px 14px', fontSize: 12.5, fontWeight: 600, borderRadius: 6,
          border: '1px solid #d1d5db', background: '#fff', color: '#374151',
          cursor: hasAny ? 'pointer' : 'not-allowed', opacity: hasAny ? 1 : 0.5,
        }}>🖨 Print</button>

        <span style={{ marginLeft: 'auto', fontSize: 13, color: '#5f6368' }}>{loading && '⟳ loading…'}</span>
      </div>

      {error && (
        <div style={{ padding: '10px 16px', borderRadius: 6, marginBottom: 14, fontSize: 14, background: '#fef2f2', color: '#991b1b', border: '1px solid #fca5a5' }}>
          {error}
        </div>
      )}

      {!loading && data && !hasAny ? (
        <div style={{ color: '#9ca3af', fontSize: 14, padding: '50px 0', textAlign: 'center', border: '2px dashed #dadce0', borderRadius: 8 }}>
          No coal or flux mines data for FY {data.fy_label}.
        </div>
      ) : data && ['Coal Mines', 'Flux Mines'].map(renderBlock)}

      <div style={{ marginTop: 8, fontSize: 12, color: '#9ca3af' }}>
        Source: the SAIL Mines monthly entries that feed the SAIL Mines Production &amp; Despatch page.
        App = plan. FY Total sums the months that have data, so FY Actual covers only the months entered
        so far. Values in &apos;000 tonnes (Tonnes view ×1000).
      </div>
    </ReportPage>
  );
}
