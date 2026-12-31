'use client';

import React, { useState, useEffect, useMemo } from 'react';
import {
  API_BASE, MONTH_NAMES_FULL, MONTH_NUM, YEARS, FY_END_YEARS, CURRENT_FY_END_YEAR,
  getDefaultPeriod, fmtNum as fmtNum3, cell, selStyle, th, pillStyle, SegmentedToggle,
  ErrorBox, EmptyState, TabIntro, ExportButtons, downloadFile,
} from './shared';
import { ReportPage } from '../reports/ReportUI';

const fmtNum = (v) => fmtNum3(v, 2);
// Production (t) and Avg. Daily Prod (TPD) come back as whole numbers.
const fmtDisplay = (d) => (Number.isInteger(d) ? d.toLocaleString('en-IN') : d);

// Best/worst month of a furnace's row, marked by the backend; worst is also
// italic so the two differ without colour.
const MARK_STYLE = {
  best: { backgroundColor: '#ceead6', color: '#0d652d' },
  worst: { backgroundColor: '#fad2cf', color: '#a50e0e', fontStyle: 'italic' },
};
const MARK_LABEL = { best: 'Best month', worst: 'Worst month' };

export default function TechnoBfFurnaceView() {
  const def = getDefaultPeriod();
  const [meta, setMeta] = useState(null);
  const [metaError, setMetaError] = useState(null);
  const [selectedFurnaces, setSelectedFurnaces] = useState([]);
  const [selectedParams, setSelectedParams] = useState([]);
  const [mode, setMode] = useState('range'); // 'range' | 'annual'
  const [error, setError] = useState(null);
  const [downloading, setDownloading] = useState(null);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);

  // Duration inputs
  // Range defaults to April of the latest month's FY through that month.
  const defFyStartYear = MONTH_NAMES_FULL.indexOf(def.monthName) >= 3 ? def.year : String(Number(def.year) - 1);
  const [startMonthName, setStartMonthName] = useState('April');
  const [startYear, setStartYear] = useState(defFyStartYear);
  const [endMonthName, setEndMonthName] = useState(def.monthName);
  const [endYear, setEndYear] = useState(def.year);
  // Annual: one column per selected FY (end year). Defaults to the last
  // completed FY — the current one has no March figures yet.
  const [fyEndYears, setFyEndYears] = useState([CURRENT_FY_END_YEAR - 1]);

  useEffect(() => {
    fetch(`${API_BASE}/api/techno-bf-furnace/meta`)
      .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then((d) => {
        setMeta(d);
        setSelectedFurnaces(d.furnace_keys || []);
        setSelectedParams((d.params || []).map((p) => p.key));
      })
      .catch((e) => setMetaError(`Failed to load furnace/parameter list: ${e.message}`));
  }, []);

  const toggleFurnace = (key) => setSelectedFurnaces((prev) =>
    prev.includes(key) ? prev.filter((x) => x !== key) : [...prev, key]);
  const toggleFy = (y) => setFyEndYears((prev) =>
    prev.includes(y) ? prev.filter((x) => x !== y) : [...prev, y].sort((a, b) => a - b));
  const toggleParam = (key) => setSelectedParams((prev) =>
    prev.includes(key) ? prev.filter((x) => x !== key) : [...prev, key]);

  const allFurnaceKeys = meta?.furnace_keys || [];
  const allParamKeys = useMemo(() => (meta?.params || []).map((p) => p.key), [meta]);

  const buildBody = () => {
    const body = {
      furnaces: selectedFurnaces,
      params: selectedParams.length === allParamKeys.length ? null : selectedParams,
      mode,
    };
    if (mode === 'range') {
      body.start_month = `${startYear}-${MONTH_NUM[startMonthName]}`;
      body.end_month = `${endYear}-${MONTH_NUM[endMonthName]}`;
    } else if (mode === 'annual') {
      body.fy_end_years = fyEndYears;
    }
    return body;
  };

  // Hide a generated table once its inputs change, so the table on screen
  // and the Excel/PDF export (built from the current inputs) always match.
  const inputsKey = JSON.stringify(buildBody());
  const [dataKey, setDataKey] = useState(null);
  const current = dataKey === inputsKey ? data : null;

  const fetchReport = () => {
    if (selectedFurnaces.length === 0) { setError('Select at least one furnace.'); return; }
    if (mode === 'annual' && fyEndYears.length === 0) { setError('Select at least one financial year.'); return; }
    setLoading(true);
    setError(null);
    fetch(`${API_BASE}/api/techno-bf-furnace/report`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(buildBody()),
    })
      .then(async (r) => {
        if (!r.ok) { const b = await r.json().catch(() => ({})); throw new Error(b.detail || `HTTP ${r.status}`); }
        return r.json();
      })
      .then((d) => { setData(d); setDataKey(inputsKey); })
      .catch((e) => setError(`Failed to load data: ${e.message}`))
      .finally(() => setLoading(false));
  };

  const handleDownload = async (kind) => {
    setDownloading(kind);
    try {
      await downloadFile(
        `${API_BASE}/api/techno-bf-furnace/${kind}`,
        buildBody(),
        `BF_Techno_Report.${kind === 'excel' ? 'xlsx' : 'pdf'}`
      );
    } catch (e) {
      setError(`Download failed: ${e.message}`);
    } finally {
      setDownloading(null);
    }
  };

  return (
    <ReportPage maxWidth={1500}>
      <TabIntro title="BF Furnace-wise Parameters">
        Furnace-wise techno-economic parameters for any SAIL blast furnace — each month of a custom
        month range plus that range&apos;s cumulative (weighted average, harmonic mean, or sum,
        whichever the parameter uses, weighted by that furnace&apos;s own production during exactly
        that range), or one or more full financial years (April-March) side by side.
      </TabIntro>

      <ErrorBox>{metaError}</ErrorBox>

      {meta && (
        <div style={{
          padding: '16px 20px', border: '1px solid #dadce0', borderRadius: '8px',
          backgroundColor: '#f8f9fa', marginBottom: '20px',
        }}>
          {/* Furnace picker, grouped by plant */}
          <div style={{ marginBottom: '14px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
              <span style={{ fontSize: '11pt', fontWeight: 600, color: '#202124' }}>Furnaces</span>
              <button onClick={() => setSelectedFurnaces(allFurnaceKeys)} style={{ ...pillStyle(false), padding: '3px 10px', fontSize: '9pt' }}>All</button>
              <button onClick={() => setSelectedFurnaces([])} style={{ ...pillStyle(false), padding: '3px 10px', fontSize: '9pt' }}>None</button>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '18px' }}>
              {Object.entries(meta.furnaces_by_plant || {}).map(([plant, units]) => (
                <div key={plant}>
                  <div style={{ fontSize: '9.5pt', fontWeight: 700, color: '#174ea6', marginBottom: '4px' }}>{plant}</div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                    {units.map((u) => {
                      const key = `${plant}:${u}`;
                      return (
                        <button key={key} onClick={() => toggleFurnace(key)} style={{ ...pillStyle(selectedFurnaces.includes(key)), padding: '5px 12px', fontSize: '9.5pt' }}>
                          {u}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Parameter picker */}
          <div style={{ marginBottom: '14px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
              <span style={{ fontSize: '11pt', fontWeight: 600, color: '#202124' }}>Parameters</span>
              <button onClick={() => setSelectedParams(allParamKeys)} style={{ ...pillStyle(false), padding: '3px 10px', fontSize: '9pt' }}>All</button>
              <button onClick={() => setSelectedParams([])} style={{ ...pillStyle(false), padding: '3px 10px', fontSize: '9pt' }}>None</button>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px 18px', maxHeight: '140px', overflowY: 'auto', border: '1px solid #dadce0', borderRadius: '6px', padding: '10px', backgroundColor: '#ffffff' }}>
              {(meta.params || []).map((p) => (
                <label key={p.key} style={{
                  display: 'inline-flex', alignItems: 'center', gap: '6px',
                  fontSize: '10pt', color: '#202124', cursor: 'pointer', padding: '3px 0',
                }}>
                  <input type="checkbox" checked={selectedParams.includes(p.key)} onChange={() => toggleParam(p.key)} style={{ cursor: 'pointer' }} />
                  {p.label}{p.unit ? ` (${p.unit})` : ''}
                </label>
              ))}
            </div>
          </div>

          {/* Duration mode */}
          <div style={{ marginBottom: '10px' }}>
            <div style={{ fontSize: '11pt', fontWeight: 600, color: '#202124', marginBottom: '8px' }}>Duration</div>
            <div style={{ marginBottom: '12px' }}>
              <SegmentedToggle
                options={[['range', 'Start - End Month'], ['annual', 'Annual (Apr-Mar)']]}
                value={mode} onChange={setMode}
              />
            </div>

            {mode === 'range' && (
              <div style={{ display: 'flex', alignItems: 'center', gap: '16px', flexWrap: 'wrap' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <label style={{ fontSize: '10.5pt', fontWeight: 600 }}>From</label>
                  <select value={startMonthName} onChange={(e) => setStartMonthName(e.target.value)} style={selStyle}>
                    {MONTH_NAMES_FULL.map((m) => <option key={m}>{m}</option>)}
                  </select>
                  <select value={startYear} onChange={(e) => setStartYear(e.target.value)} style={selStyle}>
                    {YEARS.map((y) => <option key={y}>{y}</option>)}
                  </select>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <label style={{ fontSize: '10.5pt', fontWeight: 600 }}>To</label>
                  <select value={endMonthName} onChange={(e) => setEndMonthName(e.target.value)} style={selStyle}>
                    {MONTH_NAMES_FULL.map((m) => <option key={m}>{m}</option>)}
                  </select>
                  <select value={endYear} onChange={(e) => setEndYear(e.target.value)} style={selStyle}>
                    {YEARS.map((y) => <option key={y}>{y}</option>)}
                  </select>
                </div>
              </div>
            )}

            {mode === 'range' && (
              <div style={{ fontSize: '9.5pt', color: '#5f6368', marginTop: '8px' }}>
                → shows each month&apos;s own figure, then the From-to-To cumulative.
              </div>
            )}

            {mode === 'annual' && (
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                  <span style={{ fontSize: '10.5pt', fontWeight: 600 }}>Financial Years (Apr-Mar)</span>
                  <button onClick={() => setFyEndYears([])} style={{ ...pillStyle(false), padding: '3px 10px', fontSize: '9pt' }}>None</button>
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', maxHeight: '110px', overflowY: 'auto' }}>
                  {FY_END_YEARS.map((y) => (
                    <button key={y} onClick={() => toggleFy(y)} style={{ ...pillStyle(fyEndYears.includes(y)), padding: '5px 12px', fontSize: '9.5pt' }}>
                      FY {y - 1}-{String(y % 100).padStart(2, '0')}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginTop: '16px' }}>
            <button
              onClick={fetchReport}
              disabled={selectedFurnaces.length === 0 || loading}
              style={{
                padding: '9px 28px', fontSize: '11pt', fontWeight: 700, border: 'none', borderRadius: '6px',
                cursor: selectedFurnaces.length === 0 || loading ? 'not-allowed' : 'pointer',
                backgroundColor: selectedFurnaces.length === 0 || loading ? '#dadce0' : '#1a73e8',
                color: '#ffffff',
              }}
            >
              {loading ? 'Generating…' : 'Generate Report'}
            </button>
            {current && (
              <ExportButtons onDownload={handleDownload} downloading={downloading} disabled={selectedFurnaces.length === 0} />
            )}
          </div>
        </div>
      )}

      <ErrorBox>{error}</ErrorBox>

      {current && current.sections?.length > 0 && (
        <div style={{
          border: '1px solid #dadce0', borderRadius: '8px',
          overflowX: 'auto', maxHeight: 'calc(100vh - 480px)', overflowY: 'auto',
        }}>
          <table style={{ borderCollapse: 'separate', borderSpacing: 0, width: '100%' }}>
            <thead>
              <tr>
                <th style={th({ textAlign: 'left', minWidth: '120px' })}>Furnace</th>
                {current.periods.map((label) => (
                  <th key={label} style={th({ minWidth: '110px' })}>{label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {current.sections.map((sec) => (
                <React.Fragment key={sec.parameter}>
                  <tr>
                    <td colSpan={1 + current.periods.length} style={{
                      ...cell, backgroundColor: '#1a73e8', color: '#ffffff',
                      fontWeight: 800, fontSize: '11pt', letterSpacing: '0.02em',
                    }}>
                      {sec.parameter}{sec.unit ? ` (${sec.unit})` : ''}
                    </td>
                  </tr>
                  {sec.rows.map((r, i) => {
                    const zebra = i % 2 === 1 ? '#f8f9fa' : '#ffffff';
                    return (
                      <tr key={r.furnace} style={{ backgroundColor: zebra }}>
                        <td style={{ ...cell, fontWeight: 600 }}>{r.furnace}</td>
                        {current.periods.map((label) => {
                          const cd = r.values?.[label] || {};
                          const fellBack = cd.method_used === 'average' && (cd.warnings || []).length > 0;
                          const computed = cd.value != null && (cd.warnings || []).some((w) => w.startsWith('No stored cumulative'));
                          return (
                            <td key={label} style={{ ...cell, textAlign: 'right', fontWeight: 700, ...MARK_STYLE[cd.mark] }}
                              title={[cd.mark && `${MARK_LABEL[cd.mark]} (${fmtNum3(cd.value, 3)})`, ...(cd.warnings || [])].filter(Boolean).join('. ') || undefined}>
                              {cd.display !== undefined && cd.display !== '' ? fmtDisplay(cd.display) : fmtNum(cd.value)}{fellBack ? '*' : ''}{computed ? '†' : ''}
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </React.Fragment>
              ))}
            </tbody>
          </table>
          <div style={{ padding: '8px 12px', fontSize: '9pt', color: '#5f6368', borderTop: '1px solid #e8eaed' }}>
            {mode === 'range' && (
              <div style={{ marginBottom: '4px' }}>
                {Object.keys(MARK_STYLE).map((m) => (
                  <span key={m} style={{ ...MARK_STYLE[m], fontWeight: 700, padding: '1px 8px', marginRight: '8px' }}>{MARK_LABEL[m]}</span>
                ))}
                of each furnace, per parameter (not marked where neither higher nor lower is better)
              </div>
            )}
            * production-weight data was incomplete for one or more months in that range — a simple average is shown instead of the weighted/harmonic figure (hover the cell for detail).
            <br />† no stored cumulative for this furnace — computed from its monthly values instead.
          </div>
        </div>
      )}

      {current && current.sections?.length === 0 && (
        <EmptyState>No data for the selected furnaces/parameters in this period.</EmptyState>
      )}
    </ReportPage>
  );
}
