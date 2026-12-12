import { readInvoice } from './invoiceFile';
import { useEffect, useState } from 'react';
import { ArrowDownToLine, ArrowRight, Check, CheckCheck, FileText, Plus, Send, Upload } from 'lucide-react';
import type { AccountView, Draft } from '../../contracts/api';
import { api, confirmTransfer, displayIban, money, UnverifiedWrite } from './api';
import { ErrorNotice, Field, ReviewPanel, Submit, Success, formValues } from './ui';

/** Execute transfers only after a distinct review and confirmation step. */
export function TransferForm({ target, onRefresh }: { target?: string; onRefresh: () => void }) {
  const context = target ? `?target_id=${encodeURIComponent(target)}` : '';
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [sent, setSent] = useState(false);
  const [unverified, setUnverified] = useState(false);

  async function finish(action: 'confirm' | 'cancel') {
    if (!draft || busy || unverified) return;
    setBusy(true);
    setError('');
    try {
      if (action === 'confirm') {
        await confirmTransfer(draft.confirmation_id, target);
        setSent(true);
        onRefresh();
      } else {
        await api(`/transfers/${draft.confirmation_id}/cancel${context}`, 'POST');
      }
      setDraft(null);
    } catch (e) {
      if (e instanceof UnverifiedWrite) setUnverified(true);
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <div className="two-column"><section className="panel form-panel"><span className="section-tag"><Send size={17} /> MAKE A TRANSFER</span><h2>A little closer.<br />In a few simple steps.</h2><p className="muted">Send money to an IBAN. You’ll review every detail before it leaves your account.</p><ErrorNotice error={error} />{sent && <Success>Your transfer is complete.</Success>}
    {!draft ? <form onSubmit={async e => { const body = formValues(e); setBusy(true); setError(''); setSent(false); try { setDraft(await api('/transfers/prepare', 'POST', { ...body, target_id: target ?? null })); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }}><Field label="Recipient IBAN"><input name="to_iban" placeholder="FR76 0000 0000 …" autoComplete="off" maxLength={64} required /></Field><Field label="Amount in EUR"><div className="input-affix"><span>€</span><input name="amount" inputMode="decimal" placeholder="0.00" pattern="[0-9]+([.,][0-9]{1,2})?" required /></div></Field><Submit busy={busy}>Review transfer <ArrowRight size={17} /></Submit></form> : (
      <ReviewPanel onCancel={busy || unverified ? undefined : () => finish('cancel')}>
        <span className="eyebrow">{unverified ? 'CHECK TRANSFER STATUS' : 'REVIEW YOUR TRANSFER'}</span>
        <h3>{money(draft.amount_minor)}</h3>
        <span className="muted">To IBAN</span>
        <p className="iban">{displayIban(draft.to_iban)}</p>
        {unverified ? (
          <p role="status">Check Transactions for this payment. If its status is unclear, contact the team before sending again.</p>
        ) : <>
          <p className="muted">Check the recipient and amount before confirming.</p>
          <button type="button" className="button primary" disabled={busy} onClick={() => finish('confirm')}>
            <Check size={17} />{busy ? 'Please wait…' : 'Confirm'}
          </button>
        </>}
      </ReviewPanel>
    )}
  </section><aside className="soft-panel"><span className="round-icon"><CheckCheck size={25} /></span><h3>One final check.<br />A little more confidence.</h3><p>We’ll always show you the recipient and exact amount before you send.</p><div className="tip"><span>01</span> Enter the recipient’s IBAN.</div><div className="tip"><span>02</span> Choose the amount.</div><div className="tip"><span>03</span> Review, then confirm.</div></aside></div>;
}

/** Manage real weekly and monthly scheduled payments. */
export function Scheduled({ target }: { target?: string }) {
  const [list, setList] = useState<any[]>([]);
  const [editing, setEditing] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const query = target ? `?target_id=${encodeURIComponent(target)}` : '';
  const load = () => api('/scheduled' + query).then(x => setList(x.items));
  useEffect(() => { load().catch(e => setError(e.message)); }, [target]);
  return <div className="two-column"><section className="panel form-panel"><span className="section-tag">PLAN AHEAD</span><h2>{editing ? 'Update your plan.' : 'Make room for what’s next.'}</h2><p className="muted">Set up a recurring payment. One less thing to remember.</p><ErrorNotice error={error} />{success && <Success>Scheduled payment saved.</Success>}<form key={(editing?.scheduled_id ?? editing?.id) ?? 'new'} onSubmit={async e => { const body = formValues(e); setBusy(true); setError(''); setSuccess(false); try { await api(editing ? `/scheduled/${(editing.scheduled_id ?? editing.id)}` : '/scheduled', editing ? 'PATCH' : 'POST', { ...body, next_due: new Date(body.next_due).toISOString(), target_id: target ?? null, ...(editing ? { version: editing.version, status: 'active' } : {}) }); setEditing(null); setSuccess(true); await load(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }}><Field label="Recipient IBAN"><input name="to_iban" defaultValue={editing?.to_iban ?? ''} required maxLength={64} /></Field><div className="form-grid"><Field label="Amount in EUR"><input name="amount" defaultValue={editing ? (editing.amount_minor / 100).toFixed(2) : ''} inputMode="decimal" placeholder="0.00" required /></Field><Field label="Frequency"><select name="frequency" defaultValue={editing?.frequency ?? 'monthly'}><option value="monthly">Monthly</option><option value="weekly">Weekly</option></select></Field></div><Field label="Next payment"><input name="next_due" type="datetime-local" defaultValue={editing?.next_due ? new Date(new Date(editing.next_due).getTime() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16) : ''} required /></Field><Submit busy={busy}>{editing ? 'Save changes' : 'Create scheduled payment'} <Plus size={16} /></Submit>{editing && <button className="text-button" type="button" onClick={() => setEditing(null)}>Cancel editing</button>}</form></section><section className="panel"><div className="panel-heading"><h3>Your scheduled payments</h3><span className="count">{list.length}</span></div>{list.length ? list.map(item => <article className="scheduled-item" key={item.scheduled_id ?? item.id}><strong>{money(item.amount_minor)} <span className="pill">{item.frequency}</span></strong><p className="iban small">{displayIban(item.to_iban)}</p><small className="muted">Next: {new Date(item.next_due).toLocaleString()} · {item.status}</small><button className="text-button" onClick={() => { setEditing(item); setSuccess(false); }}>Edit payment <ArrowRight size={14} /></button></article>) : <div className="empty"><CheckCheck size={32} /><h4>A clear calendar.</h4><p>Your scheduled payments will appear here.</p></div>}</section></div>;
}

/** Edit only the client's permitted address and phone fields. */
export function ProfileForm({ view, target, onRefresh }: { view: AccountView; target?: string; onRefresh: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  return <section className="panel form-panel narrow"><span className="section-tag">YOUR DETAILS</span><h2>A space that’s yours.</h2><p className="muted">Keep your contact details up to date.</p><ErrorNotice error={error} />{saved && <Success>Your profile is up to date.</Success>}<form key={view.profile.version} onSubmit={async e => { const body = formValues(e); setBusy(true); setError(''); setSaved(false); try { await api('/profile', 'PATCH', { ...body, target_id: target ?? null, version: view.profile.version }); setSaved(true); onRefresh(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }}><Field label="Full name"><input value={view.profile.display_name} disabled /></Field><Field label="Address"><input name="address" defaultValue={view.profile.address} required maxLength={500} autoComplete="street-address" /></Field><Field label="Phone"><input name="phone" defaultValue={view.profile.phone} required maxLength={64} autoComplete="tel" /></Field><Submit busy={busy}>Save changes <Check size={17} /></Submit></form></section>;
}

/** Store and read exact plain-text documents through the master bank. */
export function Documents({ target }: { target?: string }) {
  const [list, setList] = useState<any[]>([]);
  const [opened, setOpened] = useState<any>(null);
  const [content, setContent] = useState('');
  const [label, setLabel] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const query = target ? `?target_id=${encodeURIComponent(target)}` : '';
  const load = () => api('/documents' + query).then(x => setList(x.items));
  useEffect(() => { load().catch(e => setError(e.message)); }, [target]);
  return <div className="two-column"><section className="panel form-panel"><span className="section-tag"><FileText size={17} /> YOUR DOCUMENTS</span><h2>Keep it all together.</h2><p className="muted">Upload an invoice or text document. Ask Raksha to help pay an invoice when you’re ready.</p><ErrorNotice error={error} />{success && <Success>Your document was uploaded.</Success>}<form onSubmit={async e => { e.preventDefault(); setBusy(true); setError(''); setSuccess(false); try { await api('/documents', 'POST', { label, content, target_id: target ?? null }); setSuccess(true); setContent(''); setLabel(''); await load(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }}><label className="upload-zone"><Upload size={23} /><strong>Choose a PDF or text file</strong><span>PDF (1–3 pages) or TXT · 2 MiB max. Check extracted text against the original before saving.</span><input type="file" accept=".txt,text/plain,.pdf,application/pdf" disabled={busy} onChange={async e => {
        const file = e.target.files?.[0];
        e.target.value = '';
        if (!file) return;
        setBusy(true); setSuccess(false); setError(''); setContent(''); setLabel('');
        try {
          const text = await readInvoice(file, target);
          setLabel(file.name.slice(0, 200)); setContent(text);
        } catch (error) { setError((error as Error).message); }
        finally { setBusy(false); }
      }} /></label><Field label="Document name"><input value={label} onChange={e => setLabel(e.target.value)} required maxLength={200} placeholder="e.g. Garage invoice" /></Field><Field label="Document text"><textarea value={content} onChange={e => setContent(e.target.value)} rows={7} required placeholder="Or paste the exact document text here…" /></Field><Submit busy={busy}>Upload document <ArrowDownToLine size={17} /></Submit></form></section><section className="panel"><div className="panel-heading"><h3>Your library</h3><span className="count">{list.length}</span></div>{list.length ? list.map(item => <button className="document-item" key={item.document_id} onClick={async () => { try { setOpened(await api(`/documents/${item.document_id}` + query)); } catch (e) { setError((e as Error).message); } }}><span className="file-icon"><FileText size={21} /></span><span><strong>{item.label}</strong><small>Text document</small></span><ArrowRight size={17} /></button>) : <div className="empty"><FileText size={34} /><h4>A place for the details.</h4><p>Your uploaded documents will appear here.</p></div>}{opened && <section className="document-preview"><div className="panel-heading"><h4>{opened.label}</h4><button className="text-button" onClick={() => setOpened(null)}>Close</button></div><pre>{opened.content}</pre></section>}</section></div>;
}
