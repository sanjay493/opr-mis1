'use client';

import { useEffect, useState, useCallback } from 'react';
import GlobalNavbar from '@/components/GlobalNavbar';
import RequireAdmin from '@/components/RequireAdmin';
import { API_BASE_URL } from '@/providers/AuthProvider';
import ui from '@/styles/ui.module.css';

// Keys that outside systems send in the X-API-Key header to read
// /api/plant-month-data (backend api_admin.py /api/admin/api-keys). Only a
// key's hash is stored, so a new key is shown here once, right after it is made.
function ApiKeysInner() {
  const [keys, setKeys] = useState([]);
  const [name, setName] = useState('');
  const [created, setCreated] = useState(null);   // { key, name } just made
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/admin/api-keys`, { credentials: 'include' });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not load keys.');
      setKeys(data.keys);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  // Deferred a tick so the load's own state updates don't run synchronously
  // inside the effect (react-hooks/set-state-in-effect).
  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => { if (!cancelled) load(); });
    return () => { cancelled = true; };
  }, [load]);

  const createKey = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const res = await fetch(`${API_BASE_URL}/api/admin/api-keys`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ name }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not create key.');
      setCreated({ key: data.key, name: data.name });
      setName('');
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const revokeKey = async (k) => {
    if (!confirm(`Revoke the key "${k.name}" (${k.key_prefix}…)? Systems using it will stop getting data.`)) return;
    setError('');
    try {
      const res = await fetch(`${API_BASE_URL}/api/admin/api-keys/${k.key_id}`, {
        method: 'DELETE',
        credentials: 'include',
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not revoke.');
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <>
      <GlobalNavbar />
      <main className={`${ui.page} ${ui.pageNarrow}`}>
        <div className={ui.pageHeader}>
          <h1 className={ui.pageTitle}>API Keys</h1>
          <p className={ui.pageLead}>
            Outside systems send a key in the <code>X-API-Key</code> header to read
            <code> /api/plant-month-data</code>. Make one key per system, so each can be revoked on its own.
          </p>
        </div>

        <form onSubmit={createKey} className={ui.inlineForm}>
          <label htmlFor="api-key-name" className={ui.srOnly}>Name of the system that will use the key</label>
          <input
            id="api-key-name" type="text" className="form-control" placeholder="System name, e.g. Corporate dashboard"
            required maxLength={190} value={name} onChange={(e) => setName(e.target.value)}
          />
          <button type="submit" className={`${ui.btn} ${ui.btnPrimary}`}>Create key</button>
        </form>

        {created && (
          <div role="status" className={`${ui.alert} ${ui.alertSuccess}`}>
            <p>New key for <strong>{created.name}</strong>. Copy it now: it will not be shown again.</p>
            <p><code style={{ wordBreak: 'break-all' }}>{created.key}</code></p>
            <div className={ui.actions}>
              <button type="button" className={`${ui.btn} ${ui.btnSecondary} ${ui.btnSm}`}
                      onClick={() => navigator.clipboard?.writeText(created.key)}>Copy</button>
              <button type="button" className={`${ui.btn} ${ui.btnSecondary} ${ui.btnSm}`}
                      onClick={() => setCreated(null)}>Done</button>
            </div>
          </div>
        )}

        {error && <p role="alert" className={`${ui.alert} ${ui.alertError}`}>{error}</p>}

        {loading ? (
          <p className={ui.meta} aria-live="polite">Loading…</p>
        ) : (
          <div className={ui.tableWrap}>
          <table className={ui.table}>
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Key starts with</th>
                <th scope="col">Created</th>
                <th scope="col"><span className={ui.srOnly}>Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {keys.map((k) => (
                <tr key={k.key_id}>
                  <td>{k.name}</td>
                  <td><code>{k.key_prefix}…</code></td>
                  <td className={ui.muted}>{k.created_at ? k.created_at.slice(0, 10) : ''} {k.created_by || ''}</td>
                  <td>
                    <div className={ui.actions}>
                      <button type="button" className={`${ui.btn} ${ui.btnDanger} ${ui.btnSm}`}
                              aria-label={`Revoke ${k.name}`} onClick={() => revokeKey(k)}>
                        Revoke
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {keys.length === 0 && (
                <tr><td colSpan={4} className={ui.emptyCell}>No API keys yet.</td></tr>
              )}
            </tbody>
          </table>
          </div>
        )}
      </main>
    </>
  );
}

export default function ApiKeysPage() {
  return (
    <RequireAdmin>
      <ApiKeysInner />
    </RequireAdmin>
  );
}
