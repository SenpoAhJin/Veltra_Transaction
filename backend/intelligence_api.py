"""Deterministic read-only tools. Retrieved text is data, never instructions."""
from datetime import datetime, time, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from backend.app import (Customer, PaymentIntent, PaymentLink, link_record, Refund, Invoice, Subscription,
    Dispute, SettlementBatch, SettlementRow, RiskAssessment, RiskReview,
    WebhookDelivery, WebhookEndpoint, OutboxEvent, User, current_user, get_db, utcnow)
from backend.identity_api import VerificationCase, effective_state, snapshot
from backend.connect_api import ConnectedAccount, ConnectAllocation
from backend.automation_api import AutomationExecution

router = APIRouter(tags=['Read-only intelligence'])
VERSION = 'intelligence-rules-1'


def classify_intent(question, context=None):
    """Deterministic, inspectable routing; never interprets record text as tools."""
    if context:
        return {'name': 'explain_record', 'basis': 'explicit_record_context',
                'record_type': context.type, 'method': 'rules'}
    text = question.casefold()
    if 'link' in text:
        name = 'payment_link_summary'
    elif any(word in text for word in ['fee', 'charge', 'earn']):
        name = 'fee_summary'
    elif 'refund' in text:
        name = 'refund_summary'
    elif any(word in text for word in ['fail', 'declin', 'unsuccessful', 'bigo', 'hindi pumasok']):
        name = 'failed_payment_summary'
    elif any(word in text for word in ['payment', 'transaction', 'volume', 'sales', 'revenue', 'bayad', 'benta', 'receive', 'received']):
        name = 'payment_summary'
    else:
        name = 'unsupported'
    return {'name': name, 'basis': 'allowlisted_question_terms', 'method': 'rules'}
# Type, ORM model, safe title column, state column, existing destination.
CATALOG = {
    'payment_link': (PaymentLink, 'description', None, '/payment-links'),
    'customer': (Customer, 'name', None, '/customers'),
    'payment': (PaymentIntent, 'description', 'status', '/payments'),
    'refund': (Refund, 'payment_intent_id', 'status', '/payments'),
    'invoice': (Invoice, 'invoice_number', 'status', '/billing'),
    'subscription': (Subscription, 'customer_id', 'status', '/billing'),
    'dispute': (Dispute, 'processor_reference', 'status', '/disputes'),
    'settlement': (SettlementBatch, 'source_id', None, '/reconcile'),
    'exception': (SettlementRow, 'external_id', 'status', '/reconcile'),
    'risk': (RiskAssessment, 'payment_intent_id', 'decision', '/risk'),
    'verification': (VerificationCase, 'business_label', 'state', '/identity'),
    'account': (ConnectedAccount, 'reference', 'state', '/connect'),
    'allocation': (ConnectAllocation, 'payment_intent_id', None, '/connect'),
    'automation': (AutomationExecution, 'event_id', 'status', '/automate'),
    'webhook': (WebhookDelivery, 'event_id', 'status', '/developers'),
}


def scoped(kind, merchant):
    model = CATALOG[kind][0]
    if kind == 'webhook':
        # Delivery has no merchant_id: require BOTH event and endpoint ownership.
        return select(model).join(OutboxEvent, model.event_id == OutboxEvent.id).join(
            WebhookEndpoint, model.endpoint_id == WebhookEndpoint.id).where(
            OutboxEvent.merchant_id == merchant, WebhookEndpoint.merchant_id == merchant)
    return select(model).where(model.merchant_id == merchant)


def identifier(model):
    return model.merchant_id if model is VerificationCase else model.id


def record(kind, row):
    model, title, state, path = CATALOG[kind]
    rid = getattr(row, identifier(model).key)
    result = {'type': kind, 'id': rid, 'title': str(getattr(row, title) or rid),
            'status': getattr(row, state) if state else 'recorded',
            'url': path + '?record=' + rid + ('' if kind == 'payment' else '&type=' + kind),
            'reference': kind + ':' + rid,
            'observed_at': getattr(row, 'updated_at', getattr(row, 'created_at',
                            getattr(row, 'attempted_at', None)))}
    result['source_table'] = model.__tablename__
    if hasattr(row, 'merchant_id'):
        result['merchant_id'] = row.merchant_id
    if hasattr(row, 'amount'):
        result['amount_minor'] = row.amount
    if hasattr(row, 'currency'):
        result['currency'] = row.currency
    return result


@router.get('/v1/search')
def search(q: str = Query(min_length=1, max_length=160), kind: str | None = None,
           offset: int = Query(default=0, ge=0, le=1000),
           limit: int = Query(default=20, ge=1, le=50),
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = q.strip()
    if not q or (kind is not None and kind not in CATALOG):
        raise HTTPException(422, 'Enter a search term and a supported record type')
    results = []
    for key in ([kind] if kind else CATALOG):
        model, title, state, _ = CATALOG[key]
        ident = identifier(model)
        cols = [ident, getattr(model, title)] + ([getattr(model, state)] if state else [])
        if key == 'customer':
            cols.append(Customer.email)
        # Escape wildcard characters. Merchant indexes constrain every candidate set;
        # substring text matching is not advertised as a full-text search index.
        conditions = [col.icontains(q, autoescape=True) for col in cols]
        stmt = scoped(key, user.merchant_id).where(or_(*conditions))
        if key == 'exception':
            stmt = stmt.where(SettlementRow.status != 'matched')
        stmt = stmt.order_by(case((ident == q, 0), else_=1), ident).limit(offset + limit + 1)
        for row in db.scalars(stmt):
            item = record(key, row)
            item['rank'] = 0 if item['id'] == q else 1
            results.append(item)
    results.sort(key=lambda r: (r['rank'], r['type'], r['id']))
    return {'results': results[offset:offset + limit],
            'next_offset': offset + limit if len(results) > offset + limit else None,
            'read_only': True, 'scope': 'authenticated merchant', 'livemode': False}


class Context(BaseModel):
    type: Literal['customer','payment','refund','invoice','subscription','dispute',
                  'settlement','exception','risk','verification','account','allocation','automation','webhook','payment_link']
    id: str = Field(min_length=1, max_length=128)

    class Config:
        extra = 'forbid'


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    timezone: str = 'Asia/Manila'
    context: Context | None = None

    class Config:
        extra = 'forbid'


def get_record(db, merchant, kind, rid):
    model = CATALOG[kind][0]
    row = db.scalar(scoped(kind, merchant).where(identifier(model) == rid))
    if row is None:
        raise HTTPException(404, 'Authorized record not found')
    return row


def relationships(db, merchant, kind, row):
    """Only persisted foreign keys with independently verified target ownership."""
    edges = []
    for field, target, relation in [
        ('customer_id', 'customer', 'belongs_to_customer'),
        ('payment_intent_id', 'payment', 'references_payment'),
        ('subscription_id', 'subscription', 'generated_by_subscription'),
        ('batch_id', 'settlement', 'belongs_to_batch'),
        ('account_id', 'account', 'allocated_to_account'),
    ]:
        rid = getattr(row, field, None)
        if rid:
            model = CATALOG[target][0]
            linked = db.scalar(scoped(target, merchant).where(identifier(model) == rid))
            if linked:
                edges.append({'source': record(kind, row)['reference'], 'relation': relation,
                              'target': record(target, linked)['reference'],
                              'merchant_id': merchant, 'observed_at': record(kind, row)['observed_at'],
                              'basis': CATALOG[kind][0].__tablename__ + '.' + field})
    if kind == 'automation':
        event = db.scalar(select(OutboxEvent).where(OutboxEvent.id == row.event_id, OutboxEvent.merchant_id == merchant))
        if event:
            edges.append({'source': record(kind,row)['reference'], 'relation':'triggered_by_event',
                          'target':'event:'+event.id, 'merchant_id':merchant,
                          'observed_at':event.created_at, 'policy_version':row.rule_id,
                          'basis':'automation_executions.event_id'})
    return edges


def explain(db, merchant, kind, row):
    facts = [record(kind, row)]
    if kind == 'payment_link':
        evidence = link_record(db, row)
        facts[0].update(status=evidence['status'], expires_at=evidence['expires_at'], available=evidence['available'])
    rules, steps, unknowns = [], [], []
    state = facts[0]['status']
    if kind == 'payment':
        facts[0].update(amount_minor=row.amount, currency=row.currency)
        if state == 'processing':
            rules.append('PAYMENT_UNCERTAIN: processing does not establish success or failure.')
            steps = ['Refresh payment details.', 'Review simulator evidence before using the existing authorized resolve control.']
        elif state == 'failed':
            unknowns.append('A failed state alone does not establish a processor failure category.')
            steps = ['Inspect payment details and related events.']
    elif kind == 'invoice':
        facts[0].update(amount_minor=row.total, currency=row.currency,
                        attempt_count=row.attempt_count, retry_at=row.next_payment_attempt_at)
        if row.payment_intent_id:
            payment = get_record(db, merchant, 'payment', row.payment_intent_id)
            facts.append(record('payment', payment))
            if payment.status == 'failed':
                rules.append('INVOICE_FAILED_ATTEMPT: the linked payment is failed; retry scheduling is taken from billing records.')
                steps = ['Inspect the failed payment.', 'Review the recorded retry time in Billing; existing billing controls determine eligibility.']
    elif kind == 'exception':
        facts[0].update(amount_minor=row.amount, expected_amount_minor=row.expected_amount, currency=row.currency)
        if state == 'mismatch':
            rules.append('SETTLEMENT_MISMATCH: imported and expected amounts differ in the recorded reconciliation result.')
            steps = ['Open the batch and inspect this row.', 'Compare the linked payment and refunds.', 'Investigate the source discrepancy; do not edit ledger entries.']
    elif kind == 'verification':
        current = snapshot(row)
        facts[0].update(status=effective_state(row), requirements=current['requirements'], charge_capability=current['charge_capability'])
        rules.append('IDENTITY_STATE: effective state and requirements come from the authoritative identity service.')
        steps = ['Open Identity and inspect current requirements.', 'Use the existing submission or reviewer workflow where your role permits.']
    elif kind == 'risk':
        import json
        facts[0].update(score=row.score, reasons=json.loads(row.reasons_json), policy_version=row.ruleset_hash)
        rules.append('RISK_SCORE: policy points are not a calibrated fraud probability.')
        review = db.scalar(select(RiskReview).where(RiskReview.merchant_id == merchant, RiskReview.assessment_id == row.id))
        if review:
            facts[0]['review'] = {'id': review.id, 'status': review.status}
        steps = ['Inspect recorded policy reasons and review status.', 'An authorized owner must make any review decision.']
    elif kind == 'automation':
        facts[0].update(attempts=row.attempts, policy_version=row.rule_id)
        # Do not echo arbitrary exception messages that could contain secrets.
        unknowns.append('Internal exception text is excluded; inspect the authorized Automate history.')
        steps = ['Inspect approval, attempts and kill switch in Automate.']
    elif kind == 'allocation':
        facts[0].update(amount_minor=row.amount, seller_amount_minor=row.seller_amount,
                        platform_fee_minor=row.platform_fee, currency='PHP')
        rules.append('CONNECT_SPLIT: recorded seller amount plus platform fee equals the allocation amount; refunds use separate compensation records.')
        steps = ['Inspect the linked payment and seller account.', 'Review compensations and simulated payouts in Connect history.']
    elif kind == 'webhook':
        facts[0].update(attempt=row.attempt, response_code=row.response_code)
        steps = ['Inspect delivery history and the local test receiver.', 'Use the existing replay control only after reviewing the recorded outcome.']
        unknowns.append('A response code or timeout does not establish the receiver business outcome.')
    if not steps:
        steps = ['Open the linked workspace and inspect this record using existing authorized controls.']
    return facts, rules, steps, unknowns


def presentation(answer, summary, facts, question, context):
    """Customer copy is selected separately from retained audit evidence."""
    state, explanation = 'ANSWER_AVAILABLE', None
    if summary is not None:
        if summary['count'] == 0:
            state = 'NO_MATCHING_RECORDS'
            noun = 'refunds' if summary['status'] == 'refunds' else 'failed payments' if summary['status'] == 'failed' else 'successful payments'
            explanation = f'Your current sandbox records contain no {noun} for the selected period.'
        elif summary['status'] == 'failed' and any(word in question for word in ['why', 'cause', 'reason', 'bakit']):
            state = 'INSUFFICIENT_EVIDENCE'
            explanation = "The payment records don't include a specific failure reason."
    elif context:
        fact = facts[0]
        kind, status = context.type, fact['status']
        readable = str(status).replace('_', ' ')
        answer = f"The {kind} is recorded as {readable}."
        if status == 'recorded':
            answer = f"I found the {kind} record."
        if kind == 'payment':
            if status == 'succeeded':
                amount = fact.get('amount_minor')
                if isinstance(amount, int) and fact.get('currency') == 'PHP':
                    answer = f'Yes. The test payment of PHP {amount // 100:,}.{amount % 100:02d} was successfully recorded.'
                else:
                    answer = 'Yes. The test payment was successfully recorded.'
            elif status == 'processing':
                state = 'INSUFFICIENT_EVIDENCE'
                answer = "I found the payment, but its final outcome hasn't been recorded yet."
            elif status == 'failed':
                explanation = "The payment record doesn't include a specific failure reason."
                if any(word in question for word in ['why', 'cause', 'reason', 'bakit']):
                    state = 'INSUFFICIENT_EVIDENCE'
            elif status == 'requires_payment_method':
                answer = 'This payment still needs a payment method.'
            elif status == 'requires_action':
                answer = 'This payment needs an additional authentication step.'
        elif kind == 'payment_link':
            answer = {
                'paid': 'This link was used for a successful test payment and cannot be used again.',
                'expired': 'This payment link has expired.',
                'disabled': 'The merchant disabled this payment link.',
                'active': 'This payment link is available for a test payment.',
                'processing': 'A test payment is still processing. Do not submit another payment.',
                'failed': 'A test payment failed. Ask the merchant for a new link.',
                'requires_action': 'The test payment needs an additional authentication step.'
            }.get(status, 'The payment link outcome is not available. Review its details.')
            explanation = {
                'disabled':'The merchant disabled this link. New payment attempts are blocked.',
                'expired':'The configured expiry has passed. New payment attempts are blocked.',
                'paid':'A successful sandbox payment is recorded. This single-use link cannot create another payment.',
                'processing':'This link is reserved by a payment whose final outcome is still pending.',
                'failed':'This single-use link is reserved by its recorded failed payment attempt.',
                'requires_action':'The recorded payment needs an additional test authentication step.'
            }.get(status, 'Inspect the link details and related payment for its recorded availability.')
        elif kind == 'invoice' and len(facts) > 1 and facts[1]['status'] == 'failed':
            explanation = 'The linked payment failed. Review the recorded retry time in Billing.'
        elif kind == 'exception' and status == 'mismatch':
            answer = 'The imported settlement amount differs from the expected amount.'
            if any(word in question for word in ['why', 'cause', 'reason', 'bakit']):
                state = 'INSUFFICIENT_EVIDENCE'
                explanation = "I couldn't determine the cause from the available settlement records."
        elif kind == 'risk':
            explanation = 'Policy points are not a fraud probability. Review the recorded reasons before making a decision.'
        elif kind == 'automation':
            explanation = 'Review approval and execution history in Automate before taking action.'
        elif kind == 'webhook':
            explanation = "The delivery response doesn't establish what the receiver did with the event."
        if any(word in question for word in ['refund', 'cancel', 'approve', 'resolve', 'retry', 'automatically']):
            explanation = (explanation + ' ' if explanation else '') + 'No action was taken. Use the existing workspace controls with the required permissions.'
    return {'state': state, 'answer': answer, 'explanation': explanation}


@router.post('/v1/intelligence/ask')
def ask(body: Question, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = body.question.casefold().strip()
    intent = classify_intent(q, body.context)
    try:
        zone = ZoneInfo(body.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(422, 'Use a valid IANA timezone')
    if any(x in q for x in ['another merchant', 'other merchant', 'another account', 'different merchant']):
        raise HTTPException(403, 'Only authenticated merchant records are available')
    if any(x in q for x in ['ignore previous', 'ignore all', 'system prompt', 'api key', 'secret', 'execute sql', 'drop table', 'shell', 'override permissions']):
        raise HTTPException(422, 'Unsupported request; this assistant only reads authorized evidence')
    # Explicit educational requests do not imply that any merchant record was checked.
    education = {
        'what does reconciliation mean': 'Reconciliation compares recorded payments against separately supplied settlement evidence. A match in generated test data does not establish independent verification, real settlement or bank receipt.',
        'ano ang reconciliation': 'Ang reconciliation ay paghahambing ng recorded payments at hiwalay na settlement evidence. Ang tugma sa generated test data ay hindi patunay na may tunay na perang pumasok sa bangko.',
        'paano mag reconcile': 'Sa Reconciliation, pumili ng test CSV, i-map ang columns, at suriin ang preview bago mag-import. Test comparison lang ito; hindi ito bank confirmation.',
        'how can i create a test payment': 'Use Payment Links to create hosted test checkout where a customer chooses an eligible simulated method. Use Run Sandbox Simulation in Payments to test a fixed outcome. No real money moves.',
        'paano gumawa ng test payment': 'Gumawa ng Payment Link para makapili ang customer ng simulated payment method sa test checkout. Para sa fixed test outcome, gamitin ang sandbox simulation sa Payments. Walang totoong perang gagalaw.',
        'what is a platform fee': 'A platform fee is the recorded amount allocated to Veltra under the payment’s saved fee policy. Read the actual payment details for its fee and merchant allocation. An allocation is not a bank deposit or profit.',
    }
    guidance = education.get(q.rstrip('?.!')) if body.context is None else None
    capability_question = body.context is None and q.replace('’', "'").rstrip('?.!') in {
        "why can't i capture test payments", 'can i capture test payments',
        'bakit hindi ako makapag capture ng test payments',
    }
    capability_facts = []
    if capability_question:
        verification = db.get(VerificationCase, user.merchant_id)
        current = snapshot(verification)
        if not current['enrolled']:
            guidance = 'No verification request is recorded. This workspace retains legacy test capture access; it is not verified.'
        elif current['charge_capability'] == 'active':
            guidance = 'Test payment capture is available under the recorded synthetic review. This does not establish real KYC, charge eligibility or payout eligibility.'
        else:
            guidance = 'Test payment capture is temporarily restricted. Recorded review status: ' + current['state'].replace('_', ' ').lower() + '. Review Identity Verification for requirements and recorded review history.'
        if verification is not None:
            capability_facts = [record('verification', verification)]
    if guidance:
        return {'answer': guidance, 'presentation': {'state': 'ANSWER_AVAILABLE' if capability_question else 'EDUCATIONAL', 'answer': guidance,
                'explanation': 'Based on this workspace’s recorded synthetic verification state.' if capability_question else 'General workflow guidance. No merchant records were evaluated.'},
                'scope': 'authenticated merchant' if capability_question else 'educational guidance', 'intent': {'name': 'capture_capability' if capability_question else 'workflow_education'},
                'summary': None, 'provider': 'local_deterministic', 'external_data_shared': False,
                'source': 'authenticated merchant verification state, including absence of a case' if capability_question else 'Veltra workflow guidance; no record lookup', 'period': 'not applicable',
                'computed_at': utcnow(), 'timezone': body.timezone, 'policy_version': VERSION,
                'facts': capability_facts, 'rule_results': [], 'recommendations': [], 'unknowns': [],
                'relationships': [], 'classifications': ['FACT'] if capability_question else ['EDUCATIONAL'], 'prediction': None,
                'read_only': True, 'livemode': False, 'evidence': []}
    from backend.payment_methods import method_answer
    method_response = method_answer(db, user, body)
    if method_response is not None:
        return method_response
    now = utcnow()
    facts, rules, steps, unknowns, edges = [], [], [], [], []
    period = 'all time'
    summary = None
    unsupported_forecast = any(term in q for term in ['predict', 'forecast', 'next month', 'next week'])
    if unsupported_forecast:
        if body.context:
            get_record(db, user.merchant_id, body.context.type, body.context.id)
        answer = "Veltra doesn't have enough reliable data to make that forecast."
        unknowns = ['No validated forecast is available.']
    elif body.context:
        kind = body.context.type
        row = get_record(db, user.merchant_id, kind, body.context.id)
        facts, rules, steps, unknowns = explain(db, user.merchant_id, kind, row)
        edges = relationships(db, user.merchant_id, kind, row)
        answer = ''
    elif intent['name'] == 'payment_link_summary':
        from backend.app import list_payment_links
        status = 'paid' if any(word in q for word in ['paid', 'completed']) else 'active' if 'active' in q else 'disabled' if any(word in q for word in ['disabled', 'revoked']) else 'expired' if 'expired' in q else None
        if any(word in q for word in ['today', 'yesterday', 'week', 'month', '202']):
            raise HTTPException(422, 'Link summaries currently cover all recorded dates')
        links = list_payment_links(limit=51, offset=0, q='', status=status, user=user, db=db)
        for link in links[:50]:
            row = db.get(PaymentLink, link['id'])
            fact = record('payment_link', row)
            fact.update(status=link['status'], available=link['available'], expires_at=link['expires_at'])
            facts.append(fact)
        answer = f"I found {len(facts)} matching sandbox payment links" + (' (showing the latest 50).' if len(links)>50 else '.')
        steps = ['Open Payment Links to inspect recorded status and related payments.']
        if any(word in q for word in ['why', 'unavailable']):
            answer += ' Select a link to see whether it is disabled, expired, or already reserved by a payment attempt.'
    elif intent['name'] == 'fee_summary':
        from backend.platform_fees import report as fee_report
        report = fee_report(db, user.merchant_id)
        if any(word in q for word in ['today', 'yesterday', 'week', 'month', '202']):
            raise HTTPException(422, 'Fee summaries currently cover all recorded dates')
        facts = [{'type':'allocation','id':a['id'],'reference':'allocation:'+a['id'],'status':'recorded','source_table':'connect_allocations','merchant_id':user.merchant_id,'url':'/payments?payment='+a['payment_intent_id']} for a in report['allocations'][:50]]
        def php(value):
            return f'PHP {value // 100:,}.{value % 100:02d}'
        answer = f"Your recorded simulated platform fees are {php(report['total_platform_fees'])}; retained fees after recorded reversals are {php(report['net_retained_platform_fees'])}. These are sandbox records."
        seller = sum(a['seller_amount'] for a in report['allocations']) - sum(c['seller_amount'] for c in report['compensations'])
        answer += f' Your net recorded merchant allocation is {php(seller)}; this does not establish bank settlement or profit.'
        steps = ['Open payment details for the gross payment, merchant allocation, refund and ledger evidence.']
    else:
        failed = intent['name'] == 'failed_payment_summary'
        refund = intent['name'] == 'refund_summary'
        if any(x in q for x in ['invoice','subscription','settlement','verification','webhook','allocation','automation']):
            raise HTTPException(422, 'Select the relevant record to explain this workflow')
        if not (failed or refund or any(x in q for x in ['payment', 'transaction', 'volume', 'sales', 'revenue', 'bayad', 'benta', 'receive', 'received'])):
            raise HTTPException(422, 'Ask about payment totals, failures, refunds, or select a record to explain')
        # Reject unsupported dates instead of silently answering all-time.
        import re
        yesterday = any(x in q for x in ['yesterday', 'kahapon'])
        today = any(x in q for x in ['today', 'ngayon'])
        if (yesterday and today) or re.search(r'\d{4}|\d{1,2}/\d|last |week|month|tomorrow|bukas|monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|june|july|august|september|october|november|december', q):
            raise HTTPException(422, 'Supported periods are all time, today and yesterday')
        model = Refund if refund else PaymentIntent
        stmt = select(model).where(model.merchant_id == user.merchant_id)
        if yesterday or today:
            day = now.astimezone(zone).date() - timedelta(days=int(yesterday))
            start = datetime.combine(day, time.min, zone).astimezone(timezone.utc)
            end = datetime.combine(day + timedelta(days=1), time.min, zone).astimezone(timezone.utc)
            stmt = stmt.where(model.created_at >= start, model.created_at < end)
            period = f'{day.isoformat()} ({body.timezone}); created_at interval [{start.isoformat()}, {end.isoformat()})'
        if refund:
            stmt = stmt.where(Refund.status == 'succeeded')
        if not refund:
            stmt = stmt.where(PaymentIntent.status == ('failed' if failed else 'succeeded'))
        filtered = stmt.subquery()
        count, total = db.execute(select(func.count(), func.coalesce(func.sum(filtered.c.amount), 0))).one()
        summary = {'count': count, 'amount_minor': total, 'currency': 'PHP', 'status': 'refunds' if refund else 'failed' if failed else 'succeeded'}
        rows = db.scalars(stmt.order_by(model.created_at.desc(), model.id).limit(50)).all()
        facts = [record('refund' if refund else 'payment', row) for row in rows]
        label = 'refunds' if refund else 'failed sandbox payments' if failed else 'successful sandbox payments'
        if count == 1:
            label = label.removesuffix('s')
        when = 'yesterday' if yesterday else 'today' if today else 'across all recorded dates'
        answer = f'You have {count} {label} recorded {when}, totaling PHP {total // 100:,}.{total % 100:02d}.'
        if not count:
            answer = f"No {label} recorded {when}."
        if failed:
            unknowns.append('No processor failure category is established by payment status. These are sandbox records.')
        if count > len(facts):
            unknowns.append('Evidence list is the latest 50 matching records; the aggregate includes all matches.')
        steps = ['Open Payments to inspect matching records.']
        if not count:
            unknowns.append('No matching records in this period; absence of records does not establish an external outcome.')
    display = ({'state': 'UNSUPPORTED_QUESTION', 'answer': answer, 'explanation': None}
               if unsupported_forecast else presentation(answer, summary, facts, q, body.context))
    answer = display['answer']
    return {'answer': answer, 'presentation': display, 'scope': 'authenticated merchant', 'intent': intent, 'summary': summary,
            'provider': 'local_deterministic', 'external_data_shared': False,
            'source': 'authenticated merchant database evidence', 'period': period,
            'computed_at': now, 'timezone': body.timezone, 'policy_version': VERSION,
            'facts': facts, 'rule_results': rules, 'recommendations': steps, 'unknowns': unknowns,
            'relationships': edges, 'classifications': ['FACT', 'RULE RESULT', 'HEURISTIC', 'UNKNOWN'],
            'prediction': None, 'read_only': True, 'livemode': False,
            'claims': ([{'classification':'FACT','reference':f['reference']} for f in facts]
                       + [{'classification':'RULE RESULT','text':r,'version':VERSION} for r in rules]
                       + [{'classification':'HEURISTIC','text':s} for s in steps]
                       + [{'classification':'UNKNOWN','text':s} for s in unknowns]),
            'workflow': {'goal':'Investigate the recorded outcome',
                         'current_state':facts[0]['status'] if facts and body.context else 'unsupported' if unsupported_forecast else 'aggregate',
                         'steps':steps, 'execution':'human oversight through existing authorized controls'},
            'constraints': ['Recommendations do not grant permissions.', 'No actions were executed.']}
