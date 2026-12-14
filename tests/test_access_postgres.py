"""Restricted-role onboarding RLS and a genuine concurrent registration conflict."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from backend.app import app, get_db, set_db_context
from test_postgres_rls import restricted_postgres

pytestmark = [pytest.mark.postgres, pytest.mark.security]


def test_orientation_rls_and_role_grants(restricted_postgres):
    with TestClient(app) as client:
        accounts = [client.post('/v1/auth/register',json={
            'merchant_name':'Synthetic Orientation', 'email':uuid4().hex+'@example.test',
            'password':'synthetic-postgres-password'}).json() for _ in range(2)]
        for account in accounts:
            assert 'merchant_id' in account
        with restricted_postgres() as db:
            flags=db.execute(text("SELECT rolbypassrls, rolsuper FROM pg_roles WHERE rolname=current_user")).one()
            assert flags == (False,False)
            set_db_context(db,merchant_id=accounts[1]['merchant_id'])
            assert db.execute(text('SELECT * FROM merchant_onboarding WHERE merchant_id=:id'),{'id':accounts[0]['merchant_id']}).all()==[]
            changed=db.execute(text('UPDATE merchant_onboarding SET completed=true WHERE merchant_id=:id'),{'id':accounts[0]['merchant_id']})
            assert changed.rowcount==0
        one={'Authorization':'Bearer '+accounts[0]['access_token']}
        two={'Authorization':'Bearer '+accounts[1]['access_token']}
        assert client.post('/v1/onboarding',headers=one,json={'action':'skip'}).json()['completed']
        assert not client.get('/v1/onboarding',headers=two).json()['completed']


def test_concurrent_registration_rolls_back_losing_merchant(restricted_postgres,monkeypatch):
    import backend.app as backend
    engine=create_engine(restricted_postgres.kw['bind'].url,pool_size=4)
    factory=sessionmaker(bind=engine,expire_on_commit=False)
    merchant_ids=[]
    def capture_merchant(conn,cursor,statement,parameters,context,executemany):
        if statement.startswith('INSERT INTO merchants '):
            merchant_ids.append(parameters['id'])
    event.listen(engine,'before_cursor_execute',capture_merchant)
    previous=app.dependency_overrides[get_db]
    def dependency():
        with factory() as db:yield db
    app.dependency_overrides[get_db]=dependency
    barrier=Barrier(2);original=backend.password_hash
    def competing_hash(password,*args,**kwargs):
        result=original(password,*args,**kwargs)
        barrier.wait(timeout=15)
        return result
    monkeypatch.setattr(backend,'password_hash',competing_hash)
    email=uuid4().hex+'@example.test'
    try:
        with TestClient(app) as client:
            def register(_):
                return client.post('/v1/auth/register',json={'merchant_name':'Concurrent Synthetic Merchant','email':email,'password':'synthetic-race-password'})
            with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(register,range(2)))
            assert sorted(r.status_code for r in responses)==[201,409], [r.text for r in responses]
            winner=next(r.json() for r in responses if r.status_code==201)
            assert client.get('/v1/me',headers={'Authorization':'Bearer '+winner['access_token']}).status_code==200
            with factory() as db:
                set_db_context(db,auth_lookup=True)
                rows=db.execute(text('SELECT merchant_id FROM users WHERE email=:email'),{'email':email}).all()
                assert rows==[(winner['merchant_id'],)]
            assert len(merchant_ids)==2
            for merchant_id in merchant_ids:
                with factory() as db:
                    set_db_context(db,merchant_id=merchant_id)
                    count=db.scalar(text('SELECT count(*) FROM merchants WHERE id=:id'),{'id':merchant_id})
                    assert count==int(merchant_id==winner['merchant_id'])
    finally:
        app.dependency_overrides[get_db]=previous
        engine.dispose()
