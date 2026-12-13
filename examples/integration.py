"""Run against a loopback sandbox API; creates only synthetic records."""
import json
import os
import secrets
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

base = os.getenv('VELTRA_API_URL', 'http://127.0.0.1:8000').rstrip('/')
assert urlsplit(base).hostname in {'127.0.0.1', 'localhost', '::1'}, 'Loopback sandbox required'
token = None


def request(path, body=None, key=None):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if key:
        headers['Idempotency-Key'] = key
    req = Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                  headers=headers, method='POST' if body is not None else 'GET')
    with urlopen(req, timeout=10) as response:
        return json.load(response)


assert request('/health')['live_processing'] is False
session = request('/v1/auth/register', {'merchant_name': 'Synthetic Python client',
    'email': f'python-{uuid4()}@example.test', 'password': secrets.token_urlsafe(24)})
token = session['access_token']
assert request('/v1/me')['merchant_id'] == session['merchant_id']
payment = request('/v1/payment_intents', {'amount': 12500, 'currency': 'PHP'}, 'python-' + str(uuid4()))
assert request(f"/v1/payment_intents/{payment['id']}/confirm", {'payment_token': 'tok_success'})['status'] == 'succeeded'
assert any(p['id'] == payment['id'] and p['status'] == 'succeeded' for p in request('/v1/payment_intents'))
assert request(f"/v1/payment_intents/{payment['id']}/refunds", {'amount': 2500}, str(uuid4()))['amount'] == 2500
link = request('/v1/payment_links', {'amount': 5000, 'description': 'Synthetic checkout'})
assert request(f"/v1/checkout/{link['id']}/pay", {'payment_token': 'tok_success'}, str(uuid4()))['status'] == 'succeeded'
endpoint = request('/v1/webhook_endpoints', {'url': 'http://127.0.0.1:43129/synthetic-hook'})
assert endpoint['secret'].startswith('whsec_')
assert any(e['id'] == endpoint['id'] and 'secret' not in e for e in request('/v1/webhook_endpoints'))
assert len(request('/v1/events')) >= 4
summary = request('/v1/dashboard/summary')
assert summary['gross_volume'] == 17500 and summary['refunded_amount'] == 2500
assert request('/v1/auth/logout', {})['status'] == 'revoked'
print(json.dumps({'client': 'python', 'status': 'passed', 'gross_volume': 17500, 'refunds': 2500}))
