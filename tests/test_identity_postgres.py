from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from backend.app import User, app, set_db_context
from backend.identity_api import VerificationCase, VerificationHistory
from test_postgres_rls import restricted_postgres

pytestmark = [pytest.mark.postgres, pytest.mark.security]


def test_identity_restricted_roles_rls_and_immutable_audit(restricted_postgres):
    factory = restricted_postgres
    with TestClient(app) as client:
        accounts = []
        for label in ('merchant', 'reviewer', 'other'):
            result = client.post('/v1/auth/register', json={'merchant_name': label,
                'email': f'{label}-{uuid4()}@example.test', 'password': 'synthetic-password-123'})
            assert result.status_code == 201, result.text
            accounts.append(result.json())
        merchant, reviewer, other = accounts
        auth = lambda account: {'Authorization': 'Bearer ' + account['access_token']}
        with factory() as db:
            set_db_context(db, merchant_id=reviewer['merchant_id'])
            db.scalar(select(User).where(User.merchant_id == reviewer['merchant_id'])).role = 'platform_reviewer'
            db.commit()
        submitted = client.post('/v1/identity/submit', headers=auth(merchant), json={
            'business_label': 'syn_business_pg', 'individual_reference': 'syn_person_pg',
            'ownership_reference': 'syn_owner_pg'})
        assert submitted.status_code == 200, submitted.text
        queue_path = '/v1/admin/identity?purpose=sandbox_capture'
        assert client.get(queue_path, headers=auth(other)).status_code == 403
        queue = client.get(queue_path, headers=auth(reviewer))
        assert queue.status_code == 200, queue.text
        assert merchant['merchant_id'] in [item['merchant_id'] for item in queue.json()]
        assert reviewer['merchant_id'] not in [item['merchant_id'] for item in queue.json()]
        case = client.get('/v1/admin/identity/' + merchant['merchant_id'] + '?purpose=sandbox_capture', headers=auth(reviewer))
        assert case.status_code == 200, case.text
        assert case.json()['history'][0]['state'] == 'PENDING'
        assert client.get('/v1/identity', headers=auth(other)).json()['state'] == 'NOT_STARTED'
        for action in ('assign', 'approve'):
            response = client.post(f"/v1/admin/identity/{merchant['merchant_id']}/review",
                headers=auth(reviewer), json={'action': action, 'reason': 'PostgreSQL verification review'})
            assert response.status_code == 200, response.text
        assert client.get('/v1/identity', headers=auth(merchant)).json()['state'] == 'VERIFIED'
        for table in ('verification_cases', 'verification_history'):
            with factory() as db:
                set_db_context(db, merchant_id=other['merchant_id'])
                assert db.execute(text(f'SELECT * FROM {table}')).all() == []
                with pytest.raises(DBAPIError):
                    if table == 'verification_cases':
                        db.add(VerificationCase(merchant_id=merchant['merchant_id']))
                    else:
                        db.add(VerificationHistory(merchant_id=merchant['merchant_id'], actor_id='forged',
                            actor_role='owner', previous_state='PENDING', resulting_state='VERIFIED', reason='forged'))
                    db.commit()
                db.rollback()
        with factory() as db:
            set_db_context(db, merchant_id=merchant['merchant_id'])
            with pytest.raises(DBAPIError):
                db.execute(text("UPDATE verification_history SET reason = 'tampered'"))
            db.rollback()
            set_db_context(db, merchant_id=merchant['merchant_id'])
            assert len(db.scalars(select(VerificationHistory)).all()) == 3
