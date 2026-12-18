"""Inventory registered UI routes and source contracts without reading database rows."""
from pathlib import Path
import json
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.engineering_inventory import inventory

OPERATIONS={'customers','disputes','reconcile','risk','insights','developers','billing','identity','connect','automate','administration','privacy','security'}
PURPOSE={
    '/':'Review recorded payment activity', '/payments':'Find payments and inspect saved financial evidence',
    '/access':'Sign in, register and orient a synthetic workspace', '/ask':'Read authorized evidence or educational explanations',
    '/customers':'Manage synthetic billing contacts', '/disputes':'Review and atomically create supported test card cases with initial evidence; append later evidence',
    '/reconcile':'Compare separately supplied synthetic evidence against recorded captures',
    '/risk':'Review deterministic rule flags and persisted relationships', '/insights':'Explore evidence-bound financial scenarios',
    '/developers':'Inspect API events and webhook delivery evidence', '/billing':'Manage catalog, invoices and renewals',
    '/identity':'Recover a guided synthetic verification draft and track recorded review requirements and capture restrictions',
    '/connect':'Manage test sellers, allocations, adjustments and simulated payouts',
    '/automate':'Approve bounded nonfinancial scenario automation', '/administration':'Authorized cross-merchant operational oversight',
    '/privacy':'Review permitted exports, requests, retention and holds', '/security':'Manage sign-in protection, sessions, keys and team access',
    '/payment-demo':'Guide a hosted test-payment demonstration', '/payment-links':'Create and manage hosted test checkout links',
    '/payment-methods':'Review and configure eligible synthetic methods', '/checkout/{link_id}':'Choose a test method and follow checkout progress',
    '/checkout/{link_id}/test-bank':'Complete a synthetic bank approval', '/docs':'Inspect developer API documentation',
    '/redoc':'Read developer API schemas', '/docs/oauth2-redirect':'Framework documentation redirect utility',
}


def audit():
    registered=inventory()['routes']
    result=[]
    for route in registered:
        path=route['path']
        if path not in PURPOSE:continue
        section=path.strip('/')
        stem=('operations' if section in OPERATIONS else 'workspace' if path in {'/','/payments','/ask'} else
              'test-bank' if path.endswith('/test-bank') else 'checkout' if path.startswith('/checkout/') else section)
        source=ROOT/'backend/ui'/f'{stem}.js'
        text=source.read_text(encoding='utf-8') if source.is_file() else ''
        if section in OPERATIONS:
            match=re.search(r'  async function '+section+r'\([^)]*\).*?(?=\n  (?:async )?function |\n  boot\(|\Z)',text,re.S)
            text=match.group() if match else text
        role=('customer with a test link' if path.startswith('/checkout/') else 'platform_admin' if section=='administration' else 'developer' if section in {'developers','docs','redoc','docs/oauth2-redirect'} else 'authenticated merchant; endpoint-specific mutation restrictions')
        result.append({
            **route,'primary_role':role,'purpose':PURPOSE[path], 'javascript':str(source.relative_to(ROOT)).replace('\\','/') if source.is_file() else None,
            'layout':'Existing responsive shared merchant shell' if section in OPERATIONS or stem=='workspace' else 'Dedicated checkout/access/developer view',
            'source_api_literals':sorted(set(re.findall(r"['\"](/v1/[^'\"\s]*)",text))),
            'source_field_labels':re.findall(r"(?:field|phpField|selectField)\('([^']+)'",text),
            'permission_boundary':'Backend session, tenant, role and scope enforcement remains authoritative; navigation grants no access.',
            'financial_consequences':'Synthetic records only. Existing API rules govern any capture, refund, allocation, import or payout mutation.',
            'empty_error_states':'Handler-specific empty messages, loading/status regions and shared API error handling; comprehensive state matrix remains open.',
            'technical_disclosure':'Native details where implemented; complete disclosure/role review remains open.',
            'responsive_acceptance':'Operations seven-width Chromium; before/after subset at 390 and 1440; see TEST_RESULTS.md for actual runs.',
            'screenshot_pattern':'.artifacts/business-workflows/{before,after}-'+section.replace('/','-')+'-{390,1440}.png' if section else 'Existing overview browser evidence',
            'priority':1 if section=='reconcile' else 2 if path=='/payments' else 3 if section=='identity' else 4,
            'remaining_acceptance':'Every role/state permutation, manual assistive technology, full contrast and zoom assessment, and independent visual acceptance are not established.',
        })
    return {'date':'2026-12-18','starting_commit':'b39ac44','route_count':len(result),'live_processing':False,
            'scope':'Code-derived route inventory with bounded browser evidence, not full application certification.', 'routes':result}


if __name__=='__main__':
    output=ROOT/'VELTRA_FULL_UI_AUDIT.json'
    output.write_text(json.dumps(audit(),indent=2)+'\n',encoding='utf-8')
    print('Wrote code-derived UI audit; no database rows inspected.')
