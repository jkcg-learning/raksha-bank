import type { SessionInfo, TransferReceipt } from '../../contracts/api';

let csrf = '';
const pendingWrites = new Map<string, string>();

/** Keep retry keys across ambiguous responses without retaining request bodies. */
async function writeSignature(method: string, path: string, payload?: string) {
  const bytes = new TextEncoder().encode(JSON.stringify([csrf, method, path, payload]));
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest)).join('.');
}

/** An interrupted write may have reached the bank. Never signal that it is safe to repeat. */
export class UnverifiedWrite extends Error {
  constructor(prefix = '') {
    super(prefix + 'We could not verify the result. Check the latest records before submitting again.');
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
  const payload = JSON.stringify(body);
  const signature = method !== 'GET' && !retryKey ? await writeSignature(method, path, payload) : undefined;
  if (signature && !pendingWrites.has(signature)) pendingWrites.set(signature, crypto.randomUUID());
  const key = signature ? pendingWrites.get(signature) : retryKey;
  let response: Response;
  let data;
  try {
    response = await fetch('/api' + path, {
      method,
      credentials: 'same-origin',
      redirect: 'error',
      headers: {
        'Content-Type': 'application/json',
        ...(method !== 'GET' && key ? { 'X-CSRF-Token': csrf, 'Idempotency-Key': key } : {}),
      },
      body: payload,
    });
    data = await response.json();
    if (!data || typeof data !== 'object' || Array.isArray(data) || !Object.keys(data).length) {
      throw new Error('Empty response');
    }
  } catch {
    if (method !== 'GET') throw new UnverifiedWrite('Network interrupted or invalid response. ');
    throw new Error('The bank could not load this information. Please refresh.');
  }
  if (data.error?.code === 'outcome_unknown' || response.status === 202) throw new UnverifiedWrite();
  if (signature && response.status < 500) pendingWrites.delete(signature);
  if (!response.ok || data.error) {
    if (method !== 'GET' && response.status >= 500 && !data.error?.code) throw new UnverifiedWrite();
    throw new Error(typeof data.error?.message === 'string' ? data.error.message : 'The bank could not complete that request.');
  }
  if (data.csrf_token && csrf !== data.csrf_token) {
    pendingWrites.clear();
    csrf = data.csrf_token;
  }
  return data as T;
}

/** Match the server receipt to the review visible in the current workspace. */
export async function confirmTransfer(id: string, target?: string): Promise<void> {
  const context = target ? `?target_id=${encodeURIComponent(target)}` : '';
  const receipt = await api<TransferReceipt>(`/transfers/${id}/confirm${context}`, 'POST');
  if (receipt.confirmation_id !== id || receipt.booked === false) throw new UnverifiedWrite();
}

/** Format integer cents for display; payment inputs remain decimal strings. */
export const money = (minor: number) => new Intl.NumberFormat('en-IE', { style: 'currency', currency: 'EUR' }).format(minor / 100);

/** Display an IBAN in readable groups without changing the stored value. */
export const displayIban = (iban: string) => iban.replace(/\s/g, '').replace(/(.{4})/g, '$1 ').trim();
