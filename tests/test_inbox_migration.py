"""Upgrade a persisted legacy receipt without rewriting financial or source evidence."""
import os
import sqlite3
import subprocess
import sys
import pytest


def test_legacy_inbox_upgrade_preserves_payload_and_defaults(tmp_path):
    path = tmp_path / 'old-inbox.db'
    env = {**os.environ, 'DATABASE_URL': 'sqlite:///' + str(path)}
    def migrate(revision):
        result = subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', revision],env=env,capture_output=True,text=True)
        assert result.returncode == 0, result.stderr
    migrate('0019_synthetic_recurring_consent')
    with sqlite3.connect(path) as db:
        db.execute('DROP TABLE provider_event_inbox')
        db.execute('''CREATE TABLE provider_event_inbox (
            id VARCHAR(36) PRIMARY KEY, merchant_id VARCHAR(36) NOT NULL, attempt_id VARCHAR(36) NOT NULL,
            provider VARCHAR(32) NOT NULL, event_key VARCHAR(100) NOT NULL, payload TEXT NOT NULL,
            payload_hash VARCHAR(64) NOT NULL,status VARCHAR(32) NOT NULL,reason VARCHAR(80),
            duplicates INTEGER NOT NULL,created_at DATETIME NOT NULL,
            UNIQUE(merchant_id,provider,event_key))''')
        db.execute("INSERT INTO provider_event_inbox VALUES ('legacy','merchant','attempt','veltra_simulator','event','immutable source','hash','pending',NULL,2,'2026-12-16')")
    migrate('head')
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT payload,payload_hash,status,duplicates,attempt_count,replay_count,lease_token FROM provider_event_inbox').fetchone() == ('immutable source','hash','pending',2,0,0,None)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE provider_event_inbox SET status='invented'")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE provider_event_inbox SET status='leased'")


@pytest.mark.parametrize('config', [{'VELTRA_ENV':'production'},{'VELTRA_LIVE_PROCESSING':'true'}])
def test_startup_rejects_unapproved_activation(config):
    result = subprocess.run([sys.executable,'-c','import backend.app'],env={**os.environ,**config},capture_output=True,text=True)
    assert result.returncode != 0
    assert 'RuntimeError' in result.stderr
