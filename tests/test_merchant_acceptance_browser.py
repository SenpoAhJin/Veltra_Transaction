"""Recorded wizard recovery, language guidance and populated responsive evidence."""
from pathlib import Path
from uuid import uuid4
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app, sign_in

pytestmark=[pytest.mark.mobile,pytest.mark.e2e]
SIZES=[(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)]


@pytest.mark.parametrize('width,height',SIZES)
def test_wizard_recovery_atomic_evidence_and_accessible_steps(browser_app,width,height):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height},has_touch=width<768)
    page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    target=Path('.artifacts/merchant-acceptance');target.mkdir(parents=True,exist_ok=True)
    def snap(name):
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),name
        page.screenshot(path=str(target/f'{name}-{width}.png'),full_page=True)
    def next_step():page.get_by_role('button',name='Next',exact=True).click()
    try:
        sign_in(page,url)
        headers={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        def get(path):return context.request.get(url+path,headers=headers).json()
        payment=context.request.post(url+'/v1/payment_intents',headers={**headers,'Idempotency-Key':uuid4().hex},data={'amount':100000,'description':'Synthetic wizard capture'}).json()
        assert context.request.post(url+'/v1/payment_intents/'+payment['id']+'/confirm',headers=headers,data={'payment_token':'tok_success'}).ok
        page.goto(url+'/disputes');snap('dispute-select')
        next_step();expect(page.locator('fieldset:visible')).to_contain_text('Synthetic wizard capture')
        next_step();page.get_by_label('Dispute Reason').select_option('duplicate');next_step()
        page.get_by_label('Dispute Amount (PHP)').fill('10.00');page.reload()
        expect(page.get_by_label('Dispute Amount (PHP)')).to_have_value('10.00')
        page.get_by_role('button',name='Back',exact=True).click()
        expect(page.get_by_label('Dispute Reason')).to_have_value('duplicate');next_step();next_step()
        expect(page.get_by_label('Synthetic Evidence')).to_be_visible();snap('dispute-evidence');next_step();snap('dispute-review')
        def lose_response(route):
            response=route.fetch();assert response.ok;route.abort('failed')
        page.route('**/v1/disputes',lose_response,times=1)
        page.get_by_role('button',name='Create Dispute',exact=True).click()
        expect(page.locator('.ops-feedback').filter(has_text='Could not reach Veltra')).to_be_visible()
        assert len(get('/v1/disputes'))==1
        page.reload();page.get_by_role('button',name='Create Dispute',exact=True).click()
        expect(page.get_by_role('button',name='Review Case',exact=True)).to_be_visible()
        cases=get('/v1/disputes');assert len(cases)==1 and len(cases[0]['evidence'])==1
        page.get_by_role('button',name='Review Case',exact=True).click()
        expect(page.get_by_role('dialog')).to_contain_text('Synthetic example receipt')
        for _ in range(6):
            page.keyboard.press('Tab')
            assert page.evaluate("document.activeElement.closest('dialog')!==null")
        page.keyboard.press('Escape');expect(page.get_by_role('dialog')).not_to_be_visible()
        expect(page.get_by_role('button',name='Review Case',exact=True)).to_be_focused()
        snap('dispute-recorded')
        page.goto(url+'/identity');next_step();next_step();page.reload()
        expect(page.get_by_label('Test Representative Information')).to_be_visible()
        next_step();next_step();snap('identity-review');next_step();snap('identity-submit')
        page.route('**/v1/identity/submit',lose_response,times=1)
        page.get_by_role('button',name='Submit For Review',exact=True).click()
        expect(page.locator('.ops-feedback').filter(has_text='Could not reach Veltra')).to_be_visible()
        page.reload();expect(page.locator('#content')).to_contain_text('Track Review: Pending')
        assert len(get('/v1/identity/history'))==1
        assert get('/v1/identity')['charge_capability']=='suspended';snap('identity-track')
        for route in ['payments','reconcile','identity','disputes','connect','billing','risk','automate','ask']:
            page.goto(url+'/'+route);page.get_by_text('Workflow Guidance',exact=True).click()
            language=page.get_by_label('Guidance Language');language.select_option('tl')
            expect(page.locator('main details').filter(has=language).locator('p')).to_have_attribute('lang','tl')
            language.select_option('mix');snap('guidance-'+route)
        assert errors==[]
    finally:context.close()


@pytest.mark.parametrize('role',['owner','finance','viewer','developer','privacy_officer','platform_reviewer','platform_admin','disabled'])
def test_identity_and_dispute_role_controls_match_recorded_states(browser_app,role):
    import sqlite3
    browser,url,work=browser_app;context=browser.new_context(viewport={'width':390,'height':844});page=context.new_page()
    try:
        sign_in(page,url);auth={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        me=context.request.get(url+'/v1/me',headers=auth).json()
        payment=context.request.post(url+'/v1/payment_intents',headers={**auth,'Idempotency-Key':uuid4().hex},data={'amount':1000}).json()
        assert context.request.post(url+'/v1/payment_intents/'+payment['id']+'/confirm',headers=auth,data={'payment_token':'tok_success'}).ok
        case=context.request.post(url+'/v1/disputes',headers=auth,data={'payment_intent_id':payment['id'],'processor_reference':'syn_'+uuid4().hex,'amount':1000,'reason':'Synthetic role matrix','evidence':[{'evidence_type':'receipt','description':'Synthetic role evidence'}]}).json()
        with sqlite3.connect(work/'browser.db') as db:db.execute('UPDATE users SET role=? WHERE merchant_id=?',(role,me['merchant_id']));db.commit()
        page.goto(url+'/disputes');expect(page.locator('#loading')).to_be_hidden()
        if role=='disabled':
            expect(page).to_have_url(__import__('re').compile(r'.*/access\?screen=signin.*'));assert context.request.get(url+'/v1/me',headers=auth).status==403;return
        expect(page.get_by_role('button',name='Review Case',exact=True)).to_be_visible()
        if role in ['owner','finance']:expect(page.get_by_label('Succeeded Payment')).to_be_visible()
        else:expect(page.get_by_label('Succeeded Payment')).to_have_count(0)
        page.get_by_role('button',name='Review Case',exact=True).click()
        expect(page.get_by_role('dialog')).to_contain_text('Synthetic role evidence')
        if role in ['owner','finance']:expect(page.get_by_label('Evidence Description')).to_be_visible()
        else:expect(page.get_by_label('Evidence Description')).to_have_count(0)
        page.keyboard.press('Escape');page.goto(url+'/identity')
        if role=='owner':expect(page.get_by_role('button',name='Next',exact=True)).to_be_visible()
        else:
            expect(page.get_by_role('button',name='Next',exact=True)).to_have_count(0)
            denied=context.request.post(url+'/v1/identity/submit',headers=auth,data={'business_label':'syn_business_role','individual_reference':'syn_person_role','ownership_reference':'syn_owner_role'})
            assert denied.status==403
        if role in ['viewer','developer','privacy_officer']:
            assert context.request.post(url+'/v1/disputes/'+case['id']+'/evidence',headers=auth,data={'evidence_type':'receipt','description':'Forbidden synthetic evidence'}).status==403
    finally:context.close()


def test_route_accessibility_observations_and_reflow(browser_app):
    import json
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':1440,'height':900});page=context.new_page()
    observations=[]
    try:
        sign_in(page,url);headers={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        link=context.request.post(url+'/v1/payment_links',headers=headers,data={'amount':100000,'description':'Synthetic accessibility checkout'}).json()
        bank=context.request.post(url+'/v1/payment_links',headers=headers,data={'amount':100000}).json()
        assert context.request.post(url+'/v1/checkout/'+bank['id']+'/pay',headers={'Idempotency-Key':uuid4().hex},data={'method_id':'bank_redirect','scenario':'success','payment_token':'tok_success'}).ok
        routes=['/','/payments','/access','/ask','/customers','/reconcile','/identity','/disputes','/billing','/connect','/risk','/insights','/automate','/security','/privacy','/administration','/developers','/payment-demo','/payment-links','/payment-methods','/checkout/'+link['id'],'/checkout/'+bank['id']+'/test-bank']
        for route in routes:
            if route=='/access':page.evaluate("localStorage.removeItem('veltra_token')")
            page.goto(url+route)
            page.wait_for_load_state('networkidle')
            if page.locator('#loading').count():expect(page.locator('#loading')).to_be_hidden()
            item={'route':route,'accessible_tree':page.locator('body').aria_snapshot(),'reflow':[]}
            item['small_targets']=page.evaluate("""()=>[...document.querySelectorAll('button,input,select,summary,a')].filter(e=>e.checkVisibility()&&!e.closest('[hidden]')).map(e=>({name:e.getAttribute('aria-label')||e.textContent||e.id,w:e.getBoundingClientRect().width,h:e.getBoundingClientRect().height})).filter(e=>e.w<24||e.h<24)""")
            item['contrast_findings']=page.evaluate(r"""()=>{
              const rgb=v=>(v.match(/[\d.]+/g)||[]).map(Number);
              const lum=c=>c.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
              const findings=[];
              for(const e of document.querySelectorAll('main *')){
                if(!e.checkVisibility()||e.closest('[hidden]')||!([...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())))continue;
                const style=getComputedStyle(e),fg=rgb(style.color);if(fg.length<3)continue;
                let bg=[255,255,255];const parents=[];let complex=false;for(let p=e;p;p=p.parentElement)parents.unshift(p);
                for(const p of parents){if(getComputedStyle(p).backgroundImage!=='none')complex=true;const c=rgb(getComputedStyle(p).backgroundColor);if(c.length<3)continue;const alpha=c[3]??1;bg=bg.map((v,i)=>c[i]*alpha+v*(1-alpha));}
                if(complex)continue;const a=lum(fg),b=lum(bg),ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05),size=parseFloat(style.fontSize),large=size>=24||(size>=18.66&&Number(style.fontWeight)>=700),required=large?3:4.5;
                if(ratio+.01<required)findings.push({text:e.textContent.trim().slice(0,100),ratio,required,color:style.color,background:bg});
              }return findings;
            }""")
            for width in [720,360]:
                page.set_viewport_size({'width':width,'height':900})
                item['reflow'].append({'layout_width':width,'overflow':page.evaluate('document.documentElement.scrollWidth>innerWidth')})
            page.set_viewport_size({'width':1440,'height':900});observations.append(item)
            if route=='/access':page.evaluate('(token)=>localStorage.setItem("veltra_token",token)',headers['Authorization'][7:])
        target=Path('.artifacts/merchant-acceptance');target.mkdir(parents=True,exist_ok=True)
        (target/'accessibility-observations.json').write_text(json.dumps({'scope':'Chromium accessible trees, target observations and 200/400 percent equivalent layout widths; manual browser zoom and screen-reader assessment remain required.','routes':observations},indent=2),encoding='utf-8')
        assert all(not r['overflow'] for item in observations for r in item['reflow'])
    finally:context.close()


@pytest.mark.parametrize('width',[390,1440])
def test_identity_recorded_review_state_visuals(browser_app,width):
    import sqlite3
    browser,url,work=browser_app;context=browser.new_context(viewport={'width':width,'height':900 if width==1440 else 844});page=context.new_page()
    target=Path('.artifacts/merchant-acceptance');target.mkdir(parents=True,exist_ok=True)
    try:
        sign_in(page,url);auth={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        merchant=context.request.get(url+'/v1/me',headers=auth).json()['merchant_id']
        reviewer=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Synthetic state reviewer','email':uuid4().hex+'@example.test','password':'synthetic-review-password-123'}).json()
        with sqlite3.connect(work/'browser.db') as db:db.execute("UPDATE users SET role='platform_reviewer' WHERE merchant_id=?",(reviewer['merchant_id'],));db.commit()
        def observe(state):
            page.goto(url+'/identity');expect(page.locator('#loading')).to_be_hidden()
            assert context.request.get(url+'/v1/identity',headers=auth).json()['state']==state
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.screenshot(path=str(target/f'identity-{state.lower()}-{width}.png'),full_page=True)
        def submit():
            ref=uuid4().hex
            response=context.request.post(url+'/v1/identity/submit',headers=auth,data={'business_label':'syn_business_'+ref,'individual_reference':'syn_person_'+ref,'ownership_reference':'syn_owner_'+ref})
            assert response.ok,response.text();observe('PENDING')
        def decide(action,state):
            response=context.request.post(url+'/v1/admin/identity/'+merchant+'/review',headers={'Authorization':'Bearer '+reviewer['access_token']},data={'action':action,'reason':'Synthetic recorded '+action,'requirements':['synthetic_ownership']})
            assert response.ok,response.text();observe(state)
        observe('NOT_STARTED');submit();decide('assign','UNDER_REVIEW');decide('request_information','ADDITIONAL_INFORMATION_REQUIRED')
        expect(page.locator('#content')).to_contain_text('Test Ownership Information')
        submit();decide('assign','UNDER_REVIEW');decide('reject','REJECTED')
        submit();decide('assign','UNDER_REVIEW');decide('approve','VERIFIED');decide('restrict','RESTRICTED');decide('reopen','ADDITIONAL_INFORMATION_REQUIRED')
        submit();decide('assign','UNDER_REVIEW');decide('approve','VERIFIED');decide('expire','EXPIRED')
    finally:context.close()
