"use strict";
// Presentation only. The workspace currently supports Philippine Time explicitly.
const veltraDate = value => new Date(typeof value==='string' && /^\d{4}-\d{2}-\d{2}T/.test(value) && !/(Z|[+-]\d{2}:\d{2})$/.test(value) ? value+'Z' : value);
const veltraMessages=Object.freeze({
  recovery_sent:['If eligible, instructions are available in the operator local synthetic mailbox. No email is sent.','Kung maaari ang account, nasa lokal na synthetic mailbox ng operator ang mga tagubilin. Walang ipinadalang email.','Kung eligible ang account, nasa local synthetic mailbox ng operator ang instructions. Walang real email.'],
  password_changed:['Password changed. Sign in with your new password and required MFA.','Napalitan ang password. Mag-sign in gamit ang bagong password at kinakailangang MFA.','Changed na ang password. Mag-sign in gamit ang new password at required MFA.'],
  email_verified:['Email verified. You can sign in.','Nakumpirma ang email. Maaari ka nang mag-sign in.','Verified na ang email. Puwede ka nang mag-sign in.'],
  mfa_invalid:['MFA code is invalid or has already been used','Hindi valid o nagamit na ang MFA code.','Invalid o nagamit na ang MFA code.'],
  link_invalid:['Link is invalid, expired or already used','Hindi valid, nag-expire o nagamit na ang link.','Invalid, expired o used na ang link.'],
  payment_pending:['Payment is pending. Check the recorded status before retrying.','Nakabinbin ang bayad. Suriin ang naka-record na katayuan bago subukan muli.','Pending ang payment. Check muna ang recorded status bago mag-retry.'],
  refund_processing:['Refund is processing. Check the recorded status before retrying.','Pinoproseso ang refund. Suriin ang naka-record na katayuan bago subukan muli.','Processing ang refund. Check muna ang recorded status bago mag-retry.'],
  identity_restricted:['Test capture is restricted pending identity review.','Limitado ang test capture habang hinihintay ang identity review.','Restricted ang test capture habang pending ang identity review.'],
  privacy_export:['Export page is ready. Access expires after 20 minutes.','Handa na ang pahina ng export. Mag-e-expire ang access pagkalipas ng 20 minuto.','Ready na ang export page. Expires ang access after 20 minutes.'],
  settlement_review:['Review saved settlement evidence. A match does not prove a bank deposit.','Suriin ang naka-save na settlement evidence. Hindi patunay ng deposito sa bangko ang match.','Review ang saved settlement evidence. Hindi bank deposit proof ang match.']
});
window.VeltraUI = Object.freeze({
  message(key) {const language=localStorage.getItem('veltra_guidance_language')||'en';return veltraMessages[key]?.[{en:0,tl:1,mix:2}[language]??0]||'';},
  timezone: 'Asia/Manila',
  timestamp(value) { return value ? +veltraDate(value) : NaN; },
  serviceError() { return 'Veltra is temporarily unavailable. Please try again shortly.'; },
  error(detail, status) {
    if (status >= 500) return this.serviceError();
    const value=typeof detail==='string'?detail:'';
    if(value==='MFA code is invalid or has already been used')return this.message('mfa_invalid');
    if(value==='Link is invalid, expired or already used')return this.message('link_invalid');
    if(value==='Synthetic identity verification required before capture')return this.message('identity_restricted');
    if (/session.*invalid|session.*expired/i.test(value)) return 'Your session has expired. Please sign in again.';
    if (/idempotency/i.test(value)) return 'This request was already used with different details. Review your information before trying again.';
    if (/payment_link_not_available|Checkout unavailable/i.test(value)) return 'This payment link is no longer available.';
    if (status===403 || /RLS|permission denied/i.test(value)) return "You don't have permission to view or change this record.";
    if (status===429) return 'Too many requests. Please wait before trying again.';
    if (!value || /traceback|sqlalchemy|SELECT\s|INSERT\s|constraint|[a-z]+_[a-z]+/i.test(value)) return 'This request could not be completed. Review your details or contact support.';
    return value;
  },
  customer(name, reference=null) { return typeof name==='string' && name.trim() ? name : reference ? 'Customer Details Unavailable' : 'Not Provided'; },
  feeLabel(bps) { return 'Veltra Platform Fee'+(Number.isSafeInteger(bps) && bps>=0 ? ' ('+(bps/100)+'%)' : ''); },
  settlement(value) { return ({not_recorded:'No Settlement Recorded Yet',simulated:'Simulated Settlement Recorded'})[value] || 'Settlement Details Unavailable'; },
  refund(amount, total, currency='PHP') {
    if (!Number.isSafeInteger(amount)) return 'Refund Details Unavailable';
    if (amount===0) return 'No refunds have been recorded.';
    return this.currency(amount,currency)+(amount===total?' fully refunded':' refunded');
  },
  event(value) {
    return ({product_created:'Product Created',checkout_link_generated:'Checkout Link Created',payment_submitted:'Payment Created',
      'payment.intent.created':'Payment Created','payment_intent.created':'Payment Created','payment.capture.succeeded':'Payment Confirmed',
      'payment_intent.succeeded':'Payment Confirmed','payment_intent.payment_failed':'Payment Failed','payment_intent.failed':'Payment Failed','payment_intent.processing':'Payment Processing',
      'payment_intent.requires_action':'Additional Authentication Required','platform_fee.recorded':'Platform Fee Recorded',
      'allocation.created':'Merchant Allocation Recorded','connect.allocated':'Merchant Allocation Recorded',
      'connect.refund_compensated':'Refund Allocation Adjusted','refund.succeeded':'Refund Completed',
      'receipt.generated':'Receipt Created',settlement_simulated:'Simulated Settlement Recorded'})[value] || 'Payment Activity Recorded';
  },
  events(records) {
    return [...(records||[])].sort((a,b)=>{
      const x=this.timestamp(a.created_at),y=this.timestamp(b.created_at);
      return (Number.isFinite(x)?x:Infinity)-(Number.isFinite(y)?y:Infinity);
    });
  },
  phpInput(value, allowZero=false) {
    const text=String(value).trim();
    if(!/^\d{1,12}(?:\.\d{1,2})?$/.test(text)) throw Error('Enter a PHP amount with up to two decimal places, such as 900.00.');
    const [whole, fraction='']=text.split('.');
    const units=BigInt(whole)*100n+BigInt(fraction.padEnd(2,'0'));
    if(units>10000000000n || units<(allowZero?0n:1n)) throw Error('Enter an amount '+(allowZero?'from 0.00':'from 0.01')+' to 100,000,000.00 PHP.');
    return Number(units);
  },
  phpDecimal(units) {
    if(!Number.isSafeInteger(units)||units<0) throw Error('The recorded amount is unavailable.');
    return String(BigInt(units)/100n)+'.'+String(BigInt(units)%100n).padStart(2,'0');
  },
  settlementCSV(text) {
    if(new TextEncoder().encode(text).length>1048576) throw Error('Choose a test CSV file smaller than 1 MB.');
    const rows=[];let row=[],cell='',quoted=false,closed=false;
    text=text.replace(/^\uFEFF/,'');
    const pushCell=()=>{row.push(cell);cell='';closed=false;if(row.length>20)throw Error('Use at most 20 columns.');};
    const pushRow=()=>{pushCell();if(row.some(v=>v.trim()))rows.push(row);row=[];if(rows.length>1001)throw Error('Use at most 1,000 records.');};
    for(let i=0;i<text.length;i++) {
      const c=text[i];
      if(quoted){if(c==='"'){if(text[i+1]==='"'){cell+='"';i++;}else{quoted=false;closed=true;}}else cell+=c;continue;}
      if(c===',')pushCell();
      else if(c==='\r'||c==='\n'){if(c==='\r'&&text[i+1]==='\n')i++;pushRow();}
      else if(c==='"'&&!cell&&!closed)quoted=true;
      else {if(closed||c==='"')throw Error('The CSV contains an invalid quoted field.');cell+=c;}
    }
    if(quoted)throw Error('The CSV contains an unfinished quoted field.');
    if(cell||row.length||closed)pushRow();
    if(rows.length<2)throw Error('Include a header and at least one test record.');
    const headers=rows.shift().map(v=>v.trim());
    if(headers.some(v=>!v)||new Set(headers).size!==headers.length)throw Error('Use unique, nonempty column names.');
    if(rows.some(r=>r.length!==headers.length))throw Error('Every record must have the same number of columns as the header.');
    return {headers,rows};
  },
  currency(amount, currency='PHP') {
    if(!Number.isSafeInteger(amount) || !/^[A-Z]{3}$/.test(currency)) return 'Not available';
    const value=BigInt(amount),absolute=value<0n?-value:value,whole=absolute/100n;
    const signed=value<0n?(whole===0n?-0:-whole):whole;
    return new Intl.NumberFormat('en-PH',{style:'currency',currency,minimumFractionDigits:2,maximumFractionDigits:2}).formatToParts(signed).map(part=>part.type==='fraction'?String(absolute%100n).padStart(2,'0'):part.value).join('');
  },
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
  status(value) { return ({succeeded:'Payment Successful',paid:'Paid',active:'Active',failed:'Payment Failed',processing:'Processing',requires_action:'Action Required',requires_payment_method:'Payment Method Required',authorized:'Payment Authorized',captured:'Payment Captured',refunded:'Refunded',disputed:'Disputed',canceled:'Canceled',expired:'Expired',disabled:'Disabled',requires_capture:'Authorized, Awaiting Capture',unconfirmed:'Outcome Unconfirmed',not_required:'Not Required',not_applicable:'Not Applicable',not_captured:'Not Captured',approved:'Approved',pending:'Pending',declined:'Declined',released:'Released'})[value] || 'Status unavailable'; },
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

// Keep keyboard focus within an open native modal, including dynamically added fields.
document.addEventListener('keydown', event => {
  if(event.key !== 'Tab')return;
  const dialogs=[...document.querySelectorAll('dialog[open]')],dialog=dialogs.at(-1);
  if(!dialog)return;
  const controls=[...dialog.querySelectorAll('a[href],button,input,select,textarea,summary,[tabindex]:not([tabindex="-1"])')]
    .filter(node=>!node.matches(':disabled')&&!node.closest('[hidden],[inert]')&&node.getClientRects().length);
  const first=controls[0],last=controls.at(-1);
  if(!first){event.preventDefault();dialog.focus();return;}
  if(!dialog.contains(document.activeElement)||(event.shiftKey&&document.activeElement===first)){
    event.preventDefault();(event.shiftKey?last:first).focus();
  }else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
});
