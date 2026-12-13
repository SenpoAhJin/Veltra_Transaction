'use strict';
const $ = selector => document.querySelector(selector);
const isPayments = location.pathname === '/payments';
let token = localStorage.getItem('veltra_token'), payments = [], customers = [], page = 1, merchantId;
const money = (amount, currency = 'PHP') => (amount / 100).toLocaleString('en-PH', {style: 'currency', currency});
const date = value => new Date(value.endsWith('Z') || /[+-]\d\d:\d\d$/.test(value) ? value : value + 'Z');
const dayKey = value => new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Manila', year: 'numeric', month: '2-digit', day: '2-digit'}).format(value);
function node(tag, text, className) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (className) el.className = className; return el; }
async function api(path, options = {}) {
  const response = await fetch(path, {...options, headers: {'Content-Type': 'application/json', ...(token ? {Authorization: 'Bearer ' + token} : {}), ...options.headers}});
  const data = await response.json();
  if (!response.ok) {
    if (response.status === 401) {token = null; localStorage.removeItem('veltra_token'); $('#app').hidden = true; $('#auth').hidden = false; $('#logout').hidden = true;}
    throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || 'Request failed'));
  }
  return data;
}
const post = (path, body, headers = {}) => api(path, {method: 'POST', body: JSON.stringify(body), headers});
async function busy(button, work, message) {
  if (button.disabled) return;
  button.disabled = true;
  try { await work(); } catch (error) { $(message).textContent = error.message; } finally { button.disabled = false; }
}
async function authenticate(register, button) {
  await busy(button, async () => {
    const payload = {email: $('#email').value, password: $('#password').value};
    if (!register) payload.code = $('#otp').value;
    if (register) payload.merchant_name = $('#merchant').value;
    const result = await post('/v1/auth/' + (register ? 'register' : 'login'), payload);
    token = result.access_token; localStorage.setItem('veltra_token', token); $('#password').value = ''; $('#authmsg').textContent = ''; await load();
  }, '#authmsg');
}
$('#auth-form').addEventListener('submit', event => { event.preventDefault(); authenticate(false, event.submitter); });
$('#register').onclick = () => {if ($('#auth-form').reportValidity()) authenticate(true, $('#register'));};
$('#logout').onclick = () => busy($('#logout'), async () => {
  await post('/v1/auth/logout', {}); token = null; localStorage.removeItem('veltra_token'); location.reload();
}, '#error');
$('#menu').onclick = () => {const open = document.body.classList.toggle('menu-open'); $('#menu').setAttribute('aria-expanded', String(open));};
document.addEventListener('keydown', event => {if (event.key === 'Escape') {document.body.classList.remove('menu-open'); $('#menu').setAttribute('aria-expanded', 'false');}});
document.querySelectorAll('.close').forEach(button => button.onclick = () => button.closest('dialog').close());
document.querySelector(`[data-route="${isPayments ? 'payments' : 'overview'}"]`).setAttribute('aria-current', 'page');
$('#overview').hidden = isPayments; $('#filters').hidden = !isPayments; $('#all-payments').hidden = isPayments;
if (isPayments) {$('#page-title').textContent = 'Payments'; $('#breadcrumb').textContent = 'Workspace / Payments'; $('#subtitle').textContent = 'Find a transaction, understand its state and take a safe next step.'; $('#new-payment').textContent = 'New payment'; $('#table-title').textContent = 'All transactions';}
document.title = 'Veltra · ' + (isPayments ? 'Payments' : 'Overview');
function filtered() {
  const search = $('#search').value.toLowerCase(), status = $('#status').value, days = Number($('#period').value);
  return payments.filter(p => (!status || p.status === status) && (!days || date(p.created_at).getTime() >= Date.now() - days * 86400000) && [p.id, p.description, customerName(p.customer_id)].join(' ').toLowerCase().includes(search));
}
function customerName(id) { return customers.find(c => c.id === id)?.name || id || 'No customer attached'; }
function renderTable() {
  const rows = isPayments ? filtered() : payments.slice(0, 5), size = isPayments ? 10 : 5;
  const pages = Math.max(1, Math.ceil(rows.length / size)); page = Math.min(page, pages);
  $('#payments').replaceChildren();
  rows.slice((page - 1) * size, page * size).forEach(p => {
    const tr = node('tr'), id = node('td'), button = node('button', p.id.slice(0, 8));
    button.title = p.id; button.setAttribute('aria-label', 'View payment ' + p.id); button.onclick = () => showDetail(p.id); id.append(button); tr.append(id, node('td', customerName(p.customer_id)), node('td', money(p.amount, p.currency)));
    const status = node('td'); status.append(node('span', p.status.replaceAll('_', ' '), 'badge ' + p.status));
    tr.append(status, node('td', date(p.created_at).toLocaleDateString('en-PH', {timeZone: 'Asia/Manila'}))); $('#payments').append(tr);
  });
  $('#empty').hidden = rows.length > 0; $('#empty').textContent = payments.length ? 'No payments match these filters.' : 'No payments yet. Create a sandbox payment to get started.';
  $('#row-count').textContent = `${rows.length} matching record(s) · latest ${payments.length} loaded`;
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
  $('#chart-note').textContent = 'Based on the latest 100 payment records. Empty days show zero.';
}
async function load() {
  $('#loading').hidden = false; $('#error').hidden = true; $('#retry').hidden = true;
  try {
    const me = await api('/v1/me'); merchantId = me.merchant_id; $('#merchant-name').textContent = me.merchant_name;
    $('#auth').hidden = true; $('#app').hidden = false; $('#logout').hidden = false;
    const [summary, records, buyers] = await Promise.all([api('/v1/dashboard/summary'), api('/v1/payment_intents'), api('/v1/customers')]);
    payments = records; customers = buyers;
    $('#volume').textContent = money(summary.gross_volume); $('#success').textContent = summary.payment_count ? (100 * summary.succeeded_count / summary.payment_count).toFixed(1) + '%' : '—';
    $('#payment-count').textContent = `${summary.succeeded_count} succeeded / ${summary.payment_count} intents`;
    $('#risk-count').textContent = summary.open_risk_reviews;
    $('#alerts').replaceChildren(node('div', `${summary.open_risk_reviews} pending risk review(s)`, 'alert'), node('div', `${payments.filter(p => p.status === 'processing').length} processing outcome(s) in the latest 100 payments`, 'alert'));
    $('#alerts').append(node('small', 'Risk review interface is awaiting implementation. Processing payments can be inspected from Payments.'));
    renderChart(); renderTable();
  } catch (error) {payments = []; customers = []; $('#error').textContent = error.message; $('#error').hidden = false; $('#retry').hidden = false; $('#payments').replaceChildren(); $('#volume').textContent = '—'; $('#success').textContent = '—'; $('#risk-count').textContent = '—'; $('#chart').replaceChildren(); $('#alerts').replaceChildren(); $('#row-count').textContent = 'Records unavailable'; $('#empty').hidden = true;}
  finally {$('#loading').hidden = true;}
}
$('#retry').onclick = load;
$('#new-payment').onclick = () => {
  const pending = JSON.parse(sessionStorage.getItem('veltra_pending_payment_' + merchantId) || 'null');
  if (pending) {$('#amount').value = pending.body.amount; $('#description').value = pending.body.description; $('#create-msg').textContent = 'Retry this interrupted creation to recover the same payment.';}
  $('#create-dialog').showModal();
};
// Retain the key and exact request after an uncertain network response. Retrying
// the form reuses the intent rather than creating another financial operation.
$('#create-form').addEventListener('submit', event => {
  event.preventDefault(); busy($('#create-submit'), async () => {
    const amount = Number($('#amount').value); if (!Number.isSafeInteger(amount) || amount <= 0) throw Error('Enter a positive integer amount in centavos.');
    const body = {amount, currency: 'PHP', description: $('#description').value}, storageKey = 'veltra_pending_payment_' + merchantId;
    let pending = JSON.parse(sessionStorage.getItem(storageKey) || 'null');
    if (pending && JSON.stringify(pending.body) !== JSON.stringify(body)) throw Error('An earlier creation has an uncertain outcome. Retry its original amount and description before starting another payment.');
    if (!pending) {pending = {body, key: crypto.randomUUID()}; sessionStorage.setItem(storageKey, JSON.stringify(pending));}
    const intent = await post('/v1/payment_intents', pending.body, {'Idempotency-Key': pending.key});
    // Creation is known; subsequent failures are recovered through this intent.
    sessionStorage.removeItem(storageKey); $('#create-msg').textContent = 'Created payment ' + intent.id;
    $('#create-dialog').close(); await load(); await showDetail(intent.id);
    try {await post(`/v1/payment_intents/${intent.id}/confirm`, {payment_token: $('#scenario').value}); await load(); await showDetail(intent.id);}
    catch (error) {$('#detail-msg').textContent = `Payment ${intent.id} was created. ${error.message} Refresh its details before retrying confirmation.`;}
    $('#create-form').reset();
  }, '#create-msg');
});
async function showDetail(id) {
  $('#detail').replaceChildren(); $('#detail-actions').replaceChildren(); $('#detail-msg').textContent = 'Loading payment…';
  if (!$('#detail-dialog').open) $('#detail-dialog').showModal();
  try {
    const p = await api('/v1/payment_intents/' + id); $('#detail-msg').textContent = '';
    const dl = node('dl'); for (const [label, value] of Object.entries({Reference: p.id, Amount: money(p.amount, p.currency), Status: p.status.replaceAll('_', ' '), Customer: customerName(p.customer_id), Description: p.description || 'None', Refunded: money(p.refunded_amount, p.currency)})) dl.append(node('dt', label), node('dd', value));
    $('#detail').append(dl, node('p', 'Sandbox simulation only. No real money was charged.'));
    for (const refund of p.refunds) $('#detail').append(node('p', `Refund ${refund.id}: ${money(refund.amount)} · ${refund.status}`));
    const refresh = node('button', 'Refresh details', 'secondary'); refresh.onclick = () => showDetail(id); $('#detail-actions').append(refresh);
    const action = (text, endpoint, outcome, explanation) => {const button = node('button', text); button.onclick = () => busy(button, async () => {
      if (!window.confirm(`${explanation}\n${money(p.amount)} · ${p.id}\nSandbox only; no real money moves.`)) return;
      await post(`/v1/payment_intents/${id}/${endpoint}`, {payment_token: outcome}); await load(); await showDetail(id);
    }, '#detail-msg'); $('#detail-actions').append(button);};
    if (p.status === 'processing') {action('Resolve as succeeded', 'resolve', 'tok_success', 'Record this uncertain outcome as succeeded?'); action('Resolve as failed', 'resolve', 'tok_declined', 'Record this uncertain outcome as failed?');}
    if (['requires_action', 'requires_payment_method'].includes(p.status)) action(p.status === 'requires_action' ? 'Complete simulated step-up' : 'Simulate success', 'confirm', 'tok_success', 'Confirm this sandbox payment?');
  } catch (error) {$('#detail-msg').textContent = error.message;}
}
$('#ask-form').addEventListener('submit', event => {event.preventDefault(); busy(event.submitter, async () => {const result = await post('/v1/assistant/ask', {question: $('#question').value}); $('#answer').textContent = result.answer; $('#provenance').textContent = `Source: ${result.source} · ${result.period}`;}, '#answer');});
$('#export').onclick = () => {
  // Prefix spreadsheet formulas in user-provided text, then RFC 4180 quote cells.
  const cell = value => '"' + String(value ?? '').replace(/^[=+@\-\t\r]/, "'$&").replaceAll('"', '""') + '"';
  const rows = [['Payment ID', 'Customer', 'Amount (centavos)', 'Currency', 'Status', 'Created at', 'Description'], ...filtered().map(p => [p.id, customerName(p.customer_id), p.amount, p.currency, p.status, p.created_at, p.description])];
  const url = URL.createObjectURL(new Blob([rows.map(row => row.map(cell).join(',')).join('\r\n')], {type: 'text/csv;charset=utf-8'}));
  const a = node('a'); a.href = url; a.download = 'veltra-sandbox-payments.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
};
if (token) load();
