"""Fresh and populated SQLite migration preserves invoice evidence and history."""
import os
import sqlite3
import subprocess
import sys
import pytest


def test_populated_0022_upgrade_preserves_invoice_and_enforces_immutable_notes(tmp_path):
    database=tmp_path/'credit-upgrade.db'
    env={**os.environ,'DATABASE_URL':'sqlite:///'+str(database)}
    def migrate(target):
        result=subprocess.run([sys.executable,'-m','alembic','upgrade',target],env=env,capture_output=True,text=True)
        assert result.returncode==0,result.stderr
    migrate('0022_subscription_changes')
    with sqlite3.connect(database) as db:
        assert not db.execute("SELECT name FROM sqlite_master WHERE name='credit_notes'").fetchall()
        db.execute("INSERT INTO merchants (id,name,created_at) VALUES ('m','Preserved merchant','2026-12-20')")
        db.execute("INSERT INTO users (id,merchant_id,email,password_hash,role,created_at) VALUES ('u','m','upgrade@example.test','not-a-credential','owner','2026-12-20')")
        db.execute("INSERT INTO customers (id,merchant_id,email,name,created_at) VALUES ('c','m','buyer@example.test','Buyer','2026-12-20')")
        db.execute("INSERT INTO invoices (id,merchant_id,customer_id,invoice_number,status,currency,subtotal,total,attempt_count,created_at) VALUES ('i','m','c','INV-KEPT','open','PHP',10000,10000,0,'2026-12-20')")
        before=db.execute('SELECT * FROM invoices').fetchall()
    migrate('head')
    with sqlite3.connect(database) as db:
        db.execute('PRAGMA foreign_keys=ON')
        assert db.execute('SELECT * FROM invoices').fetchall()==before
        assert db.execute('SELECT version_num FROM alembic_version').fetchone()==('0023_credit_notes',)
        insert="INSERT INTO credit_notes (id,merchant_id,invoice_id,customer_id,actor_id,number,amount,currency,reason,status,effect,idempotency_key,request_hash,created_at) VALUES (?,?,?,?,?, ?,?,'PHP','Service adjustment','issued','reduce_amount_due',?,'hash','2026-12-20')"
        db.execute(insert,('n','m','i','c','u','CN-KEPT',2500,'key'))
        db.commit()
        for statement in ("UPDATE credit_notes SET reason='changed'",'DELETE FROM credit_notes'):
            with pytest.raises(sqlite3.IntegrityError,match='immutable'):
                db.execute(statement)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(insert,('over','m','i','c','u','CN-OVER',7501,'other'))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(insert,('foreign','m','i','foreign','u','CN-FOREIGN',1,'foreign'))
        assert db.execute('SELECT count(*) FROM credit_notes').fetchone()==(1,)
    # Reconnect after the process migration and issuance, preserving persisted history.
    with sqlite3.connect(database) as db:
        assert db.execute('SELECT amount,number FROM credit_notes').fetchall()==[(2500,'CN-KEPT')]
