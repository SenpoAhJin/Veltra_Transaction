"use strict";
// Presentation only. The workspace currently supports Philippine Time explicitly.
const veltraDate = value => new Date(typeof value==='string' && /^\d{4}-\d{2}-\d{2}T/.test(value) && !/(Z|[+-]\d{2}:\d{2})$/.test(value) ? value+'Z' : value);
window.VeltraUI = Object.freeze({
  timezone: 'Asia/Manila',
  timestamp(value) { return value ? +veltraDate(value) : NaN; },
  serviceError() { return 'Veltra is temporarily unavailable. Please try again shortly.'; },
  currency(amount, currency='PHP') { return Number.isSafeInteger(amount) ? new Intl.NumberFormat('en-PH',{style:'currency',currency}).format(amount/100) : 'Not available'; },
  date(value) { if (!value) return 'Not recorded'; const d=veltraDate(value); return Number.isNaN(+d)?'Not recorded':new Intl.DateTimeFormat('en-PH',{timeZone:'Asia/Manila',year:'numeric',month:'long',day:'numeric'}).format(d); },
  time(value) { if (!value) return 'Not recorded'; const d=veltraDate(value); return Number.isNaN(+d)?'Not recorded':new Intl.DateTimeFormat('en-PH',{timeZone:'Asia/Manila',hour:'numeric',minute:'2-digit'}).format(d); },
  recordLabel(value) {
    const labels={merchants:'Merchant Workspaces',users:'Account Members',sessions:'Account Sessions',customers:'Customers',payment_intents:'Payments',payment_links:'Payment Links',idempotency_records:'Payment Retry Protection',ledger_transactions:'Financial Transactions',ledger_entries:'Accounting Entries',refunds:'Refunds',products:'Products',prices:'Product Prices',subscriptions:'Subscriptions',invoices:'Invoices',invoice_line_items:'Invoice Items',billing_idempotency:'Billing Retry Protection',sandbox_clocks:'Sandbox Calendar',disputes:'Disputes',dispute_evidence:'Dispute Evidence',settlement_batches:'Settlement Imports',settlement_rows:'Imported Payments',risk_rules:'Risk Policies',risk_assessments:'Risk Assessments',risk_reviews:'Risk Reviews',graph_relationships:'Recorded Relationships',financial_insights:'Financial Scenarios',outbox_events:'Workspace Events',webhook_endpoints:'Webhook Destinations',webhook_deliveries:'Webhook Deliveries',webhook_delivery_jobs:'Delivery Scheduling',merchant_onboarding:'Workspace Setup',automation_controls:'Automation Settings',automation_rules:'Automation Policies',automation_executions:'Scenario Executions',automation_audit:'Automation History',governance_audit:'Privacy And Administration History',connected_accounts:'Connected Accounts',connect_allocations:'Payment Allocations',connect_compensations:'Refund Adjustments',connect_payouts:'Simulated Payouts',connect_audit:'Connect History',mfa_credentials:'Authenticator Settings',api_credentials:'API Credentials',security_rate_limits:'Access Protection',verification_cases:'Verification Cases',verification_history:'Verification History'};
    return labels[value]||'Workspace Records';
  },
  timezoneLabel() { return 'Philippine Time (Asia/Manila)'; },
  absolute(value) { return value && Number.isFinite(+veltraDate(value)) ? this.date(value)+' at '+this.time(value)+' (Philippine Time)' : 'Not recorded'; },
  relative(value, now=Date.now()) {
    if (!value || !Number.isFinite(+veltraDate(value)) || !Number.isFinite(+now)) return 'Not recorded';
    const delta=veltraDate(value)-now;
    if (delta===0) return 'Expired';
    const seconds=Math.abs(delta)/1000;
    if(seconds<60) return delta>0?'Expires in less than a minute':'Expired less than a minute ago';
    const unit=seconds<3600?'minute':seconds<86400?'hour':'day';
    const divisor=unit==='minute'?60:unit==='hour'?3600:86400;
    const count=delta>0?Math.ceil(seconds/divisor):Math.floor(seconds/divisor);
    const label=count+' '+unit+(count===1?'':'s');
    return delta>0?'Expires in '+label:'Expired '+label+' ago';
  },
  status(value) { return ({succeeded:'Payment Successful',paid:'Paid',active:'Active',failed:'Payment Failed',processing:'Processing',requires_action:'Action Required',expired:'Expired',disabled:'Disabled'})[value] || 'Status unavailable'; },
  reference(value) { return typeof value==='string' ? value : 'Not recorded'; },
  expiry(preset, value, now=Date.now()) {
    if(preset==='never') return null;
    if(['1','7','30'].includes(preset)) return new Date(now+Number(preset)*86400000).toISOString();
    if(preset!=='custom') throw Error('Choose a supported expiration option.');
    if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) throw Error('Choose a valid date and time.');
    const date=new Date(value+':00+08:00');
    if(Number.isNaN(+date) || new Date(+date+8*3600000).toISOString().slice(0,16)!==value || +date<=now) throw Error('Choose a valid future date and time.');
    return date.toISOString();
  }
});
