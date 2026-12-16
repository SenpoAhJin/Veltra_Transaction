"""Upgrade the prior schema without replacing merchant records."""
import os
import sqlite3
import subprocess
import sys


def test_upgrade_from_previous_head_preserves_existing_merchant(tmp_path):
    database=tmp_path/'previous.db'
    env={**os.environ,'DATABASE_URL':'sqlite:///'+str(database)}
    def migrate(target):
        result=subprocess.run([sys.executable,'-m','alembic','upgrade',target],env=env,capture_output=True,text=True)
        assert result.returncode==0,result.stderr
    migrate('0014_security_controls')
    with sqlite3.connect(database) as db:
        # Historical 0001 imports current metadata. Reproduce the actual old schema.
        db.execute('DROP TABLE merchant_onboarding')
        db.execute("INSERT INTO merchants (id,name,created_at) VALUES ('upgrade-merchant','Existing Synthetic Merchant','2026-12-14')")
    migrate('head')
    with sqlite3.connect(database) as db:
        assert db.execute('SELECT name FROM merchants').fetchone()==('Existing Synthetic Merchant',)
        assert db.execute('SELECT count(*) FROM merchant_onboarding').fetchone()==(0,)
        assert db.execute('SELECT version_num FROM alembic_version').fetchone()==('0019_synthetic_recurring_consent',)
