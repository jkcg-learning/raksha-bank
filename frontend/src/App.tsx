import { useEffect, useState } from 'react';
import { ArrowDownLeft, ArrowRight, ArrowUpRight, CalendarDays, Check, ChevronDown, Copy, CreditCard, FileText, HeartHandshake, LayoutDashboard, Leaf, LoaderCircle, LogOut, Menu, RefreshCw, Send, ShieldCheck, Sparkles, UserRound, Users, X } from 'lucide-react';
import type { AccountView, SessionInfo } from '../../contracts/api';
import { api, displayIban, money, session } from './api';
import Admin from './Admin';
import Auth from './Auth';
import Chat from './Chat';
import { Documents, ProfileForm, Scheduled, TransferForm } from './Operations';
import { Brand, ErrorNotice } from './ui';

const navigation = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'transactions', label: 'Transactions', icon: ArrowDownLeft },
  { id: 'transfer', label: 'Transfer', icon: Send },
  { id: 'scheduled', label: 'Scheduled payments', icon: CalendarDays },
  { id: 'documents', label: 'Documents', icon: FileText },
  { id: 'profile', label: 'Profile', icon: UserRound },
];

/** Render the public landing page with one-click access to login, signup, and chat. */
function Landing({ onAuth, onChat }: { onAuth: (signup: boolean) => void; onChat: () => void }) {
  return <div className="landing"><header className="landing-header"><Brand /><nav aria-label="Main navigation"><a href="#features">The Raksha way</a><a href="#why-raksha">Made for you</a></nav><div><button className="text-button" onClick={() => onAuth(false)}>Log in <ArrowUpRight size={16} /></button><button className="button primary small-button" onClick={() => onAuth(true)}>Sign up</button></div></header><main>
    <section className="hero"><div className="hero-copy"><span className="eyebrow"><span className="tiny-dot" /> A DIFFERENT KIND OF EVERYDAY BANKING</span><h1>A little more<br /><em>peace of mind.</em></h1><p>Check an invoice, spot signs of a scam or pay a supplier.<br className="desktop-break" /> Ask Raksha before you send money.</p><div className="hero-actions"><button className="button primary" onClick={onChat}><Sparkles size={18} /> Ask Raksha</button><button className="text-button" onClick={() => onAuth(true)}>Open your account <ArrowRight size={16} /></button></div><div className="hero-note"><ShieldCheck size={17} /><span>Your next chapter starts with feeling secure.</span></div></div><div className="hero-art" aria-hidden="true"><div className="art-orbit orbit-one" /><div className="art-orbit orbit-two" /><div className="art-orbit orbit-three" /><div className="floating-note"><span className="round-icon"><Check size={20} /></span><span>A little less worry.<strong>A lot more possibility.</strong></span></div><div className="bank-card"><div><span className="card-mark">R</span><span>raksha bank</span><Sparkles size={20} /></div><div className="card-chip"><span /><span /><span /></div><p>YOUR SPACE TO GROW.</p><footer><span>Thoughtful banking.</span><span className="card-circles"><i /><i /></span></footer></div><div className="art-caption"><span className="tiny-dot" /> DESIGNED AROUND YOU</div><div className="floating-leaf"><Leaf size={29} /></div></div></section>
    <section className="feature-strip" id="features"><div><span className="feature-number">01</span><span className="round-icon"><CreditCard size={24} /></span><h3>Everyday, effortless.</h3><p>Your balance, payments, and account details. Together in one clear space.</p></div><div><span className="feature-number">02</span><span className="round-icon"><Sparkles size={24} /></span><h3>A helping hand.</h3><p>Ask Raksha a question, check your balance, or get help paying an invoice.</p></div><div><span className="feature-number">03</span><span className="round-icon"><ShieldCheck size={24} /></span><h3>Always your decision.</h3><p>Review the recipient and amount. A transfer only goes ahead when you confirm.</p></div></section>
    <section className="landing-bottom" id="why-raksha"><span className="eyebrow">A BANK THAT FEELS A LITTLE MORE HUMAN</span><h2>Less friction.<br /><em>More living.</em></h2><button className="button primary" onClick={() => onAuth(true)}>Let’s get started <ArrowUpRight size={18} /></button></section>
  </main><footer className="landing-footer"><Brand /><span>Paris AI Hackathon · Virtual banking experience</span><span>© 2026 Raksha Bank team</span></footer></div>;
}

/** Display real transaction records without inventing account activity. */
function Transactions({ rows, accountId, loading, compact = false }: { rows: any[]; accountId: string; loading: boolean; compact?: boolean }) {
  const shown = compact ? rows.slice(0, 5) : rows;
  if (loading) return <div className="empty"><LoaderCircle className="spin" size={26} /><p>Loading your activity…</p></div>;
  if (!shown.length) return <div className="empty"><span className="round-icon"><ArrowDownLeft size={25} /></span><h4>A fresh page.</h4><p>When money moves, you’ll see it here.</p></div>;
  return <div className="transaction-list">{shown.map((row, i) => { const outgoing = row.from_account_id === accountId; return <div className="transaction-row" key={row.transaction_id ?? row.id ?? i}><span className={`transaction-icon ${outgoing ? '' : 'incoming'}`}>{outgoing ? <ArrowUpRight size={20} /> : <ArrowDownLeft size={20} />}</span><div><strong>{row.label || (outgoing ? 'Bank transfer' : 'Incoming transfer')}</strong><small>{row.created_at ? new Date(row.created_at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' }) : 'Recorded transaction'}</small></div><span className="transaction-amount">{outgoing ? '−' : '+'}{money(row.amount_minor)}</span></div>; })}</div>;
}

/** Coordinate public, client, advisor, and admin experiences around the cookie session. */
export default function App() {
  const [chatOpen, setChatOpen] = useState(false);
  const [info, setInfo] = useState<SessionInfo | null>(null);
  const [auth, setAuth] = useState<'login' | 'signup' | null>(null);
  const [tab, setTab] = useState('overview');
  const [mobile, setMobile] = useState(false);
  const [clients, setClients] = useState<any[]>([]);
  const [target, setTarget] = useState<string>();
  const [view, setView] = useState<AccountView | null>(null);
  const [transactions, setTransactions] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const [copied, setCopied] = useState(false);
  const [switching, setSwitching] = useState(false);
  async function switchClient(next?: string) {
    if (switching) return;
    setSwitching(true);
    try {
      await api('/advisor/reset', 'POST');
      setView(null);
      setTransactions([]);
      setTarget(next);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSwitching(false);
    }
  }
  const refresh = () => setRevision(x => x + 1);
  const loadSession = () => session().then(setInfo).catch(e => setError(e.message));
  useEffect(() => { loadSession(); }, []);
  const user = info?.user ?? null;
  const chatProps = { open: chatOpen, onOpen: setChatOpen, demo: info?.demo ?? false, modelConfigured: info?.model_configured ?? false };
  const demoNotice = info?.demo && <div className="demo-notice">Local demo · Simulated funds · Use fictional data only</div>;
  useEffect(() => {
    setChatOpen(false); setView(null); setTarget(undefined); setClients([]); setTab('overview');
    if (user?.role === 'advisor') api('/clients').then(x => setClients(x.items)).catch(e => setError(e.message));
  }, [user?.id]);
  useEffect(() => {
    if (!user || user.role === 'admin' || (user.role === 'advisor' && !target)) return;
    let active = true;
    setLoading(true); setError('');
    const query = target ? `?target_id=${encodeURIComponent(target)}` : '';
    Promise.all([api<AccountView>('/account' + query), api('/transactions' + query)]).then(([account, data]) => { if (active) { setView(account); setTransactions(data.items); } }).catch(e => { if (active) { setView(null); setError(e.message); } }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [user?.id, target, revision]);
  const go = (id: string) => { setTab(id); setMobile(false); };
  if (!info) return <main className="initial-loading"><Brand />{error ? <><ErrorNotice error={error} /><button className="button primary" onClick={loadSession}>Try again</button></> : <><LoaderCircle className="spin" /><p>Making a little space for you…</p></>}</main>;
  if (!user) return <>{demoNotice}{auth ? <Auth key={auth} signup={auth === 'signup'} onBack={() => setAuth(null)} onSwitch={() => setAuth(auth === 'signup' ? 'login' : 'signup')} onDone={() => { setAuth(null); loadSession(); }} /> : <Landing onChat={() => setChatOpen(true)} onAuth={signup => setAuth(signup ? 'signup' : 'login')} />}<Chat {...chatProps} key="guest" user={null} onRefresh={refresh} /></>;
  const title = user.role === 'admin' ? 'A clear view of your bank.' : tab === 'overview' ? `Welcome back, ${user.display_name.split(' ')[0]}.` : navigation.find(x => x.id === tab)?.label ?? 'Your account';
  return <div className="app-shell"><a className="skip-link" href="#content">Skip to content</a><aside className={`sidebar ${mobile ? 'visible' : ''}`}><div className="sidebar-top"><Brand /><button className="icon-button mobile-only" onClick={() => setMobile(false)} aria-label="Close navigation"><X size={20} /></button></div><span className="sidebar-label">YOUR EVERYDAY BANK</span><nav aria-label="Account navigation">{(user.role === 'admin' ? [{ id: 'overview', label: 'Users', icon: Users }] : navigation).map(item => <button key={item.id} className={tab === item.id ? 'nav-item active' : 'nav-item'} onClick={() => go(item.id)}><item.icon size={19} /><span>{item.label}</span>{tab === item.id && <span className="nav-dot" />}</button>)}</nav><div className="sidebar-spacer" /><div className="sidebar-note"><span className="round-icon"><HeartHandshake size={23} /></span><strong>A little guidance?</strong><p>Raksha is just a message away.</p><span className="sidebar-note-arrow"><Sparkles size={14} /> Use Ask Raksha below</span></div><div className="sidebar-user"><span className="avatar">{user.display_name.split(' ').map(x => x[0]).slice(0, 2).join('')}</span><div><strong>{user.display_name}</strong><small className="capitalize">{user.role === 'client' ? 'Personal banking' : user.role}</small></div><button className="icon-button" aria-label="Log out" title="Log out" onClick={async () => { try { await api('/logout', 'POST'); setView(null); setTarget(undefined); await loadSession(); } catch (e) { setError((e as Error).message); } }}><LogOut size={18} /></button></div></aside>{mobile && <button className="sidebar-shade" aria-label="Close navigation" onClick={() => setMobile(false)} />}
    <div className="workspace">{demoNotice}<header className="workspace-top"><button className="icon-button mobile-only" aria-label="Open navigation" onClick={() => setMobile(true)}><Menu size={23} /></button><span>YOUR PERSONAL SPACE <span className="top-separator">/</span> <strong>{user.role === 'admin' ? 'Administration' : 'Everyday banking'}</strong></span><div><span className="connected"><i /> Connected</span><span className="today">{new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })}</span><span className="top-avatar"><ShieldCheck size={20} /></span></div></header>
    <main id="content" className="workspace-content"><div className="page-heading"><div><span className="eyebrow">{user.role === 'admin' ? 'BANK MANAGEMENT' : 'MAKE YOURSELF AT HOME'}</span><h1>{title}</h1><p>{user.role === 'admin' ? 'The people and permissions behind your bank.' : 'A little clarity for whatever comes next.'}</p></div><button className="button secondary small-button" onClick={refresh} disabled={loading}><RefreshCw size={15} className={loading ? 'spin' : ''} />Refresh</button></div><ErrorNotice error={error} />
    {user.role === 'admin' ? <Admin key={revision} /> : <>
      {user.role === 'advisor' && <section className="advisor-selector"><span className="round-icon"><Users size={22} /></span><div><strong>Advisor workspace</strong><small>{view ? `Acting for ${view.client.display_name}` : 'Choose a client to view and manage their account.'}</small></div><label className="client-select"><span className="sr-only">Choose a client</span><select value={target ?? ''} disabled={switching} onChange={e => switchClient(e.target.value || undefined)}><option value="">Choose a client</option>{clients.map(c => <option key={c.id} value={c.id}>{c.display_name} · {c.username}</option>)}</select><ChevronDown size={16} /></label></section>}
      {user.role === 'advisor' && !target ? <div className="client-grid">{clients.map(c => <button key={c.id} className="panel client-card" disabled={switching} onClick={() => switchClient(c.id)}><span className="avatar">{c.display_name.split(' ').map((x: string) => x[0]).slice(0, 2).join('')}</span><strong>{c.display_name}</strong><small>{c.username}</small><span className="text-button">Choose client <ArrowRight size={15} /></span></button>)}</div> : loading && !view ? <div className="empty"><LoaderCircle className="spin" size={28} /><p>Loading your account…</p></div> : view && <>
        {tab === 'overview' && <><div className="overview-grid"><section className="balance-card"><div className="balance-top"><span><span className="tiny-dot" /> EVERYDAY ACCOUNT</span><span className="balance-plan">{view.profile.category}</span></div><span className="balance-label">Available balance</span><h2>{money(view.account.balance_minor)}</h2><div className="balance-iban"><span>{displayIban(view.account.iban)}</span><button className="icon-button" aria-label="Copy IBAN" onClick={async () => { try { await navigator.clipboard.writeText(view.account.iban); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch { setError('Copy was unavailable. Select the displayed IBAN to copy it.'); } }}>{copied ? <Check size={16} /> : <Copy size={16} />}</button></div><footer><span><ShieldCheck size={15} />{view.profile.display_name}</span><span>EUR</span></footer><div className="balance-art" aria-hidden="true"><i /><i /><i /></div></section><section className="panel quick-actions"><span className="eyebrow">LET’S MAKE IT SIMPLE</span><h3>Your next move.</h3><button onClick={() => go('transfer')}><span className="round-icon"><Send size={20} /></span><span><strong>Send money</strong><small>A few details. One final check.</small></span><ArrowUpRight size={19} /></button><button onClick={() => go('scheduled')}><span className="round-icon"><CalendarDays size={20} /></span><span><strong>Plan a payment</strong><small>Make a little room for later.</small></span><ArrowUpRight size={19} /></button><button onClick={() => go('documents')}><span className="round-icon"><FileText size={20} /></span><span><strong>Upload an invoice</strong><small>Keep the details in one place.</small></span><ArrowUpRight size={19} /></button></section></div><div className="overview-bottom"><section className="panel activity"><div className="panel-heading"><h3>Recent activity</h3><button className="text-button" onClick={() => go('transactions')}>View all <ArrowRight size={15} /></button></div><Transactions rows={transactions} accountId={view.account.account_id} loading={loading} compact /></section><section className="assistant-card"><span className="assistant-spark"><Sparkles size={28} /></span><span className="eyebrow">PAYMENT SAFETY</span><h3>Ask Raksha</h3><p>Check your latest invoice or talk through a suspicious request before you pay.</p><button className="button primary small-button" onClick={() => setChatOpen(true)}>Start a chat <ArrowUpRight size={16} /></button></section></div></>}
        {tab === 'transactions' && <section className="panel"><div className="panel-heading"><h3>Account activity</h3><span className="pill">EUR account</span></div><Transactions rows={transactions} accountId={view.account.account_id} loading={loading} /></section>}
        {tab === 'transfer' && <TransferForm key={target ?? user.id} target={target} onRefresh={refresh} />}
        {tab === 'scheduled' && <Scheduled key={target ?? user.id} target={target} />}
        {tab === 'documents' && <Documents key={target ?? user.id} target={target} />}
        {tab === 'profile' && <ProfileForm key={target ?? user.id} view={view} target={target} onRefresh={refresh} />}
      </>}
    </>}
    <footer className="workspace-footer"><span><ShieldCheck size={14} /> A little more peace of mind.</span><span>Raksha Bank · Virtual banking</span></footer></main></div>{!switching && <Chat {...chatProps} key={JSON.stringify([user.id, target])} user={user} target={target} onRefresh={refresh} />}
  </div>;
}
