'use client';

import { REMARK_COLORS, Rich, plain, wrapSelection, clearSelection } from '../reports/rmt-plan/rich';
import { entryStyles as e, wb } from './EntryUI';

// Bold / colour buttons for the remark textarea last focused (`targetRef`:
// a ref to { el, set }). onMouseDown keeps the textarea's selection.
export function MarkTools({ targetRef }) {
  const apply = (fn) => {
    const t = targetRef.current;
    if (t?.el.isConnected) fn(t.el, t.set);
  };
  const keep = (ev) => ev.preventDefault();
  return (
    <div style={{ display: 'flex', gap: 4, alignItems: 'center', flexWrap: 'wrap' }}>
      <span className={wb.muted} style={{ fontSize: 12 }}>Selected text:</span>
      <button type="button" className={`${wb.btn} ${wb.btnSm}`} title="Bold (**…**)" onMouseDown={keep}
              onClick={() => apply((el, set) => wrapSelection(el, '**', '**', set))}><b>B</b></button>
      {Object.entries(REMARK_COLORS).map(([k, c]) => (
        <button key={k} type="button" className={`${wb.btn} ${wb.btnSm}`} title={`${c.label} ([${k}]…[/${k}])`} onMouseDown={keep}
                style={{ color: c.hex, fontWeight: 600 }}
                onClick={() => apply((el, set) => wrapSelection(el, `[${k}]`, `[/${k}]`, set))}>{c.label}</button>
      ))}
      <button type="button" className={`${wb.btn} ${wb.btnSm}`} title="Remove bold / colour from the selection (or the whole remark)" onMouseDown={keep}
              onClick={() => apply(clearSelection)}>Clear</button>
    </div>
  );
}

// A remark textarea, with a preview of how it prints once it has marks.
// `placeholder` / `title`: grey text shown while the box is empty (the remark
// filled in from the database), shown without its marks.
export function RemarkBox({ value, rows, label, set, targetRef, placeholder, title }) {
  return (
    <>
      <textarea className={e.textarea} rows={rows} value={value} aria-label={label}
                placeholder={placeholder ? plain(placeholder) : undefined} title={title}
                onFocus={(ev) => { targetRef.current = { el: ev.target, set }; }}
                onChange={(ev) => set(ev.target.value)} />
      {value !== plain(value) && (
        <div style={{ fontSize: 12, padding: '2px 4px', lineHeight: 1.4 }}><Rich text={value} /></div>
      )}
      {!value && placeholder && placeholder !== plain(placeholder) && (
        <div style={{ fontSize: 12, padding: '2px 4px', lineHeight: 1.4, opacity: 0.75 }}><Rich text={placeholder} /></div>
      )}
    </>
  );
}
