'use strict';
const form = document.querySelector('#checkout-form'), button = document.querySelector('#checkout-submit'), scenario = document.querySelector('#checkout-scenario'), result = document.querySelector('#checkout-result'), next = document.querySelector('#checkout-next');
const linkId = location.pathname.split('/').pop(), storageKey = 'veltra_checkout_' + linkId;
function finish(payment) {
  result.textContent = `Payment ${VeltraBrand.status(payment.status)} · ${payment.id}`;
  button.disabled = true; scenario.disabled = true;
  if (payment.status === 'succeeded') next.textContent = VeltraBrand.text("Sandbox receipt: ") + document.querySelector('#checkout-amount').textContent + VeltraBrand.text('. No real money was charged. You may close this page.');
  else if (payment.status === 'failed') next.textContent = VeltraBrand.text("The simulated payment was declined. No funds moved. Ask the merchant for a new checkout link to try again.");
  else if (payment.status === 'requires_action') next.textContent = VeltraBrand.text("A simulated step-up is required. Contact the merchant to complete this sandbox intent. Do not start another payment.");
  else next.textContent = VeltraBrand.text("The outcome is not final. Contact the merchant to inspect and resolve this payment. Do not start another payment.");
}
if (form.dataset.completed === 'true') {button.disabled = true; scenario.disabled = true; result.textContent = VeltraBrand.text("Payment link completed. This sandbox payment link has already been used. No real money was charged.");}
else {
  const pending = JSON.parse(sessionStorage.getItem(storageKey) || 'null');
  if (pending) {scenario.value = pending.token; scenario.disabled = true; if (pending.payment) finish(pending.payment); else next.textContent = VeltraBrand.text("A previous response was interrupted. Confirm again to recover the same attempt.");}
}
form.addEventListener('submit', async event => {
  event.preventDefault(); if (button.disabled) return;
  button.disabled = true; scenario.disabled = true; result.textContent = VeltraBrand.text("Processing simulated payment…"); next.textContent = '';
  try {
    let attempt = JSON.parse(sessionStorage.getItem(storageKey) || 'null');
    if (!attempt) {attempt = {key: crypto.randomUUID(), token: scenario.value}; sessionStorage.setItem(storageKey, JSON.stringify(attempt));}
    const response = await fetch(`/v1/checkout/${encodeURIComponent(linkId)}/pay`, {method: 'POST', headers: {'Content-Type': 'application/json', 'Idempotency-Key': attempt.key}, body: JSON.stringify({payment_token: attempt.token})});
    const payment = await response.json(); if (!response.ok) throw Error(typeof payment.detail === 'string' ? payment.detail : VeltraBrand.text("Checkout is unavailable. Contact the merchant."));
    attempt.payment = payment; sessionStorage.setItem(storageKey, JSON.stringify(attempt)); finish(payment); await loadReceipt();
  } catch (error) {result.textContent = error.message; next.textContent = VeltraBrand.text("The response was interrupted or unavailable. Retry to recover the same attempt; do not start another payment."); button.disabled = false;}
});

async function loadReceipt() {
  const response = await fetch('/v1/checkout/' + encodeURIComponent(linkId) + '/receipt');
  if (!response.ok) return;
  const receipt = await response.json();
  if (receipt.receipt_id) {
    document.querySelector('#receipt')?.remove();
    const evidence = document.createElement('p'); evidence.id='receipt';
    evidence.textContent='Sandbox Receipt | ' + receipt.receipt_id + ' | PHP ' + (receipt.amount/100).toFixed(2) + ' | ' + receipt.status;
    document.querySelector('#checkout-next').append(evidence);
  }
}
loadReceipt();
