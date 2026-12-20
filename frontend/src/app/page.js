'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import GlobalNavbar from '@/components/GlobalNavbar';
import TechnoPerformanceCharts from '@/components/TechnoPerformanceCharts';
import HomeRecords from '@/components/HomeRecords';
import s from './home.module.css';

const API = process.env.NEXT_PUBLIC_API_URL || '';

const ISPS = [
  { code: 'BSP', name: 'Bhilai' }, { code: 'DSP', name: 'Durgapur' }, { code: 'RSP', name: 'Rourkela' },
  { code: 'BSL', name: 'Bokaro' }, { code: 'ISP', name: 'Burnpur' },
];
const SSPS = [
  { code: 'ASP', name: 'Alloy Steels, Durgapur' }, { code: 'SSP', name: 'Salem' }, { code: 'VISL', name: 'Bhadravati' },
];
const PLANT_NAMES = Object.fromEntries([...ISPS, ...SSPS].map(p => [p.code, p.name]));
const FS = 'Finished Steel';
// KPI tiles (SAIL, 8 plants) and the plant table's product dropdown
const ITEMS = [
  { key: 'Hot Metal',         label: 'Hot metal' },
  { key: 'Total Crude Steel', label: 'Crude steel' },
  { key: FS,                  label: 'Finished steel' },
  { key: 'Saleable Steel',    label: 'Saleable steel' },
];
const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

const monthName = (m) => `${MONTH_NAMES[Number(m.slice(5)) - 1]} ${m.slice(0, 4)}`;
const shortMonth = (m) => `${MONTH_NAMES[Number(m.slice(5)) - 1].slice(0, 3)}'${m.slice(2, 4)}`;
const fyOf = (m) => (Number(m.slice(5)) >= 4 ? Number(m.slice(0, 4)) : Number(m.slice(0, 4)) - 1);
const fyLabel = (y) => `${y}-${String(y + 1).slice(2)}`;
const fmt = (v, d = 2) => (v == null ? '—' : v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d }));
// plan / actual / CPLY plus the two ratios the report shows
const row = ({ plan, actual, cply }) => ({
  plan, actual, cply,
  ach: actual != null && plan ? (actual / plan) * 100 : null,
  growth: actual != null && cply ? ((actual - cply) / cply) * 100 : null,
});
const pctClass = (p) => (p == null ? '' : p >= 100 ? s.pillGood : p >= 95 ? s.pillMid : s.pillBad);
const statusOf = (p) => (p == null ? null
  : p >= 100 ? { dot: s.dotG, color: 'var(--ui-success)' }
  : p >= 95 ? { dot: s.dotA, color: '#f9ab00' }
  : { dot: s.dotR, color: 'var(--ui-danger)' });

// 12-month trend for a KPI tile, from production_table / production_plan_table
// (SAIL 8-plant totals via /api/production-fy): actual as a solid line, AAP plan
// dashed on the same scale, the selected month marked. Hovering a month
// shows its actual and plan. Months an integrated plant has not reported are gaps.
function TrendChart({ points, label }) {
  const W = 220, H = 56, PADX = 4, TOP = 6, BOT = 14;
  const vals = points.flatMap(p => [p.actual, p.plan]).filter(v => v != null);
  if (points.filter(p => p.actual != null).length < 2) {
    return <div className={s.trendEmpty}>Not enough monthly data for a trend</div>;
  }
  const min = Math.min(...vals), max = Math.max(...vals), span = max - min || 1;
  const step = (W - PADX * 2) / Math.max(points.length - 1, 1);
  const x = (i) => PADX + i * step;
  const y = (v) => TOP + (1 - (v - min) / span) * (H - TOP - BOT);
  // polyline segments, broken at missing months
  const segs = (key) => {
    const out = [];
    let cur = [];
    points.forEach((p, i) => {
      if (p[key] == null) { if (cur.length) out.push(cur); cur = []; return; }
      cur.push(`${x(i).toFixed(1)},${y(p[key]).toFixed(1)}`);
    });
    if (cur.length) out.push(cur);
    return out;
  };
  const last = points.length - 1;
  const sel = points[last];
  return (
    <svg className={s.trend} viewBox={`0 0 ${W} ${H}`} role="img"
         aria-label={`${label}: monthly actual vs AAP, ${points[0].month} to ${sel.month}`}>
      {segs('plan').map((sg, i) => (
        <polyline key={`p${i}`} points={sg.join(' ')} fill="none" stroke="#9aa0a6" strokeWidth="1.2" strokeDasharray="3 3" />
      ))}
      {segs('actual').map((sg, i) => (
        sg.length > 1
          ? <polyline key={`a${i}`} points={sg.join(' ')} fill="none" stroke="#1a73e8" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
          : <circle key={`a${i}`} cx={sg[0].split(',')[0]} cy={sg[0].split(',')[1]} r="1.6" fill="#1a73e8" />
      ))}
      {sel.actual != null && <circle cx={x(last)} cy={y(sel.actual)} r="3.2" fill="#1a73e8" stroke="#fff" strokeWidth="1.5" />}
      <text x={PADX} y={H - 2} className={s.trendLbl}>{points[0].short}</text>
      <text x={W - PADX} y={H - 2} textAnchor="end" className={s.trendLbl}>{sel.short}</text>
      {points.map((p, i) => (
        <rect key={p.month} x={x(i) - step / 2} y="0" width={step} height={H - BOT} fill="transparent">
          <title>{`${p.short}: actual ${fmt(p.actual)}${p.plan != null ? ` · AAP ${fmt(p.plan)}` : ''} ('000 T)`}</title>
        </rect>
      ))}
    </svg>
  );
}

function Cells({ r }) {
  return (
    <>
      <td className={s.muted}>{fmt(r.plan)}</td>
      <td>{fmt(r.actual)}</td>
      <td>{r.ach == null ? '—' : <span className={`${s.pill} ${pctClass(r.ach)}`}>{r.ach.toFixed(1)}%</span>}</td>
      <td className={s.muted}>{fmt(r.cply)}</td>
      <td><Growth value={r.growth} /></td>
    </>
  );
}

function PlantRow({ p }) {
  return (
    <tr>
      <td className={`${s.left} ${s.plantCell}`}><i className={statusOf(p.ach)?.dot || s.dotNone} />{p.code} <span className={s.plantName}>{p.name}</span></td>
      <Cells r={p} />
    </tr>
  );
}

function TotalRow({ label, t, cls }) {
  return <tr className={cls}><td className={s.left}>{label}</td><Cells r={t} /></tr>;
}

function Growth({ value }) {
  if (value == null) return <span className={s.muted}>—</span>;
  return <span className={`${s.delta} ${value >= 0 ? s.up : s.down}`}>{value >= 0 ? '+' : ''}{value.toFixed(1)}%</span>;
}

export default function HomePage() {
  const [fys, setFys] = useState([]);         // [{fy_start, label}], newest first
  const [fy, setFy] = useState(null);         // selected financial year (fy_start)
  const [fyData, setFyData] = useState({});   // fy_start -> /api/production-fy response (cache)
  const [error, setError] = useState(null);
  const [month, setMonth] = useState(null);   // selected YYYY-MM (default: latest complete month of the FY)
  const [basis, setBasis] = useState('month');   // 'month' | 'cum' (April to the selected month)
  const [item, setItem] = useState('Hot Metal'); // product shown in the plant table

  useEffect(() => {
    (async () => {
      try {
        const list = (await (await fetch(`${API}/api/production-fys`)).json()).fys || [];
        if (!list.length) throw new Error('no financial years with data');
        setFys(list);
        setFy(list[0].fy_start);
      } catch (e) {
        setError(`Could not load production data: ${e.message}`);
      }
    })();
  }, []);

  // The selected FY and the one before it: the previous FY gives CPLY
  // and fills the 12-month trend for early-FY months. Cached per FY.
  useEffect(() => {
    if (fy == null) return;
    const need = [fy, fy - 1].filter(y => !(y in fyData) && fys.some(f => f.fy_start === y));
    if (!need.length) return;
    let cancelled = false;
    Promise.all(need.map(async y => {
      const r = await fetch(`${API}/api/production-fy?fy_start=${y}`);
      return [y, r.ok ? await r.json() : null];
    }))
      .then(loaded => { if (!cancelled) setFyData(prev => ({ ...prev, ...Object.fromEntries(loaded) })); })
      .catch(e => { if (!cancelled) setError(`Could not load production data: ${e.message}`); });
    return () => { cancelled = true; };
  }, [fy, fys, fyData]);

  // value(plant, item, kind, month) from the loaded FY datasets
  const value = useMemo(() => (plant, item, kind, m) => {
    const d = fyData[fyOf(m)];
    return d?.plants?.find(p => p.plant === plant)?.items?.find(i => i.item_name === item)?.[kind]?.[m] ?? null;
  }, [fyData]);

  // Sum over plants. Null unless all five integrated plants reported (a partial
  // sum would mislead); a special steel plant without a figure adds nothing.
  const total = useMemo(() => (plants, itemKey, kind, m) => {
    if (ISPS.some(p => value(p.code, itemKey, kind, m) == null)) return null;
    return plants.reduce((a, p) => a + (value(p.code, itemKey, kind, m) ?? 0), 0);
  }, [value]);

  // SAIL: 8 plants; Finished Steel actuals include Conversion, as on report pages 3-4
  const sail = useMemo(() => (itemKey, kind, m) => {
    const t = total([...ISPS, ...SSPS], itemKey, kind, m);
    const conv = itemKey === FS && kind === 'actual' ? value('SAIL', 'Conversion', 'actual', m) : null;
    return t == null ? null : t + (conv ?? 0);
  }, [total, value]);

  // Selectable months: the chosen FY's months where all 5 integrated plants reported hot metal
  const months = useMemo(() => (fy == null ? [] : (fyData[fy]?.months || [])
    .filter(m => sail('Hot Metal', 'actual', m) != null)), [fy, fyData, sail]);

  const sel = month && months.includes(month) ? month : months[months.length - 1];
  // Calendar month `n` months away from `m`
  const shift = (m, n) => {
    const d = new Date(Number(m.slice(0, 4)), Number(m.slice(5)) - 1 + n, 1);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
  };
  const trend = sel ? Array.from({ length: 12 }, (_, i) => shift(sel, i - 11)) : [];

  // The months the figures cover: the selected month, or April up to it
  const span = !sel ? [] : basis === 'month' ? [sel]
    : Array.from({ length: (Number(sel.slice(5)) + 8) % 12 + 1 }, (_, i) => shift(sel, -i)).reverse();
  // Sum of get(month); null when any month is missing, so plan, actual and CPLY always cover the same months
  const sum = (get, ms) => {
    const vals = ms.map(get);
    return !vals.length || vals.some(v => v == null) ? null : vals.reduce((a, v) => a + v, 0);
  };
  const figures = (get) => row({
    plan: sum(m => get('plan', m), span),
    actual: sum(m => get('actual', m), span),
    cply: sum(m => get('actual', m), span.map(m => shift(m, -12))),
  });

  const tiles = sel ? ITEMS.map(t => ({
    ...t,
    ...figures((kind, m) => sail(t.key, kind, m)),
    trend: trend.map(m => ({ month: m, short: shortMonth(m), actual: sail(t.key, 'actual', m), plan: sail(t.key, 'plan', m) })),
  })) : [];

  const plantRow = (p) => ({ ...p, ...figures((kind, m) => value(p.code, item, kind, m)) });
  const isps = sel ? ISPS.map(plantRow) : [];
  const ssps = sel ? SSPS.map(plantRow) : [];
  const ispTotal = figures((kind, m) => total(ISPS, item, kind, m));
  const conversion = item === FS ? figures((kind, m) => (kind === 'actual' ? value('SAIL', 'Conversion', kind, m) : null)) : null;
  const sailTotal = figures((kind, m) => sail(item, kind, m));
  // Special steel plants that have a plan for this product but have not reported every month shown
  const pending = ssps.filter(p => p.plan && p.actual == null).map(p => p.code);

  const ranked = [...isps, ...ssps].filter(p => p.ach != null).sort((a, b) => b.ach - a.ach);
  const leader = ranked[0];
  const laggard = ranked[ranked.length - 1];
  const topVolume = isps.filter(p => p.actual != null).sort((a, b) => b.actual - a.actual)[0];
  const itemLabel = ITEMS.find(i => i.key === item).label;
  const spanLabel = !sel ? '' : span.length > 1 ? `${shortMonth(span[0])} – ${shortMonth(sel)}` : monthName(sel);

  const loading = !error && (fy == null || !(fy in fyData));

  return (
    <main className={s.main}>
      <GlobalNavbar />
      <div className={s.inner}>

        <header className={s.header}>
          <div>
            <span className={s.eyebrow}>Operations Directorate · MIS</span>
            <h1 className={s.title}>SAIL Operations Monthly Informatics</h1>
            <p className={s.lead}>
              Production, plan achievement and techno-economic performance of SAIL&apos;s five integrated
              and three special steel plants.
            </p>
          </div>
        </header>

        <div className={s.status}>
          <span><i className={s.statusDot} />Showing <span className={s.statusStrong}>{sel ? monthName(sel) : '—'}</span>{sel && ` · FY ${fyLabel(fyOf(sel))}`}</span>
          <span className={s.statusSep} />
          <span>Scope: 5 integrated and 3 special steel plants</span>
          {fys.length > 0 && (
            <>
              <span className={s.statusSep} />
              <label>FY{' '}
                <select className={s.select} value={fy ?? ''} onChange={e => { setFy(Number(e.target.value)); setMonth(null); }}>
                  {fys.map(f => <option key={f.fy_start} value={f.fy_start}>{f.label}</option>)}
                </select>
              </label>
            </>
          )}
          {months.length > 0 && (
            <label>Month{' '}
              <select className={s.select} value={sel} onChange={e => setMonth(e.target.value)}>
                {[...months].reverse().map(m => <option key={m} value={m}>{monthName(m)}</option>)}
              </select>
            </label>
          )}
          <div className={s.toggle} role="group" aria-label="Period">
            {[['month', 'Month'], ['cum', 'Cumulative']].map(([k, label]) => (
              <button key={k} type="button" aria-pressed={basis === k}
                      className={basis === k ? s.toggleOn : ''} onClick={() => setBasis(k)}>{label}</button>
            ))}
          </div>
          {!loading && fy != null && fy in fyData && months.length === 0 && (
            <span className={s.muted}>No complete month in FY {fyLabel(fy)}</span>
          )}
        </div>

        {error && <div className={s.error}>{error}</div>}
        {loading && <div className={s.state}>Loading production data…</div>}

        {sel && (
          <>
            <section className={s.kpis}>
              {tiles.map(t => (
                <div key={t.key} className={s.kpi}>
                  <div className={s.kpiHead}>
                    <span className={s.kpiLabel}>{t.label} · SAIL</span>
                    {t.ach != null && <span className={`${s.pill} ${pctClass(t.ach)}`}>{t.ach.toFixed(1)}% of plan</span>}
                  </div>
                  <div className={s.kpiValue}>{fmt(t.actual)}</div>
                  <div className={s.kpiUnit}>&apos;000 T · {spanLabel}</div>
                  <dl className={s.kpiFacts}>
                    <div><dt>Plan</dt><dd>{fmt(t.plan)}</dd></div>
                    <div><dt>CPLY</dt><dd>{fmt(t.cply)}</dd></div>
                    <div><dt>Growth</dt><dd><Growth value={t.growth} /></dd></div>
                  </dl>
                  <div className={s.kpiFoot}>
                    <span className={s.trendKey}>12 months</span>
                    <span className={s.trendKey}><i className={s.keyActual} />Actual <i className={s.keyPlan} />AAP</span>
                  </div>
                  <TrendChart points={t.trend} label={t.label} />
                </div>
              ))}
            </section>

            <div className={s.grid}>
              <section className={s.card}>
                <div className={s.cardHead}>
                  <div>
                    <h2 className={s.cardTitle}>Plant performance: {itemLabel.toLowerCase()}</h2>
                    <p className={s.cardSub}>Actual against Annual Action Plan (AAP) and last year, {spanLabel}</p>
                  </div>
                  <label className={s.itemPick}>Product{' '}
                    <select className={s.select} value={item} onChange={e => setItem(e.target.value)}>
                      {ITEMS.map(i => <option key={i.key} value={i.key}>{i.label}</option>)}
                    </select>
                  </label>
                </div>

                {ranked.length > 1 && topVolume && (
                  <div className={s.highlights}>
                    <div>
                      <div className={s.hlLabel}>Best plan achievement</div>
                      <div className={s.hlValue}>{leader.code} {leader.name}</div>
                      <div className={s.hlMeta} style={{ color: statusOf(leader.ach).color }}>{leader.ach.toFixed(1)}% of plan</div>
                    </div>
                    <div>
                      <div className={s.hlLabel}>Top volume</div>
                      <div className={s.hlValue}>{fmt(topVolume.actual)}</div>
                      <div className={s.hlMeta}>{topVolume.code} {topVolume.name}</div>
                    </div>
                    <div>
                      <div className={s.hlLabel}>Furthest from plan</div>
                      <div className={s.hlValue}>{laggard.code} {laggard.name}</div>
                      <div className={s.hlMeta} style={{ color: statusOf(laggard.ach).color }}>{laggard.ach.toFixed(1)}% of plan</div>
                    </div>
                  </div>
                )}

                <div className={s.tableWrap}>
                <table className={s.table}>
                  <thead>
                    <tr>
                      <th className={s.left}>Plant</th>
                      <th>Plan</th>
                      <th>Actual</th>
                      <th>% plan</th>
                      <th>CPLY</th>
                      <th>Growth %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {isps.map(p => <PlantRow key={p.code} p={p} />)}
                    <TotalRow label="5 integrated plants" t={ispTotal} cls={s.subTotalRow} />
                    {ssps.map(p => <PlantRow key={p.code} p={p} />)}
                    {conversion && <TotalRow label="Conversion" t={conversion} />}
                    <TotalRow label={conversion ? 'SAIL incl. conversion' : 'SAIL (8 plants)'} t={sailTotal} cls={s.totalRow} />
                  </tbody>
                </table>
                </div>
                <div className={s.tableNote}>
                  <span>Figures in &apos;000 T · — = no plan or not produced / not reported
                    {pending.length > 0 && ` · SAIL total is without ${pending.join(', ')} for the months not yet reported`}</span>
                  <Link href="/reports/production-analysis" className={s.cardLink}>Full month-wise production →</Link>
                </div>
              </section>

              <section className={s.card}>
                <div className={s.cardHead}>
                  <div>
                    <h2 className={s.cardTitle}>Techno-economic efficiency</h2>
                    <p className={s.cardSub}>FY-to-date coal to hot metal, fuel rate, specific energy and CO₂ — 5 plants</p>
                  </div>
                  <Link href="/reports/techno-monthly" className={s.cardLink}>Techno reports →</Link>
                </div>
                <TechnoPerformanceCharts />
              </section>
            </div>
          </>
        )}

        {sel && <HomeRecords month={sel} basis={basis} plantNames={PLANT_NAMES} />}

        <footer className={s.footer}>
          <span>Steel Authority of India Limited · Operations Directorate · MIS Group</span>
          <span>Figures in &apos;000 tonnes · AAP = Annual Action Plan · CPLY = same period last year</span>
        </footer>
      </div>
    </main>
  );
}
