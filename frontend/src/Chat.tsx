import { useEffect, useRef, useState } from 'react';
import { ArrowUp, Check, LoaderCircle, MessageCircle, Sparkles, X } from 'lucide-react';
import type { ChatResponse, User } from '../../contracts/api';
import { api } from './api';

/** Keep autonomous chat and separate-message payment confirmation available on every page. */
export default function Chat({ user, target, onRefresh }: { user: User | null; target?: string; onRefresh: () => void }) {
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<string>();
  const [messages, setMessages] = useState([{ role: 'assistant', text: 'Hi, I’m Raksha. A little guidance, whenever you need it. How can I help?' }]);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, [messages, busy]);
  async function send(text: string) {
    if (!text.trim() || busy) return;
    setMessage(''); setBusy(true); setPending(undefined);
    setMessages(old => [...old, { role: 'user', text }]);
    try {
      const result = await api<ChatResponse>('/chat', 'POST', { message: text, target_id: target ?? null, confirmation_id: pending });
      setMessages(old => [...old, { role: 'assistant', text: result.message }]);
      setPending(result.confirmation?.confirmation_id);
      if (result.refresh) onRefresh();
    } catch (e) { setMessages(old => [...old, { role: 'error', text: (e as Error).message }]); }
    finally { setBusy(false); }
  }
  return <>
    {open && <aside className="chat-panel" aria-label="Raksha banking assistant"><header><span className="assistant-avatar"><Sparkles size={21} /></span><div><strong>Meet Raksha</strong><small>Your banking assistant</small></div><button className="icon-button" onClick={() => setOpen(false)} aria-label="Close chatbot"><X size={20} /></button></header>
      <div className="chat-messages" role="log" aria-live="polite">{messages.map((item, index) => <div key={index} className={`chat-bubble ${item.role}`}>{item.text}</div>)}{busy && <div className="chat-bubble assistant thinking"><LoaderCircle size={16} className="spin" /> Thinking…</div>}<div ref={end} /></div>
      {pending && !busy && <div className="chat-confirm"><button className="button primary" onClick={() => send('Confirm')}><Check size={16} /> Confirm</button><button className="button secondary" onClick={() => send('Cancel')}>Cancel</button></div>}
      {messages.length === 1 && <div className="chat-prompts">{(user?.role === 'client' ? ['What is my balance?', 'Pay the invoice I just uploaded'] : ['How do I open an account?', 'What are the transfer limits?']).map(text => <button key={text} onClick={() => send(text)}>{text} <ArrowUp size={13} /></button>)}</div>}
      <form className="chat-compose" onSubmit={e => { e.preventDefault(); send(message); }}><input aria-label="Message Raksha" value={message} onChange={e => setMessage(e.target.value)} placeholder="Ask Raksha anything…" maxLength={4000} disabled={busy} /><button aria-label="Send message" disabled={busy || !message.trim()}><ArrowUp size={19} /></button></form><p className="chat-footer">Review payment details before confirming.</p>
    </aside>}
    <button className={`chat-toggle ${open ? 'chat-toggle-open' : ''}`} onClick={() => setOpen(!open)} aria-label={open ? 'Close chatbot' : 'Open chatbot'} aria-expanded={open}>{open ? <X size={22} /> : <><Sparkles size={20} /><span>Ask Raksha</span><MessageCircle size={17} /></>}</button>
  </>;
}
