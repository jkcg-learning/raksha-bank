import { useState } from 'react';
import { ArrowLeft, ArrowUpRight, Check, ShieldCheck } from 'lucide-react';
import { api } from './api';
import { Brand, ErrorNotice, Field, Submit, formValues } from './ui';

/** Provide the required username/password login and immediate-use signup. */
export default function Auth({ signup, onBack, onSwitch, onDone }: {
  signup: boolean; onBack: () => void; onSwitch: () => void; onDone: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  return <div className="auth-layout">
    <aside className="auth-story"><Brand light /><div><span className="eyebrow light">A LITTLE MORE PEACE OF MIND</span><h1>Good things<br />start with<br /><em>feeling secure.</em></h1><p>A simpler space for your money.<br />A helpful voice when you need one.</p><div className="story-pills"><span><Check size={16} /> Thoughtful by design</span><span><Check size={16} /> Always in your control</span></div></div><div className="auth-story-footer"><ShieldCheck size={18} /> Raksha Bank · Virtual banking</div></aside>
    <main className="auth-form"><button className="text-button back" onClick={onBack}><ArrowLeft size={17} /> Back to home</button><div className="auth-form-inner"><span className="eyebrow">YOUR NEXT CHAPTER</span><h2>{signup ? 'Make yourself at home.' : 'Welcome back.'}</h2><p className="muted">{signup ? 'Open your account and start with a fresh perspective.' : 'Log in to your account. We’ll take it from here.'}</p><ErrorNotice error={error} />
      <form onSubmit={async event => {
        const values = formValues(event); setBusy(true); setError('');
        let created = false;
        try {
          if (signup) { await api('/signup', 'POST', values); created = true; }
          await api('/login', 'POST', { username: values.username, password: values.password });
          onDone();
        } catch (e) { setError((created ? 'Your account was created. Please log in. ' : '') + (e as Error).message); }
        finally { setBusy(false); }
      }}>
        {signup && <Field label="Full name"><input name="display_name" autoComplete="name" required maxLength={200} placeholder="Your full name" /></Field>}
        <div className={signup ? 'form-grid' : ''}><Field label="Username"><input name="username" autoComplete="username" required maxLength={64} placeholder="Your username" /></Field><Field label="Password"><input name="password" type="password" autoComplete={signup ? 'new-password' : 'current-password'} required maxLength={128} placeholder="Your password" /></Field></div>
        {signup && <><Field label="Address"><input name="address" autoComplete="street-address" required maxLength={500} placeholder="Street, city, postal code" /></Field><Field label="Phone"><input name="phone" type="tel" autoComplete="tel" required maxLength={64} placeholder="Your phone number" /></Field><Field label="Reference IBAN"><input name="reference_iban" required maxLength={64} placeholder="FR76 …" /><small>The reference IBAN supplied for your game signup, sent to the bank exactly as typed. Your own account IBAN is assigned by the bank and shown on your Account page.</small></Field></>}
        <Submit busy={busy}>{signup ? 'Sign up' : 'Log in'} <ArrowUpRight size={17} /></Submit>
      </form><p className="auth-switch">{signup ? 'Already have an account?' : 'New to Raksha?'} <button className="text-button" onClick={onSwitch}>{signup ? 'Log in' : 'Sign up'}</button></p><div className="fine-print"><ShieldCheck size={16} /> Your banking session stays private.</div>
    </div></main>
  </div>;
}
