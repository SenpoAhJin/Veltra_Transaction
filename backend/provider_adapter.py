"""Provider-neutral contracts with a concrete adapter for the existing simulator only."""
from dataclasses import dataclass
import hashlib
import hmac
from typing import Protocol


class UnsupportedOperation(ValueError): pass


@dataclass(frozen=True)
class Capabilities:
    methods: frozenset[str]
    operations: frozenset[str]
    live: bool = False


class ProviderAdapter(Protocol):
    def capabilities(self) -> Capabilities: ...
    def verify_event(self, raw: bytes, timestamp: str, signature: str, secret: str, now: float) -> bool: ...
    def create_payment(self, db, payment, request, key): ...
    def retrieve_payment(self, db, merchant, payment_id): ...
    def confirm_payment(self, db, payment, attempt, action): ...
    def cancel_payment(self, db, payment, attempt): ...
    def capture_payment(self, db, payment, attempt): ...


def require_operation(adapter, operation, method=None):
    capabilities = adapter.capabilities()
    if (capabilities.live or operation not in capabilities.operations or
            (method is not None and method not in capabilities.methods)):
        raise UnsupportedOperation('Adapter capability is unavailable')


class SyntheticAdapter:
    def capabilities(self):
        # Initialize the legacy app-owned model/router registry before importing its engine.
        from backend import app
        from backend.payment_methods import REGISTRY
        return Capabilities(frozenset(k for k, v in REGISTRY.items() if v['simulator_available']),
            frozenset({'create', 'retrieve', 'confirm', 'cancel', 'capture', 'verify_event'}))

    def verify_event(self, raw, timestamp, signature, secret, now):
        try:
            age = abs(now - int(timestamp))
            candidate = signature.encode('ascii')
        except (ValueError, UnicodeError): return False
        expected = hmac.new(secret.encode(), timestamp.encode() + b'.' + raw, hashlib.sha256).hexdigest()
        return age <= 300 and hmac.compare_digest(candidate, expected.encode())

    def create_payment(self, db, payment, request, key):
        require_operation(self, 'create', request.method_id)
        from backend.payment_methods import start
        return start(db, payment, request, key)

    def retrieve_payment(self, db, merchant, payment_id):
        require_operation(self, 'retrieve')
        from backend.payment_methods import payment_lock
        return payment_lock(db, merchant, payment_id)

    def confirm_payment(self, db, payment, attempt, action):
        require_operation(self, 'confirm', attempt.method_id)
        if action in {'capture', 'cancel'}: require_operation(self, action, attempt.method_id)
        from backend.payment_methods import perform
        return perform(db, payment, attempt, action)

    def cancel_payment(self, db, payment, attempt):
        require_operation(self, 'cancel', attempt.method_id)
        return self.confirm_payment(db, payment, attempt, 'cancel')

    def capture_payment(self, db, payment, attempt):
        require_operation(self, 'capture', attempt.method_id)
        return self.confirm_payment(db, payment, attempt, 'capture')


def adapter_for(mode='synthetic', provider='veltra_simulator') -> ProviderAdapter:
    if mode != 'synthetic' or provider != 'veltra_simulator':
        raise UnsupportedOperation('No authorized provider test or production adapter is installed')
    return SyntheticAdapter()
