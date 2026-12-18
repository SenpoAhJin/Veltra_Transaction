'use strict';
const $ = selector => document.querySelector(selector);
const isPayments = location.pathname === '/payments';
let detailGeneration = 0;
let token = localStorage.getItem('veltra_token'), payments = [], customers = [], page = 1, merchantId;
const money = (amount, currency='PHP') => VeltraUI.currency(amount,currency);
const date = value => new Date(VeltraUI.timestamp(value));
const dayKey = value => new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Manila', year: 'numeric', month: '2-digit', day: '2-digit'}).format(value);
function node(tag, text, className) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (className) el.className = className; return el; }
async function api(path, options = {}) {
  const response = await fetch(path, {...options, headers: {'Content-Type': 'application/json', ...(token ? {Authorization: 'Bearer ' + token} : {}), ...options.headers}});
  const data = await response.json();
  if (!response.ok) {
    if ((response.status === 401 && String(data.detail).startsWith('Session is invalid')) || (response.status === 403 && data.detail === 'Membership is disabled')) {token = null; localStorage.removeItem('veltra_token'); VeltraSession.leave();}
    const error = new Error(VeltraUI.error(data.detail,response.status));
    error.status = response.status; throw error;
  }
  return data;
}
const post = (path, body, headers = {}) => api(path, {method: 'POST', body: JSON.stringify(body), headers});
async function busy(button, work, message) {
  if (button.disabled) return;
  button.disabled = true;
  try { await work(); } catch (error) { $(message).textContent = error.message; $(message).hidden = false; } finally { button.disabled = false; }
}
$('#logout').onclick = () => busy($('#logout'), async () => {
  await post('/v1/auth/logout', {}); token = null; localStorage.removeItem('veltra_token'); VeltraSession.leave();
}, '#error');
$('#menu').onclick = () => {const open = document.body.classList.toggle('menu-open'); $('#menu').setAttribute('aria-expanded', String(open));};
document.addEventListener('keydown', event => {if (event.key === 'Escape') {document.body.classList.remove('menu-open'); $('#menu').setAttribute('aria-expanded', 'false');}});
document.querySelectorAll('.close').forEach(button => button.onclick = () => button.closest('dialog').close());
document.querySelector(`[data-route="${isPayments ? 'payments' : 'overview'}"]`).setAttribute('aria-current', 'page');
$('#overview').hidden = isPayments; $('#filters').hidden = !isPayments; $('#all-payments').hidden = isPayments;
if (isPayments) {$('#page-title').textContent = 'Payments'; $('#breadcrumb').textContent = 'Workspace / Payments'; $('#subtitle').textContent = VeltraBrand.text("Find a transaction, understand its state and take a safe next step."); $('#table-title').textContent = 'All Transactions';}
$('#new-payment').textContent='Run Sandbox Simulation';
const collectionLink=node('a','Create Customer Payment');collectionLink.href='/payment-links';$('#new-payment').before(collectionLink);
document.title = 'Veltra · ' + (isPayments ? 'Payments' : 'Overview');
function filtered() {
  const search = $('#search').value.toLowerCase(), status = $('#status').value, days = Number($('#period').value);
  return payments.filter(p => (!status || p.status === status) && (!days || date(p.created_at).getTime() >= Date.now() - days * 86400000) && [p.id, p.description, customerName(p.customer_id)].join(' ').toLowerCase().includes(search));
}
function customerName(id) { return VeltraUI.customer(customers.find(c => c.id === id)?.name,id); }
function renderTable() {
  const rows = isPayments ? filtered() : payments.slice(0, 5), size = isPayments ? 10 : 5;
  const pages = Math.max(1, Math.ceil(rows.length / size)); page = Math.min(page, pages);
  $('#payments').replaceChildren();
  rows.slice((page - 1) * size, page * size).forEach(p => {
    const tr = node('tr'), id = node('td'), button = node('button', p.description || 'View Payment');
    button.setAttribute('aria-label', 'View Payment '+(p.description || 'Details')); button.onclick = () => showDetail(p.id); id.append(button); tr.append(id, node('td', customerName(p.customer_id)), node('td', money(p.amount, p.currency)));
    const status = node('td'); status.append(node('span', VeltraBrand.status(p.status), 'badge ' + p.status));
    tr.append(status, node('td', VeltraUI.date(p.created_at))); $('#payments').append(tr);
  });
  $('#empty').hidden = rows.length > 0; $('#empty').textContent = payments.length ? VeltraBrand.text("No payments match these filters.") : VeltraBrand.text("No payments yet. Create a sandbox payment to get started.");
  $('#row-count').textContent = `${rows.length} Matching Record(s) · Latest ${payments.length} Loaded`;
  $('#page-number').textContent = `${page} / ${pages}`; $('#previous').disabled = page <= 1; $('#next').disabled = page >= pages;
}
for (const id of ['search', 'status', 'period']) $('#' + id).addEventListener('input', () => {page = 1; renderTable();});
$('#previous').onclick = () => {page--; renderTable();}; $('#next').onclick = () => {page++; renderTable();};
function renderChart() {
  const today = new Date(), buckets = Array.from({length: 7}, (_, i) => {const d = new Date(today.getTime() - (6 - i) * 86400000); return {key: dayKey(d), label: d.toLocaleDateString('en-PH', {weekday: 'short', timeZone: 'Asia/Manila'}), amount: 0};});
  for (const p of payments.filter(p => p.status === 'succeeded')) {const b = buckets.find(b => b.key === dayKey(date(p.created_at))); if (b) b.amount += p.amount;}
  const max = Math.max(1, ...buckets.map(b => b.amount)); $('#chart').replaceChildren();
  for (const b of buckets) {const column = node('div', undefined, 'chart-column'), bar = node('div', undefined, 'chart-bar'); bar.style.height = `${Math.max(2, b.amount / max * 130)}px`; column.title = `${b.key}: ${money(b.amount)}`; column.append(bar, node('small', b.label)); $('#chart').append(column);}
  $('#chart').setAttribute('aria-label', buckets.map(b => `${b.key}: ${money(b.amount)}`).join('; '));
  $('#chart-note').textContent = VeltraBrand.text("Based on the latest 100 payment records. Empty days show zero.");
}
async function load() {
  $('#loading').hidden = false; $('#error').hidden = true; $('#retry').hidden = true;
  try {
    const me = await api('/v1/me'); merchantId = me.merchant_id; $('#merchant-name').textContent = me.merchant_name;
    $('#app').hidden = false; $('#logout').hidden = false; VeltraSession.ready();
    const [summary, records, buyers] = await Promise.all([api('/v1/dashboard/summary'), api('/v1/payment_intents'), api('/v1/customers')]);
    payments = records; customers = buyers;
    $('#volume').textContent = money(summary.gross_volume); $('#success').textContent = summary.payment_count ? (100 * summary.succeeded_count / summary.payment_count).toFixed(1) + '%' : '—';
    $('#payment-count').textContent = `${summary.succeeded_count} Succeeded / ${summary.payment_count} Intents`;
    $('#risk-count').textContent = summary.open_risk_reviews;
    $('#alerts').replaceChildren(node('div', `${summary.open_risk_reviews} Pending Risk Review(s)`, 'alert'), node('div', `${payments.filter(p => p.status === 'processing').length} Processing Outcome(s) In The Latest 100 Payments`, 'alert'));
    $('#alerts').append(node('small', VeltraBrand.text("Open Risk for pending reviews. Inspect processing payments from Payments.")));
    const fees=await api('/v1/fees/summary');
    $('#alerts').append(node('p','Veltra Platform Fees: ' + money(fees.total_platform_fees) + ' | Refunded Fees: ' + money(fees.refunded_platform_fees) + ' | Net Retained Fees: ' + money(fees.net_retained_platform_fees)));
    renderChart(); renderTable();
    const selected=new URLSearchParams(location.search).get('payment');
    if(selected && records.some(p=>p.id===selected) && !$('#detail-dialog').open) await showDetail(selected);
  } catch (error) {if(document.documentElement.classList.contains('session-locked'))VeltraSession.leave();payments = []; customers = []; $('#error').textContent = error.message; $('#error').hidden = false; $('#retry').hidden = false; $('#payments').replaceChildren(); $('#volume').textContent = '—'; $('#success').textContent = '—'; $('#risk-count').textContent = '—'; $('#chart').replaceChildren(); $('#alerts').replaceChildren(); $('#row-count').textContent = VeltraBrand.text("Records unavailable"); $('#empty').hidden = true;}
  finally {$('#loading').hidden = true;}
}
$('#retry').onclick = load;
$('#new-payment').onclick = () => {
  const pending = JSON.parse(sessionStorage.getItem('veltra_pending_payment_' + merchantId) || 'null');
  if (pending) {$('#amount').value = VeltraUI.phpDecimal(pending.body.amount); $('#description').value = pending.body.description; $('#create-msg').textContent = VeltraBrand.text("Retry this interrupted creation to recover the same payment.");}
  $('#create-dialog').showModal();
};
// Retain the key and exact request after an uncertain network response. Retrying
// the form reuses the intent rather than creating another financial operation.
$('#create-form').addEventListener('submit', event => {
  event.preventDefault(); busy($('#create-submit'), async () => {
    const amount = VeltraUI.phpInput($('#amount').value);
    const body = {amount, currency: 'PHP', description: $('#description').value}, storageKey = 'veltra_pending_payment_' + merchantId;
    let pending = JSON.parse(sessionStorage.getItem(storageKey) || 'null');
    if (pending && JSON.stringify(pending.body) !== JSON.stringify(body)) throw Error(VeltraBrand.text("An earlier creation has an uncertain outcome. Retry its original amount and description before starting another payment."));
    if (!pending) {pending = {body, key: crypto.randomUUID()}; sessionStorage.setItem(storageKey, JSON.stringify(pending));}
    const intent = await post('/v1/payment_intents', pending.body, {'Idempotency-Key': pending.key});
    // Creation is known; subsequent failures are recovered through this intent.
    sessionStorage.removeItem(storageKey); $('#create-msg').textContent = 'Payment Created';
    $('#create-dialog').close(); await load(); await showDetail(intent.id);
    try {await post(`/v1/payment_intents/${intent.id}/confirm`, {payment_token: $('#scenario').value}); await load(); await showDetail(intent.id);}
    catch (error) {$('#detail-msg').textContent = `Payment created. ${error.message} Refresh its details before retrying confirmation.`;}
    $('#create-form').reset();
  }, '#create-msg');
});
async function showDetail(id) {
  const generation=++detailGeneration;
  $('#detail').replaceChildren(); $('#detail-actions').replaceChildren(); $('#detail-msg').textContent = VeltraBrand.text("Loading payment…");
  if (!$('#detail-dialog').open) $('#detail-dialog').showModal();
  try {
    const p = await api('/v1/payment_intents/' + encodeURIComponent(id)); if(generation!==detailGeneration)return; $('#detail-msg').textContent = '';
    const section = (title, values) => {
      const group=node('section',undefined,'payment-detail-section'), dl=node('dl');
      group.append(node('h3',title),dl);
      for(const [label,value] of Object.entries(values)) dl.append(node('dt',label),node('dd',value));
      $('#detail').append(group);return group;
    };
    section('Payment Summary',{'Payment Status':VeltraUI.status(p.status),'Payment Amount':money(p.amount,p.currency),Customer:customerName(p.customer_id),Description:p.description||'Not Provided','Payment Date':VeltraUI.absolute(p.created_at)});
    $('#detail').append(node('p','Sandbox simulation only. No real money was charged.'));
    if(p.status==='processing')$('#detail').append(node('p',VeltraUI.message('payment_pending')));
    const technical=node('details',undefined,'payment-technical');technical.append(node('summary','Technical Details'),node('p','Payment Reference: '+VeltraUI.reference(p.id)));
    const copy=node('button','Copy Payment Reference','secondary');copy.onclick=async()=>{try{await navigator.clipboard.writeText(p.id);$('#detail-msg').textContent='Payment reference copied.';}catch{$('#detail-msg').textContent='Clipboard unavailable. Open Technical Details to select the exact reference.';}};
    $('#detail-actions').append(copy);
    // A secondary service failure must not hide the recorded payment or its actions.
    try {
      const fee = await api('/v1/fees/payments/' + encodeURIComponent(id));
      if(generation!==detailGeneration)return;
      const values={};
      if(fee.allocation){
        const a=fee.allocation;
        values[VeltraUI.feeLabel(fee.fee_bps)]=money(a.platform_fee,p.currency);
        values['Merchant Allocation']=money(a.seller_amount,p.currency);
        values['Allocation Status']='Merchant Allocation Recorded';
        technical.append(node('p','Fee Policy: '+(a.policy_version||'Not recorded')));
        if(Number.isSafeInteger(fee.reversed_platform_fee))values['Reversed Platform Fee']=money(fee.reversed_platform_fee,p.currency);
        if(Number.isSafeInteger(fee.net_retained_platform_fee))values['Net Retained Platform Fee']=money(fee.net_retained_platform_fee,p.currency);
      } else values['Merchant Allocation']='No Merchant Allocation Recorded';
      values['Refund Summary']=VeltraUI.refund(p.refunded_amount,p.amount,p.currency);
      values['Settlement Summary']=VeltraUI.settlement(fee.settlement_status);
      section('Financial Breakdown',values);
      if(fee.events?.length){
        const history=node('details',undefined,'payment-history');history.append(node('summary','Payment History'));
        const list=node('ol');
        for(const e of VeltraUI.events(fee.events))list.append(node('li',VeltraUI.event(e.type)+' / '+VeltraUI.absolute(e.created_at)));
        history.append(list);$('#detail').append(history);
        const pre=node('pre',JSON.stringify(fee.events,null,2));technical.append(node('h3','Original Events'),pre);
      }
    } catch(error){if(generation!==detailGeneration)return;$('#detail').append(node('p','Financial breakdown could not be loaded. Refresh the details to try again.'));}
    if(p.refunds?.length){
      const history=node('details');history.append(node('summary','Refund History'));
      for(const refund of p.refunds)history.append(node('p',money(refund.amount,p.currency)+' / '+(refund.status==='succeeded'?'Refund Completed':VeltraUI.status(refund.status))+' / '+VeltraUI.absolute(refund.created_at)));
      $('#detail').append(history);
    }
    $('#detail').append(technical);
    const explain = node('a',VeltraBrand.text("Explain this payment")); explain.href='/ask?type=payment&record='+encodeURIComponent(id); $('#detail-actions').append(explain);
    const refresh = node('button', 'Refresh Details', 'secondary'); refresh.onclick = () => showDetail(id); $('#detail-actions').append(refresh);
    const action = (text, endpoint, outcome, explanation) => {const button = node('button', text); button.onclick = () => busy(button, async () => {
      if (!window.confirm(`${explanation}\n${money(p.amount)} / ${p.description || 'Selected Payment'}\nSandbox Only; No Real Money Moves.`)) return;
      await post(`/v1/payment_intents/${id}/${endpoint}`, {payment_token: outcome}); await load(); await showDetail(id);
    }, '#detail-msg'); $('#detail-actions').append(button);};
    let methodAttempt=null;
    try {const attempts=await api('/v1/payment_intents/'+encodeURIComponent(id)+'/attempts');if(generation!==detailGeneration)return;methodAttempt=attempts.at(-1)||null;}catch{}
    if(methodAttempt){
      const labels={card:'Test Card',ewallet:'Test E-Wallet',qr:'Test QR Reference',bank_transfer:'Test Bank Transfer',virtual_account:'Test Virtual Account',bank_redirect:'Test Bank Redirect'};
      section('Payment Method',{'Method':labels[methodAttempt.method_id],'Authentication':VeltraUI.status(methodAttempt.authentication_status),'Authorization':VeltraUI.status(methodAttempt.authorization_status),'Capture':VeltraUI.status(methodAttempt.capture_status),'Recorded Reason':methodAttempt.failure_reason||'No failure reason recorded'});
      for(const [label,operation] of (methodAttempt.status==='requires_capture'?[['Capture Authorized Test Payment','capture'],['Cancel Authorization','cancel']]:['processing','unconfirmed'].includes(methodAttempt.status)?[['Recover Test Confirmation','recover'],['Record Failed Test Confirmation','fail']]:methodAttempt.status==='requires_action'?[['Approve Test Request','approve'],['Decline Test Request','fail']]:[])){
        const control=node('button',label);control.onclick=()=>busy(control,async()=>{await post('/v1/payment_intents/'+encodeURIComponent(id)+'/attempts/'+encodeURIComponent(methodAttempt.id)+'/actions',{action:operation});await load();await showDetail(id);},'#detail-msg');$('#detail-actions').append(control);
      }
    }
    if (!methodAttempt && p.status === 'processing') {action('Resolve As Succeeded', 'resolve', 'tok_success', VeltraBrand.text("Record this uncertain outcome as succeeded?")); action('Resolve As Failed', 'resolve', 'tok_declined', VeltraBrand.text("Record this uncertain outcome as failed?"));}
    if (!methodAttempt && ['requires_action', 'requires_payment_method'].includes(p.status)) action(p.status === 'requires_action' ? 'Complete Simulated Step-Up' : 'Simulate Success', 'confirm', 'tok_success', VeltraBrand.text("Confirm this sandbox payment?"));
  } catch (error) {$('#detail-msg').textContent = error.message;}
}
const answerHistory = [];
function renderAnswer(result) {
  const card = IntelligenceUI.IntelligenceAnswerCard(result);
  const question = node('p', $('#question').value, 'intelligence-question');
  answerHistory.unshift({question: question.textContent, card});
  answerHistory.splice(5);
  $('#answer').replaceChildren(card);
  if (answerHistory.length > 1) {
    const history = node('details', undefined, 'intelligence-history');
    history.append(node('summary', 'Previous Questions'));
    for (const previous of answerHistory.slice(1)) history.append(node('h3', previous.question), previous.card);
    $('#answer').append(history);
  }
  card.prepend(question);
  $('#provenance').textContent = '';
}
$('#ask-form').addEventListener('submit', async event => {
  event.preventDefault(); const button = event.submitter;
  if (button.disabled) return;
  button.disabled = true; $('#answer').setAttribute('aria-busy', 'true');
  $('#answer').replaceChildren(IntelligenceUI.IntelligenceLoadingState());
  $('#provenance').textContent = '';
  try {
    const params = new URLSearchParams(location.search), body = {question: $('#question').value, timezone: 'Asia/Manila'};
    if(params.has('type') && params.has('record')) body.context = {type: params.get('type'), id: params.get('record')};
    renderAnswer(await post('/v1/intelligence/ask', body));
  } catch(error) { $('#answer').replaceChildren(IntelligenceUI.IntelligenceErrorState(error.message, error.status)); }
  finally { button.disabled = false; $('#answer').setAttribute('aria-busy', 'false'); }
});
if(location.pathname==='/ask') {
  document.body.classList.add('ask-workspace');
  $('#subtitle').textContent=VeltraBrand.text("Find authorized records and understand the evidence behind their state.");
  $('#workspace-welcome').textContent=VeltraBrand.text("Understand your workspace");
  $('#page-title').textContent='Ask Veltra';$('#breadcrumb').textContent='Workspace / Ask Veltra';document.title='Veltra \u00b7 Ask Veltra';
  const examples=node('div',undefined,'workspace-shortcuts');
  for(const question of [VeltraBrand.text("Payments today"),VeltraBrand.text("Why did payments fail yesterday?"),VeltraBrand.text("Magkano ang benta kahapon?"),VeltraBrand.text("Total refunds")]){const button=node('button',question);button.type='button';button.onclick=()=>{history.replaceState(null,'','/ask');$('#question').value=question;$('#question').focus();};examples.append(button);}
  document.querySelector('.assistant').append(examples);
  const params=new URLSearchParams(location.search);if(params.has('record'))$('#question').value='Explain this record';
}
$('#export').onclick = () => {
  // Prefix spreadsheet formulas in user-provided text, then RFC 4180 quote cells.
  const cell = value => '"' + String(value ?? '').replace(/^[=+@\-\t\r]/, "'$&").replaceAll('"', '""') + '"';
  const rows = [['Payment ID', 'Customer', 'Amount (centavos)', 'Currency', 'Status', VeltraBrand.text("Created at"), 'Description'], ...filtered().map(p => [p.id, customerName(p.customer_id), p.amount, p.currency, p.status, p.created_at, p.description])];
  const url = URL.createObjectURL(new Blob([rows.map(row => row.map(cell).join(',')).join('\r\n')], {type: 'text/csv;charset=utf-8'}));
  const a = node('a'); a.href = url; a.download = 'veltra-sandbox-payments.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
};
if (!token) VeltraSession.leave();
if (token) load().then(()=>{const id=new URLSearchParams(location.search).get('record');if(isPayments&&id)showDetail(id);});

/* VELTRA_INTELLIGENCE_V1 */
(function initIntelligentWorkspace(){
  // Maintain the existing authenticated financial assistant and its safe backend route.
  const onOverview = !isPayments;
  if(!onOverview)return;
  const hero = document.getElementById('assistant-slot');
  const assistant = document.querySelector('.assistant');
  if(hero && assistant){hero.appendChild(assistant);assistant.setAttribute('aria-label',VeltraBrand.text("Ask Veltra financial assistant"));}
  if(location.pathname === '/ask' && hero){
    const discovery=node('details',undefined,'intelligence-discovery');
    discovery.append(node('summary','Find A Record Or Open A Workspace'));
    const container=hero.closest('.workspace-hero');
    for(const child of [...container.children])if(child.id !== 'assistant-slot')discovery.append(child);
    container.prepend(discovery);
  }

  // Preserve all existing data-driven rendering and IDs; detailed tables and
  // historical charts become available on demand instead of dominating Home.
  const chartBlock = document.querySelector('#overview .overview-grid > section:first-child');
  if(chartBlock){const disclosure=document.createElement('details');disclosure.className='workspace-details';const label=document.createElement('summary');label.textContent=VeltraBrand.text("View payment activity chart");disclosure.append(label,chartBlock);document.querySelector('#overview .overview-grid').before(disclosure);}
  const table = document.getElementById('payments')?.closest('section.panel');
  if(table){const disclosure=document.createElement('details');disclosure.className='workspace-details';const label=document.createElement('summary');label.textContent=VeltraBrand.text("View recent transactions");disclosure.append(label,table);document.querySelector('#overview').after(disclosure);}
  const form=document.getElementById('workspace-search-form');
  const input=document.getElementById('workspace-search');
  const root=document.getElementById('workspace-search-results');
  if(!form||!input||!root)return;
  let serial=0,term='';
  async function searchRecords(offset=0){
    const request=++serial;root.hidden=false;if(!offset)root.textContent=VeltraBrand.text("Searching authorized records...");
    try {
      const result=await api('/v1/search?q='+encodeURIComponent(term)+'&offset='+offset);
      if(request!==serial)return;if(!offset)root.replaceChildren();root.querySelector('.search-more')?.remove();
      for(const record of result.results){const a=node('a',VeltraBrand.status(record.type)+' - '+record.title+' - '+VeltraBrand.status(record.status));a.href='/ask?type='+encodeURIComponent(record.type)+'&record='+encodeURIComponent(record.id);root.append(a);}
      if(!result.results.length)root.textContent=VeltraBrand.text("No authorized matching records.");
      if(result.next_offset!==null){const more=node('button','More Results','search-more');more.type='button';more.onclick=()=>{more.disabled=true;searchRecords(result.next_offset);};root.append(more);}
    } catch(error){if(request===serial)root.textContent=error.message;}
  }
  form.addEventListener('submit',e=>{e.preventDefault();term=input.value.trim();searchRecords();});
})();
