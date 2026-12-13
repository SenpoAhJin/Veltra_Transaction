import json
import os
import subprocess
import sys


def test_runtime_diagnostics_distinguish_empty_and_migrated_database(tmp_path):
    env={**os.environ,'DATABASE_URL':'sqlite:///'+str(tmp_path/'diagnostics.db')}
    command=[sys.executable,'-m','backend.diagnostics']
    before=subprocess.run(command,env=env,check=True,capture_output=True,text=True)
    report=json.loads(before.stdout)
    assert report['reachable'] and not report['current']
    assert report['error_type']=='OperationalError'
    subprocess.run([sys.executable,'-m','alembic','upgrade','head'],env=env,check=True,capture_output=True)
    after=json.loads(subprocess.run(command,env=env,check=True,capture_output=True,text=True).stdout)
    assert after['reachable'] and after['current']
    assert after['applied_revision']==after['expected_revision']
