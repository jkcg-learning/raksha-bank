import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, confirmTransfer, session, UnverifiedWrite } from './api';

afterEach(() => {
  vi.unstubAllGlobals();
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
