"""Guided merchant workflows against real Chromium and isolated sandbox APIs."""
from pathlib import Path
from uuid import uuid4

import pytest
import subprocess
from playwright.sync_api import sync_playwright, expect
from test_mobile import browser_app, sign_in


def test_ask_education_is_explicit_and_read_only(client,auth):
    for question in ['What does reconciliation mean?', 'Ano ang reconciliation?', 'Paano mag reconcile?', 'How can I create a test payment?', 'Paano gumawa ng test payment?', 'What is a platform fee?']:
        response=client.post('/v1/intelligence/ask',headers=auth,json={'question':question})
        assert response.status_code==200,response.text
        answer=response.json()
        assert answer['presentation']['state']=='EDUCATIONAL'
        assert answer['facts']==[] and answer['summary'] is None and answer['read_only']
        assert answer['external_data_shared'] is False and answer['livemode'] is False
        assert 'no record lookup' in answer['source']
    question={'question':"Why can't I capture test payments?"}
    answer=client.post('/v1/intelligence/ask',headers=auth,json=question).json()
    assert 'legacy test capture access' in answer['answer'] and answer['facts']==[]
    submitted=client.post('/v1/identity/submit',headers=auth,json={'business_label':'syn_business_education','individual_reference':'syn_person_education','ownership_reference':'syn_owner_education'})
    assert submitted.status_code==200,submitted.text
    answer=client.post('/v1/intelligence/ask',headers=auth,json=question).json()
    assert answer['presentation']['state']=='ANSWER_AVAILABLE'
    assert 'temporarily restricted' in answer['answer'] and len(answer['facts'])==1
    assert answer['read_only'] and answer['classifications']==['FACT']


def test_exact_php_and_bounded_csv():
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        page.add_script_tag(path=str(Path('backend/ui/presentation.js').resolve()))
        for value,units in [('900',90000),('0.01',1),('1.1',110),('100000000.00',10000000000),('0001.00',100)]:
            assert page.evaluate('(v)=>VeltraUI.phpInput(v)',value)==units
            assert page.evaluate('(v)=>VeltraUI.phpInput(VeltraUI.phpDecimal(v))',units)==units
        for value in ['0','-1','1.001','1e3','1,000','NaN','Infinity','100000000.01','.50','1.','']:
            assert page.evaluate('(v)=>{try{VeltraUI.phpInput(v);return false;}catch{return true;}}',value)
        assert page.evaluate("VeltraUI.phpInput('0',true)")==0
        csv='\ufeffrecord,payment,amount_php\r\n"row,1","payment""test",900.01\r\n'
        assert page.evaluate('(v)=>VeltraUI.settlementCSV(v)',csv)['rows']==[['row,1','payment"test','900.01']]
        for csv in ['a,a\n1,2','a,b\n1','a,b\n"unfinished,2','a,b\n"ok"bad,2','a,b\n'+('1,2\n'*1001),'x'*1048577]:
            assert page.evaluate('(v)=>{try{VeltraUI.settlementCSV(v);return false;}catch{return true;}}',csv)
        browser.close()


def test_guided_reconciliation_preview_import_and_identity(browser_app):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':390,'height':844})
    page=context.new_page();page.on('dialog',lambda dialog:dialog.accept())
    try:
        sign_in(page,url)
        headers={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        def post(path,body,key=None):
            response=context.request.post(url+path,data=body,headers={**headers,**({'Idempotency-Key':key} if key else {})})
            assert response.ok,response.text()
            return response.json()
        payment=post('/v1/payment_intents',{'amount':90000,'description':'Guided Test Capture'},str(uuid4()))
        post('/v1/payment_intents/'+payment['id']+'/confirm',{'payment_token':'tok_success'})
        bank_link=post('/v1/payment_links',{'amount':90000,'description':'Unsupported Bank Dispute'})
        bank_payment=post('/v1/checkout/'+bank_link['id']+'/pay',{'payment_token':'tok_success','method_id':'bank_transfer','scenario':'success'},str(uuid4()))
        assert post('/v1/checkout/'+bank_link['id']+'/actions',{'action':'recover'})['status']=='succeeded'
        page.goto(url+'/disputes')
        expect(page.get_by_label('Succeeded Payment').locator('option')).to_have_count(1)
        assert page.get_by_label('Succeeded Payment').input_value()==payment['id']
        rejected=context.request.post(url+'/v1/disputes',headers=headers,data={'payment_intent_id':bank_payment['id'],'processor_reference':'syn_unsupported','amount':100,'reason':'Synthetic bank case'})
        assert rejected.status==409
        page.goto(url+'/reconcile')
        expect(page.locator('#content')).to_contain_text('Nothing has been reconciled yet.')
        expect(page.get_by_label('Unique Source ID')).not_to_be_visible()
        for scenario,count in [('mismatch','mismatch_count'),('duplicate','duplicate_count'),('missing','missing_count')]:
            page.get_by_label('Test Comparison Scenario').select_option(scenario)
            page.get_by_role('button',name='Generate A Test Settlement',exact=True).click()
            expect(page.get_by_role('heading',name='Review Import',exact=True)).to_be_visible()
            page.get_by_role('button',name='Confirm Test Import',exact=True).click()
            expect(page.get_by_role('heading',name='Review Import',exact=True)).not_to_be_visible()
            batches=context.request.get(url+'/v1/settlements',headers=headers).json()
            assert any(b[count]==1 for b in batches)
        csv='record,payment,amount_php\nfile-example,'+payment['id']+',900.00\n'
        page.get_by_label('Choose A Test File').set_input_files({'name':'synthetic.csv','mimeType':'text/csv','buffer':csv.encode()})
        page.get_by_role('button',name='Preview Test Records',exact=True).click()
        expect(page.locator('#content')).to_contain_text('Total ₱900.00')
        before=len(context.request.get(url+'/v1/settlements',headers=headers).json())
        page.get_by_role('button',name='Confirm Test Import',exact=True).dblclick()
        expect(page.get_by_role('heading',name='Review Import',exact=True)).not_to_be_visible()
        assert len(context.request.get(url+'/v1/settlements',headers=headers).json())==before+1
        # Re-selecting identical normalized evidence after reload uses the same source.
        page.reload()
        page.get_by_label('Choose A Test File').set_input_files({'name':'same-evidence.csv','mimeType':'text/csv','buffer':csv.encode()})
        page.get_by_role('button',name='Preview Test Records',exact=True).click()
        page.get_by_role('button',name='Confirm Test Import',exact=True).click()
        expect(page.get_by_role('heading',name='Review Import',exact=True)).not_to_be_visible()
        assert len(context.request.get(url+'/v1/settlements',headers=headers).json())==before+1
        target=Path('.artifacts/business-workflows');target.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(target/'reconciliation-390.png'),full_page=True)
        page.goto(url+'/identity')
        expect(page.locator('#content')).to_contain_text('legacy simulation access')
        assert page.locator('#content input[type=text]').count()==0
        for _ in range(5):page.get_by_role('button',name='Next',exact=True).click()
        page.get_by_role('button',name='Submit For Review',exact=True).click()
        expect(page.locator('#content')).to_contain_text('Test payment capture is temporarily restricted.')
        state=context.request.get(url+'/v1/identity',headers=headers).json()
        assert state['enrolled'] and state['business_label'].startswith('syn_business_')
        page.screenshot(path=str(target/'identity-390.png'),full_page=True)
    finally:
        context.close()


@pytest.mark.parametrize('role,can_import',[('finance',True),('viewer',False),('developer',False),('privacy_officer',False)])
def test_reconciliation_role_controls_match_backend(browser_app,role,can_import):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':390,'height':844})
    page=context.new_page()
    try:
        sign_in(page,url)
        owner={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        email=uuid4().hex+'@example.test';password='synthetic-role-password-123'
        response=context.request.post(url+'/v1/security/members',headers=owner,data={
            'email':email,'password':password,'role':role,'reason':'Synthetic workflow acceptance'})
        assert response.status==201,response.text()
        session=context.request.post(url+'/v1/auth/login',data={'email':email,'password':password})
        assert session.ok,session.text()
        token=session.json()['access_token']
        page.evaluate('(token)=>localStorage.setItem("veltra_token",token)',token)
        page.goto(url+'/reconcile')
        expect(page.locator('#loading')).to_be_hidden()
        expect(page.locator('#error')).to_be_hidden()
        generate=page.get_by_role('button',name='Generate A Test Settlement',exact=True)
        if can_import:
            expect(generate).to_be_visible()
        else:
            expect(generate).to_have_count(0)
            response=context.request.post(url+'/v1/settlements/import',headers={'Authorization':'Bearer '+token},data={
                'source_id':'forbidden-test','rows':[{'external_id':'test','payment_intent_id':str(uuid4()),'amount':100}]})
            assert response.status==403
        if role=='developer':
            page.get_by_text('Developer JSON Import',exact=True).click()
            expect(page.get_by_role('button',name='Import Settlement Batch',exact=True)).to_be_disabled()
        if role=='viewer':
            expect(page.get_by_text('Developer JSON Import',exact=True)).not_to_be_visible()
    finally:
        context.close()


@pytest.mark.parametrize('width,height',[(390,844),(1440,900)])
def test_before_after_screenshots_from_real_application(browser_app,width,height):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height})
    page=context.new_page()
    target=Path('.artifacts/business-workflows');target.mkdir(parents=True,exist_ok=True)
    try:
        sign_in(page,url)
        headers={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        payment=context.request.post(url+'/v1/payment_intents',headers={**headers,'Idempotency-Key':str(uuid4())},data={'amount':100000,'description':'Screenshot Test Payment'}).json()
        assert context.request.post(url+'/v1/payment_intents/'+payment['id']+'/confirm',headers=headers,data={'payment_token':'tok_success'}).ok
        def recorded(path,body,key=None):
            response=context.request.post(url+path,headers={**headers,**({'Idempotency-Key':key} if key else {})},data=body)
            assert response.ok,response.text()
            return response.json()
        customer=recorded('/v1/customers',{'name':'Synthetic acceptance buyer','email':'acceptance@example.test'})
        link=recorded('/v1/payment_links',{'amount':100000,'description':'Populated fee and allocation evidence'})
        recorded('/v1/checkout/'+link['id']+'/pay',{'payment_token':'tok_success'},str(uuid4()))
        recorded('/v1/disputes',{'payment_intent_id':payment['id'],'processor_reference':'syn_'+uuid4().hex,'amount':10000,'reason':'Synthetic screenshot case','evidence':[{'evidence_type':'receipt','description':'Synthetic initial evidence'}]})
        recorded('/v1/settlements/import',{'source_id':'syn_'+uuid4().hex,'rows':[{'external_id':'row','payment_intent_id':payment['id'],'amount':100000}]})
        recorded('/v1/risk/rules',{'rule_key':'synthetic_review','name':'Synthetic amount review','rule_type':'amount_threshold','threshold':50000,'window_minutes':0,'points':50,'enabled':True})
        recorded('/v1/risk/assessments',{'payment_intent_id':payment['id']})
        recorded('/v1/automate/rules',{'rule_key':'synthetic_scenario','trigger':'payment_intent.succeeded','minimum_amount':0,'horizon_days':7,'enabled':True,'reason':'Synthetic screenshot policy'})
        recorded('/v1/automate/enqueue',{})
        product=recorded('/v1/products',{'name':'Synthetic screenshot product'})
        price=recorded('/v1/prices',{'product_id':product['id'],'unit_amount':100000,'interval':'one_time'})
        recorded('/v1/invoices',{'customer_id':customer['id'],'lines':[{'price_id':price['id'],'quantity':1}]},str(uuid4()))
        recorded('/v1/identity/submit',{'business_label':'syn_business_screenshot','individual_reference':'syn_person_screenshot','ownership_reference':'syn_owner_screenshot'})
        baseline={name:subprocess.check_output(['git','show','b39ac44:backend/ui/'+name]) for name in ['operations.js','navigation.js','presentation.js','branding.js','workspace.js','workspace.html']}
        def original(route):
            name=route.request.url.rsplit('/',1)[-1]
            route.fulfill(status=200,body=baseline[name],content_type='application/javascript')
        for name in baseline:
            if name.endswith('.js'):page.route('**/assets/'+name,original)
        routes=['reconcile','payments','identity','disputes','billing','connect','risk','insights','automate','security','privacy','administration','developers','ask','payment-demo','payment-links','payment-methods']
        for stage in ['before','after']:
            if stage=='after':page.unroute_all()
            for route in routes:
                page.goto(url+'/'+route)
                if page.locator('#loading').count():expect(page.locator('#loading')).to_be_hidden()
                if page.locator('#error').count():expect(page.locator('#error')).to_be_hidden()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(route,stage,width)
                page.screenshot(path=str(target/f'{stage}-{route}-{width}.png'),full_page=True)
    finally:
        context.close()
