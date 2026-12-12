import type { SessionInfo } from '../../contracts/api';

let csrf = '';
const pendingWrites = new Map<string, string>();

/** Load the cookie session and refresh its CSRF value. */
export async function session(): Promise<SessionInfo> {
  const result = await api<SessionInfo>('/session');
  csrf = result.csrf_token;
  return result;
}

/** Call only the same-origin application API, with per-action retry keys. */
export async function api<T = any>(path: string, method = 'GET', body?: unknown, retryKey?: string): Promise<T> {
  const signature = method + ':' + path + ':' + JSON.stringify(body);
  if (method !== 'GET' && !pendingWrites.has(signature)) pendingWrites.set(signature, crypto.randomUUID());
  const response = await fetch('/api' + path, {
    method,
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      ...(method !== 'GET' ? { 'X-CSRF-Token': csrf, 'Idempotency-Key': retryKey ?? pendingWrites.get(signature)! } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (response.ok || response.status < 500) pendingWrites.delete(signature);
  if (!response.ok) throw new Error(data.error?.message ?? 'We could not complete that request. Please try again.');
  if (data.csrf_token) csrf = data.csrf_token;
  return data as T;
}

/** Format integer cents for display; payment inputs remain decimal strings. */
export const money = (minor: number) => new Intl.NumberFormat('en-IE', { style: 'currency', currency: 'EUR' }).format(minor / 100);

/** Display an IBAN in readable groups without changing the stored value. */
export const displayIban = (iban: string) => iban.replace(/\s/g, '').replace(/(.{4})/g, '$1 ').trim();
