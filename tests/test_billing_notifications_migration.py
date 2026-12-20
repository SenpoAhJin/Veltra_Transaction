"""Populated pre-notification upgrade retains financial and event evidence."""
import os
import sqlite3
import subprocess
import sys
import pytest


def test_populated_0023_upgrade(tmp_path):
    path = tmp_path/'notifications.db'
    env = {**os.environ, 'DATABASE_URL': 'sqlite:///'+str(path)}
    def migrate(target):
        result = subprocess.run([sys.executable,'-m','alembic','upgrade',target],env=env,capture_output=True,text=True)
        assert result.returncode == 0,result.stderr
    migrate('0023_credit_notes')
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT name FROM sqlite_master WHERE name='billing_notifications'").fetchall() == []
        db.execute("INSERT INTO merchants (id,name,created_at) VALUES ('m','Preserved notification merchant','2026-12-20')")
        db.execute("INSERT INTO customers (id,merchant_id,email,name,created_at) VALUES ('c','m','upgrade@example.test','Synthetic buyer','2026-12-20')")
        db.execute("INSERT INTO invoices (id,merchant_id,customer_id,invoice_number,status,currency,subtotal,total,attempt_count,created_at) VALUES ('i','m','c','INV-KEPT','open','PHP',10000,10000,0,'2026-12-20')")
        db.execute("INSERT INTO outbox_events (id,merchant_id,event_type,payload,created_at) VALUES ('e','m','invoice.created','{}','2026-12-20')")
        before = db.execute('SELECT * FROM invoices').fetchall()
    migrate('head')
    with sqlite3.connect(path) as db:
        db.execute('PRAGMA foreign_keys=ON')
        assert db.execute('SELECT * FROM invoices').fetchall() == before
        assert db.execute('SELECT count(*) FROM outbox_events').fetchone() == (1,)
        assert db.execute('SELECT count(*) FROM billing_notifications').fetchone() == (0,)
        assert db.execute('SELECT version_num FROM alembic_version').fetchone() == ('0024_billing_notifications',)
        insert="""INSERT INTO billing_notifications
          (id,merchant_id,customer_id,source_event_id,notification_type,object_reference,invoice_id,template_version,transport,
          recipient,subject,body,status,attempt_count,next_attempt_at,created_at)
          VALUES ('n','m','c','e','invoice.created','INV-KEPT','i','en-v1','synthetic','c','Veltra','SYNTHETIC ONLY','pending',0,'2026-12-20','2026-12-20')"""
        db.execute(insert)
        db.commit()
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(insert.replace("'n'", "'duplicate'"))
        with pytest.raises(sqlite3.IntegrityError,match='immutable'):
            db.execute("UPDATE billing_notifications SET recipient='unrelated'")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(insert.replace("'n'", "'foreign'").replace("'e'", "'foreign-event'"))
