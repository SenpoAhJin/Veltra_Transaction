'use strict';
// Guided UI from the supplied patch. Financial records remain server-authoritative.
(() => {
  const $ = selector => document.querySelector(selector);
  const token = () => localStorage.getItem('veltra_token') || '';
  const stateKey = () => 'veltra_fee_demo_' + token().slice(-16);
  let state = null, paymentId = null, authenticated = false, preparing = false, refreshing = false;
  let merchant = null, generation = 0;
  const canMutate = () => authenticated && ['owner','finance','platform_admin'].includes(merchant?.role);
  const currency = amount => Number.isSafeInteger(amount) ? '\u20b1' + (amount/100).toLocaleString('en-PH',{minimumFractionDigits:2,maximumFractionDigits:2}) : 'Not Available';
  const displayStatus = value => String(value || 'Pending').replaceAll('_',' ').replace(/\b[a-z]/g,m=>m.toUpperCase());
  const eventLabels = {'product_created':'Product Created','checkout_link_generated':'Checkout Link Generated','payment_submitted':'Payment Submitted','payment_intent.succeeded':'Payment Confirmed','payment_intent.payment_failed':'Payment Declined','payment_intent.failed':'Payment Declined','payment_intent.processing':'Payment Processing','payment_intent.requires_action':'Additional Test Action Required','connect.allocated':'Platform Fee And Merchant Allocation Recorded','receipt.generated':'Receipt Available','refund.succeeded':'Refund Processed','settlement_simulated':'Settlement Simulated'};
  const feedback = (selector,message,error=false) => {const el=$(selector);el.textContent=message;el.dataset.error=String(error);};
  const parsedState = () => {
    try {const s=JSON.parse(sessionStorage.getItem(stateKey())||'null');return s && typeof s.id==='string' && s.url==='/checkout/'+s.id && /^[A-Za-z0-9-]+$/.test(s.id) ? s : null;} catch {return null;}
  };
  function clearEvidence() {
    paymentId=null;$('#step-three').dataset.complete='false';$('#evidence').replaceChildren();$('#journey').replaceChildren();$('#technical').textContent='';$('#unsupported').textContent='';
    for(const id of ['#refund','#receipt-link','#transaction-link'])$(id).hidden=true;
    $('#platform-result').replaceChildren();
  }
  function showAuth(message='Sign in to your merchant workspace to create a checkout or review its records.',invalidate=false) {
    authenticated=false;merchant=null;generation++;
    if(invalidate)localStorage.removeItem('veltra_token');
    state=null;clearEvidence();$('#workspace-context').textContent='Merchant Sign-In Required';
    $('#auth-banner').hidden=false;$('#auth-heading').textContent=token()?'Connection Check Required':'Sign In To Start Your Demo';$('#auth-copy').textContent=message;
    updateCheckout();$('#admin-controls').hidden=true;$('#admin-notice').hidden=false;$('#platform').disabled=true;
  }
  async function api(path,body,key) {
    const access=token();
    if(!access){showAuth();throw Error('Sign in to continue.');}
    let response;
    try {response=await fetch(path,{method:body===undefined?'GET':'POST',headers:{Authorization:'Bearer '+access,'Content-Type':'application/json',...(key?{'Idempotency-Key':key}:{})},body:body===undefined?undefined:JSON.stringify(body)});}
    catch {throw Error('The service could not be reached. Check your connection and retry.');}
    if(token()!==access){showAuth('Your workspace session changed. Reload to continue.');throw Error('Your workspace session changed. Reload to continue.');}
    if(response.status===401){showAuth('Your session expired. Sign in again to continue.',true);throw Error('Your session expired. Sign in again to continue.');}
    let data;try{data=await response.json();}catch{throw Error('The service returned an unreadable response. Please retry.');}
    if(response.status===403 && data.detail==='Membership is disabled'){showAuth('This membership is disabled. Sign in with an active account.',true);throw Error('This membership is disabled.');}
    if(!response.ok){const e=Error(response.status===403?'This action requires additional permissions.':response.status===404?'The requested record is not available.':response.status===422?'Check your entries and retry.':response.status===409?'This record changed. Refresh its results before continuing.':response.status===429?'Too many requests. Please wait before retrying.':'The service is temporarily unavailable. Please retry.');e.status=response.status;throw e;}
    return data;
  }
  async function checkAuth() {
    if(!token()){showAuth();return false;}
    try {
      const me=await api('/v1/me');merchant=me;authenticated=true;
      state=parsedState();$('#auth-banner').hidden=true;$('#workspace-context').textContent=me.merchant_name+' | Sandbox Workspace';
      $('#admin-controls').hidden=me.role!=='platform_admin';$('#admin-notice').hidden=me.role==='platform_admin';
      $('#platform').disabled=me.role!=='platform_admin';
      if(me.role==='platform_admin'&&!$('#merchant-ref').value)$('#merchant-ref').value=me.merchant_id;
      updateCheckout();return true;
    } catch(error) {
      if(token())showAuth(error.message);return false;
    }
  }
  function parsePesos(value) {
    const text=String(value).trim();
    if(!/^(?:0|[1-9]\d{0,8})(?:\.\d{1,2})?$/.test(text))return null;
    const [whole,decimals='']=text.split('.');
    const cents=Number(whole)*100+Number(decimals.padEnd(2,'0'));
    return Number.isSafeInteger(cents)&&cents>0&&cents<=10000000000?cents:null;
  }
  function updatePreview() {
    const amount=parsePesos($('#demo-amount').value),valid=amount!==null;
    $('#demo-amount').setAttribute('aria-invalid',String(!valid));
    const fee=valid?Math.floor((amount*200+5000)/10000):null;
    $('#gross-preview').textContent=currency(amount);$('#fee-preview').textContent=currency(fee);
    $('#merchant-preview').textContent=currency(valid?amount-fee:null);$('#total-preview').textContent=currency(amount);
  }
  function updateCheckout() {
    const ready=!!state;$('#checkout').hidden=!ready;
    if(ready)$('#checkout').href=state.url;else $('#checkout').removeAttribute('href');
    $('#checkout-state-title').textContent=ready?'Checkout Link Ready':'Checkout Not Created Yet';
    $('#checkout-state-copy').textContent=ready?'Open checkout and complete a synthetic payment, then refresh the results.':'Create a test checkout in Step 1 to continue.';
    $('#prepare').disabled=!canMutate()||ready||preparing;$('#refresh').disabled=!authenticated||!ready||refreshing;
    $('#new-demo').disabled=preparing||refreshing;
    $('#step-one').dataset.complete=String(ready);$('#step-two').dataset.complete=String(!!paymentId);
  }
  function stat(label,value){const box=document.createElement('div');box.className='demo-stat';const l=document.createElement('span'),v=document.createElement('strong');l.textContent=label;v.textContent=value;box.append(l,v);return box;}
  function renderPayment(receipt,journey) {
    const a=journey.allocation,container=$('#evidence');container.replaceChildren();
    const label=document.createElement('div');label.className='demo-outcome';const dot=document.createElement('span');dot.className='demo-status-dot '+(receipt.status==='succeeded'?'success':receipt.status==='failed'?'failed':'');
    label.append(dot,document.createTextNode('Payment '+displayStatus(receipt.status)));container.append(label);
    const grid=document.createElement('div');grid.className='demo-stat-grid';
    const rate=journey.fee_bps===null?'':' ('+journey.fee_bps/100+'%)';
    grid.append(stat('Customer Payment',currency(receipt.amount)),stat('Veltra Platform Fee'+rate,currency(a?.platform_fee)),stat('Merchant Allocation',currency(a?.seller_amount)),stat('Refund Amount',currency(journey.refunded_amount)),stat('Reversed Platform Fee',currency(journey.reversed_platform_fee)),stat('Net Retained Platform Fee',currency(journey.net_retained_platform_fee)),stat('Allocation Status',a?'Recorded':receipt.status==='succeeded'?'Pending':'Not Earned'),stat('Settlement Status',displayStatus(journey.settlement_status)));
    container.append(grid);const reference=document.createElement('p');reference.className='demo-reference';reference.textContent='Payment Reference: '+paymentId;container.append(reference);
    const explanation=document.createElement('p');explanation.textContent=receipt.status==='failed'?'The test payment was declined. No capture or platform fee was earned. Create a new demo to try again.':receipt.status==='processing'?'The outcome is pending. The merchant can resolve the existing test payment from Payments. Do not start a second attempt.':receipt.status==='requires_action'?'Complete the simulated step-up from Payments, then refresh this result.':journey.refunded_amount===receipt.amount?'This sandbox payment is fully refunded. Applicable allocations were reversed.':'Recorded amounts are sandbox accounting only; no real funds moved.';container.append(explanation);
  }
  function renderJourney(journey) {
    $('#journey').replaceChildren();
    for(const event of journey.events){const item=document.createElement('li');item.dataset.eventType=event.type;
      const value=event.created_at;const stamp=value && !/[Zz]|[+-]\d{2}:\d{2}$/.test(value)?value+'Z':value;
      item.textContent=(eventLabels[event.type]||displayStatus(event.type.replaceAll('.',' ')))+(stamp?' | '+new Date(stamp).toLocaleString('en-PH',{timeZone:'Asia/Manila'}):'');$('#journey').append(item);}
    $('#unsupported').textContent='Customer-open tracking is not recorded. Settlement appears only after a matched synthetic reconciliation.';
  }
  async function refresh() {
    if(!authenticated||!state||refreshing)return;
    const id=state.id,version=generation;refreshing=true;updateCheckout();
    try {
      if(!await checkAuth())return;
      const receipt=await api('/v1/checkout/'+encodeURIComponent(id)+'/receipt');
      const ref=receipt.payment_intent_id||receipt.receipt_id;
      if(!ref){feedback('#refresh-status','No payment attempt is recorded yet. Complete checkout, then refresh.');return;}
      const [journey,details]=await Promise.all([api('/v1/fees/payments/'+encodeURIComponent(ref)),api('/v1/payment_intents/'+encodeURIComponent(ref))]);
      if(!state||state.id!==id||version!==generation||!authenticated)return;
      paymentId=ref;renderPayment(receipt,journey);renderJourney(journey);$('#technical').textContent=JSON.stringify(journey,null,2);
      $('#refund').hidden=!canMutate()||receipt.status!=='succeeded'||details.amount<=details.refunded_amount;
      $('#receipt-link').hidden=!receipt.receipt_id;$('#receipt-link').href=state.url+'#receipt';
      $('#transaction-link').hidden=false;$('#transaction-link').href='/payments?payment='+encodeURIComponent(ref);
      $('#step-three').dataset.complete=String(receipt.status==='succeeded');
      feedback('#refresh-status','Payment information updated from saved records.');
    } catch(error){if(error.status===404)feedback('#refresh-status','No payment attempt is recorded yet. Complete checkout, then refresh.');else feedback('#refresh-status',error.message,true);}
    finally{refreshing=false;updateCheckout();}
  }
  $('#demo-amount').addEventListener('input',updatePreview);
  $('#demo-form').addEventListener('submit',async event=>{
    event.preventDefault();if(preparing)return;
    const name=$('#demo-product').value.trim(),amount=parsePesos($('#demo-amount').value);
    if(!authenticated){showAuth();return;}if(state){updateCheckout();return;}
    if(!name){feedback('#status','Enter a product name.',true);return;}
    if(amount===null){feedback('#status','Enter a positive PHP price with at most two decimal places. Currency symbols, commas and scientific notation are not accepted.',true);return;}
    preparing=true;updateCheckout();$('#demo-form').setAttribute('aria-busy','true');
    try {
      if(!await checkAuth()||!canMutate())return;
      if(state)return;
      feedback('#status','Creating your sandbox checkout...');
      const product=await api('/v1/products',{name,description:'Synthetic payment demo'});
      const price=await api('/v1/prices',{product_id:product.id,unit_amount:amount});
      const link=await api('/v1/payment_links',{amount:price.unit_amount,description:product.name,price_id:price.id});
      if(typeof link.id!=='string'||link.url!=='/checkout/'+link.id||!/^[A-Za-z0-9-]+$/.test(link.id))throw Error('The service did not return a valid checkout link.');
      state={id:link.id,url:link.url,product_id:product.id,price_id:price.id};sessionStorage.setItem(stateKey(),JSON.stringify(state));
      feedback('#status','Checkout created. Continue to Step 2.');
    } catch(error){feedback('#status',error.message,true);}
    finally{preparing=false;$('#demo-form').setAttribute('aria-busy','false');updateCheckout();}
  });
  $('#new-demo').addEventListener('click',()=>{
    if(preparing||refreshing||!confirm('Start a new demo? Existing sandbox payment records will be retained.'))return;
    sessionStorage.removeItem(stateKey());state=null;clearEvidence();$('#step-three').dataset.complete='false';
    feedback('#status','Ready to create a new checkout.');feedback('#refresh-status','');updateCheckout();
  });
  $('#refresh').addEventListener('click',refresh);
  $('#refund').addEventListener('click',async()=>{
    if(!canMutate()||!paymentId||$('#refund').disabled||!confirm('Refund the remaining sandbox payment? No real funds move.'))return;
    $('#refund').disabled=true;const id=paymentId;
    try {
      if(!await checkAuth()||!canMutate())return;
      const p=await api('/v1/payment_intents/'+encodeURIComponent(id)),remaining=p.amount-p.refunded_amount;
      if(remaining>0)await api('/v1/payment_intents/'+encodeURIComponent(id)+'/refunds',{amount:remaining},'demo-refund-'+id+'-'+p.refunded_amount);
      await refresh();
    }catch(error){feedback('#refresh-status',error.message,true);}finally{$('#refund').disabled=false;}
  });
  $('#platform').addEventListener('click',async()=>{
    if(!authenticated||merchant?.role!=='platform_admin')return;
    const id=$('#merchant-ref').value.trim();$('#platform-result').replaceChildren();
    if(!/^[A-Za-z0-9-]{1,80}$/.test(id)){feedback('#platform-result','Enter a valid merchant reference.',true);return;}
    $('#platform').disabled=true;
    try {
      const data=await api('/v1/admin/fees/'+encodeURIComponent(id));
      const dl=document.createElement('dl');
      const values={'Merchant Reference':data.merchant_id,'Gross Eligible Payment Volume':currency(data.eligible_captured_volume),'Recorded Platform Fees':currency(data.total_platform_fees),'Reversed Platform Fees':currency(data.refunded_platform_fees),'Net Retained Platform Fees':currency(data.net_retained_platform_fees)};
      for(const [key,value] of Object.entries(values)){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=key;dd.textContent=value;dl.append(dt,dd);}$('#platform-result').append(dl);
      const technical=document.createElement('details'),summary=document.createElement('summary'),pre=document.createElement('pre');summary.textContent='View Revenue Evidence';pre.textContent=JSON.stringify(data,null,2);technical.append(summary,pre);$('#platform-result').append(technical);
    }catch(error){feedback('#platform-result',error.message,true);}finally{$('#platform').disabled=!authenticated||merchant?.role!=='platform_admin';}
  });
  window.addEventListener('storage',event=>{if(event.key==='veltra_token'){showAuth('Your workspace session changed. Sign in or reload to continue.');}});
  window.addEventListener('pageshow',event=>{if(event.persisted){showAuth();checkAuth();}});
  updatePreview();updateCheckout();checkAuth();
})();
