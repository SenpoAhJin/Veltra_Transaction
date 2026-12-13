"""Tenant-scoped automation process. No financial mutation action exists."""
import argparse
from datetime import timedelta,timezone
import time
from uuid import uuid4

from sqlalchemy import or_,select
from backend.app import InsightIn, SessionLocal, User, set_db_context, utcnow
from backend.automation_api import AutomationExecution, AutomationRule, audit, enqueue, latest_rules, lock_control
from backend.graph_insights_api import create_forecast

MAX_ATTEMPTS=3


def aware(value):return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


def claim(factory,merchant):
    with factory() as db:
        set_db_context(db,merchant_id=merchant)
        control=lock_control(db,merchant)
        if control.stopped:return None
        enqueue(db,merchant)
        now=utcnow()
        candidates=db.scalars(select(AutomationExecution).where(AutomationExecution.merchant_id==merchant,
            AutomationExecution.status.in_(['ready','retry','running'])).order_by(AutomationExecution.created_at).with_for_update()).all()
        for row in candidates:
            if row.status=='running' and aware(row.lease_until)>now:continue
            if aware(row.next_attempt_at)>now:continue
            if not row.approved_by:continue
            if row.attempts>=MAX_ATTEMPTS:
                row.status='failed';row.lease_token=None;row.lease_until=None;continue
            rule=db.get(AutomationRule,row.rule_id)
            current=next((r for r in latest_rules(db,merchant) if r.rule_key==rule.rule_key),None)
            if not current or current.id!=rule.id or not rule.enabled:
                row.status='canceled';audit(db,merchant,row.id,'automation-worker','worker','Policy version superseded',{}, {'status':'canceled'});continue
            row.status='running';row.lease_token=str(uuid4());row.lease_until=now+timedelta(seconds=60);row.attempts+=1
            result=(row.id,row.lease_token);db.commit();return result
        db.commit();return None


def execute(factory,merchant,execution_id,token):
    with factory() as db:
        set_db_context(db,merchant_id=merchant)
        control=lock_control(db,merchant)
        row=db.scalar(select(AutomationExecution).where(AutomationExecution.merchant_id==merchant,AutomationExecution.id==execution_id).with_for_update())
        if not row or row.status!='running' or row.lease_token!=token or aware(row.lease_until)<=utcnow():return False
        if control.stopped:
            row.status='ready';row.lease_token=None;row.lease_until=None;db.commit();return False
        rule=db.get(AutomationRule,row.rule_id)
        current=next((r for r in latest_rules(db,merchant) if r.rule_key==rule.rule_key),None)
        if not current or current.id!=rule.id or not rule.enabled:
            row.status='canceled';db.commit();return False
        try:
            # Nested transaction isolates failed action writes. create_forecast is passed
            # a session facade whose commit only flushes, keeping effect+result atomic.
            class AtomicSession:
                def __getattr__(self,name):return getattr(db,name)
                def commit(self):db.flush()
            with db.begin_nested():
                actor=User(id='automation-worker',merchant_id=merchant,role='worker')
                if rule.action!='generate_scenario':raise ValueError('Action outside allowlist')
                result=create_forecast(InsightIn(horizon_days=rule.horizon_days),actor,AtomicSession())
            row.result_id=result['id'];row.status='succeeded';row.last_error=None
            audit(db,merchant,row.id,'automation-worker','worker','Approved scenario generated',{'status':'running'},{'status':'succeeded','result_id':row.result_id})
        except Exception as error:
            row.status='failed' if row.attempts>=MAX_ATTEMPTS else 'retry'
            # Keep exception text out of merchant logs: it may contain driver details.
            row.last_error=type(error).__name__;row.next_attempt_at=utcnow()+timedelta(seconds=2**row.attempts)
            audit(db,merchant,row.id,'automation-worker','worker','Action failed',{'status':'running'},{'status':row.status,'error':row.last_error})
        row.lease_token=None;row.lease_until=None;db.commit();return row.status=='succeeded'


def process_once(factory,merchant):
    claimed=claim(factory,merchant)
    return execute(factory,merchant,*claimed) if claimed else False


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--merchant',required=True);parser.add_argument('--once',action='store_true');args=parser.parse_args()
    while True:
        process_once(SessionLocal,args.merchant)
        if args.once:return
        time.sleep(1)


if __name__=='__main__':main()
