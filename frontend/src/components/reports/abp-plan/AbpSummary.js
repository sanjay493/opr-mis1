'use client';

import React, { useEffect, useState } from 'react';
import { Field, FilterBar, Loading, ReportPage, Status, wb } from '../ReportUI';

const API = process.env.NEXT_PUBLIC_API_URL || '';
const RULE = '1px solid #000';
const PLAN_BG = '#dce6f1';     // colors_config.json abp_plan_bg

// Shared by the ABP planning tabs: the API helpers, the table renderer for the
// backend's report shape (abp_plan_report.py), and the page of the BF, SMS and
// balance tabs.

export const fyLabel = (y) => `${y}-${String((Number(y) + 1) % 100).padStart(2, '0')}`;

export const fmt = (v, d = 0) => {
  if (v == null) return '';
  if (typeof v === 'string') return v;
  const s = v.toFixed(d);
  return /^-0(\.0*)?$/.test(s) ? s.slice(1) : s;
};

export async function api(path, options) {
  const res = await fetch(`${API}/api/abp-plan${path}`, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `HTTP ${res.status}`);
  return body;
}

export const post = (path, body) => api(path, {
  method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}),
});

export async function download(path) {
  const res = await fetch(`${API}/api/abp-plan${path}`);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(`Download failed: ${body.detail || `HTTP ${res.status}`}`);
  }
  const cd = res.headers.get('content-disposition') || '';
  const url = window.URL.createObjectURL(await res.blob());
  const a = document.createElement('a');
  a.href = url;
  a.download = (cd.match(/filename="([^"]+)"/) || [])[1] || 'ABP';
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

export function Downloads({ path, disabled, query = '', onError }) {
  const [busy, setBusy] = useState('');
  const go = async (ext) => {
    setBusy(ext);
    onError(null);
    try {
      await download(`${path}/${ext}${query}`);
    } catch (e) {
      onError(e.message);
    } finally {
      setBusy('');
    }
  };
  return [['xlsx', 'Excel'], ['pdf', 'PDF']].map(([ext, label]) => (
    <button key={ext} type="button" className={`${wb.btn} ${wb.btnGhost}`} disabled={disabled || !!busy} onClick={() => go(ext)}>
      {busy === ext ? 'Preparing…' : `⬇ ${label}`}
    </button>
  ));
}

const cell = (extra) => ({ border: RULE, padding: '2px 5px', fontSize: '9pt', textAlign: 'center', whiteSpace: 'nowrap', ...extra });

export function ReportTables({ report }) {
  return (
    <div style={{ background: '#fff', padding: 12, borderRadius: 8, border: '1px solid #e2e8f0', color: '#000' }}>
      <div style={{ fontFamily: "'Times New Roman', serif", fontSize: '13pt', fontWeight: 700 }}>{report.title}</div>
      <div style={{ fontSize: '8pt', marginBottom: 4 }}>Unit: &apos;000 T unless stated</div>
      {report.tables.map((t) => (
        <div key={t.title} style={{ overflowX: 'auto', marginBottom: 12 }}>
          {t.title && <h3 style={{ fontSize: '10.5pt', margin: '6px 0 4px' }}>{t.title}</h3>}
          <table style={{ borderCollapse: 'collapse', border: RULE, fontFamily: 'Arial, sans-serif' }}>
            <thead>
              {t.head.map((row, i) => (
                <tr key={i}>
                  {row.map((h, k) => (
                    <th key={k} rowSpan={h.rs} colSpan={h.cs} style={cell({ fontSize: '8.5pt', fontWeight: 700, whiteSpace: 'normal' })}>{h.t}</th>
                  ))}
                </tr>
              ))}
            </thead>
            <tbody>
              {t.rows.map((r, i) => (
                <tr key={i}>
                  {r.cells.map((v, k) => {
                    const long = typeof v === 'string' && v.length > 12;
                    return (
                      <td key={k} style={cell({
                        fontWeight: r.total ? 700 : 400,
                        textAlign: long || k === 0 ? 'left' : 'center',
                        ...(long ? { whiteSpace: 'normal', minWidth: 220 } : {}),
                        background: t.plan_from != null && k >= t.plan_from ? PLAN_BG : undefined,
                      })}>
                        {fmt(v, t.dec[k])}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
      {report.notes.map((n) => <div key={n} style={{ fontSize: '8.5pt' }}>{n}</div>)}
    </div>
  );
}

export default function AbpSummary({ kind, title, description }) {
  const [fys, setFys] = useState([]);
  const [fy, setFy] = useState('');
  // The loaded report and the fy it is for; loading = it is for another.
  const [result, setResult] = useState({ fy: '', report: null });
  const [error, setError] = useState(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    api('/fys')
      .then((d) => { setFys(d.fys); if (d.default) setFy(String(d.default)); })
      .catch((e) => setError(`Could not load financial years: ${e.message}`));
  }, []);

  useEffect(() => {
    if (!fy) return undefined;
    let live = true;
    api(`/report/${kind}?fy=${fy}`)
      .then((report) => { if (live) { setResult({ fy, report }); setError(null); } })
      .catch((e) => { if (live) { setResult({ fy, report: null }); setError(e.message); } });
    return () => { live = false; };
  }, [fy, kind, reload]);

  const loading = !!fy && result.fy !== fy;
  return (
    <ReportPage title={title} description={description}>
      <FilterBar actions={(
        <>
          <button type="button" className={`${wb.btn} ${wb.btnGhost}`} disabled={!fy} onClick={() => setReload((n) => n + 1)}>Refresh</button>
          <Downloads path={`/report/${kind}`} query={`?fy=${fy}`} disabled={loading || !result.report} onError={setError} />
        </>
      )}>
        <Field label="FY" htmlFor={`abp-${kind}-fy`}>
          <select id={`abp-${kind}-fy`} className={wb.select} value={fy} onChange={(e) => setFy(e.target.value)}>
            {fys.map((y) => <option key={y} value={y}>{fyLabel(y)}</option>)}
          </select>
        </Field>
      </FilterBar>
      <Status status={error && { type: 'error', text: error }} />
      {loading && !result.report && !error && <Loading />}
      {result.report && <div style={{ opacity: loading ? 0.5 : 1 }}><ReportTables report={result.report} /></div>}
    </ReportPage>
  );
}
