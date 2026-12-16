# Veltra sandbox API quickstart

This guide calls the local Veltra API using the same registration, login, payment-intent and simulator routes exercised by the API tests. It uses a merchant session token, not a long-lived API key. API key issuance, scopes and rotation are not implemented yet.

## Start the sandbox

From the repository root, apply migrations and start the API:

```powershell
veltra db migrate
veltra start
```

Open `http://127.0.0.1:8000/docs` for the generated OpenAPI reference. Create a synthetic sandbox owner through `POST /v1/auth/register`, or log in with `POST /v1/auth/login`. Store the demo owner's email and password in environment variables; never put real customer credentials in examples.

```powershell
$env:VELTRA_OWNER_EMAIL = 'owner@example.test'
$env:VELTRA_OWNER_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Synthetic sandbox password' -AsSecureString)).Password
$env:VELTRA_API_URL = 'http://127.0.0.1:8000'
```

## Executed standalone clients

The `examples/` clients use a new synthetic merchant per run, never print credentials, and assert payment capture, persisted payment status, partial refund, single-use checkout, webhook endpoint creation/secret redaction, database-derived totals and session revocation. They require a loopback sandbox API and reject other destinations. Python uses the standard library; JavaScript and TypeScript require Node 24+; PowerShell works with Windows PowerShell or PowerShell 7.

With the API running at `http://127.0.0.1:8000` (override with `VELTRA_API_URL`):

```powershell
python examples/integration.py
node examples/integration.mjs
node examples/integration.mts
powershell -NoProfile -File examples/integration.ps1
```

Run `python -m pytest -q tests/test_integration_clients.py` to start an isolated, migrated real HTTP server and execute all four clients automatically. On 2026-12-13 all four passed locally. Missing language runtimes are reported as skips; they do not count as verification. CI explicitly installs Node 24 and runs the clients on Windows as well as the full PostgreSQL job.

These clients configure webhooks and verify event records. They do not run a webhook receiver: `tests/test_webhooks.py` separately asserts actual HMAC-signed delivery, failure, retry, recovery and replay. Do not point clients at a live environment. API keys/scopes and request logs remain incomplete.

For a cURL status check:

```sh
curl --fail http://127.0.0.1:8000/health
curl --fail http://127.0.0.1:8000/v1/me -H "Authorization: Bearer $VELTRA_SESSION_TOKEN"
```

## Python

This example uses only the Python standard library.

```python
import json
import os
import urllib.error
import urllib.request
from uuid import uuid4

base_url = os.getenv("VELTRA_API_URL", "http://127.0.0.1:8000").rstrip("/")
email = os.environ["VELTRA_OWNER_EMAIL"]
password = os.environ["VELTRA_OWNER_PASSWORD"]

def post(path, body, headers=None):
    request = urllib.request.Request(
        f"{base_url}{path}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Veltra returned HTTP {error.code}: {detail}") from None

session = post("/v1/auth/login", {"email": email, "password": password})
auth = {"Authorization": f"Bearer {session['access_token']}"}
payment = post(
    "/v1/payment_intents",
    {"amount": 12500, "currency": "PHP", "description": "Synthetic order 1001"},
    {**auth, "Idempotency-Key": str(uuid4())},
)
result = post(
    f"/v1/payment_intents/{payment['id']}/confirm",
    {"payment_token": "tok_success"},
    auth,
)
print({"id": result["id"], "status": result["status"], "amount": result["amount"], "currency": result["currency"]})
```

## JavaScript

Node.js 18 or later provides `fetch`.

```javascript
const baseUrl = (process.env.VELTRA_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

async function post(path, body, headers = {}) {
  const response = await fetch(`${baseUrl}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(`Veltra returned HTTP ${response.status}: ${JSON.stringify(data)}`);
  return data;
}

const session = await post("/v1/auth/login", {
  email: process.env.VELTRA_OWNER_EMAIL,
  password: process.env.VELTRA_OWNER_PASSWORD,
});
const auth = { Authorization: `Bearer ${session.access_token}` };
const payment = await post("/v1/payment_intents", {
  amount: 12500,
  currency: "PHP",
  description: "Synthetic order 1001",
}, { ...auth, "Idempotency-Key": crypto.randomUUID() });
const result = await post(`/v1/payment_intents/${payment.id}/confirm`, {
  payment_token: "tok_success",
}, auth);
console.log({ id: result.id, status: result.status, amount: result.amount, currency: result.currency });
```

## TypeScript

The same HTTP flow works with the built-in `fetch` types in a Node.js TypeScript project.

```typescript
type Session = { access_token: string };
type Payment = { id: string; status: string; amount: number; currency: string };

const baseUrl = (process.env.VELTRA_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

async function post<T>(path: string, body: unknown, headers: Record<string, string> = {}): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(`Veltra returned HTTP ${response.status}: ${JSON.stringify(data)}`);
  return data as T;
}

const session = await post<Session>("/v1/auth/login", {
  email: process.env.VELTRA_OWNER_EMAIL,
  password: process.env.VELTRA_OWNER_PASSWORD,
});
const auth = { Authorization: `Bearer ${session.access_token}` };
const payment = await post<Payment>("/v1/payment_intents", {
  amount: 12500,
  currency: "PHP",
  description: "Synthetic order 1001",
}, { ...auth, "Idempotency-Key": crypto.randomUUID() });
const result = await post<Payment>(`/v1/payment_intents/${payment.id}/confirm`, {
  payment_token: "tok_success",
}, auth);
console.log({ id: result.id, status: result.status, amount: result.amount, currency: result.currency });
```

## cURL

PowerShell example using the `curl.exe` binary; the returned session token stays in shell variables.

```powershell
$sessionJson = curl.exe -sS -f "$env:VELTRA_API_URL/v1/auth/login" -H 'Content-Type: application/json' -d (@{ email = $env:VELTRA_OWNER_EMAIL; password = $env:VELTRA_OWNER_PASSWORD } | ConvertTo-Json -Compress)
$session = $sessionJson | ConvertFrom-Json
$auth = "Authorization: Bearer $($session.access_token)"
$paymentJson = curl.exe -sS -f "$env:VELTRA_API_URL/v1/payment_intents" -H $auth -H "Idempotency-Key: $([guid]::NewGuid())" -H 'Content-Type: application/json' -d (@{ amount = 12500; currency = 'PHP'; description = 'Synthetic order 1001' } | ConvertTo-Json -Compress)
$payment = $paymentJson | ConvertFrom-Json
curl.exe -sS -f "$env:VELTRA_API_URL/v1/payment_intents/$($payment.id)/confirm" -H $auth -H 'Content-Type: application/json' -d '{"payment_token":"tok_success"}'
```

Amounts are integer minor units (`12500` means PHP 125.00). `tok_success` is a simulator value, not card data. The API accepts documented simulator tokens only; never send card numbers, security codes or real customer data. Payment confirmation is a sandbox-only outcome and does not move money. See [OpenAPI](http://127.0.0.1:8000/docs), `SECURITY.md` and `KNOWN_LIMITATIONS.md` for the current boundaries.


## Synthetic Payment Methods - December 16, 2026

Apply migration head 0019. With an authorized merchant session, create an existing PaymentIntent, then POST /v1/payment_intents/{id}/attempts using Idempotency-Key and {"method_id":"card","scenario":"authentication_required","capture_mode":"manual"}. Use the returned attempt ID with /actions and {"action":"approve"}, then merchant {"action":"capture"}. Reuse the attempt key and original body after interruption. Legacy confirm/resolve reject new-engine intents.

Signed local events use HMAC-SHA256 over timestamp-dot-exact-body, a distinct VELTRA_SIMULATOR_EVENT_SECRET, X-Veltra-Timestamp and X-Veltra-Signature, plus normal session authorization. Unknown providers are rejected. Missing configuration returns 503. Pending receipt processing can be replayed using the authorized inbox retry endpoint. See PAYMENT_METHODS_ARCHITECTURE.md for the exact envelope and complete API table.

Refund requests optionally select success/pending/failure; pending resolution is /refunds/{refund}/resolve. Card-only saved references require explicit authorized customer/scope consent. Pass saved_method_reference for opt-in synthetic recurring subscriptions. No real mandate or payment credential is created.
