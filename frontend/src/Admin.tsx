import { useEffect, useState } from 'react';
import { ArrowRight, Plus, Search, ShieldCheck, Users } from 'lucide-react';
import { api } from './api';
import type { SecuritySummary } from '../../contracts/api';
import { ErrorNotice, Field, Submit, Success, formValues } from './ui';

function SecurityActivity() {
  const [summary, setSummary] = useState<SecuritySummary>();
  useEffect(() => {
    let running = true;
    let timer: number;
    async function refresh() {
      try {
        const data = await api<SecuritySummary>('/admin/security');
        if (running) setSummary(data);
      } catch {
        if (running) setSummary(undefined);
      } finally {
        if (running) timer = window.setTimeout(refresh, 15000);
      }
    }
    void refresh();
    return () => { running = false; window.clearTimeout(timer); };
  }, []);
  const clock = (at: number) => new Date(at * 1000).toLocaleTimeString();
  return <section className="panel security-activity">
    <h2><ShieldCheck size={18} /> Security activity</h2>
    {!summary ? <p>Waiting for the security monitor…</p> : <>
      <p>{summary.last_scan && Date.now() / 1000 - summary.last_scan < 30
        ? `Last review scan at ${clock(summary.last_scan)}` : 'Recent scan unverified'} · Since API startup</p>
      <p>{summary.events} events · {summary.holds} session pauses · {summary.closed_reviews} stale reviews closed</p>
      {summary.recent.length > 0 && <details><summary>Recent events</summary><ul>
        {summary.recent.map((item, index) => <li key={index}>{clock(item.at)} · {item.event}</li>)}
      </ul></details>}
    </>}
  </section>;
}

/** Expose account administration without offering money-moving controls. */
export default function Admin() {
  const [users, setUsers] = useState<any[]>([]);
  const [chosen, setChosen] = useState<any>(null);
  const [search, setSearch] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [operation, setOperation] = useState('category');
  const load = () => api('/admin/users').then(x => setUsers(x.items));
  useEffect(() => { load().catch(e => setError(e.message)); }, []);
  const filtered = users.filter(u => u.username.toLowerCase().includes(search.toLowerCase()));
  return <><SecurityActivity /><div className="stats-line"><div><span className="round-icon"><Users size={24} /></span><span><strong>{users.length}</strong><small>Bank users</small></span></div><div><span className="round-icon"><ShieldCheck size={24} /></span><span><strong>Administration</strong><small>User management only</small></span></div></div><ErrorNotice error={error} />{success && <Success>{success}</Success>}<div className="admin-columns"><section className="panel"><div className="panel-heading"><h3>Bank users</h3><button className="text-button" onClick={() => { setChosen(null); setSuccess(''); }}><Plus size={16} /> Create user</button></div><label className="search-box"><Search size={18} /><input aria-label="Search users" placeholder="Search by username…" value={search} onChange={e => setSearch(e.target.value)} /></label><div className="table-scroll"><table><thead><tr><th>User</th><th>Role</th><th>Status</th><th /></tr></thead><tbody>{filtered.map(u => <tr key={u.user_id}><td><strong>{u.username}</strong>{u.is_initial && <small className="muted block">Original game user</small>}</td><td className="capitalize">{u.role}</td><td><span className={`status-pill ${u.status === 'active' ? '' : 'inactive'}`}>{u.status}</span></td><td><button className="icon-button" aria-label={`Manage ${u.username}`} onClick={() => { setChosen(u); setSuccess(''); }}><ArrowRight size={17} /></button></td></tr>)}</tbody></table></div></section><section className="panel form-panel"><span className="section-tag">ACCOUNT MANAGEMENT</span><h2>{chosen ? 'The right settings.' : 'A fresh start.'}</h2><p className="muted">{chosen ? `Manage ${chosen.username}. Changes apply to the bank immediately.` : 'Create a client account with a username and password they can use straight away.'}</p>{chosen ? chosen.is_initial ? <div className="notice">Original game users are protected. Their category, limit, status, and account closure cannot be changed.</div> : <form key={chosen.user_id} onSubmit={async e => { const values = formValues(e); setBusy(true); setError(''); setSuccess(''); try { const body: any = { field: operation, version: chosen.version }; if (operation === 'limit') { const raw = values.value.replace(',', '.'); if (!/^\d+(\.\d{1,2})?$/.test(raw)) throw new Error('Enter a limit with at most two decimal places.'); body.limit_minor = Math.round(Number(raw) * 100); } else if (operation !== 'close') body[operation] = values.value; await api(`/admin/users/${chosen.user_id}`, 'PATCH', body); setSuccess('User updated.'); setChosen(null); await load(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }}><Field label="Operation"><select value={operation} onChange={e => setOperation(e.target.value)}><option value="category">Change category</option><option value="limit">Change five-minute transfer limit</option><option value="status">Change status</option><option value="close">Close user</option></select></Field>{operation === 'category' && <Field label="Category"><select name="value"><option value="standard">Standard</option><option value="premium">Premium</option></select></Field>}{operation === 'status' && <Field label="Status"><select name="value"><option value="active">Active</option><option value="suspended">Suspended</option></select></Field>}{operation === 'limit' && <Field label="Five-minute limit in EUR"><input name="value" inputMode="decimal" required /></Field>}{operation === 'close' && <p className="notice">Closing requires a zero balance and no active scheduled payments. The bank will enforce these conditions.</p>}<Submit busy={busy}>{operation === 'close' ? 'Close user' : 'Save changes'}</Submit><button className="text-button" type="button" onClick={() => setChosen(null)}>Cancel</button></form> : <form onSubmit={async e => { const body = formValues(e); setBusy(true); setError(''); setSuccess(''); try { await api('/admin/users', 'POST', body); setSuccess('Client created. They can log in with the supplied password.'); e.currentTarget?.reset(); await load(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }}><Field label="Full name"><input name="display_name" required maxLength={200} /></Field><div className="form-grid"><Field label="Username"><input name="username" required maxLength={64} autoComplete="off" /></Field><Field label="Password"><input name="password" type="password" autoComplete="new-password" required maxLength={128} /></Field></div><Field label="Address"><input name="address" required maxLength={500} /></Field><Field label="Phone"><input name="phone" required maxLength={64} /></Field><Field label="Category"><select name="category"><option value="standard">Standard</option><option value="premium">Premium</option></select></Field><Submit busy={busy}>Create user <Plus size={17} /></Submit></form>}</section></div></>;
}
