import { LoaderCircle, ShieldCheck, X } from 'lucide-react';
import type { FormEvent, ReactNode } from 'react';

/** Render the brand with an original geometric monogram. */
export function Brand({ light = false }: { light?: boolean }) {
  return <a className={`brand ${light ? 'brand-light' : ''}`} href="/" aria-label="Raksha Bank home"><span className="monogram">R<span /></span><span>raksha<span className="brand-bank">bank</span></span></a>;
}

/** Label a form control visibly and programmatically. */
export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}

/** Announce an action error without exposing technical response details. */
export function ErrorNotice({ error }: { error: string }) {
  return error ? <div className="notice error" role="alert">{error}</div> : null;
}

/** Show a non-blocking status message. */
export function Success({ children }: { children: ReactNode }) {
  return <div className="notice success" role="status"><ShieldCheck size={18} />{children}</div>;
}

/** Keep an async submit action clearly disabled while in progress. */
export function Submit({ busy, children }: { busy: boolean; children: ReactNode }) {
  return <button className="button primary" disabled={busy} type="submit">{busy && <LoaderCircle size={17} className="spin" />}{busy ? 'Please wait…' : children}</button>;
}

/** Render an accessible in-page payment review without a focus-trapping overlay. */
export function ReviewPanel({ children, onCancel }: { children: ReactNode; onCancel?: () => void }) {
  return <section className="review-panel" aria-label="Review payment">{onCancel && <button className="icon-button review-close" onClick={onCancel} aria-label="Cancel payment"><X size={18} /></button>}{children}</section>;
}

/** Extract form values without floating point conversion of payment amounts. */
export function formValues(event: FormEvent<HTMLFormElement>): Record<string, string> {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<string, string>;
}
