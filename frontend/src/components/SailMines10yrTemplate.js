'use client';

import React from 'react';

// Mirrors backend/page_templates/sail_mines_10yr.html — Iron Ore Performance
// of SAIL Mines during the last ten FYs ('000 Tonnes), from the mines tables.

const BORDER = '0.5pt solid #5f6368';
const NAVY = '#1e3a8a';
const SECONDARY = '#5f6368';
const CELL = { border: BORDER, padding: '6px 6px' };

export default function SailMines10yrTemplate({ data }) {
  const { title, unit, years = [], rows = [] } = data || {};

  return (
    <div>
      <div style={{ textAlign: 'center', fontWeight: 700, fontSize: '15pt', color: NAVY, textDecoration: 'underline', marginBottom: 2 }}>
        {title}
      </div>
      <div style={{ textAlign: 'right', fontSize: '9.5pt', color: SECONDARY, margin: '14px 0 4px 0' }}>
        Unit in {unit}
      </div>
      <table style={{ fontSize: '10.5pt', borderCollapse: 'collapse', width: '100%', lineHeight: 1.3 }}>
        <thead>
          <tr>
            <th colSpan={2} style={{ ...CELL, fontWeight: 700, textAlign: 'center' }}>Iron ore performance</th>
            {years.map((y) => (
              <th key={y} style={{ ...CELL, fontWeight: 700, textAlign: 'center' }}>{y}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} style={row.total ? { fontWeight: 700 } : undefined}>
              {row.group && !row.sub ? (
                <td colSpan={2} style={{ ...CELL, textAlign: 'left', fontWeight: 600 }}>{row.group}</td>
              ) : (
                <>
                  {row.group && (
                    <td rowSpan={3} style={{ ...CELL, textAlign: 'left', fontWeight: 600 }}>{row.group}</td>
                  )}
                  <td style={{ ...CELL, textAlign: 'left' }}>{row.sub}</td>
                </>
              )}
              {row.values.map((v, j) => (
                <td key={j} style={{ ...CELL, textAlign: 'right', whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
