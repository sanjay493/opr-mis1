'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import RequireEditor from '@/components/RequireEditor';
import { EntryPage, ContextBar, Field, Section, Status, Loading, SaveButton, cellClass, entryStyles as e, wb } from '../EntryUI';
import RmtViews from './RmtViews';
import { MarkTools, RemarkBox } from '../RemarkTools';

const API = process.env.NEXT_PUBLIC_API_URL || '';
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const NUM_FIELDS = ['export_qty', 'ps_ic', 'stock', 'app_typed', 'op_typed'];
const FIELDS = [...NUM_FIELDS, 'remarks'];
const SHADE = { background: 'rgba(127, 127, 127, 0.08)' };
const WRAP = { whiteSpace: 'normal', lineHeight: 1.25, verticalAlign: 'bottom' };   // headings wrap inside the fixed columns

// The sheet is prepared for the month being planned, so open on next month.
function nextMonth() {
  const d = new Date();
  d.setMonth(d.getMonth() + 1, 1);
  return { month: String(d.getMonth() + 1).padStart(2, '0'), year: String(d.getFullYear()) };
}

const txt = (v) => (v == null ? '' : String(v));
const f1 = (v) => (v == null ? '' : v.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }));

// '' -> null, '1,234.5' -> 1234.5, anything else -> NaN
function parseNum(s) {
  const t = s.trim().replace(/,/g, '');
  return t === '' ? null : (/^-?\d*\.?\d+$/.test(t) ? Number(t) : NaN);
}

// The typed cells of every row, as text, from GET /api/rmt-avail/form.
function toTyped(rows) {
  const typed = {};
  rows.forEach((r) => {
    if (r.typed) typed[r.key] = Object.fromEntries(FIELDS.map((k) => [k, txt(r.typed[k])]));
  });
  return typed;
}

// The POST body's rows: only rows with something typed; NaN numbers become null (checked by `invalid`).
function toPayload(typed) {
  return Object.entries(typed)
    .filter(([, v]) => FIELDS.some((k) => v[k].trim() !== ''))
    .map(([row_key, v]) => ({
      row_key,
      ...Object.fromEntries(NUM_FIELDS.map((k) => { const n = parseNum(v[k]); return [k, Number.isNaN(n) ? null : n]; })),
      remarks: v.remarks,
    }));
}

const invalid = (typed) => Object.entries(typed).flatMap(([key, v]) => NUM_FIELDS.filter((k) => Number.isNaN(parseNum(v[k]))).map((k) => `${key} ${k}`));

function RmtAvailInner() {
  const start = nextMonth();
  const [month, setMonth] = useState(start.month);
  const [year, setYear] = useState(start.year);
  const [data, setData] = useState(null);        // last GET /api/rmt-avail/form
  const [typed, setTyped] = useState(null);      // what is being edited
  const [calc, setCalc] = useState(null);        // the rows with live Availability / totals
  const [reloadKey, setReloadKey] = useState(0);
  const [loadError, setLoadError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState(null);
  const seq = useRef(0);
  const markTarget = useRef(null); // the remark textarea MarkTools acts on

  const reportMonth = `${year}-${month}`;
  const monthLabel = `${MONTHS[Number(month) - 1]} ${year}`;
  const years = useMemo(() => {
    const y = new Date().getFullYear();
    return Array.from({ length: 8 }, (_, i) => String(y - 5 + i));
  }, []);

  useEffect(() => {
    let live = true;
    fetch(`${API}/api/rmt-avail/form?month=${encodeURIComponent(reportMonth)}`)
      .then(async (res) => {
        const body = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Load failed (${res.status})`);
        return body;
      })
      .then((body) => { if (live) { setData(body); setTyped(toTyped(body.rows)); setCalc(body.rows); setLoadError(null); } })
      .catch((err) => { if (live) setLoadError({ key: reportMonth, text: err.message }); });
    return () => { live = false; };
  }, [reportMonth, reloadKey]);

  const error = loadError?.key === reportMonth ? loadError.text : null;
  const loading = !error && (!data || data.month !== reportMonth || !typed);
  const dirty = !loading && !error && JSON.stringify(typed) !== JSON.stringify(toTyped(data.rows));

  // Live Availability and totals: the server calculates them (nothing is saved), so the
  // formulas live in one place. Debounced; a stale answer is dropped.
  useEffect(() => {
    if (loading || error || !dirty) return undefined;
    const mine = ++seq.current;
    const t = setTimeout(() => {
      fetch(`${API}/api/rmt-avail/preview`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ month: reportMonth, rows: toPayload(typed) }),
      }).then((res) => (res.ok ? res.json() : null))
        .then((body) => { if (body && mine === seq.current) setCalc(body.rows); })
        .catch(() => {});
    }, 400);
    return () => clearTimeout(t);
  }, [typed, loading, error, dirty, reportMonth]);

  const guard = (fn) => (...args) => {
    if (dirty && !window.confirm('Discard the unsaved Availability entries?')) return;
    setStatus(null);
    fn(...args);
  };

  const cell = (key) => typed[key] ?? Object.fromEntries(FIELDS.map((k) => [k, '']));
  const setField = (key, field, value) => setTyped((t) => ({ ...t, [key]: { ...cell(key), [field]: value } }));

  const save = async () => {
    const bad = invalid(typed);
    if (bad.length) { setStatus({ type: 'error', text: `Not a number: ${bad.slice(0, 3).join(', ')}` }); return; }
    setSaving(true);
    setStatus(null);
    try {
      const res = await fetch(`${API}/api/rmt-avail`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ month: reportMonth, rows: toPayload(typed) }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Save failed (${res.status})`);
      setReloadKey((k) => k + 1);
      setStatus({ type: 'success', text: `Availability for ${monthLabel} saved (${body.rows} rows with entries).` });
    } catch (err) {
      setStatus({ type: 'error', text: err.message });
    } finally {
      setSaving(false);
    }
  };

  const download = (ev) => {
    if (dirty && !window.confirm('The download uses the last saved values, not your unsaved entries. Download anyway?')) ev.preventDefault();
  };

  const input = (key, field, extra = {}) => (
    <input className={cellClass({ filled: cell(key)[field] !== '' })} style={{ textAlign: 'right', width: '100%' }}
           inputMode="decimal" value={cell(key)[field]} aria-label={`${key} ${field}`}
           placeholder={extra.placeholder} onChange={(ev) => setField(key, field, ev.target.value)} />
  );
  const mapped = (v, what) => <span title={`From the database (${what})`}>{f1(v)}</span>;

  return (
    <EntryPage
      title="RMT Availability — Saleable Steel production plan and availability"
      description="APP, Operating Plan and IPT come from the database (shaded), and so does the grey APP / OP text of each plant (kept unless you type your own remark). Type Export, PS+IC, Stock and remarks; Availability and the totals are calculated. APP / OP can be typed only for a product the database has no plan for."
    >
      <RmtViews active="availability" />
      <ContextBar actions={(
        <>
          <a className={wb.btn} href={`${API}/api/rmt-avail/xlsx?month=${reportMonth}`} onClick={download}>Download Excel</a>
          <a className={wb.btn} href={`${API}/api/rmt-avail/pdf?month=${reportMonth}`} onClick={download}>Download PDF</a>
          <SaveButton dirty={dirty} saving={saving} onClick={save}>Save</SaveButton>
        </>
      )}>
        <Field label="Report month" htmlFor="avail-month">
          <select id="avail-month" className={wb.select} value={month} onChange={guard((ev) => setMonth(ev.target.value))}>
            {MONTHS.map((m, i) => <option key={m} value={String(i + 1).padStart(2, '0')}>{m}</option>)}
          </select>
          <select className={wb.select} value={year} aria-label="Year" onChange={guard((ev) => setYear(ev.target.value))}>
            {years.map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </Field>
      </ContextBar>

      <Status status={status} />
      {error && <Status status={{ type: 'error', text: `Could not load: ${error}` }} />}

      {loading ? (!error && <Loading />) : (
        <Section title={data.title} actions={<MarkTools targetRef={markTarget} />}
                 sub="Unit: '000 T. Availability = Operating Plan − Export − PS+IC − IPT (RSP and BSL rows also add Stock). Select part of a remark and click Bold or a colour; each plant's Saleable Steel remark collects its mills' remarks.">
          <table className={e.table} style={{ tableLayout: 'fixed', minWidth: 1100 }}>
            <colgroup>
              {['16%', '6.5%', '8%', '8.5%', '6.5%', '6.5%', '5%', '7%', 'auto'].map((w, i) => <col key={i} style={{ width: w }} />)}
            </colgroup>
            <thead>
              <tr style={{ whiteSpace: 'normal' }}>
                <th style={WRAP}>Item</th><th style={{ ...WRAP, ...SHADE }}>APP</th><th style={{ ...WRAP, ...SHADE }}>Operating Plan</th>
                <th style={WRAP}>Availability for Home sales</th><th style={WRAP}>Export</th><th style={WRAP}>PS+IC</th>
                <th style={{ ...WRAP, ...SHADE }}>IPT</th><th style={WRAP}>Stock avail for Sales</th><th style={WRAP}>Remarks</th>
              </tr>
            </thead>
            <tbody>
              {calc.map((r) => {
                const shown = cell(r.key).remarks || r.remarks_auto || '';
                const remarks = (
                  <RemarkBox value={cell(r.key).remarks} rows={Math.min(6, shown.split('\n').length)} label={`${r.label} remarks`}
                             targetRef={markTarget} set={(v) => setField(r.key, 'remarks', v)} placeholder={r.remarks_auto}
                             title={r.remarks_auto ? 'Filled from the database (and the mills\' remarks) unless you type your own' : undefined} />
                );
                if (r.kind === 'plant') {
                  return (
                    <tr key={r.key} className={e.subRow}><td colSpan={8}>{r.label}</td><td>{remarks}</td></tr>
                  );
                }
                const bold = r.kind === 'item' ? undefined : { fontWeight: 700 };
                const num = (v) => <span style={{ display: 'block', textAlign: 'right', ...bold }}>{f1(v)}</span>;
                if (r.kind !== 'item') {
                  return (
                    <tr key={r.key}>
                      <td className={e.itemCell}>{r.label}</td>
                      <td style={SHADE}>{num(r.app)}</td><td style={SHADE}>{num(r.op)}</td><td>{num(r.avail)}</td>
                      <td>{num(r.export_qty)}</td><td>{num(r.ps_ic)}</td><td style={SHADE}>{num(r.ipt)}</td><td>{num(r.stock)}</td>
                      <td>{remarks}</td>
                    </tr>
                  );
                }
                return (
                  <tr key={r.key}>
                    <td className={e.itemCell}>{r.label}</td>
                    <td style={r.app_mapped ? SHADE : undefined}>{r.app_mapped ? mapped(r.app, 'APP') : input(r.key, 'app_typed')}</td>
                    <td style={r.op_mapped ? SHADE : undefined}>
                      {r.op_mapped ? mapped(r.op, 'Operating Plan')
                        : input(r.key, 'op_typed', { placeholder: r.op_is_app ? f1(r.op) : undefined })}
                    </td>
                    <td><span style={{ display: 'block', textAlign: 'right' }}>{f1(r.avail)}</span></td>
                    <td>{input(r.key, 'export_qty')}</td>
                    <td>{input(r.key, 'ps_ic')}</td>
                    <td style={SHADE}>{r.ipt != null ? mapped(r.ipt, 'IPT, planned semis leaving the plant') : ''}</td>
                    <td>{r.has_stock ? input(r.key, 'stock') : ''}</td>
                    <td>{remarks}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Section>
      )}
    </EntryPage>
  );
}

export default function RmtAvailForm() {
  return (
    <RequireEditor>
      <RmtAvailInner />
    </RequireEditor>
  );
}
