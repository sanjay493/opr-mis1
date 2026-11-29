'use client';

import React from 'react';

// Mirrors backend/page_templates/major_unit_records_plant.html (Annexure-3,
// one page per ISP). The backend's *_display strings are built for that
// Jinja template: a number followed by `<span class="mur-period">(...)</span>`,
// or "—", or an HTML-escaped free-text remark (see page_major_unit_records.py's
// _fmt_pair/_fmt_daily). They're parsed here rather than injected as HTML.

const BORDER = '0.5pt solid #5f6368';
const NAVY = '#1e3a8a';
const RUST = '#B7410E';
const TEAL = '#0f766e';
const SAME_FY_BG = '#bbf7d0';
const THIS_MONTH_BG = '#fde68a'; // colors_config.json mur_this_month_bg

const PERIOD_RE = /^(.*?)\s*<span class="mur-period">\((.*)\)<\/span>$/;

function unescapeHtml(s) {
  return s
    .replace(/&lt;/g, '<').replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"').replace(/&#x27;/g, "'")
    .replace(/&amp;/g, '&');
}

function DisplayCell({ display, bold, bg, color, sameFy, thisMonth }) {
  const text = display ?? '—';
  const m = PERIOD_RE.exec(text);
  const fill = thisMonth ? THIS_MONTH_BG : sameFy ? SAME_FY_BG : bg;
  return (
    <td style={{ border: BORDER, padding: '2.5px 6px', textAlign: 'center', whiteSpace: 'nowrap', fontWeight: bold || sameFy || thisMonth ? 700 : undefined, background: fill, color }}>
      {m ? (
        <>
          {m[1]}{' '}
          <span style={{ color: TEAL, fontWeight: 600, fontSize: '0.93em' }}>({m[2]})</span>
        </>
      ) : unescapeHtml(text)}
    </td>
  );
}

export default function MajorUnitRecordsTemplate({ data }) {
  const { plant_name: plantName, rows = [], same_fy_label: sameFyLabel, this_month_label: thisMonthLabel } = data || {};

  return (
    <div>
      <div style={{ textAlign: 'center', fontWeight: 700, fontSize: '15pt', color: NAVY, textDecoration: 'underline', marginBottom: 2 }}>
        {plantName}
      </div>
      <div style={{ textAlign: 'center', fontWeight: 600, fontSize: '10.5pt', color: '#5f6368', marginBottom: 10 }}>
        Major Units — Best Achieved (Annual / Monthly &apos;000 T, Daily T; Oven Pushing in Nos/day)
      </div>

      {sameFyLabel && (
        <div style={{ textAlign: 'right', fontSize: '9.5pt', marginBottom: 3 }}>
          {thisMonthLabel && (
            <>
              <span style={{ display: 'inline-block', width: 18, height: 9, marginRight: 4, background: THIS_MONTH_BG, border: BORDER }} />
              Record set in {thisMonthLabel}
              <span style={{ display: 'inline-block', width: 14 }} />
            </>
          )}
          <span style={{ display: 'inline-block', width: 18, height: 9, marginRight: 4, background: SAME_FY_BG, border: BORDER }} />
          Record set {thisMonthLabel ? 'earlier ' : ''}in FY {sameFyLabel}
        </div>
      )}

      <table style={{ fontSize: '11pt', borderCollapse: 'collapse', width: '100%', lineHeight: 1.2 }}>
        <thead>
          <tr>
            {['Unit', 'Annual Best', 'Monthly Best', 'Daily Best'].map((h) => (
              <th key={h} style={{ border: BORDER, padding: '2.5px 6px', fontWeight: 700, textAlign: 'center' }}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => {
            const highlight = row.row_class === 'mur-row-highlight';
            const bg = highlight ? '#fff7e0' : undefined;
            const color = highlight ? RUST : undefined;
            return (
              <tr key={`${row.label}-${i}`}>
                <td style={{
                  border: BORDER, padding: '2.5px 6px', textAlign: 'left', background: bg, color,
                  fontWeight: highlight ? 600 : undefined,
                }}>
                  {row.label}
                </td>
                <DisplayCell display={row.annual_display} bold={highlight} bg={bg} color={color} sameFy={row.annual_same_fy} />
                <DisplayCell display={row.monthly_display} bold={highlight} bg={bg} color={color} sameFy={row.monthly_same_fy} thisMonth={row.monthly_this_month} />
                <DisplayCell display={row.daily_display} bold={highlight} bg={bg} color={color} sameFy={row.daily_same_fy} thisMonth={row.daily_this_month} />
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
