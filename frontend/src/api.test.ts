import { afterEach, expect, test, vi } from 'vitest';

afterEach(() => { vi.unstubAllGlobals(); vi.resetModules(); });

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
