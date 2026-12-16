'use strict';
const form = document.querySelector('#checkout-form'), button = document.querySelector('#checkout-submit'), scenario = document.querySelector('#checkout-scenario'), result = document.querySelector('#checkout-result'), next = document.querySelector('#checkout-next');
const linkId = location.pathname.split('/').pop(), storageKey = 'veltra_checkout_' + linkId;
function savedAttempt() {try {return JSON.parse(sessionStorage.getItem(storageKey)||'null');} catch {return null;}}
function finish(payment) {
  result.textContent = VeltraUI.status(payment.status);
  button.disabled = true; scenario.disabled = true;
  if (payment.status === 'succeeded') next.textContent = 'Your test payment of '+document.querySelector('#checkout-amount').textContent+' was successful. No real money was charged.';
  else if (payment.status === 'failed') next.textContent = VeltraBrand.text("The simulated payment was declined. No funds moved. Ask the merchant for a new checkout link to try again.");
  else if (payment.status === 'requires_action') next.textContent = VeltraBrand.text("A simulated step-up is required. Contact the merchant to complete this sandbox intent. Do not start another payment.");
  else next.textContent = VeltraBrand.text("The outcome is not final. Contact the merchant to inspect and resolve this payment. Do not start another payment.");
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
    if (!attempt) {attempt = {key: crypto.randomUUID(), token: scenario.value}; sessionStorage.setItem(storageKey, JSON.stringify(attempt));}
    const response = await fetch(`/v1/checkout/${encodeURIComponent(linkId)}/pay`, {method: 'POST', headers: {'Content-Type': 'application/json', 'Idempotency-Key': attempt.key}, body: JSON.stringify({payment_token: attempt.token})});
    const payment = await response.json(); if (!response.ok) throw Error('Checkout is unavailable. Contact the merchant.');
    attempt.payment = payment; sessionStorage.setItem(storageKey, JSON.stringify(attempt)); finish(payment); await loadReceipt().catch(()=>{next.textContent += " Receipt details could not be loaded. Refresh this page to recover the recorded outcome.";});
  } catch (error) {result.textContent = error.message; next.textContent = VeltraBrand.text("The response was interrupted or unavailable. Retry to recover the same attempt; do not start another payment."); button.disabled = false;}
});

async function loadReceipt() {
  const response = await fetch('/v1/checkout/' + encodeURIComponent(linkId) + '/receipt');
  if (!response.ok) return;
  const receipt = await response.json();
  finish(receipt);
  if (receipt.receipt_id) {
    document.querySelector('#receipt-disclosure')?.remove();
    const evidence=document.createElement('section'); evidence.id='receipt'; evidence.className='panel';
    const heading=document.createElement('h2'); heading.textContent='Veltra / Payment Successful'; evidence.append(heading);
    for(const [label,value] of [['Amount Paid',VeltraUI.currency(receipt.amount,receipt.currency)],['Merchant',document.querySelector('.summary h2').textContent],['Product',document.querySelector('#checkout-description').textContent],['Transaction Date',VeltraUI.absolute(receipt.created_at)],['Payment Status','Successful test payment']]) {
      const p=document.createElement('p');const strong=document.createElement('strong');strong.textContent=label+': ';p.append(strong,document.createTextNode(value));evidence.append(p);
    }
    const disclosure=document.createElement('p');disclosure.textContent='Sandbox only. No real money was charged. Details available on request.';evidence.append(disclosure);
    const print=document.createElement('button');print.type='button';print.textContent='Print Receipt';print.onclick=()=>window.print();evidence.append(print);
    const details=document.createElement('details');details.id='receipt-disclosure';details.open=location.hash==='#receipt';const toggle=document.createElement('summary');toggle.textContent='View Receipt';details.append(toggle,evidence);document.querySelector('#checkout-next').after(details);
  }
}
loadReceipt().catch(()=>{next.textContent="Receipt details are unavailable. Refresh to recover the recorded payment outcome.";});
