'use client';

import React, { useState, useEffect, useMemo } from 'react';
import {
  API_BASE, selStyle, th, cell, pillStyle, ErrorBox, EmptyState, TabIntro, fmtNum, monthLabel,
  downloadFile,
} from './shared';
import { ReportPage } from '../reports/ReportUI';

const PLANTS = ['BSP', 'DSP', 'RSP', 'BSL', 'ISP', 'SAIL'];

// The 12 major techno parameters — same names page 27 / techno_period.py use.
const MAJOR_PARAMS = [
  'Coal to Hot Metal Ratio', 'Coke Rate', 'Nut Coke Rate', 'CDI Rate', 'Fuel Rate',
  'Sinter in Burden', 'Pellet in Burden', 'BF Productivity',
  'Hot Metal Consumption', 'Scrap Consumption', 'TMI', 'Specific Energy Consumption',
];

const BASIS_LABEL = { hm: 'Hot Metal', crude_steel: 'Crude Steel' };
const METHOD_LABEL = { weighted: 'weighted avg', harmonic: 'harmonic', sum: 'sum', average: 'simple avg' };

function fyStartOf(ym) {
  const [y, m] = ym.split('-').map((n) => parseInt(n, 10));
  return m >= 4 ? y : y - 1;
}
const fyLabel = (fy) => `${fy}-${String((fy + 1) % 100).padStart(2, '0')}`;

export default function TechnoPeriodView() {
  const [selectedPlants, setSelectedPlants] = useState([...PLANTS]);
  const [selectedParams, setSelectedParams] = useState([...MAJOR_PARAMS]);
  const [availableMonths, setAvailableMonths] = useState([]);
  const [months, setMonths] = useState([]);
  const [quickFy, setQuickFy] = useState('');
  const [calYear, setCalYear] = useState('');
  const [rangeFrom, setRangeFrom] = useState('');
  const [rangeTo, setRangeTo] = useState('');
  const [data, setData] = useState(null);
  const [dataKey, setDataKey] = useState(null);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState(null);
  const [open, setOpen] = useState({});

  useEffect(() => {
    fetch(`${API_BASE}/api/production-query-meta`)
      .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then((d) => {
        const ms = (d.months || []).filter((m) => /^\d{4}-\d{2}$/.test(m)).sort();
        setAvailableMonths(ms);
        if (ms.length) {
          const last = ms[ms.length - 1];
          setQuickFy(String(fyStartOf(last)));
          setCalYear(last.slice(0, 4));
        }
      })
      .catch((e) => setError(`Failed to load available months: ${e.message}`));
  }, []);

  const fyOptions = useMemo(
    () => [...new Set(availableMonths.map(fyStartOf))].sort((a, b) => b - a), [availableMonths]);
  const yearOptions = useMemo(
    () => [...new Set(availableMonths.map((m) => m.slice(0, 4)))].sort().reverse(), [availableMonths]);
  const monthsByFy = useMemo(() => {
    const map = {};
    availableMonths.forEach((m) => { (map[fyStartOf(m)] = map[fyStartOf(m)] || []).push(m); });
    return map;
  }, [availableMonths]);

  const pick = (list) => setMonths([...new Set(list)].sort());
  const toggleMonth = (m) => setMonths((p) => (p.includes(m) ? p.filter((x) => x !== m) : [...p, m].sort()));
  const togglePlant = (p) => setSelectedPlants((prev) => (prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p]));
  const toggleParam = (p) => setSelectedParams((prev) => (prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p]));

  const wholeFy = () => pick(monthsByFy[quickFy] || []);
  const calendarYear = () => pick(availableMonths.filter((m) => m.startsWith(`${calYear}-`)));
  const customRange = () => {
    if (!rangeFrom || !rangeTo) return;
    pick(availableMonths.filter((m) => m >= rangeFrom && m <= rangeTo));
  };

  const body = { plants: selectedPlants, params: selectedParams, months };
  const inputsKey = JSON.stringify(body);
  const current = dataKey === inputsKey ? data : null;
  const ready = months.length > 0 && selectedPlants.length > 0 && selectedParams.length > 0;

  const generate = () => {
    if (!ready) return;
    setLoading(true);
    setError(null);
    fetch(`${API_BASE}/api/techno-period-trace`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
      .then(async (r) => {
        if (!r.ok) {
          const j = await r.json().catch(() => null);
          throw new Error(j?.detail || `HTTP ${r.status}`);
        }
        return r.json();
      })
      .then((d) => { setData(d); setDataKey(inputsKey); setOpen({}); })
      .catch((e) => setError(`Failed to load data: ${e.message}`))
      .finally(() => setLoading(false));
  };

  const download = async () => {
    setDownloading(true);
    try {
      await downloadFile(`${API_BASE}/api/techno-period-trace/excel`, body,
        `Techno_Period_Analysis_${months[0]}_to_${months[months.length - 1]}.xlsx`);
    } catch (e) {
      setError(`Download failed: ${e.message}`);
    } finally {
      setDownloading(false);
    }
  };

  const box = { padding: '16px 20px', border: '1px solid #dadce0', borderRadius: '8px', marginBottom: '20px' };
  const lbl = { fontSize: '11pt', fontWeight: 600, color: '#202124', marginBottom: '8px' };
  const btn = (disabled) => ({
    ...pillStyle(false), opacity: disabled ? 0.5 : 1, cursor: disabled ? 'not-allowed' : 'pointer',
  });

  return (
    <ReportPage maxWidth={1500}>
      <TabIntro title="Techno Period Analysis">
        The 12 major techno parameters for chosen plants &amp; SAIL over any set of months — a calendar year,
        Jan–Nov, an FY or ticked months. The figure for the period is calculated fresh (weighted average,
        harmonic mean, sum or plain average, whichever the parameter uses, weighted by Hot Metal or Crude
        Steel production of each month); click a row to see the monthly values and weights behind it.
      </TabIntro>

      <div style={{ ...box, backgroundColor: '#f8f9fa' }}>
        <div style={{ marginBottom: '14px' }}>
          <div style={lbl}>Plants</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
            {PLANTS.map((p) => (
              <button key={p} onClick={() => togglePlant(p)} style={pillStyle(selectedPlants.includes(p))}>{p}</button>
            ))}
          </div>
        </div>
        <div>
          <div style={{ ...lbl, display: 'flex', gap: '14px', alignItems: 'baseline' }}>
            Parameters
            <button onClick={() => setSelectedParams([...MAJOR_PARAMS])} style={{ ...btn(false), padding: '2px 10px', fontSize: '9pt' }}>All</button>
            <button onClick={() => setSelectedParams([])} style={{ ...btn(false), padding: '2px 10px', fontSize: '9pt' }}>None</button>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px 18px' }}>
            {MAJOR_PARAMS.map((p) => (
              <label key={p} style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', fontSize: '10pt', cursor: 'pointer', padding: '3px 0' }}>
                <input type="checkbox" checked={selectedParams.includes(p)} onChange={() => toggleParam(p)} />
                {p}
              </label>
            ))}
          </div>
        </div>
      </div>

      <div style={{ ...box, backgroundColor: '#ffffff' }}>
        <div style={lbl}>Months ({months.length} selected{months.length ? `: ${monthLabel(months[0])} – ${monthLabel(months[months.length - 1])}` : ''})</div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap', marginBottom: '12px' }}>
          <label style={{ fontSize: '10.5pt', fontWeight: 600 }}>FY</label>
          <select value={quickFy} onChange={(e) => setQuickFy(e.target.value)} style={selStyle}>
            {fyOptions.map((fy) => <option key={fy} value={fy}>{fyLabel(fy)}</option>)}
          </select>
          <button onClick={wholeFy} style={btn(false)}>Whole FY</button>
          <span style={{ width: '16px' }} />
          <label style={{ fontSize: '10.5pt', fontWeight: 600 }}>Calendar year</label>
          <select value={calYear} onChange={(e) => setCalYear(e.target.value)} style={selStyle}>
            {yearOptions.map((y) => <option key={y}>{y}</option>)}
          </select>
          <button onClick={calendarYear} style={btn(false)}>Jan–Dec</button>
          <span style={{ width: '16px' }} />
          <label style={{ fontSize: '10.5pt', fontWeight: 600 }}>From</label>
          <input type="month" value={rangeFrom} onChange={(e) => setRangeFrom(e.target.value)} style={selStyle} />
          <label style={{ fontSize: '10.5pt', fontWeight: 600 }}>To</label>
          <input type="month" value={rangeTo} onChange={(e) => setRangeTo(e.target.value)} style={selStyle} />
          <button onClick={customRange} disabled={!rangeFrom || !rangeTo} style={btn(!rangeFrom || !rangeTo)}>Select range</button>
          <button onClick={() => setMonths([])} style={btn(false)}>Clear</button>
        </div>
        <div style={{
          display: 'flex', flexDirection: 'column', gap: '10px', maxHeight: '180px', overflowY: 'auto',
          border: '1px solid #dadce0', borderRadius: '6px', padding: '10px', backgroundColor: '#f8f9fa',
        }}>
          {fyOptions.map((fy) => (
            <div key={fy} style={{ display: 'flex', alignItems: 'center', gap: '10px', rowGap: '6px', flexWrap: 'wrap' }}>
              <span style={{ fontSize: '9.5pt', fontWeight: 700, color: '#174ea6', minWidth: '60px' }}>{fyLabel(fy)}</span>
              {(monthsByFy[fy] || []).map((m) => (
                <label key={m} style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', fontSize: '9.5pt', cursor: 'pointer', userSelect: 'none' }}>
                  <input type="checkbox" checked={months.includes(m)} onChange={() => toggleMonth(m)} />
                  {monthLabel(m)}
                </label>
              ))}
            </div>
          ))}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginTop: '16px' }}>
          <button
            onClick={generate} disabled={!ready || loading}
            style={{
              padding: '9px 28px', fontSize: '11pt', fontWeight: 700, border: 'none', borderRadius: '6px',
              cursor: !ready || loading ? 'not-allowed' : 'pointer',
              backgroundColor: !ready || loading ? '#dadce0' : '#1a73e8', color: '#ffffff',
            }}
          >
            {loading ? 'Generating…' : 'Generate'}
          </button>
          {current && (
            <button onClick={download} disabled={downloading} style={btn(downloading)}>
              {downloading ? 'Preparing…' : '⬇ Excel'}
            </button>
          )}
        </div>
      </div>

      <ErrorBox>{error}</ErrorBox>

      {current && current.sections?.length === 0 && <EmptyState>No data for the selected plants/parameters.</EmptyState>}

      {current && current.sections?.length > 0 && (
        <div style={{ border: '1px solid #dadce0', borderRadius: '8px', overflowX: 'auto', maxHeight: 'calc(100vh - 200px)', overflowY: 'auto' }}>
          <table style={{ borderCollapse: 'separate', borderSpacing: 0, width: '100%' }}>
            <thead>
              <tr>
                <th style={th({ textAlign: 'left', minWidth: '110px' })}>Plant</th>
                <th style={th({ minWidth: '110px' })}>Period value</th>
                <th style={th({ textAlign: 'left', minWidth: '120px' })}>Method</th>
              </tr>
            </thead>
            <tbody>
              {current.sections.map((sec) => (
                <React.Fragment key={sec.parameter}>
                  <tr>
                    <td colSpan={3} style={{ ...cell, backgroundColor: '#1a73e8', color: '#ffffff', fontWeight: 800, fontSize: '11pt' }}>
                      {sec.parameter}{sec.unit ? ` (${sec.unit})` : ''}
                      <span style={{ fontWeight: 500, fontSize: '9.5pt', marginLeft: '12px' }}>
                        {METHOD_LABEL[sec.method] || sec.method}{sec.basis ? `, weight: ${BASIS_LABEL[sec.basis]}` : ''}
                      </span>
                    </td>
                  </tr>
                  {sec.rows.map((r, i) => {
                    const key = `${sec.parameter}|${r.plant}`;
                    const isSail = r.plant === 'SAIL';
                    const fellBack = r.method_used === 'average' && (r.warnings || []).length > 0;
                    const detail = r.detail || [];
                    const totW = detail.reduce((a, d) => a + (d.weight > 0 ? d.weight : 0), 0);
                    const bg = isSail ? '#f9ab00' : (i % 2 ? '#f8f9fa' : '#ffffff');
                    return (
                      <React.Fragment key={key}>
                        <tr onClick={() => setOpen((p) => ({ ...p, [key]: !p[key] }))} style={{ backgroundColor: bg, cursor: 'pointer' }}>
                          <td style={{ ...cell, fontWeight: isSail ? 800 : 600 }}>{open[key] ? '▾' : '▸'} {r.plant}</td>
                          <td style={{ ...cell, textAlign: 'right', fontWeight: 700 }} title={fellBack ? r.warnings.join(' ') : ''}>
                            {r.display || '—'}{fellBack ? '*' : ''}
                          </td>
                          <td style={{ ...cell, color: isSail ? '#3c2f00' : '#5f6368' }}>{METHOD_LABEL[r.method_used] || r.method_used}</td>
                        </tr>
                        {open[key] && (
                          <tr>
                            <td colSpan={3} style={{ ...cell, padding: '8px 16px 12px 32px', backgroundColor: '#ffffff' }}>
                              {detail.length === 0 ? <span style={{ color: '#5f6368' }}>{(r.warnings || []).join(' ') || 'No data.'}</span> : (
                                <table style={{ borderCollapse: 'collapse', fontSize: '10pt' }}>
                                  <thead>
                                    <tr>
                                      {[isSail ? 'Plant' : 'Month', isSail ? '' : 'Unit / Shop', 'Value', 'Weight', 'Weight %'].map((h, hi) => (
                                        <th key={hi} style={{ padding: '3px 14px', textAlign: hi < 2 ? 'left' : 'right', color: '#174ea6', borderBottom: '1px solid #dadce0' }}>{h}</th>
                                      ))}
                                    </tr>
                                  </thead>
                                  <tbody>
                                    {detail.map((d, di) => (
                                      <tr key={di}>
                                        <td style={{ padding: '2px 14px' }}>{d.plant || monthLabel(d.month)}</td>
                                        <td style={{ padding: '2px 14px', color: '#5f6368' }}>{d.shop || d.unit || ''}</td>
                                        <td style={{ padding: '2px 14px', textAlign: 'right' }}>{fmtNum(d.value)}</td>
                                        <td style={{ padding: '2px 14px', textAlign: 'right' }}>{d.weight == null ? '—' : fmtNum(d.weight)}</td>
                                        <td style={{ padding: '2px 14px', textAlign: 'right' }}>
                                          {d.weight > 0 && totW > 0 ? `${((d.weight / totW) * 100).toFixed(1)}%` : '—'}
                                        </td>
                                      </tr>
                                    ))}
                                  </tbody>
                                </table>
                              )}
                              {(r.warnings || []).length > 0 && <div style={{ color: '#c5221f', fontSize: '9.5pt', marginTop: '4px' }}>{r.warnings.join(' ')}</div>}
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })}
                </React.Fragment>
              ))}
            </tbody>
          </table>
          <div style={{ padding: '8px 12px', fontSize: '9pt', color: '#5f6368', borderTop: '1px solid #e8eaed' }}>
            Always calculated over exactly the months selected, so an April-to-month period can differ slightly from the
            reported till-month on page 27. * = production weight incomplete for a month, simple average used.
          </div>
        </div>
      )}
    </ReportPage>
  );
}
