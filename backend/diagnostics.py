"""Read-only observations for CLI diagnostics; never print database credentials."""
import json
import os
from pathlib import Path
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app import engine


def database_report():
    root=Path(__file__).resolve().parents[1]
    config=Config(str(root/'alembic.ini'));config.set_main_option('script_location',str(root/'migrations'))
    expected=ScriptDirectory.from_config(config).get_current_head()
    result={'reachable':False,'dialect':engine.dialect.name,'expected_revision':expected,'applied_revision':None,'current':False}
    try:
        with engine.connect() as connection:
            connection.execute(text('SELECT 1'));result['reachable']=True
            result['applied_revision']=connection.scalar(text('SELECT version_num FROM alembic_version'))
            result['current']=result['applied_revision']==expected
            if engine.dialect.name=='postgresql':
                role=connection.execute(text('SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user')).one()
                result['restricted_runtime_role']=not any(role)
                protected=connection.execute(text("SELECT relname,relrowsecurity,relforcerowsecurity FROM pg_class WHERE relname IN ('payment_intents','ledger_entries','verification_cases','connected_accounts','automation_rules','api_credentials')")).all()
                result['rls_protected_tables']=len(protected)
                result['rls_enforced']=len(protected)==6 and all(row[1] and row[2] for row in protected)
    except Exception as error:result['error_type']=type(error).__name__
    if result['current']:
        try:
            from backend.app import Merchant
            from backend.inbox_worker import diagnostics
            merchants = [v.strip() for v in os.getenv('VELTRA_INBOX_MERCHANT_IDS', '').split(',') if v.strip()]
            with Session(engine) as db:
                if engine.dialect.name == 'sqlite': merchants = list(db.scalars(select(Merchant.id)))
                result['inbox_observations'] = [diagnostics(db, merchant) for merchant in merchants]
                result['inbox_scope_configured'] = bool(merchants) or engine.dialect.name == 'sqlite'
        except Exception as error: result['inbox_error_type'] = type(error).__name__
    return result


if __name__=='__main__':print(json.dumps(database_report(), default=str))
