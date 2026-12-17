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
    def method_capabilities(self, method): ...
    def authorize_payment(self, db, payment, attempt): ...
    def refund_payment(self, db, user, payment_id, request, key): ...
    def retrieve_refund(self, db, user, refund_id): ...
    def map_event(self, raw): ...
    def import_settlement(self, db, user, request): ...
    def reconcile(self, db, user, batch_id): ...
    def map_dispute(self, raw): ...
    def create_dispute(self, db, user, request): ...
    def classify_error(self, status, retry_after=None): ...


@dataclass(frozen=True)
class ProviderError:
    category: str
    retryable: bool
    retry_after_seconds: int | None = None


def require_operation(adapter, operation, method=None):
    capabilities = adapter.capabilities()
    if (capabilities.live or operation not in capabilities.operations or
            (method is not None and method not in capabilities.methods)):
        raise UnsupportedOperation('Adapter capability is unavailable')
    if method is not None and hasattr(adapter, 'method_capabilities'):
        if operation not in adapter.method_capabilities(method):
            raise UnsupportedOperation('Operation is unavailable for this payment method')


class SyntheticAdapter:
    def capabilities(self):
        # Initialize the legacy app-owned model/router registry before importing its engine.
        from backend import app
        from backend.payment_methods import REGISTRY
        return Capabilities(frozenset(k for k, v in REGISTRY.items() if v['simulator_available']),
            frozenset({'create', 'retrieve', 'confirm', 'cancel', 'capture', 'authorize', 'verify_event',
                       'refund', 'retrieve_refund', 'map_event', 'import_settlement', 'reconcile', 'dispute'}))

    def method_capabilities(self, method):
        from backend.payment_methods import REGISTRY
        if method not in self.capabilities().methods:
            return frozenset()
        result = set(self.capabilities().operations)
        if method != 'card': result -= {'authorize', 'capture'}
        if not REGISTRY[method]['refund_support']: result -= {'refund', 'retrieve_refund'}
        if not REGISTRY[method]['dispute_support']: result.discard('dispute')
        return frozenset(result)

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

    def authorize_payment(self, db, payment, attempt):
        require_operation(self, 'authorize', attempt.method_id)
        if attempt.capture_mode != 'manual':
            raise UnsupportedOperation('Authorization-only operation requires manual capture')
        if attempt.status == 'requires_capture' and attempt.authorization_status == 'authorized':
            return attempt
        # Use the existing synthetic authentication/state machine, never authorize directly.
        return self.confirm_payment(db, payment, attempt, 'approve')

    def refund_payment(self, db, user, payment_id, request, key):
        require_operation(self, 'refund')
        from backend.app import refund_payment
        from backend.payment_methods import payment_lock, latest
        payment = payment_lock(db, user.merchant_id, payment_id)
        attempt = latest(db, payment)
        if attempt: require_operation(self, 'refund', attempt.method_id)
        return refund_payment(payment_id, request, key, user, db)

    def retrieve_refund(self, db, user, refund_id):
        require_operation(self, 'retrieve_refund')
        from backend.app import Refund
        from sqlalchemy import select
        from fastapi import HTTPException
        row = db.scalar(select(Refund).where(Refund.id == refund_id, Refund.merchant_id == user.merchant_id))
        if row is None: raise HTTPException(404, 'Refund not found')
        return {'id': row.id, 'payment_intent_id': row.payment_intent_id, 'amount': row.amount,
                'status': row.status, 'livemode': False}

    def map_event(self, raw):
        require_operation(self, 'map_event')
        from backend.payment_methods import EventIn
        return EventIn.parse_raw(raw)

    def import_settlement(self, db, user, request):
        require_operation(self, 'import_settlement')
        from backend.disputes_api import import_settlement
        return import_settlement(request, user, db)

    def reconcile(self, db, user, batch_id):
        require_operation(self, 'reconcile')
        from backend.disputes_api import get_settlement
        return get_settlement(batch_id, user, db)

    def map_dispute(self, raw):
        require_operation(self, 'dispute')
        from backend.app import DisputeIn
        return DisputeIn.parse_raw(raw)

    def create_dispute(self, db, user, request):
        require_operation(self, 'dispute')
        from backend.disputes_api import open_dispute
        from backend.payment_methods import payment_lock, latest
        payment = payment_lock(db, user.merchant_id, request.payment_intent_id)
        attempt = latest(db, payment)
        if attempt: require_operation(self, 'dispute', attempt.method_id)
        return open_dispute(request, user, db)

    def classify_error(self, status, retry_after=None):
        # A retryable outcome never authorizes another charge; retain the operation key
        # and query existing status first. Exception bodies are deliberately excluded.
        if status == 429:
            try: delay = max(1, min(int(retry_after), 300))
            except (ValueError, TypeError, OverflowError): delay = 1
            return ProviderError('rate_limited', True, delay)
        if status is None or 500 <= status <= 599:
            return ProviderError('outcome_unknown', True)
        if status in {401, 403}: return ProviderError('configuration_or_authority', False)
        if status == 409: return ProviderError('conflict_requires_investigation', False)
        return ProviderError('request_rejected', False)


def adapter_for(mode='synthetic', provider='veltra_simulator') -> ProviderAdapter:
    if mode != 'synthetic' or provider != 'veltra_simulator':
        raise UnsupportedOperation('No authorized provider test or production adapter is installed')
    return SyntheticAdapter()
