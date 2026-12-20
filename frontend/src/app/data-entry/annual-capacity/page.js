'use client';

import RequireEditor from '@/components/RequireEditor';

import React, { useState, useCallback, useEffect } from 'react';
import GlobalNavbar from '@/components/GlobalNavbar';

const API = process.env.NEXT_PUBLIC_API_URL || '';

const PLANTS = ['BSP', 'DSP', 'RSP', 'BSL', 'ISP', 'ASP', 'SSP', 'VISL'];

// { value: db_item, label } — kept in sync with backend api_capacity.py's
// CAPACITY_ITEMS / page4.py's PAGE4_ITEMS `has_capacity` flags. Each plant's
// furnaces, steel shops (unit_items, abp_plan.py's layout) and mills
// (mill_items, abp_mills.py's mill list) come from the API as one list.
const ITEMS = [
  { value: 'Hot Metal', label: 'Hot Metal' },
  { value: 'Total Crude Steel', label: 'Crude Steel' },
  { value: 'Saleable Steel', label: 'Saleable Steel' },
  { value: 'Finished Steel', label: 'Finished Steel' },
];

// api_capacity.py's CAPACITY_TYPES. Operating = rated capacity (CU%, page 4,
// Parliament); Installed = design capacity (ABP projection, mills reports).
const TYPES = [
  { value: 'operating', label: 'Operating' },
  { value: 'installed', label: 'Installed' },
];
const typeLabel = v => TYPES.find(t => t.value === v)?.label || v;

const S = {
  H:  { padding: '10px 8px', textAlign: 'center', fontWeight: 700, color: '#5f6368',
        borderBottom: '1px solid #dadce0', fontSize: 13, backgroundColor: '#f8f9fa',
        whiteSpace: 'nowrap' },
  TD: { padding: '7px 8px', borderBottom: '1px solid #f0f4f8', fontSize: 14, verticalAlign: 'middle' },
  SEL: { padding: '5px 6px', fontSize: 12.5, border: '1px solid #dadce0', borderRadius: 4, width: '100%' },
  INPUT: { padding: '5px 6px', fontSize: 12.5, border: '1px solid #dadce0', borderRadius: 4, width: '100%' },
  BTN_SM: { padding: '4px 10px', border: 'none', borderRadius: 4, fontSize: 12.5, cursor: 'pointer', fontWeight: 600 },
};

function Notice({ type, text }) {
  if (!text) return null;
  const ok = type === 'success';
  return (
    <div style={{
      padding: '10px 16px', borderRadius: 6, marginBottom: 14, fontSize: 14,
      background: ok ? '#f0fdf4' : '#fef2f2',
      color: ok ? '#166534' : '#991b1b',
      border: `1px solid ${ok ? '#86efac' : '#fca5a5'}`,
    }}>
      {text}
    </div>
  );
}

function emptyDraft(defaults = {}) {
  return {
    plant: defaults.plant || 'BSP',
    item: defaults.item || ITEMS[0].value,
    capacity_type: defaults.capacity_type || 'operating',
    effective_month: '', annual_capacity: '', reason: '',
  };
}

// The plant's furnaces, steel shops and mills as { value, label } options.
const millOptions = (millItems, plant) =>
  (millItems[plant] || []).map(m => ({ value: m.item, label: `${m.label} (${m.item})` }));

const itemLabelOf = (millItems, row) =>
  [...ITEMS, ...millOptions(millItems, row.plant_name)]
    .find(it => it.value === row.item_name)?.label || row.item_name;

function ItemOptions({ mills }) {
  return (
    <>
      {ITEMS.map(it => <option key={it.value} value={it.value}>{it.label}</option>)}
      {mills.length > 0 && (
        <optgroup label="Furnaces, steel shops and mills">
          {mills.map(m => <option key={m.value} value={m.value}>{m.label}</option>)}
        </optgroup>
      )}
    </>
  );
}

function EntryFields({ draft, setDraft, millItems }) {
  const setPlant = plant => setDraft(d => {
    // a unit or mill item belongs to one plant: fall back to the first main item
    const ok = ITEMS.some(it => it.value === d.item) || millOptions(millItems, plant).some(m => m.value === d.item);
    return { ...d, plant, item: ok ? d.item : ITEMS[0].value };
  });
  return (
    <>
      <td style={S.TD}>
        <select style={S.SEL} value={draft.plant} onChange={e => setPlant(e.target.value)}>
          {PLANTS.map(p => <option key={p} value={p}>{p}</option>)}
        </select>
      </td>
      <td style={S.TD}>
        <select style={S.SEL} value={draft.item} onChange={e => setDraft(d => ({ ...d, item: e.target.value }))}>
          <ItemOptions mills={millOptions(millItems, draft.plant)} />
        </select>
      </td>
      <td style={S.TD}>
        <select style={S.SEL} value={draft.capacity_type}
          onChange={e => setDraft(d => ({ ...d, capacity_type: e.target.value }))}>
          {TYPES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
        </select>
      </td>
      <td style={S.TD}>
        <input type="month" style={S.INPUT} value={draft.effective_month}
          onChange={e => setDraft(d => ({ ...d, effective_month: e.target.value }))} />
      </td>
      <td style={S.TD}>
        <input type="number" step="0.01" style={S.INPUT} value={draft.annual_capacity}
          onChange={e => setDraft(d => ({ ...d, annual_capacity: e.target.value }))} placeholder="'000 T / yr" />
      </td>
      <td style={S.TD}>
        <input type="text" style={S.INPUT} value={draft.reason}
          onChange={e => setDraft(d => ({ ...d, reason: e.target.value }))}
          placeholder="e.g. New BF-3 commissioned" />
      </td>
    </>
  );
}

function validateDraft(draft) {
  if (!draft.plant) return 'Plant is required';
  if (!draft.item) return 'Item is required';
  if (!draft.effective_month) return 'Effective month is required';
  const cap = Number(draft.annual_capacity);
  // 0 = shut down / decommissioned
  if (draft.annual_capacity === '' || !(cap >= 0)) return 'Annual capacity must be 0 or more';
  return null;
}

function draftPayload(draft) {
  return {
    plant: draft.plant,
    item: draft.item,
    capacity_type: draft.capacity_type,
    effective_month: draft.effective_month,
    annual_capacity: Number(draft.annual_capacity),
    reason: draft.reason.trim(),
  };
}

function AddEntryForm({ defaults, millItems, onAdded, onCancel }) {
  const [draft, setDraft] = useState(() => emptyDraft(defaults));
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState(null);

  const handleAdd = async () => {
    const v = validateDraft(draft);
    if (v) { setErr(v); return; }
    setSaving(true); setErr(null);
    try {
      const res = await fetch(`${API}/api/capacity`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(draftPayload(draft)),
      });
      if (!res.ok) throw new Error(await res.text());
      onAdded();
    } catch (e) {
      setErr(e.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <tr style={{ backgroundColor: '#eff6ff' }}>
      <EntryFields draft={draft} setDraft={setDraft} millItems={millItems} />
      <td style={{ ...S.TD, textAlign: 'center', whiteSpace: 'nowrap' }}>
        <button onClick={handleAdd} disabled={saving}
          style={{ ...S.BTN_SM, backgroundColor: '#10b981', color: '#fff', marginRight: 6 }}>
          {saving ? '…' : 'Add'}
        </button>
        <button onClick={onCancel} style={{ ...S.BTN_SM, backgroundColor: '#f1f3f4', color: '#374151' }}>Cancel</button>
        {err && <div style={{ color: '#dc2626', fontSize: 11.5, marginTop: 4 }}>{err}</div>}
      </td>
    </tr>
  );
}

function EntryRow({ row, millItems, onChanged }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(() => ({
    plant: row.plant_name, item: row.item_name, capacity_type: row.capacity_type, effective_month: row.effective_month,
    annual_capacity: String(row.annual_capacity), reason: row.reason || '',
  }));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);

  const handleSave = async () => {
    const v = validateDraft(draft);
    if (v) { setErr(v); return; }
    setBusy(true); setErr(null);
    try {
      const res = await fetch(`${API}/api/capacity/${row.id}`, {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(draftPayload(draft)),
      });
      if (!res.ok) throw new Error(await res.text());
      setEditing(false);
      onChanged();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async () => {
    if (!confirm('Delete this capacity entry? This cannot be undone.')) return;
    setBusy(true); setErr(null);
    try {
      const res = await fetch(`${API}/api/capacity/${row.id}`, { method: 'DELETE' });
      if (!res.ok) throw new Error(await res.text());
      onChanged();
    } catch (e) {
      setErr(e.message);
      setBusy(false);
    }
  };

  if (editing) {
    return (
      <tr style={{ backgroundColor: '#fffbeb' }}>
        <EntryFields draft={draft} setDraft={setDraft} millItems={millItems} />
        <td style={{ ...S.TD, textAlign: 'center', whiteSpace: 'nowrap' }}>
          <button onClick={handleSave} disabled={busy}
            style={{ ...S.BTN_SM, backgroundColor: '#10b981', color: '#fff', marginRight: 6 }}>
            {busy ? '…' : 'Save'}
          </button>
          <button onClick={() => setEditing(false)} style={{ ...S.BTN_SM, backgroundColor: '#f1f3f4', color: '#374151' }}>Cancel</button>
          {err && <div style={{ color: '#dc2626', fontSize: 11.5, marginTop: 4 }}>{err}</div>}
        </td>
      </tr>
    );
  }

  const itemLabel = itemLabelOf(millItems, row);

  return (
    <tr>
      <td style={{ ...S.TD, textAlign: 'center', fontWeight: 600 }}>{row.plant_name}</td>
      <td style={S.TD}>{itemLabel}</td>
      <td style={{ ...S.TD, textAlign: 'center' }}>{typeLabel(row.capacity_type)}</td>
      <td style={{ ...S.TD, textAlign: 'center' }}>{row.effective_month}</td>
      <td style={{ ...S.TD, textAlign: 'center' }}>{row.annual_capacity}</td>
      <td style={S.TD}>{row.reason || <span style={{ color: '#9aa0a6' }}>—</span>}</td>
      <td style={{ ...S.TD, textAlign: 'center', whiteSpace: 'nowrap' }}>
        <button onClick={() => setEditing(true)}
          style={{ ...S.BTN_SM, backgroundColor: '#eef2ff', color: '#3730a3', marginRight: 6 }}>Edit</button>
        <button onClick={handleDelete} disabled={busy}
          style={{ ...S.BTN_SM, backgroundColor: '#fef2f2', color: '#991b1b' }}>Delete</button>
        {err && <div style={{ color: '#dc2626', fontSize: 11.5, marginTop: 4 }}>{err}</div>}
      </td>
    </tr>
  );
}

function AnnualCapacityDataEntryPageInner() {
  const [plantFilter, setPlantFilter] = useState('');
  const [itemFilter, setItemFilter]   = useState('');
  const [typeFilter, setTypeFilter]   = useState('');
  const [search, setSearch]           = useState('');
  const [rows, setRows]               = useState([]);
  const [loading, setLoading]         = useState(false);
  const [status, setStatus]           = useState(null);
  const [adding, setAdding]           = useState(false);
  const [millItems, setMillItems]     = useState({});

  const load = useCallback(async () => {
    setLoading(true);
    setStatus(null);
    try {
      const params = new URLSearchParams();
      if (plantFilter) params.set('plant', plantFilter);
      if (itemFilter) params.set('item', itemFilter);
      const res = await fetch(`${API}/api/capacity?${params.toString()}`);
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setRows(data.rows || []);
      const units = data.unit_items || {}, mills = data.mill_items || {};
      setMillItems(Object.fromEntries([...new Set([...Object.keys(units), ...Object.keys(mills)])]
        .map(p => [p, [...(units[p] || []), ...(mills[p] || [])]])));
    } catch (err) {
      setStatus({ type: 'error', text: `Load failed: ${err.message}` });
    } finally {
      setLoading(false);
    }
  }, [plantFilter, itemFilter]);

  useEffect(() => { load(); }, [load]);

  // Free-text search: every word must match somewhere in plant, item (name or
  // label), type, month, capacity or reason.
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = rows.filter(r => {
    if (typeFilter && r.capacity_type !== typeFilter) return false;
    if (!words.length) return true;
    const hay = [
      r.plant_name, r.item_name, itemLabelOf(millItems, r), typeLabel(r.capacity_type),
      r.effective_month, r.annual_capacity, r.reason,
    ].join(' ').toLowerCase();
    return words.every(w => hay.includes(w));
  });

  return (
    <div style={{ height: '100vh', display: 'flex', flexDirection: 'column', background: '#ffffff' }}>
      <GlobalNavbar />

      <div style={{ flex: 1, overflow: 'auto', maxWidth: 1500, margin: '0 auto', padding: '22px 20px', width: '100%', boxSizing: 'border-box' }}>

        <div style={{ marginBottom: 18 }}>
          <h2 style={{ fontSize: '1.6rem', fontWeight: 700, color: '#202124', margin: '0 0 4px' }}>
            Annual Capacity — Data Entry
          </h2>
          <span style={{ fontSize: 13, color: '#5f6368' }}>
            Annual capacity ('000 T/yr) per plant/item, of two types. <strong>Operating</strong> (rated)
            capacity computes the Capacity and CU% (Capacity Utilisation %) columns on the Plant Wise
            Performance of Main Items page and the Parliament Annexure-II. <strong>Installed</strong> (design)
            capacity feeds the ABP Production Projection, ABP Mills, Mills Performance, BF Plan and SMS Plan reports; it changes
            when facilities are upgraded or removed (0 = shut down). A report shows blank where its type has
            no entry. By default, one entry
            (dated to FY-start) covers the whole FY — add another entry with a later Effective Month only
            when a mid-year commissioning/decommissioning actually changes the rated capacity; from that
            month onward the new rate applies, and it carries forward until the next change or FY entry.
          </span>
        </div>

        <div style={{
          display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap',
          marginBottom: 18, background: '#fff', border: '1px solid #dadce0',
          borderRadius: 8, padding: '14px 18px',
        }}>
          <label style={{ fontSize: 13, fontWeight: 600, color: '#374151' }}>Plant</label>
          <select value={plantFilter} onChange={e => setPlantFilter(e.target.value)}
            style={{ padding: '7px 10px', fontSize: 14, border: '1px solid #d1d5db', borderRadius: 4 }}>
            <option value="">All plants</option>
            {PLANTS.map(p => <option key={p} value={p}>{p}</option>)}
          </select>

          <label style={{ fontSize: 13, fontWeight: 600, color: '#374151' }}>Item</label>
          <select value={itemFilter} onChange={e => setItemFilter(e.target.value)}
            style={{ padding: '7px 10px', fontSize: 14, border: '1px solid #d1d5db', borderRadius: 4 }}>
            <option value="">All items</option>
            <ItemOptions mills={plantFilter ? millOptions(millItems, plantFilter)
              : [...new Map(Object.keys(millItems).flatMap(p => millOptions(millItems, p))
                  .map(m => [m.value, { value: m.value, label: m.value }])).values()]} />
          </select>

          <label style={{ fontSize: 13, fontWeight: 600, color: '#374151' }}>Type</label>
          <select value={typeFilter} onChange={e => setTypeFilter(e.target.value)}
            style={{ padding: '7px 10px', fontSize: 14, border: '1px solid #d1d5db', borderRadius: 4 }}>
            <option value="">All types</option>
            {TYPES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
          </select>

          <input type="search" value={search} onChange={e => setSearch(e.target.value)}
            placeholder="Search plant, item, type, month, reason…"
            style={{ padding: '7px 10px', fontSize: 14, border: '1px solid #d1d5db', borderRadius: 4, minWidth: 280 }} />

          <button onClick={() => setAdding(true)} disabled={adding} style={{
            padding: '7px 20px', fontSize: 14, fontWeight: 600,
            background: '#1a73e8', color: '#fff', border: 'none', borderRadius: 4,
            cursor: adding ? 'not-allowed' : 'pointer',
          }}>
            + Add Capacity Entry
          </button>

          <span style={{ marginLeft: 'auto', fontSize: 13, color: '#5f6368' }}>
            {loading && 'Loading… ⟳'}
          </span>
        </div>

        <Notice type={status?.type} text={status?.text} />

        <div style={{ backgroundColor: '#fff', border: '1px solid #dadce0', borderRadius: 8, overflow: 'hidden' }}>
          <div style={{
            padding: '14px 18px', backgroundColor: '#f8f9fa', color: '#202124',
            display: 'flex', justifyContent: 'space-between', alignItems: 'center',
          }}>
            <span style={{ fontWeight: 700, fontSize: 14 }}>Capacity Entries</span>
            <span style={{ fontSize: 13, color: '#5f6368' }}>
              {shown.length} entr{shown.length !== 1 ? 'ies' : 'y'}
            </span>
          </div>

          <div style={{ overflowX: 'auto', maxHeight: 'calc(100vh - 380px)', overflowY: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
              <thead>
                <tr style={{ position: 'sticky', top: 0, zIndex: 1 }}>
                  <th style={S.H}>Plant</th>
                  <th style={{ ...S.H, textAlign: 'left' }}>Item</th>
                  <th style={S.H}>Type</th>
                  <th style={S.H}>Effective Month</th>
                  <th style={S.H}>Annual Capacity ('000 T)</th>
                  <th style={{ ...S.H, textAlign: 'left' }}>Reason</th>
                  <th style={S.H}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {adding && (
                  <AddEntryForm defaults={{ plant: plantFilter || 'BSP', item: itemFilter || ITEMS[0].value,
                                         capacity_type: typeFilter || 'operating' }}
                    millItems={millItems}
                    onAdded={() => { setAdding(false); load(); }}
                    onCancel={() => setAdding(false)} />
                )}
                {!adding && shown.length === 0 && (
                  <tr>
                    <td colSpan={7} style={{ padding: 24, textAlign: 'center', color: '#5f6368', fontSize: 14 }}>
                      {rows.length > 0
                        ? 'No entries match the current search/filters.'
                        : <>No capacity entries yet. Click <strong>+ Add Capacity Entry</strong> to add one.</>}
                    </td>
                  </tr>
                )}
                {shown.map(row => (
                  <EntryRow key={row.id} row={row} millItems={millItems} onChanged={load} />
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function AnnualCapacityDataEntryPage() {
  return (
    <RequireEditor>
      <AnnualCapacityDataEntryPageInner />
    </RequireEditor>
  );
}
