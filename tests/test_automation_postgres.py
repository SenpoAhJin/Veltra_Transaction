from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import os
import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy import select,text
from sqlalchemy.exc import DBAPIError
from test_postgres_rls import restricted_postgres
from test_automation import setup_automation
from backend.app import set_db_context
from backend.automation_api import AutomationExecution

pytestmark=[pytest.mark.postgres,pytest.mark.security,pytest.mark.integration]


def test_automation_restricted_background_processes_execute_once(restricted_postgres):
    from fastapi.testclient import TestClient
    from backend.app import app
    factory=restricted_postgres
    with TestClient(app) as client:
        account=client.post('/v1/auth/register',json={'merchant_name':'Automation PostgreSQL','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        auth={'Authorization':'Bearer '+account['access_token']}
        merchant,post,row,rule=setup_automation(client,auth)
        assert post('/executions/'+row['id']+'/decision',{'decision':'approve','reason':'Background execution authorized'}).status_code==200
        env={**os.environ,'DATABASE_URL':os.environ['VELTRA_RLS_TEST_URL']}
        def worker():return subprocess.run([sys.executable,'-m','backend.automation_worker','--merchant',merchant,'--once'],env=env,capture_output=True,text=True,timeout=30)
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:worker(),range(2)))
        assert all(r.returncode==0 for r in results),[r.stderr for r in results]
        executions=client.get('/v1/automate',headers=auth).json()['executions']
        assert len(executions)==1 and executions[0]['status']=='succeeded'
        assert len(client.get('/v1/insights/forecasts',headers=auth).json())==1
        outsider=client.post('/v1/auth/register',json={'merchant_name':'Other','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        for table in ('automation_controls','automation_rules','automation_executions','automation_audit'):
            with factory() as db:
                set_db_context(db,merchant_id=outsider['merchant_id'])
                assert db.execute(text(f'SELECT * FROM {table}')).all()==[]
        for table in ('automation_rules','automation_audit'):
            with factory() as db:
                set_db_context(db,merchant_id=merchant)
                with pytest.raises(DBAPIError):db.execute(text(f'UPDATE {table} SET id=id'))
