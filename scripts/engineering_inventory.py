"""Emit code-derived route/schema inventory without database access or row values."""
import json
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def inventory():
    from backend.app import Base, app
    from backend.governance_api import data_inventory
    classifications = {row['table']: row for row in data_inventory()}
    routes = []
    for route in app.routes:
        routes.append({'path': route.path, 'methods': sorted(getattr(route, 'methods', [])),
                       'handler': getattr(getattr(route, 'endpoint', None), '__module__', None),
                       'dependencies': [getattr(d.call, '__name__', 'unknown') for d in
                                        getattr(getattr(route, 'dependant', None), 'dependencies', [])]})
    tables = []
    for name, table in sorted(Base.metadata.tables.items()):
        category = classifications[name]['category']
        tables.append({'table': name, 'classification': category, 'owner': 'Veltra owner to assign accountable data owner',
            'purpose': {'credentials': 'Authenticate, authorize or bind consent', 'financial': 'Record and reconcile synthetic financial activity',
                        'synthetic_contact': 'Synthetic customer contact', 'operational': 'Operate and audit the sandbox'}[category],
            'controller_processor_role': 'Requires qualified review', 'retention_category': 'Unapproved; no automatic deletion',
            'access': 'Trusted backend scope; endpoint-specific authenticated roles; PostgreSQL policy where migrated',
            'export_eligibility': 'Explicit endpoint allowlist only; credentials excluded',
            'anonymization_eligibility': 'Synthetic name/email only with authorization and no active hold' if name == 'customers' else 'No general anonymization API',
            'deletion_restrictions': 'No automatic financial, authentication, audit or operational deletion',
            'legal_hold_dependency': 'Contact holds enforced; broader statutory hold policy requires qualified review',
            'audit_retention': 'No approved duration; existing immutable history retained',
            'columns': [{'name': c.name, 'type': str(c.type), 'nullable': c.nullable,
                         'foreign_keys': sorted(str(f.target_fullname) for f in c.foreign_keys)} for c in table.columns]})
    return {'schema_revision': '0024_billing_notifications', 'live_processing': False,
            'routes': sorted(routes, key=lambda r: (r['path'], r['methods'])), 'tables': tables,
            'python_modules': sorted(str(p.relative_to(ROOT)).replace('\\', '/') for package in ('backend','veltra') for p in (ROOT / package).glob('*.py')),
            'workers': ['backend.inbox_worker', 'backend.webhook_worker', 'backend.automation_worker', 'backend.service_worker'],
            'supervisors': ['veltra.cli (legacy local launcher)', 'backend.service_supervisor', 'compose.staging.yml'],
            'migrations': sorted(p.name for p in (ROOT / 'migrations' / 'versions').glob('*.py')),
            'ci_jobs': {str(p.relative_to(ROOT)).replace('\\', '/'): re.findall(r'^  ([A-Za-z0-9_-]+):', p.read_text().split('jobs:',1)[-1], re.MULTILINE)
                        for p in (ROOT / '.github' / 'workflows').glob('*.yml')},
            'ci_workflows': sorted(str(p.relative_to(ROOT)).replace('\\', '/') for p in (ROOT / '.github' / 'workflows').glob('*.yml'))}


if __name__ == '__main__':
    destination = ROOT / 'ENGINEERING_INVENTORY.json'
    result = inventory()
    destination.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(f"Wrote {len(result['routes'])} routes and {len(result['tables'])} table classifications; no database records read.")
