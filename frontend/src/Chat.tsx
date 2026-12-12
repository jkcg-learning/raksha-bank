import { useEffect, useRef, useState } from 'react';
import { ArrowUp, ArrowUpRight, Check, LoaderCircle, ShieldAlert, Sparkles, X } from 'lucide-react';
import type { ChatResponse, User } from '../../contracts/api';
import { api, money } from './api';

type Message = {
  role: 'user' | 'assistant' | 'error';
  text: string;
  reply?: ChatResponse;
};

type ChatProps = {
  user: User | null;
  target?: string;
  demo: boolean;
  available: boolean;
  open: boolean;
  onOpen: (open: boolean) => void;
  onRefresh: () => void;
};

function Reply({ reply, text }: { reply?: ChatResponse; text: string }) {
  const review = reply?.confirmation;
  return <>
    {reply?.warning && <strong className="chat-signal"><ShieldAlert size={16} /> Safety check</strong>}
    {reply?.source && <span className="chat-source">{reply.source === 'invoice' ? 'Latest uploaded document' : 'Your transfer request'}</span>}
    {review ? <>
      {review.instructions}
      <dl className="chat-review">
        {review.document && <><dt>Invoice</dt><dd><bdi>{review.document.label}</bdi> {review.document.created_at.slice(0, 10)}</dd></>}
        <dt>From</dt><dd><bdi>{review.client.display_name}</bdi></dd>
        <dt>To IBAN</dt><dd dir="ltr">{review.to_iban}</dd>
        <dt>Amount</dt><dd dir="ltr">{money(review.amount_minor)}</dd>
      </dl>
    </> : text}
  </>;
}

/** Show only the current workspace's chat and bind each decision to its displayed review. */
export default function Chat({ user, target, demo, available, open, onOpen, onRefresh }: ChatProps) {
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<ChatResponse['confirmation']>();
  const [messages, setMessages] = useState<Message[]>([]);
  const end = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const canBank = user?.role === 'client' || (user?.role === 'advisor' && target);
  const prompts = canBank
    ? ['What is my balance?', 'Check my latest invoice', 'Pay the invoice I just uploaded']
    : ['How do I open an account?', 'What are the transfer limits?', 'My supplier changed their bank details. Is this a scam?'];

  useEffect(() => {
    if (!open || !end.current) return;
    const latest = end.current.previousElementSibling;
    if (!busy && (pending || messages.at(-1)?.reply?.warning)) {
      latest?.scrollIntoView({ block: 'start' });
    } else {
      end.current.scrollIntoView({ block: 'nearest' });
    }
  }, [open, messages, busy, pending]);
  useEffect(() => {
    if (open) field.current?.focus();
  }, [open]);
  useEffect(() => {
    if (!pending) return;
    const timeout = window.setTimeout(() => {
      setPending(undefined);
      setMessages(old => [...old, { role: 'assistant', text: 'This review expired. Ask for a new one to continue.' }]);
    }, Math.max(0, pending.expires_at * 1000 - Date.now()));
    return () => window.clearTimeout(timeout);
  }, [pending]);

  async function send(text: string) {
    if (!text.trim() || busy) return;
    setMessage('');
    setBusy(true);
    setPending(undefined);
    setMessages(old => [...old, { role: 'user', text }]);
    try {
      const result = await api<ChatResponse>('/chat', 'POST', {
        message: text, target_id: target ?? null, confirmation_id: pending?.confirmation_id,
      });
      setMessages(old => [...old, { role: 'assistant', text: result.message, reply: result }]);
      setPending(result.retain_review ? pending : result.confirmation);
      if (result.refresh) onRefresh();
    } catch (e) {
      setMessages(old => [...old, { role: 'error', text: (e as Error).message }]);
    } finally {
      setBusy(false);
    }
  }

  return <>
    {open && <aside className="chat-panel" aria-label="Raksha banking assistant"
      onKeyDown={event => { if (event.key === 'Escape') onOpen(false); }}>
      <header>
        <span className="assistant-avatar"><Sparkles size={20} /></span>
        <div><strong>Ask Raksha</strong><small>{demo ? 'Local demo · Simulated funds' : 'Your banking assistant'}</small></div>
        <button className="icon-button" onClick={() => onOpen(false)} aria-label="Close chatbot"><X size={20} /></button>
      </header>
      <div className="chat-messages" role="log" aria-live="polite">
        <div className="chat-bubble assistant">
          {!available ? 'AI chat is unavailable. You can still check session security or use the banking pages.'
            : canBank ? 'I can check an invoice without preparing a payment, show your balance or help you pay a supplier.'
            : 'Ask about our services or describe a suspicious request. Leave out personal information and login codes.'}
        </div>
        {!messages.length && <div className="chat-prompts">
          {available && prompts.map(text => <button key={text} onClick={() => send(text)}>{text} <ArrowUpRight size={16} /></button>)}
          {user?.role === 'admin' && <button onClick={() => send('Review security activity')}>Review security activity <ArrowUpRight size={16} /></button>}
          <button onClick={() => send('Check my session security')}>Check my session security <ArrowUpRight size={16} /></button>
        </div>}
        {messages.map((item, index) => <div key={index}
          className={['chat-bubble', item.role, item.reply?.warning ? 'warning' : ''].join(' ')}>
          <Reply reply={item.reply} text={item.text} />
          {pending && !busy && item.reply?.confirmation?.confirmation_id === pending.confirmation_id &&
            <div className="chat-confirm">
              <button className="button secondary" onClick={() => send('Cancel')}>Cancel</button>
              <button className="button primary" onClick={() => send('Confirm')}><Check size={16} /> Confirm</button>
            </div>}
        </div>)}
        {busy && <div className="chat-bubble assistant thinking"><LoaderCircle className="spin" size={16} /> Checking…</div>}
        <div ref={end} />
      </div>
      <form className="chat-compose" onSubmit={e => { e.preventDefault(); send(message); }}>
        <input ref={field} aria-label="Message Raksha" value={message} onChange={e => setMessage(e.target.value)}
          placeholder={pending ? 'Confirm or cancel this payment' : 'Ask a banking question…'} maxLength={4000}
          autoComplete="off" disabled={busy || !available} />
        <button aria-label="Send message" disabled={busy || !message.trim() || !available}><ArrowUp size={17} /></button>
      </form>
      <p className="chat-footer">{pending ? 'Check the IBAN separately. A new request closes this review.' : 'Never share a password or verification code.'}</p>
    </aside>}
    <button className={open ? 'chat-toggle chat-toggle-open' : 'chat-toggle'} onClick={() => onOpen(!open)}
      aria-label={open ? 'Close chatbot' : 'Open chatbot'} aria-expanded={open}>
      {open ? <X size={22} /> : <><Sparkles size={18} /><span>Ask Raksha</span></>}
    </button>
  </>;
}
