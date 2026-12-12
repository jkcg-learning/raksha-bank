import { afterEach, describe, expect, it, test, vi } from 'vitest';
import { api, confirmTransfer, session, UnverifiedWrite } from './api';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
});

describe('payment receipts', () => {
  it('sends the current session token and matches the receipt to the reviewed client and draft', async () => {
    const fetch = vi.fn()
      .mockResolvedValueOnce(Response.json({ csrf_token: 'session-value' }))
      .mockResolvedValueOnce(Response.json({ confirmation_id: 'review', booked: true }));
    vi.stubGlobal('fetch', fetch);
    await session();
    await confirmTransfer('review', 'A & B');
    expect(fetch).toHaveBeenLastCalledWith('/api/transfers/review/confirm?target_id=A%20%26%20B',
      expect.objectContaining({
        method: 'POST',
        credentials: 'same-origin',
        headers: expect.objectContaining({ 'X-CSRF-Token': 'session-value' }),
      }));
  });

  it.each([
    new Response('<html>unavailable</html>'),
    new Response(null, { status: 204 }),
    Response.json({}),
    Response.json({ confirmation_id: 'different' }),
    Response.json({ confirmation_id: 'review', booked: false }),
    Response.json({ confirmation_id: 'review' }, { status: 202 }),
    Response.json({ error: { code: 'outcome_unknown' } }, { status: 502 }),
  ])('does not report success or resend an unverified payment (%#)', async response => {
    const fetch = vi.fn().mockResolvedValue(response);
    vi.stubGlobal('fetch', fetch);
    await expect(confirmTransfer('review')).rejects.toBeInstanceOf(UnverifiedWrite);
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it('distinguishes an interrupted write from a failed read', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('disconnected')));
    await expect(confirmTransfer('review')).rejects.toBeInstanceOf(UnverifiedWrite);
    await expect(api('/account')).rejects.toThrow('Please refresh');
  });

  it('preserves a definite refusal', async () => {
    const error = { code: 'limit', message: 'Transfer limit reached.' };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ error }, { status: 422 })));
    await expect(confirmTransfer('review')).rejects.toThrow(error.message);
  });
});

test('writes carry the current CSRF token and preserve exact signup inputs', async () => {
  const fetcher = vi.fn()
    .mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: 'csrf-test', user: null, chat_available: false })))
    .mockResolvedValueOnce(new Response(JSON.stringify({ user: { id: 'new' } })));
  vi.stubGlobal('fetch', fetcher);
  const { session, api } = await import('./api');
  await session();
  const body = { reference_iban: 'FR14 2004 1010 0505 0001 3M02 606' };
  await api('/signup', 'POST', body);
  const options = fetcher.mock.calls[1][1];
  expect(options.headers['X-CSRF-Token']).toBe('csrf-test');
  expect(options.credentials).toBe('same-origin');
  expect(JSON.parse(options.body)).toEqual(body);
  expect(options.headers['Idempotency-Key']).toBeTruthy();
});

test('an uncertain network result keeps its idempotency key on retry', async () => {
  const fetcher = vi.fn()
    .mockRejectedValueOnce(new TypeError('Network interrupted'))
    .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'ok' })))
    .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'ok' })));
  vi.stubGlobal('fetch', fetcher);
  const { api } = await import('./api');
  const body = { amount: '18.40', frequency: 'monthly' };
  await expect(api('/scheduled', 'POST', body)).rejects.toThrow('Network interrupted');
  await api('/scheduled', 'POST', body);
  expect(fetcher.mock.calls[0][1].headers['Idempotency-Key']).toBe(fetcher.mock.calls[1][1].headers['Idempotency-Key']);
  await api('/scheduled', 'POST', body);
  expect(fetcher.mock.calls[2][1].headers['Idempotency-Key']).not.toBe(fetcher.mock.calls[1][1].headers['Idempotency-Key']);
});
