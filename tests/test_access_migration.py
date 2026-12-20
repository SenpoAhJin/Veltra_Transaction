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
        assert db.execute('SELECT version_num FROM alembic_version').fetchone()==('0024_billing_notifications',)


def test_subscription_change_upgrade_from_0021_is_additive(tmp_path):
    database = tmp_path / 'billing-0021.db'
    env = {**os.environ, 'DATABASE_URL': 'sqlite:///' + str(database)}
    for target in ('0021_account_challenges', 'head'):
        result = subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', target],
            env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        with sqlite3.connect(database) as db:
            if target == '0021_account_challenges':
                assert not db.execute("SELECT name FROM sqlite_master WHERE name='subscription_changes'").fetchall()
                before = db.execute("SELECT sql FROM sqlite_master WHERE name IN ('invoices','subscriptions','invoice_line_items') ORDER BY name").fetchall()
                db.execute("INSERT INTO merchants (id,name,created_at) VALUES ('billing-upgrade','Synthetic preserved merchant','2026-12-20')")
            else:
                assert db.execute("SELECT name FROM merchants WHERE id='billing-upgrade'").fetchone() == ('Synthetic preserved merchant',)
                assert db.execute("SELECT sql FROM sqlite_master WHERE name IN ('invoices','subscriptions','invoice_line_items') ORDER BY name").fetchall() == before
                assert db.execute('SELECT count(*) FROM subscription_changes').fetchone() == (0,)
