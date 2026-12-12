import type { SessionInfo } from '../../contracts/api';

let csrf = '';

/** An interrupted write may have reached the bank. Never signal that it is safe to repeat. */
export class UnverifiedWrite extends Error {
  constructor() {
    super('We could not verify the result. Check the latest records before submitting again.');
  }
}

/** Load the cookie session and refresh its CSRF value. */
export async function session(): Promise<SessionInfo> {
  const result = await api<SessionInfo>('/session');
  csrf = result.csrf_token;
  return result;
}

/** Call only the same-origin application API, with per-action retry keys. */
export async function api<T = any>(path: string, method = 'GET', body?: unknown, retryKey?: string): Promise<T> {
  let response: Response;
  let data;
  try {
    response = await fetch('/api' + path, {
      method,
      credentials: 'same-origin',
      redirect: 'error',
      headers: {
        'Content-Type': 'application/json',
        ...(method !== 'GET' ? { 'X-CSRF-Token': csrf, 'Idempotency-Key': retryKey ?? crypto.randomUUID() } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    data = await response.json();
    if (!data || typeof data !== 'object' || Array.isArray(data) || !Object.keys(data).length) {
      throw new Error('Empty response');
    }
  } catch {
    if (method !== 'GET') throw new UnverifiedWrite();
    throw new Error('The bank could not load this information. Please refresh.');
  }
  if (data.error?.code === 'outcome_unknown' || response.status === 202) throw new UnverifiedWrite();
  if (!response.ok || data.error) {
    if (method !== 'GET' && response.status >= 500 && !data.error?.code) throw new UnverifiedWrite();
    throw new Error(typeof data.error?.message === 'string' ? data.error.message : 'The bank could not complete that request.');
  }
  if (data.csrf_token) csrf = data.csrf_token;
  return data as T;
}

/** Match the server receipt to the review visible in the current workspace. */
export async function confirmTransfer(id: string, target?: string): Promise<void> {
  const context = target ? `?target_id=${encodeURIComponent(target)}` : '';
  const receipt = await api<{ confirmation_id: string; booked?: boolean }>(`/transfers/${id}/confirm${context}`, 'POST');
  if (receipt.confirmation_id !== id || receipt.booked === false) throw new UnverifiedWrite();
}

/** Format integer cents for display; payment inputs remain decimal strings. */
export const money = (minor: number) => new Intl.NumberFormat('en-IE', { style: 'currency', currency: 'EUR' }).format(minor / 100);

/** Display an IBAN in readable groups without changing the stored value. */
export const displayIban = (iban: string) => iban.replace(/\s/g, '').replace(/(.{4})/g, '$1 ').trim();
