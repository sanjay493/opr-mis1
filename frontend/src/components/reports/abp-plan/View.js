'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useAuth } from '@/providers/AuthProvider';
import { SaveButton, cellClass } from '../../entry/EntryUI';
import { Field, FilterBar, Loading, ReportPage, Section, Status, Toggle, entryStyles, wb } from '../ReportUI';
import { Downloads, ReportTables, api, fmt, fyLabel, post } from './AbpSummary';

// One plant's ABP plan for an FY, in named versions. Only the boxes are
// typed; POST /calculate (backend abp_plan.py) works out everything else, also
// before saving. A box keeps the text as typed; toInputs() turns it into
// numbers on the way out, and the backend names any box it can't accept.

const TEXT = new Set(['unit', 'key', 'name', 'remarks', 'conv', 'rest_conv']);

function toInputs(v, key) {
  if (Array.isArray(v)) return v.map((x) => toInputs(x));
  if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, toInputs(x, k)]));
  if (typeof v !== 'string' || TEXT.has(key)) return v;
  return v.trim() === '' ? null : Number(v);
}

// A copy of obj with the value at path replaced.
function setAt(obj, [k, ...rest], value) {
  const copy = Array.isArray(obj) ? [...obj] : { ...obj };
  copy[k] = rest.length ? setAt(obj[k], rest, value) : value;
  return copy;
}

const num = { whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' };

function Grid({ heads, children }) {
  return (
    <table className={entryStyles.table}>
      <thead><tr>{heads.map((h, i) => <th key={i}>{h}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  );
}

const Out = ({ v, d = 0, bold }) => (
  <td style={{ ...num, fontWeight: bold ? 700 : 400, color: typeof v === 'number' && v < -0.5 ? '#c5221f' : undefined }}>{fmt(v, d)}</td>
);

function Editor({ version, fy, versions, canEdit, onDirty, onChanged, onGone }) {
  const [draft, setDraft] = useState({ name: version.name, note: version.note || '', inputs: version.inputs });
  const [dirty, setDirty] = useState(false);
  const [calc, setCalc] = useState({ result: version.result, checks: version.checks, error: null });
  const [status, setStatus] = useState(null);
  const [busy, setBusy] = useState('');
  const [newName, setNewName] = useState('');
  const [compare, setCompare] = useState({ id: '', report: null });
  const { inputs } = draft;
  const r = calc.result;

  const change = (path, value) => {
    setDraft((d) => setAt(d, path, value));
    setDirty(true);
    onDirty(true);
  };

  // Recalculate shortly after the last keystroke; a late answer is dropped.
  useEffect(() => {
    if (!dirty) return undefined;
    let live = true;
    const timer = setTimeout(() => {
      post('/calculate', { plant: version.plant, fy, inputs: toInputs(inputs) })
        .then((d) => { if (live) setCalc({ ...d, error: null }); })
        .catch((e) => { if (live) setCalc((c) => ({ ...c, error: e.message })); });
    }, 300);
    return () => { live = false; clearTimeout(timer); };
  }, [dirty, inputs, version.plant, fy]);

  useEffect(() => {
    if (!dirty) return undefined;
    const warn = (e) => e.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  const run = async (what, fn) => {
    setBusy(what);
    setStatus(null);
    try {
      await fn();
    } catch (e) {
      setStatus({ type: 'error', text: e.message });
    } finally {
      setBusy('');
    }
  };

  const save = () => run('save', async () => {
    await post(`/version/${version.id}`, { name: draft.name, note: draft.note, inputs: toInputs(inputs), updated_at: version.updated_at });
    onChanged(version.id, 'Saved.');
  });

  // A copy of what is on the screen, so unsaved changes go to the new version.
  const saveAsNew = () => run('copy', async () => {
    const { id } = await post('/version', { plant: version.plant, fy, name: newName, copy_from: version.id });
    try {
      const made = await api(`/version/${id}`);
      await post(`/version/${id}`, { name: made.name, note: draft.note, inputs: toInputs(inputs), updated_at: made.updated_at });
    } catch (e) {
      throw new Error(`"${newName}" was created from the saved figures, but your changes were not copied to it: ${e.message}`);
    }
    onChanged(id, `Version "${newName}" created.`);
  });

  const select = () => run('select', async () => {
    await post(`/version/${version.id}/select`);
    onChanged(version.id, 'This version now feeds the SAIL tables.');
  });

  const remove = () => {
    if (!window.confirm(`Delete version "${version.name}" of ${version.plant}? This can't be undone.`)) return;
    run('delete', async () => {
      await api(`/version/${version.id}`, { method: 'DELETE', credentials: 'include' });
      onGone(`Version "${version.name}" deleted.`);
    });
  };

  const pickCompare = (id) => {
    setCompare({ id, report: null });
    if (id) run('compare', async () => setCompare({ id, report: await api(`/compare?a=${version.id}&b=${id}`) }));
  };

  const inp = (path, label, width = 72) => {
    const value = path.reduce((o, k) => o[k], inputs);
    return (
      <input aria-label={label} inputMode="decimal" className={cellClass({ filled: true })} style={{ width, textAlign: 'right' }}
             value={value ?? ''} onChange={(e) => change(['inputs', ...path], e.target.value)} />
    );
  };
  const txt = (path, label, width = 260) => (
    <input aria-label={label} title={path.reduce((o, k) => o[k], inputs) || undefined} maxLength={path[path.length - 1] === 'remarks' ? 500 : 40}
           className={cellClass({ filled: true, text: true })} style={{ width }} value={path.reduce((o, k) => o[k], inputs) ?? ''} onChange={(e) => change(['inputs', ...path], e.target.value)} />
  );

  const big = !!inputs.furnaces;
  const fixed = version.facilities;     // plant data, not part of the plan
  const cards = [
    ['Hot Metal', r.hm], ['Crude Steel', r.cs, big && r.cs_hm_pct != null ? `${fmt(r.cs_hm_pct, 1)}% of Hot Metal` : ''],
    ...(big ? [['Finished Steel', r.finished], ['Semis surplus', r.surplus, r.surplus < -0.5 ? 'needed from other plants' : '']] : []),
    ['Saleable Steel', r.saleable],
  ];
  const others = versions.filter((v) => v.plant === version.plant && v.id !== version.id);
  const working = !!busy;

  return (
    <>
      <FilterBar actions={(
        <>
          {canEdit && <SaveButton dirty={dirty} saving={busy === 'save'} onClick={save} />}
          <Downloads path={`/version/${version.id}`} disabled={dirty || working} onError={(m) => setStatus(m && { type: 'error', text: m })} />
        </>
      )}>
        {canEdit && (
          <>
            <Field label="Version name" htmlFor="abp-plan-name">
              <input id="abp-plan-name" className={wb.input} maxLength={60} value={draft.name} onChange={(e) => change(['name'], e.target.value)} />
            </Field>
            <Field label="Save as a new version" htmlFor="abp-plan-new">
              <input id="abp-plan-new" className={wb.input} style={{ width: 200 }} maxLength={60} placeholder="e.g. Pre-ABP Kolkata" value={newName} onChange={(e) => setNewName(e.target.value)} />
              <button type="button" className={`${wb.btn} ${wb.btnGhost}`} disabled={!newName.trim() || working} onClick={saveAsNew}>Create</button>
            </Field>
          </>
        )}
        {others.length > 0 && (
          <Field label="Compare with" htmlFor="abp-plan-compare">
            <select id="abp-plan-compare" className={wb.select} value={compare.id} onChange={(e) => pickCompare(e.target.value)}>
              <option value="">None</option>
              {others.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
            </select>
          </Field>
        )}
        {canEdit && !version.is_selected && (
          <Field label="This version">
            <button type="button" className={`${wb.btn} ${wb.btnPrimary}`} disabled={dirty || working} onClick={select}>Use in SAIL tables</button>
            <button type="button" className={`${wb.btn} ${wb.btnDanger}`} disabled={working} onClick={remove}>Delete</button>
          </Field>
        )}
      </FilterBar>

      <Status status={status} />
      <Status status={calc.error && { type: 'error', text: `${calc.error}. The results below are from before this change.` }} />
      {dirty && canEdit && !calc.error && <Status status={{ type: 'info', text: 'Unsaved changes. The results already include them; downloads, comparison and the SAIL tables use the saved figures.' }} />}
      {compare.report && <div style={{ marginBottom: 14 }}><ReportTables report={compare.report} /></div>}

      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', margin: '12px 0', opacity: calc.error ? 0.5 : 1 }}>
        {cards.map(([label, v, sub]) => (
          <div key={label} style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8, padding: '8px 16px', minWidth: 130 }}>
            <div style={{ fontSize: 12, color: '#5f6368' }}>{label}</div>
            <div style={{ fontSize: 20, fontWeight: 700, color: v < -0.5 ? '#c5221f' : undefined }}>{fmt(v)}</div>
            <div style={{ fontSize: 11, color: '#5f6368' }}>{sub || "'000 T"}</div>
          </div>
        ))}
      </div>

      {calc.checks.length > 0 && (
        <div className={`${wb.alert} ${wb.alertInfo}`} style={{ display: 'block', marginBottom: 12 }}>
          <strong>Checks</strong>
          <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>{calc.checks.map((c) => <li key={c}>{c}</li>)}</ul>
        </div>
      )}

      <fieldset disabled={!canEdit} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}>
        {!big && (
          <Section title="Plan" sub="Typed totals, '000 T">
            <Grid heads={['Hot Metal', 'Crude Steel', 'Saleable Steel']}>
              <tr>
                <td>{inp(['hm'], 'Hot Metal', 110)}</td>
                <td>{inp(['cs'], 'Crude Steel', 110)}</td>
                <td>{inp(['saleable'], 'Saleable Steel', 110)}</td>
              </tr>
            </Grid>
          </Section>
        )}
        {big && (
          <>
            <Section title="Blast furnaces" sub={`The year has ${r.days} days. A furnace down all year has ${r.days} CR days. W.V. is kept in Data Entry > Large BF Benchmarking, and capacity (installed) in Data Entry > Annual Capacity.`}>
              <Grid heads={['BF', 'W.V. (m³)', 'Capacity', 'CR days', 'S/d days', 'Available', 'T/m³/day', 'Production', 'tpd', 'Remarks']}>
                {inputs.furnaces.map((f, i) => {
                  const c = r.furnaces[i];
                  return (
                    <tr key={f.unit}>
                      <td>{f.unit}</td>
                      <Out v={fixed.wv[f.unit] ?? 'not entered'} />
                      <Out v={fixed.capacity[f.unit] ?? 'not entered'} />
                      <td>{inp(['furnaces', i, 'cr_days'], `${f.unit} CR days`, 56)}</td>
                      <td>{inp(['furnaces', i, 'sd_days'], `${f.unit} shutdown days`, 56)}</td>
                      <Out v={c.available} />
                      <td>{inp(['furnaces', i, 'productivity'], `${f.unit} productivity`)}</td>
                      <Out v={c.production} bold />
                      <Out v={c.tpd} />
                      <td>{txt(['furnaces', i, 'remarks'], `${f.unit} remarks`)}</td>
                    </tr>
                  );
                })}
                <tr>
                  <td colSpan={6} style={{ fontWeight: 700 }}>Shop</td>
                  <Out v={r.productivity} d={2} bold />
                  <Out v={r.hm} bold />
                  <Out v={r.hm_tpd} bold />
                  <td>{inputs.hm_to_asp != null && version.plant === 'DSP' && <>Hot Metal sent to ASP {inp(['hm_to_asp'], 'Hot Metal sent to ASP')}</>}</td>
                </tr>
              </Grid>
            </Section>

            <Section title="Steel melting shops" sub="Give the days with fewer converters and their heats per day; the rest of the year runs at the last rate. Capacity (installed) is kept in Data Entry > Annual Capacity.">
              <Grid heads={['Shop', 'Capacity', 'Heat wt (T)', 'Converters, days and heats/day', 'Avg heats/day', 'Crude Steel', 'Remarks']}>
                {inputs.shops.map((s, i) => {
                  const c = r.shops[i];
                  const lines = ['inputs', 'shops', i, 'lines'];
                  return (
                    <tr key={s.unit}>
                      <td>{s.unit}</td>
                      <Out v={fixed.capacity[s.unit] ?? 'not entered'} />
                      <td>{inp(['shops', i, 'heat_weight'], `${s.unit} heat weight`)}</td>
                      <td style={{ whiteSpace: 'nowrap', lineHeight: 2.2 }}>
                        {s.lines.map((_, k) => (
                          <div key={k}>
                            {txt(['shops', i, 'lines', k, 'conv'], `${s.unit} line ${k + 1} converters`, 80)} for {inp(['shops', i, 'lines', k, 'days'], `${s.unit} line ${k + 1} days`, 50)} days
                            @ {inp(['shops', i, 'lines', k, 'rate'], `${s.unit} line ${k + 1} heats per day`, 60)}{' '}
                            <button type="button" className={`${wb.btn} ${wb.btnGhost} ${wb.btnSm}`} aria-label={`Remove ${s.unit} line ${k + 1}`}
                                    onClick={() => change(lines, s.lines.filter((__, j) => j !== k))}>×</button>
                          </div>
                        ))}
                        <div>
                          {txt(['shops', i, 'rest_conv'], `${s.unit} remaining converters`, 80)} for {fmt(c.rest_days)} days
                          @ {inp(['shops', i, 'rest_rate'], `${s.unit} remaining heats per day`, 60)}
                        </div>
                        <div>
                          No production for {inp(['shops', i, 'nil_days'], `${s.unit} days without production`, 50)} days{' '}
                          <button type="button" className={`${wb.btn} ${wb.btnGhost} ${wb.btnSm}`} disabled={s.lines.length >= 10}
                                  onClick={() => change(lines, [...s.lines, { conv: '', days: 0, rate: 0 }])}>+ Line</button>
                        </div>
                      </td>
                      <Out v={c.heats_day} d={1} />
                      <Out v={c.production} bold />
                      <td>{txt(['shops', i, 'remarks'], `${s.unit} remarks`)}</td>
                    </tr>
                  );
                })}
                <tr><td colSpan={5} style={{ fontWeight: 700 }}>Crude Steel</td><Out v={r.cs} bold /><td /></tr>
              </Grid>
            </Section>

            <Section title="Mills">
              <Grid heads={['Mill', 'Plan', 'Yield (%)', 'Rolls', 'Needed']}>
                {inputs.mills.map((m, i) => (
                  <tr key={m.key}>
                    <td>{m.key}</td>
                    <td>{inp(['mills', i, 'plan'], `${m.key} plan`)}</td>
                    <td>{r.mills[i].feed ? inp(['mills', i, 'yield'], `${m.key} yield`) : ''}</td>
                    <td>{r.mills[i].feed || ''}</td>
                    <Out v={r.mills[i].feed_needed} />
                  </tr>
                ))}
                {r.coil_left != null && <tr><td>Coil left after the downstream mills</td><Out v={r.coil_left} /><td colSpan={3} /></tr>}
                <tr><td style={{ fontWeight: 700 }}>Finished Steel</td><Out v={r.finished} bold /><td colSpan={3} /></tr>
              </Grid>
            </Section>

            <Section title="Semis">
              <Grid heads={['Type', 'Caster yield (%)', 'Needed', 'Planned', 'Surplus']}>
                {r.semis.map((s) => (
                  <tr key={s.type}>
                    <td style={{ textTransform: 'capitalize' }}>{s.type}</td>
                    <td>{inp(['semis', s.type, 'yield'], `${s.type} caster yield`)}</td>
                    <Out v={s.needed} />
                    {s.type === version.balance
                      ? <td style={num} title="The rest of Crude Steel">{fmt(s.planned)}</td>
                      : <td style={num}>{inp(['semis', s.type, 'planned'], `${s.type} planned`)}</td>}
                    <Out v={s.surplus} bold />
                  </tr>
                ))}
                {version.plant === 'DSP' && (
                  <tr><td colSpan={3}>Ingot</td><td style={num}>{inp(['ingot'], 'Ingot')}</td><Out v={r.ingot} bold /></tr>
                )}
                <tr><td colSpan={3} style={{ fontWeight: 700 }}>Total</td><Out v={r.cs} bold /><Out v={r.surplus} bold /></tr>
              </Grid>
            </Section>

            <Section title="Sinter">
              <Grid heads={['Fe burden (kg/THM)', 'Sinter in burden (%)', 'Return sinter (%)', "Skip sinter ('000 T)", "Gross sinter ('000 T)"]}>
                <tr>
                  <td>{inp(['sinter', 'burden'], 'Fe burden')}</td>
                  <td>{inp(['sinter', 'pct'], 'Sinter in burden')}</td>
                  <td>{inp(['sinter', 'return_pct'], 'Return sinter')}</td>
                  <Out v={r.sinter.skip} />
                  <Out v={r.sinter.gross} bold />
                </tr>
              </Grid>
            </Section>

            <Section title="Coke">
              <Grid heads={['Batteries', 'Dry coal charge (T/oven)', 'Pushings/day', 'BF coke yield (%)']}>
                {inputs.coke.batteries.map((b, i) => (
                  <tr key={i}>
                    <td>{b.name}</td>
                    <td>{inp(['coke', 'batteries', i, 'charge'], `${b.name} charge`)}</td>
                    <td>{inp(['coke', 'batteries', i, 'pushings'], `${b.name} pushings`)}</td>
                    <td>{inp(['coke', 'batteries', i, 'yield'], `${b.name} yield`)}</td>
                  </tr>
                ))}
              </Grid>
              <Grid heads={['BF coke (tpd)', 'Screening loss (%)', 'Skip coke (tpd)', 'Coke rate (kg/THM)', 'Needed (tpd)', "Surplus ('000 T/year)"]}>
                <tr>
                  <Out v={r.coke.bf_coke_tpd} />
                  <td>{inp(['coke', 'screening_loss'], 'Screening loss')}</td>
                  <Out v={r.coke.skip_tpd} />
                  <td>{inp(['coke', 'coke_rate'], 'Coke rate')}</td>
                  <Out v={r.coke.needed_tpd} />
                  <Out v={r.coke.surplus} bold />
                </tr>
              </Grid>
            </Section>
          </>
        )}
        <Section title="Note" flush={false}>
          <textarea aria-label="Note" className={wb.textarea} rows={2} maxLength={500} style={{ width: '100%' }}
                    value={draft.note} onChange={(e) => change(['note'], e.target.value)} />
        </Section>
      </fieldset>
    </>
  );
}

export default function AbpPlanView() {
  const { user } = useAuth();
  const canEdit = user?.role === 'editor' || user?.role === 'admin';
  const [fys, setFys] = useState([]);
  const [fy, setFy] = useState('');
  const [plant, setPlant] = useState('BSP');
  const [list, setList] = useState({ fy: '', plants: ['BSP'], versions: [], earlier: [] });
  const [picked, setPicked] = useState(null);       // version id chosen by hand, else the selected one
  const [loaded, setLoaded] = useState(null);       // the open version, with inputs and result
  const [tick, setTick] = useState(0);              // bumped to read again after a write
  const [status, setStatus] = useState(null);
  const [busy, setBusy] = useState(false);
  const dirty = useRef(false);
  const onDirty = useCallback((d) => { dirty.current = d; }, []);

  const mine = list.fy === fy ? list.versions.filter((v) => v.plant === plant) : [];
  const current = mine.find((v) => v.id === picked) || mine.find((v) => v.is_selected);
  const id = current?.id;

  useEffect(() => {
    api('/fys')
      .then((d) => { setFys(d.fys); if (d.default) setFy(String(d.default)); })
      .catch((e) => setStatus({ type: 'error', text: `Could not load financial years: ${e.message}` }));
  }, []);

  useEffect(() => {
    if (!fy) return undefined;
    let live = true;
    Promise.all([api(`/versions?fy=${fy}`), api(`/versions?fy=${Number(fy) - 1}`)])
      .then(([d, before]) => { if (live) setList({ fy, ...d, earlier: before.versions }); })
      .catch((e) => { if (live) setStatus({ type: 'error', text: e.message }); });
    return () => { live = false; };
  }, [fy, tick]);

  useEffect(() => {
    if (!id) return undefined;
    let live = true;
    api(`/version/${id}`)
      .then((v) => { if (live) setLoaded(v); })
      .catch((e) => { if (live) setStatus({ type: 'error', text: e.message }); });
    return () => { live = false; };
  }, [id, tick]);

  const leave = (go) => {
    if (dirty.current && !window.confirm('You have unsaved changes to this version. Discard them?')) return;
    dirty.current = false;
    setStatus(null);
    go();
  };

  const onChanged = (versionId, text) => {
    dirty.current = false;
    setPicked(versionId);
    setStatus({ type: 'success', text });
    setTick((n) => n + 1);
  };

  const start = async (copyFrom, name) => {
    setBusy(true);
    setStatus(null);
    try {
      const made = await post('/version', { plant, fy: Number(fy), name, copy_from: copyFrom });
      onChanged(made.id, `Version "${name}" created.`);
    } catch (e) {
      setStatus({ type: 'error', text: e.message });
    } finally {
      setBusy(false);
    }
  };

  const open = loaded && loaded.id === id ? loaded : null;
  return (
    <ReportPage
      title="Plant Plan"
      description="Each plant's Annual Business Plan for the coming year, in named versions. Type in the boxes; everything else is calculated. The version marked with a star feeds the BF, SMS, Balance, Projection and Mills tabs."
    >
      <FilterBar>
        <Field label="FY" htmlFor="abp-plan-fy">
          <select id="abp-plan-fy" className={wb.select} value={fy} onChange={(e) => { const y = e.target.value; leave(() => { setFy(y); setPicked(null); }); }}>
            {fys.map((y) => <option key={y} value={y}>{fyLabel(y)}</option>)}
          </select>
        </Field>
        <Field label="Plant">
          <Toggle label="Plant" value={plant} options={list.plants.map((p) => ({ id: p, label: p }))}
                  onChange={(p) => { if (p !== plant) leave(() => { setPlant(p); setPicked(null); }); }} />
        </Field>
        {mine.length > 0 && (
          <Field label="Version" htmlFor="abp-plan-version">
            <select id="abp-plan-version" className={wb.select} value={id || ''} onChange={(e) => { const v = Number(e.target.value); leave(() => setPicked(v)); }}>
              {mine.map((v) => <option key={v.id} value={v.id}>{v.is_selected ? '★ ' : ''}{v.name}</option>)}
            </select>
          </Field>
        )}
      </FilterBar>
      <Status status={status} />
      {!canEdit && open && <Status status={{ type: 'info', text: 'You can view this plan. Sign in as an editor to change it.' }} />}

      {fy && list.fy === fy && mine.length === 0 && (
        <div className={wb.empty}>
          <p>{plant} has no plan for FY {fyLabel(fy)} yet.</p>
          {canEdit && (
            <div style={{ display: 'flex', gap: 8, justifyContent: 'center', flexWrap: 'wrap' }}>
              {list.earlier.filter((v) => v.plant === plant).map((v) => (
                <button key={v.id} type="button" className={`${wb.btn} ${wb.btnPrimary}`} disabled={busy} onClick={() => start(v.id, v.name)}>
                  Copy {v.fy} {v.name}
                </button>
              ))}
              <button type="button" className={`${wb.btn} ${wb.btnGhost}`} disabled={busy} onClick={() => start(null, 'Workbook R-1')}>
                Start from the ABP 27-28 R-1 workbook
              </button>
            </div>
          )}
        </div>
      )}
      {id && !open && <Loading />}
      {open && (
        <Editor key={`${open.id}-${open.updated_at}-${open.is_selected}`} version={open} fy={Number(fy)} versions={mine} canEdit={canEdit}
                onDirty={onDirty} onChanged={onChanged}
                onGone={(text) => { dirty.current = false; setPicked(null); setStatus({ type: 'success', text }); setTick((n) => n + 1); }} />
      )}
    </ReportPage>
  );
}
