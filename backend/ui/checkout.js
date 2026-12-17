'use strict';
const form = document.querySelector('#checkout-form'), button = document.querySelector('#checkout-submit'), scenario = document.querySelector('#checkout-scenario'), result = document.querySelector('#checkout-result'), next = document.querySelector('#checkout-next');
const linkId = location.pathname.split('/').pop(), storageKey = 'veltra_checkout_' + linkId;
function savedAttempt() {try {return JSON.parse(sessionStorage.getItem(storageKey)||'null');} catch {return null;}}
function finish(payment) {
  result.textContent = ({failed:'Payment Could Not Be Completed',processing:'Payment Is Still Processing',requires_action:'Additional Test Authentication Required',requires_capture:'Payment Authorized',unconfirmed:'Payment Status Is Unconfirmed',expired:'Test Payment Expired',canceled:'Test Payment Canceled'})[payment.status]||VeltraUI.status(payment.status);
  button.disabled = true; scenario.disabled = true; document.querySelector('#checkout-method').disabled = true;
  if (payment.status === 'succeeded') next.textContent = 'Your test payment of '+document.querySelector('#checkout-amount').textContent+' was successful. No real money was charged.';
  else if (payment.status === 'failed') next.textContent = 'The test payment was not completed. No funds moved. Ask the merchant for a new checkout link to try again.';
  else if (payment.status === 'requires_action') next.textContent = 'Additional test authentication is required. Contact the merchant to complete this payment. Do not start another payment.';
  else next.textContent = 'The outcome has not been confirmed. Do not submit another payment. Contact the merchant to review the recorded status.';
}
if (form.dataset.completed === 'true') {button.disabled = true; scenario.disabled = true; result.textContent = VeltraBrand.text("Payment link completed. This sandbox payment link has already been used. No real money was charged.");}
else {
  const pending = savedAttempt();
  if (pending) {scenario.value = pending.token; scenario.disabled = true; if (pending.payment) finish(pending.payment); else next.textContent = VeltraBrand.text("A previous response was interrupted. Confirm again to recover the same attempt.");}
}
form.addEventListener('submit', async event => {
  event.preventDefault(); if (button.disabled) return;
  button.disabled = true; scenario.disabled = true; result.textContent = VeltraBrand.text("Processing simulated payment…"); next.textContent = '';
  try {
    let attempt = savedAttempt();
    if (!attempt) {attempt = {key: crypto.randomUUID(), token: scenario.value, method: method.value}; sessionStorage.setItem(storageKey, JSON.stringify(attempt));}
    const response = await fetch(`/v1/checkout/${encodeURIComponent(linkId)}/pay`, {method: 'POST', headers: {'Content-Type': 'application/json', 'Idempotency-Key': attempt.key}, body: JSON.stringify({payment_token: attempt.token, method_id: attempt.method || method.value, scenario: scenarioName(attempt.token)})});
    const payment = await response.json(); if (!response.ok) throw Error('Checkout is unavailable. Contact the merchant.');
    attempt.payment = payment; sessionStorage.setItem(storageKey, JSON.stringify(attempt)); finish(payment); await loadState(); await loadReceipt().catch(()=>{next.textContent += " Receipt details could not be loaded. Refresh this page to recover the recorded outcome.";});
  } catch (error) {result.textContent = 'Payment Status Could Not Be Confirmed'; next.textContent = VeltraBrand.text("The response was interrupted or unavailable. Retry to recover the same attempt; do not start another payment."); button.disabled = false;}
});

async function loadReceipt() {
  const response = await fetch('/v1/checkout/' + encodeURIComponent(linkId) + '/receipt');
  if (!response.ok) return;
  const receipt = await response.json();
  finish(receipt);
  if (receipt.receipt_id) {
    document.querySelector('#receipt-disclosure')?.remove();
    const evidence=document.createElement('section'); evidence.id='receipt'; evidence.className='panel';
    const heading=document.createElement('h2'); heading.textContent='Payment Successful'; evidence.append(VeltraLogo.create('light'),heading);
    for(const [label,value] of [['Amount Paid',VeltraUI.currency(receipt.amount,receipt.currency)],['Merchant',document.querySelector('.summary h2').textContent],['Product',document.querySelector('#checkout-description').textContent],['Transaction Date',VeltraUI.absolute(receipt.created_at)],['Payment Status','Successful test payment']]) {
      const p=document.createElement('p');const strong=document.createElement('strong');strong.textContent=label+': ';p.append(strong,document.createTextNode(value));evidence.append(p);
    }
    if(receipt.payment_method){const method=document.createElement('p');method.textContent='Payment Method: '+receipt.payment_method;evidence.append(method);}
    const disclosure=document.createElement('p');disclosure.textContent='Sandbox only. No real money was charged. Details available on request.';evidence.append(disclosure);
    const print=document.createElement('button');print.type='button';print.textContent='Print Receipt';print.onclick=()=>window.print();evidence.append(print);
    const copy=document.createElement('button');copy.type='button';copy.textContent='Copy Payment Reference';copy.onclick=async()=>{try{await navigator.clipboard.writeText(receipt.payment_intent_id);copy.textContent='Reference Copied';}catch{const reference=document.createElement('p');reference.textContent='Payment Reference: '+VeltraUI.reference(receipt.payment_intent_id);evidence.append(reference);copy.disabled=true;}};evidence.append(copy);
    const details=document.createElement('details');details.id='receipt-disclosure';details.open=location.hash==='#receipt';const toggle=document.createElement('summary');toggle.textContent='View Receipt';details.append(toggle,evidence);document.querySelector('#checkout-next').after(details);
  }
}
loadReceipt().then(loadState).catch(()=>{next.textContent="Receipt details are unavailable. Refresh to recover the recorded payment outcome.";});

const method = document.querySelector('#checkout-method');
const instructions = document.querySelector('#method-instructions');
const actions = document.querySelector('#payment-actions');
let confirmationTimer, confirmationPolls=0, observedStatus;
function watchConfirmation(status) {
  clearTimeout(confirmationTimer);observedStatus=status;
  if(!['processing','unconfirmed','requires_action','requires_capture'].includes(status) || confirmationPolls>=90)return;
  confirmationTimer=setTimeout(async()=>{
    confirmationPolls++;
    if(document.hidden){watchConfirmation(observedStatus);return;}
    try {
      const response=await fetch('/v1/checkout/'+encodeURIComponent(linkId)+'/state');
      if(response.ok){const state=await response.json();if(state.status!==observedStatus){await loadReceipt();await loadState();return;}}
    } catch { /* Keep the recorded pending outcome; the next bounded poll retries. */ }
    watchConfirmation(observedStatus);
  },2000);
}
window.addEventListener('pagehide',()=>clearTimeout(confirmationTimer));
function scenarioName(token) {return ({tok_success:'success',tok_declined:'declined',tok_timeout:'timeout',tok_requires_action:'authentication_required'})[token] || token;}
const originalOptions = [...scenario.options].map(o=>({value:o.value,text:o.textContent}));
function updateScenarios() {
  const previous = scenario.value;
  scenario.replaceChildren();
  for(const entry of originalOptions) {
    if(method.value !== 'card' && !['tok_success','tok_declined','timeout','unknown','cancel'].includes(entry.value)) continue;
    const option=document.createElement('option'); option.value=entry.value;option.textContent=entry.text;scenario.append(option);
  }
  if([...scenario.options].some(o=>o.value===previous)) scenario.value=previous;
}
method.addEventListener('change',updateScenarios);
fetch('/v1/checkout/'+encodeURIComponent(linkId)+'/methods').then(async response=>{
  if(!response.ok) throw Error('Payment methods are unavailable.');
  const methods=await response.json();
  method.replaceChildren();
  for(const entry of methods) {const option=document.createElement('option');option.value=entry.id;option.textContent=entry.display_name;method.append(option);}
  const prior=savedAttempt(); if(prior?.method)method.value=prior.method;
  updateScenarios();if(prior)scenario.value=prior.token;
  if(!methods.length){button.disabled=true;next.textContent='The merchant has no eligible test payment methods enabled.';}
}).catch(()=>{button.disabled=true;next.textContent='Payment methods could not be loaded. Refresh to try again.';});
function addAction(label,action) {
  const control=document.createElement('button');control.type='button';control.textContent=label;
  control.onclick=async()=>{
    [...actions.querySelectorAll('button')].forEach(b=>b.disabled=true);
    try {
      const response=await fetch('/v1/checkout/'+encodeURIComponent(linkId)+'/actions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});
      if(!response.ok)throw Error('This action could not be completed. Refresh to check the recorded outcome.');
      await loadReceipt();await loadState();
    } catch(error){next.textContent=error.message;control.disabled=false;}
  };
  actions.append(control);
}
async function loadState() {
  const response=await fetch('/v1/checkout/'+encodeURIComponent(linkId)+'/state');
  if(!response.ok)return;
  const state=await response.json(), attempt=state.attempt;
  watchConfirmation(state.status);
  actions.replaceChildren();instructions.textContent='';
  if(!attempt)return;
  finish(state);method.value=attempt.method_id;method.disabled=true;
  const labels={card:'Test Card',ewallet:'Test E-Wallet',qr:'Test QR Reference',bank_transfer:'Test Bank Transfer',virtual_account:'Test Virtual Account',bank_redirect:'Test Bank Redirect'};
  if(attempt.synthetic_reference && ['qr','bank_transfer','virtual_account'].includes(attempt.method_id)) {
    instructions.textContent=labels[attempt.method_id]+': '+attempt.synthetic_reference+'. This reference cannot receive money. Use the confirmation simulator below; never send a bank transfer.';
  }
  if(attempt.failure_reason)next.textContent=attempt.failure_reason+'. No real money was charged.';
  if(['failed','expired','canceled'].includes(state.status)) {
    const retry=document.createElement('button');retry.type='button';retry.textContent='Try Another Test Method';
    retry.onclick=()=>{sessionStorage.removeItem(storageKey);method.disabled=false;scenario.disabled=false;button.disabled=false;actions.replaceChildren();instructions.textContent='';result.textContent='Choose A Test Method';next.textContent='';};actions.append(retry);
    return;
  }
  if(state.status==='succeeded') {instructions.textContent='';next.textContent='Your test payment was successful. No real money was charged.';return;}
  if(state.status==='requires_capture') {
    next.textContent='The test payment is authorized. The merchant must capture it before it expires. No payment has been recorded as captured.';
  } else if(attempt.authentication_status==='pending') {
    next.textContent=attempt.method_id==='card'?'Approve or fail this synthetic authentication challenge. This is not card-network 3-D Secure.':'Approve or decline the simulated request. Returning to this page alone never confirms payment.';
    addAction('Approve Test Request','approve'); addAction('Decline Test Request','fail');
    if(attempt.method_id==='bank_redirect') {
      const bank=document.createElement('a');bank.href='/checkout/'+encodeURIComponent(linkId)+'/test-bank';bank.textContent='Open Test Bank';actions.prepend(bank);
    }
  } else {
    next.textContent='Waiting for simulated confirmation. No real funds have moved.';
    addAction('Simulate Incoming Confirmation','recover');addAction('Simulate Failed Confirmation','fail');
  }
  addAction('Cancel Test Payment','cancel');addAction('Simulate Expiry','expire');
}
