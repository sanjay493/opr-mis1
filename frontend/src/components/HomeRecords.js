'use client';

// Home page "records set" block: where the selected month, or April to that
// month, beat every earlier year — production, the 12 major techno parameters
// and each blast furnace. Data: /api/home-records (backend/home_records.py).
import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import s from '@/app/home.module.css';

const API = process.env.NEXT_PUBLIC_API_URL || '';
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const monOf = (m) => MON[Number(m.slice(5)) - 1];
const AREAS = [['production', 'Production'], ['techno', 'Techno']];

// Same decimals for a record and the figure it beat (6.20 from 6.21)
const decimals = (r) => Math.min(3, Math.max(...[r.value, r.prev].map(v => (String(v).split('.')[1] || '').length)));
// Production to 1 decimal (3 below 10); techno as the report prints it.
const num = (r, v) => (r.area === 'production'
  ? v.toLocaleString('en-IN', { minimumFractionDigits: v < 10 ? 3 : 1, maximumFractionDigits: v < 10 ? 3 : 1 })
  : v.toLocaleString('en-IN', { minimumFractionDigits: decimals(r), maximumFractionDigits: 3 }));
const period = (p) => (/^\d{4}-\d{2}$/.test(p) && p.length === 7 ? `${monOf(p)}'${p.slice(2, 4)}` : p);

function RecordList({ records, basis }) {
  return AREAS.map(([area, title]) => {
    const rows = records.filter(r => r.area === area);
    if (!rows.length) return null;
    return (
      <div key={area}>
        <div className={s.recArea}>{title}</div>
        <ul className={s.recList}>
          {rows.map(r => (
            <li key={r.label} className={s.recItem}>
              <span className={s.recLabel}>
                {r.label}
                {r.ever && <span className={`${s.pill} ${s.pillGood} ${s.recEver}`}>Best month ever</span>}
              </span>
              <span className={s.recFigures}>
                <b>{num(r, r.value)}</b> <span className={s.muted}>{r.unit}</span>
                <span className={s.recPrev}>
                  {r.better === 'low' ? '▼' : '▲'} from {num(r, r.prev)} ({basis === 'cum' ? r.prev_period : period(r.prev_period)})
                </span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    );
  });
}

export default function HomeRecords({ month, basis, plantNames }) {
  const [result, setResult] = useState(null);   // {month, groups} or {month, error}

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const r = await fetch(`${API}/api/home-records?month=${month}`);
        if (!r.ok) throw new Error(`server answered ${r.status}`);
        const d = await r.json();
        if (!cancelled) setResult(d);
      } catch (e) {
        if (!cancelled) setResult({ month, error: e.message });
      }
    })();
    return () => { cancelled = true; };
  }, [month]);

  const data = result?.month === month ? result : null;   // ignore the previous month's answer
  const span = monOf(month) === 'Apr' ? 'April' : `April–${monOf(month)}`;
  const groups = (data?.groups || []).map(g => ({ ...g, records: g[basis] }));
  const withRecords = groups.filter(g => g.records.length);
  const without = groups.filter(g => !g.records.length);

  return (
    <section className={s.card}>
      <div className={s.cardHead}>
        <div>
          <h2 className={s.cardTitle}>
            {basis === 'cum' ? `Best ever ${span}` : `Best ever ${monOf(month)}`}: records set by SAIL and plants
          </h2>
          <p className={s.cardSub}>
            {basis === 'cum'
              ? `${span} figures better than the same period of every earlier year`
              : `${monOf(month)}'${month.slice(2, 4)} figures better than ${monOf(month)} of every earlier year`}
            {' '}· production, 12 major techno parameters and blast furnaces
          </p>
        </div>
        <Link href="/reports/highlights-records" className={s.cardLink}>All records →</Link>
      </div>

      {!data && <div className={s.state}>Loading records…</div>}
      {data?.error && <div className={s.error}>Could not load records: {data.error}</div>}
      {data?.groups && (
        <>
          <div className={s.recGrid}>
            {withRecords.map(g => (
              <div key={g.plant} className={`${s.recCard} ${g.plant === 'SAIL' ? s.recSail : ''}`}>
                <div className={s.recHead}>
                  <span>{g.plant} <span className={s.plantName}>{plantNames[g.plant] || ''}</span></span>
                  <span className={s.muted}>{g.records.length}</span>
                </div>
                <RecordList records={g.records} basis={basis} />
              </div>
            ))}
          </div>
          {without.length > 0 && (
            <div className={s.tableNote}>
              <span>No record {basis === 'cum' ? `for ${span}` : 'this month'}: {without.map(g => g.plant).join(', ')}</span>
            </div>
          )}
        </>
      )}
    </section>
  );
}
