from pathlib import Path
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app, sign_in

pytestmark=[pytest.mark.mobile,pytest.mark.e2e]


@pytest.mark.parametrize('width,height',[(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)])
def test_intelligence_real_search_context_and_mobile(browser_app,width,height):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height})
    page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        sign_in(page,url)
        expect(page.locator('#sidebar a[aria-current]')).to_have_count(1)
        expect(page.locator('#sidebar a[href="/administration"]')).to_be_hidden()
        if width>=768:
            toggle=page.get_by_role('button',name='Collapse Navigation',exact=True)
            toggle.click()
            expect(page.locator('#sidebar')).to_have_attribute('inert','')
            page.set_viewport_size({'width':390,'height':844})
            expect(page.get_by_role('button',name='Expand Navigation',exact=True)).to_have_count(0)
            assert page.locator('#sidebar').evaluate('(n)=>!n.inert')
            page.set_viewport_size({'width':width,'height':height})
            page.get_by_role('button',name='Collapse Navigation',exact=True).click()
            expect(page.get_by_role('button',name='Expand Navigation',exact=True)).to_have_attribute('aria-expanded','false')
            page.get_by_role('button',name='Expand Navigation',exact=True).click()
            assert page.locator('#sidebar').evaluate('(n)=>!n.inert')
        expect(page.locator('.workspace-hero .assistant')).to_be_visible()
        expect(page.locator('#chart')).to_be_hidden()
        page.get_by_text('View Payment Activity Chart',exact=True).click()
        expect(page.locator('#chart')).to_be_visible()
        token=page.evaluate("localStorage.getItem('veltra_token')")
        r=context.request.post(url+'/v1/payment_intents',headers={'Authorization':'Bearer '+token,'Idempotency-Key':'browser-intelligence'},data={'amount':12345,'description':'Synthetic evidence <img src=x onerror=alert(1)>'})
        assert r.status==201;rid=r.json()['id']
        page.locator('#workspace-search').fill(rid);page.locator('#workspace-search-form button').click()
        expect(page.locator('#workspace-search-results')).to_contain_text('Synthetic evidence')
        assert page.locator('#workspace-search-results img').count()==0
        page.locator('#workspace-search-results a').click()
        expect(page.locator('#page-title')).to_have_text('Ask Veltra')
        expect(page.locator('#sidebar a[aria-current]')).to_have_count(1)
        expect(page.locator('#sidebar a[href="/ask"]')).to_have_attribute('aria-current','page')
        page.locator('#ask-form button').click()
        expect(page.locator('#answer')).to_contain_text('still needs a payment method')
        page.get_by_text('View Details',exact=True).click()
        expect(page.locator('#answer')).to_contain_text('PHP 123.45')
        expect(page.locator('#answer a')).to_have_attribute('href','/payments?record='+rid)
        assert page.locator('#answer img').count()==0
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        target=Path(__file__).resolve().parents[1]/'.artifacts/intelligence-browser';target.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(target/f'ask-{width}.png'),full_page=True)
        page.locator('#answer a').click()
        expect(page.locator('#detail-dialog')).to_be_visible()
        page.locator('.payment-technical summary').click()
        expect(page.locator('.payment-technical')).to_contain_text(rid)
        assert not errors,errors
    finally:context.close()


@pytest.mark.parametrize('width,height',[(320,720),(390,844),(1440,900)])
def test_structured_cards_safety_history_and_errors(browser_app,width,height):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height})
    page=context.new_page()
    try:
        sign_in(page,url)
        page.locator('#question').fill('Payments today')
        page.locator('#ask-form button').click()
        expect(page.locator('.intelligence-main')).to_contain_text('No successful sandbox payments recorded today.')
        expect(page.locator('.intelligence-metrics')).to_have_count(0)
        expect(page.locator('#answer')).to_contain_text('Your current sandbox records')
        assert page.locator('.intelligence-answer-card').get_attribute('data-state')=='NO_MATCHING_RECORDS'
        assert not page.locator('#answer .intelligence-label').count()
        assert 'UNKNOWN' not in page.locator('#answer').inner_text()
        expect(page.locator('#answer pre')).to_have_count(0)
        payload={'answer':'<img src=x onerror=alert(1)>','summary':{'count':51,'amount_minor':9007199254740991,'currency':'PHP'},'facts':[{'type':'payment','status':'failed','reference':'<script>bad</script>','url':'javascript:alert(1)'}],'unknowns':['Cause Unknown'],'recommendations':['Inspect Evidence'],'rule_results':[],'relationships':[],'period':'all time','provider':'local_deterministic'}
        page.route('**/v1/intelligence/ask',lambda route:route.fulfill(json=payload))
        page.locator('#question').fill('Failed payments')
        page.locator('#ask-form button').click()
        expect(page.locator('.intelligence-answer-card').first).to_contain_text('PHP 90,071,992,547,409.91')
        expect(page.locator('.intelligence-history')).to_be_visible()
        assert page.locator('#answer img, #answer script, #answer a[href^="javascript:"]').count()==0
        page.get_by_text('View Details',exact=True).first.focus()
        page.keyboard.press('Enter')
        expect(page.locator('.intelligence-answer-card').first).to_contain_text('<script>bad</script>')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        payload.clear();payload['answer']='Malformed'
        page.locator('#ask-form button').click()
        expect(page.locator('#answer [role="alert"]')).to_contain_text('Could Not Be Displayed Safely')
        expect(page.locator('#ask-form button')).to_be_enabled()
    finally:
        context.close()


@pytest.mark.parametrize('width,height', [(390,844),(1440,900)])
def test_response_policy_states_and_missing_money(browser_app, width, height):
    browser, url, _ = browser_app
    context = browser.new_context(viewport={'width':width,'height':height})
    page = context.new_page()
    try:
        sign_in(page,url)
        page.locator('#question').fill('Predict revenue next month')
        page.locator('#ask-form button').click()
        expect(page.locator('.intelligence-main')).to_contain_text("enough reliable data")
        expect(page.locator('.intelligence-metrics')).to_have_count(0)
        for state in ['ANSWER_AVAILABLE','NO_MATCHING_RECORDS','INSUFFICIENT_EVIDENCE','UNSUPPORTED_QUESTION','TEMPORARILY_UNAVAILABLE']:
            result = page.evaluate("""state => {
                const r={answer:'A concise answer.', presentation:{state,answer:'A concise answer.',explanation:null},facts:[{type:'payment',status:'processing',url:'//evil.test/payments'}],unknowns:[],recommendations:[],rule_results:[],relationships:[]};
                const card=IntelligenceUI.IntelligenceAnswerCard(r);
                document.querySelector('#answer').replaceChildren(card);
                return {state:card.dataset.state,text:card.innerText,metrics:card.querySelectorAll('.intelligence-metric').length,links:card.querySelectorAll('a').length,empty:[...card.querySelectorAll('.intelligence-section')].some(n=>!n.childNodes.length)};
            }""", state)
            assert result['state'] == state
            assert result['text'].split() == 'A concise answer. View Details'.split()
            assert result['metrics'] == 0 and result['links'] == 0 and not result['empty']
            assert page.locator('.intelligence-main').count()==1
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.screenshot(path=str(Path(__file__).resolve().parents[1]/f'.artifacts/intelligence-browser/compact-{width}.png'),full_page=True)
    finally:
        context.close()


@pytest.mark.parametrize('width,height', [(390,844),(1440,900)])
def test_real_financial_answer_and_material_limitation(browser_app, width, height):
    browser, url, _ = browser_app
    context = browser.new_context(viewport={'width':width,'height':height})
    page = context.new_page()
    try:
        sign_in(page,url)
        token = page.evaluate("localStorage.getItem('veltra_token')")
        headers = {'Authorization':'Bearer '+token,'Idempotency-Key':'natural-answer'}
        created = context.request.post(url+'/v1/payment_intents',headers=headers,data={'amount':245001}).json()
        rid = created['id']
        assert context.request.post(url+'/v1/payment_intents/'+rid+'/confirm',headers=headers,data={'payment_token':'tok_success'}).status == 200
        page.locator('#question').fill('How much did I receive today?')
        page.locator('#ask-form button').click()
        expect(page.locator('.intelligence-main')).to_contain_text('PHP 2,450.01')
        card = page.locator('.intelligence-answer-card').first
        assert card.inner_text().count('2,450.01') == 1
        assert card.get_attribute('data-state') == 'ANSWER_AVAILABLE'
        assert 'FACT' not in card.inner_text() and 'UNKNOWN' not in card.inner_text()
        expect(card.locator('a')).to_have_attribute('href','/payments?record='+rid)
        assert card.locator('.intelligence-metrics').count() == 0
        page.screenshot(path=str(Path(__file__).resolve().parents[1]/f'.artifacts/intelligence-browser/total-{width}.png'),full_page=True)
        page.goto(url+'/ask?type=payment&record='+rid)
        page.locator('#ask-form button').click()
        expect(page.locator('.intelligence-main')).to_contain_text('was successfully recorded')
        expect(page.locator('.intelligence-metrics')).to_contain_text('PHP 2,450.01')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    finally:
        context.close()
