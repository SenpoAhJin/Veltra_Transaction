import { run } from './scenario.mjs';
const base = new URL(process.env.VELTRA_API_URL ?? 'http://127.0.0.1:8000');
if (!['127.0.0.1', 'localhost', '[::1]'].includes(base.hostname)) throw Error('Loopback sandbox required');
async function request(path, body, key, token) {
  const response = await fetch(new URL(path, base), {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(key ? { 'Idempotency-Key': key } : {}) },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    signal: AbortSignal.timeout(10000), redirect: 'error',
  });
  if (!response.ok) throw Error(`API returned HTTP ${response.status}`);
  return response.json();
}
await run(request, 'javascript');
