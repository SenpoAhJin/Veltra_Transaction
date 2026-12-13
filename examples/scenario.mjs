import assert from 'node:assert/strict';
import { randomUUID, randomBytes } from 'node:crypto';

export async function run(request, client) {
  assert.equal((await request('/health')).live_processing, false);
  const session = await request('/v1/auth/register', {
    merchant_name: `Synthetic ${client} client`, email: `${client}-${randomUUID()}@example.test`,
    password: randomBytes(24).toString('hex'),
  });
  const token = session.access_token;
  const api = (path, body, key) => request(path, body, key, token);
  assert.equal((await api('/v1/me')).merchant_id, session.merchant_id);
  const payment = await api('/v1/payment_intents', { amount: 12500, currency: 'PHP' }, randomUUID());
  assert.equal((await api(`/v1/payment_intents/${payment.id}/confirm`, { payment_token: 'tok_success' })).status, 'succeeded');
  assert.ok((await api('/v1/payment_intents')).some(p => p.id === payment.id && p.status === 'succeeded'));
  assert.equal((await api(`/v1/payment_intents/${payment.id}/refunds`, { amount: 2500 }, randomUUID())).amount, 2500);
  const link = await api('/v1/payment_links', { amount: 5000, description: 'Synthetic checkout' });
  assert.equal((await api(`/v1/checkout/${link.id}/pay`, { payment_token: 'tok_success' }, randomUUID())).status, 'succeeded');
  const endpoint = await api('/v1/webhook_endpoints', { url: 'http://127.0.0.1:43129/synthetic-hook' });
  assert.ok(endpoint.secret.startsWith('whsec_'));
  assert.ok((await api('/v1/webhook_endpoints')).some(e => e.id === endpoint.id && !('secret' in e)));
  assert.ok((await api('/v1/events')).length >= 4);
  const summary = await api('/v1/dashboard/summary');
  assert.equal(summary.gross_volume, 17500);
  assert.equal(summary.refunded_amount, 2500);
  assert.equal((await api('/v1/auth/logout', {})).status, 'revoked');
  console.log(JSON.stringify({ client, status: 'passed', gross_volume: 17500, refunds: 2500 }));
}
