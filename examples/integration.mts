// Node 24+ executes this typed client directly using built-in type stripping.
import { run } from './scenario.mjs';
type JsonObject = Record<string, unknown>;
type ApiRequest = (path: string, body?: JsonObject, key?: string, token?: string) => Promise<unknown>;
const base = new URL(process.env.VELTRA_API_URL ?? 'http://127.0.0.1:8000');
if (!['127.0.0.1', 'localhost', '[::1]'].includes(base.hostname)) throw Error('Loopback sandbox required');
const request: ApiRequest = async (path, body, key, token) => {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (key) headers['Idempotency-Key'] = key;
  const response: Response = await fetch(new URL(path, base), {
    method: body === undefined ? 'GET' : 'POST', headers,
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    signal: AbortSignal.timeout(10000), redirect: 'error',
  });
  if (!response.ok) throw Error(`API returned HTTP ${response.status}`);
  return response.json();
};
await run(request, 'typescript');
