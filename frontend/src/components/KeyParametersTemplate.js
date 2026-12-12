import React from 'react';

// Mirrors backend/page_templates/key_parameters.html — plain data table, no
// editing (every value here is computed from other tables' data, not a
// primary source itself). Rows come in 3 shapes (see page_key_parameters.py):
// section (group label spanning the full width), spacer (blank full-width
// row), and data (the normal Parameter/UoM/plant-values row, optionally
// `highlight`ed, or a `continuation` of the row above sharing its rowSpan-ed
// label cell). None of `parameter` (undefined on section/spacer rows, and
// explicitly null on continuation rows) is unique, so keys are index-based.
const C = {
  textHeadingDark: '#1e293b',
  textSecondary: '#475569',
  border: '#000000',
  sectionBg: '#f8fafc',
  highlightBg: '#eef2f6',
  // Best/worst cell highlight in the Efficiency Parameters section (see
  // page_key_parameters.py _BETTER) — copies of kp_best_bg/kp_worst_bg in
  // colors_config.json.
  bestBg: '#bbf7d0',
  worstBg: '#fecaca',
};

export default function KeyParametersTemplate({ data }) {
  const { title = '', plants = [], rows = [] } = data || {};
  const cellStyle = { padding: '1.6px 5px', border: `1px solid ${C.border}`, textAlign: 'center' };
  const colSpan = 2 + plants.length;

  return (
    <div style={{ padding: 2, fontFamily: "'Roboto', sans-serif", fontSize: '8pt' }}>
      <div style={{ textAlign: 'center', fontWeight: 700, fontSize: '11pt', color: C.textHeadingDark, marginBottom: 3 }}>
        {title}
      </div>
      <table style={{ width: '100%', borderCollapse: 'collapse', border: `1px solid ${C.border}`, fontSize: '8pt' }}>
        <thead>
          <tr>
            <th style={{ ...cellStyle, textAlign: 'left', width: '30%' }}>Parameter</th>
            <th style={{ ...cellStyle, width: '10%' }}>UoM</th>
            {plants.map((p) => <th key={p} style={cellStyle}>{p}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => {
            if (row.type === 'section') {
              return (
                <tr key={i}>
                  <td colSpan={colSpan} style={{ ...cellStyle, textAlign: 'left', fontWeight: 700, background: C.sectionBg }}>
                    {row.label}
                  </td>
                </tr>
              );
            }
            if (row.type === 'spacer') {
              return (
                <tr key={i}>
                  <td colSpan={colSpan} style={{ padding: 0, height: 3, lineHeight: '3px', fontSize: 1, border: `1px solid ${C.border}` }}>&nbsp;</td>
                </tr>
              );
            }
            return (
              <tr key={i} style={{ background: row.highlight ? C.highlightBg : undefined }}>
                {!row.continuation && (
                  <td rowSpan={row.label_rowspan || undefined} style={{ ...cellStyle, textAlign: 'left' }}>
                    {row.parameter}
                    {row.note && (
                      <div style={{ fontSize: '6.5pt', fontStyle: 'italic', fontWeight: 400, color: C.textSecondary }}>
                        {row.note}
                      </div>
                    )}
                  </td>
                )}
                <td style={{ ...cellStyle, fontStyle: 'italic', color: C.textSecondary }}>{row.unit}</td>
                {plants.map((p) => {
                  const isBest = row.best_plants && row.best_plants.includes(p);
                  const isWorst = row.worst_plants && row.worst_plants.includes(p);
                  const bg = isBest ? C.bestBg : (isWorst ? C.worstBg : undefined);
                  let val = row.plant_values && row.plant_values[p] !== null && row.plant_values[p] !== undefined ? row.plant_values[p] : '—';
                  const unitTags = row.unit_rank && row.unit_rank[p];
                  if (unitTags) {
                    // TMI: one figure per SMS unit, each ranked on its own
                    val = String(val).split('/').map((part, j) => {
                      const t = unitTags[j];
                      const span = t ? <span style={{ background: t === 'best' ? C.bestBg : C.worstBg, fontWeight: 700 }}>{part}</span> : part;
                      return <span key={j}>{j > 0 && '/'}{span}</span>;
                    });
                  }
                  return (
                    <td key={p} style={{ ...cellStyle, background: bg, fontWeight: bg ? 700 : undefined }}>
                      {val}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
