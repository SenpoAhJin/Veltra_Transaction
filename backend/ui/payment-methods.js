'use strict';
const settings=document.querySelector('#method-settings'), status=document.querySelector('#settings-status');
const token=localStorage.getItem('veltra_token');
async function load() {
  settings.replaceChildren();
  if(!token){status.textContent='Sign in to view merchant payment methods.';document.querySelector('#settings-signin').hidden=false;return;}
  try {
    const headers={Authorization:'Bearer '+token};
    const [response,profile,reportResponse]=await Promise.all([fetch('/v1/payment_methods',{headers}),fetch('/v1/me',{headers}),fetch('/v1/payment_methods/report',{headers}).catch(()=>null)]);
    if(!response.ok||!profile.ok)throw Error('Sign in to view your authorized settings.');
    const methods=await response.json(), me=await profile.json();
    const report=reportResponse?.ok?await reportResponse.json().catch(()=>null):null;
    for(const method of methods) {
      const panel=document.createElement('section');panel.className='panel';
      const heading=document.createElement('h2');heading.textContent=method.display_name;panel.append(heading);
      const details=document.createElement('p');
      details.textContent=(method.enabled?'Enabled':'Disabled')+' · '+method.currencies.join(', ')+' · '+(method.refund_support?'Refunds and partial refunds supported':'In-app refunds unavailable')+' · '+(method.recurring_support?'Synthetic saved references supported':'Automatic recurring charging unavailable')+'.';panel.append(details);
      const capture=document.createElement('p');capture.textContent='Capture: '+(method.capture_behavior==='automatic_or_manual'?'automatic or merchant-controlled manual capture':'after simulated confirmation')+'. Authentication: '+({synthetic_challenge:'synthetic challenge',synthetic_approval:'synthetic approval',synthetic_bank_approval:'synthetic bank approval',none:'none'})[method.authentication_behavior]+'. Eligible amounts: PHP 0.01–100,000,000.00. Live provider unavailable.';panel.append(capture);
      const recorded=report?.methods.find(row=>row.method_id===method.id);
      if(recorded){
        const heading=document.createElement('h3');heading.textContent='Recorded Sandbox Activity';panel.append(heading);
        const list=document.createElement('dl');
        const values={'Payment Attempts':String(recorded.attempts),'Successful Attempts':String(recorded.successful_attempts),'Success Rate':recorded.success_rate===null?'No Attempts Recorded':(recorded.success_rate*100).toFixed(1)+'%','Captured Amount':VeltraUI.currency(recorded.captured_amount),'Authorized Amount':VeltraUI.currency(recorded.authorized_amount),'Pending Amount':VeltraUI.currency(recorded.pending_amount),'Platform Fee Revenue':VeltraUI.currency(recorded.platform_fee_revenue),'Merchant Allocation':VeltraUI.currency(recorded.merchant_allocation),'Refunded Amount':VeltraUI.currency(recorded.refunded_amount),'Dispute Amount':VeltraUI.currency(recorded.dispute_amount),'Matched Settlement Records':String(recorded.settlement_evidence.length)};
        for(const [label,value] of Object.entries(values)){const term=document.createElement('dt'),detail=document.createElement('dd');term.textContent=label;detail.textContent=value;list.append(term,detail);}panel.append(list);
      }
      if(method.simulator_available&&me.role==='owner') {
        const label=document.createElement('label'),toggle=document.createElement('input');toggle.type='checkbox';toggle.checked=method.enabled;label.append(toggle,document.createTextNode(' Enable '+method.display_name));panel.append(label);
        toggle.onchange=async()=>{
          toggle.disabled=true;
          try {const response=await fetch('/v1/payment_methods/'+encodeURIComponent(method.id),{method:'PUT',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({enabled:toggle.checked})});if(!response.ok)throw Error('Payment method settings could not be saved.');status.textContent='Payment method settings saved.';await load();}
          catch(error){status.textContent=error.message;toggle.checked=!toggle.checked;toggle.disabled=false;}
        };
      }
      settings.append(panel);
    }
    const evidence=document.createElement('p');
    evidence.textContent=report?'Incoming test notifications: '+report.unmatched_transfers+' unmatched, '+report.duplicate_notifications+' duplicate deliveries, '+report.provider_event_failures+' rejected, '+report.pending_events+' awaiting processing. Recorded account payouts: '+report.payout_evidence.length+'. Allocations do not establish settlement or funds delivered. Provider costs and net profit are unavailable.':'Recorded method activity could not be loaded. Refresh to try again.';
    settings.append(evidence);
  } catch(error){status.textContent=error.message;document.querySelector('#settings-signin').hidden=false;}
}
load();
