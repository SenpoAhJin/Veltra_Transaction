'use strict';
/* Veltra operations: only calls the existing merchant-scoped sandbox API.
   DOM construction uses textContent; no user/provider data is rendered as HTML. */
(() => {
  const $ = id => document.getElementById(id);
  const section = location.pathname.slice(1).replace(/\/$/, '');
  const pages = {
    customers: ['Customers', VeltraBrand.text("Manage customers attached to your synthetic merchant workspace.")],
    disputes: ['Disputes', VeltraBrand.text("Review sandbox dispute cases and immutable evidence history.")],
    reconcile: ['Reconciliation', VeltraBrand.text("Compare synthetic settlement imports to captured payments.")],
    risk: ['Risk & Graph', VeltraBrand.text("Review activity flagged by recorded rules and inspect its evidence. A rule flag or relationship is not proof of fraud.")],
    insights: ['Financial Insights', VeltraBrand.text("Scenario forecasts with evidence and explicitly uncalibrated uncertainty.")],
    developers: ['Developers', VeltraBrand.text("Inspect sandbox webhooks, event deliveries and API documentation.")],
    billing: ['Billing', VeltraBrand.text("Create products and prices, then bill a customer once or on a recurring schedule. Adjust eligible unpaid invoices with credit notes. Credits do not create refunds. Taxes and proration are unavailable.")],
    identity: ['Identity Verification', VeltraBrand.text("Keep sensitive reviews clear, auditable and explicitly synthetic.")],
    connect: ['Connect', VeltraBrand.text("Connected accounts represent test sellers. Allocations record their share of captured payments; they are not bank deposits. Simulated payouts do not move money.")],
    automate: ['Automate', VeltraBrand.text("Rules are transparent, bounded and auditable, with approval for every execution.")],
    administration: ['Administration', VeltraBrand.text("Authorized administrators oversee merchant workspaces. Identity and privacy decisions require their separately authorized review workflows.")],
    privacy: ['Privacy', VeltraBrand.text("Review stored synthetic information, request exports and manage eligible privacy requests. Holds and retention rules can prevent deletion.")],
    security: ['Security Settings', VeltraBrand.text("Protect sign-in with an authenticator, review active sessions and manage team access. API keys grant only their recorded scopes; store recovery codes privately.")]
  };
  const page = pages[section];
  if (!page) { location.replace('/'); return; }
  $('page-title').textContent = page[0];
  $('subtitle').textContent = page[1];
  $('breadcrumb').textContent = 'Workspace / ' + page[0];
  document.title = 'Veltra · ' + page[0];
  for (const link of document.querySelectorAll('#sidebar a[href]')) {
    if (link.getAttribute('href') === '/' + section) link.setAttribute('aria-current', 'page');
  }
  const authToken = () => localStorage.getItem('veltra_token');
  const money = (amount,currency='PHP') => VeltraUI.currency(amount,currency);
  const short = value => String(value ?? '—').slice(0, 16);
  const displayDate = value => value ? VeltraUI.absolute(value) : 'Not recorded';
  const el = (tag, content, cls) => {
    const n = document.createElement(tag); if (content !== undefined && content !== null) n.textContent = String(content);
    if (cls) n.className = cls; return n;
  };
  const add = (parent, ...children) => {parent.append(...children); return parent;};
  function field(label, type='text', required=true) {
    const wrap=el('label',label); const input=document.createElement(type==='textarea'?'textarea':'input');
    if(type!=='textarea')input.type=type; input.required=required; wrap.append(input); return {wrap,input};
  }
  function phpField(label, zero=false) {const f=field(label);f.input.inputMode='decimal';f.input.dataset.php=zero?'zero':'positive';f.units=()=>VeltraUI.phpInput(f.input.value,zero);return f;}
  function box(title, text) {const b=el('section',undefined,'ops-panel');add(b,el('h2',VeltraBrand.status(title)));if(text)add(b,el('p',text,'intro'));return b;}
  function button(text,fn,secondary=false){const b=el('button',VeltraBrand.status(text),secondary?'secondary':'');b.type='button';b.addEventListener('click',fn);return b;}
  const status = value => el('span',VeltraBrand.status(value||'unknown'),'ops-status '+String(value||'').replace(/[^a-z_]/gi,''));
  function rec(title, meta, state){const r=el('article',undefined,'ops-record');add(r,el('h3',title),el('p',meta));if(state)r.append(status(state));return r;}
  function empty(text){return el('p',text,'ops-muted');}
  const feedback = target => {const n=el('p','', 'ops-feedback');n.setAttribute('role','status');target.append(n);return n;};
  // Drafts contain synthetic choices only and are scoped to the signed-in account.
  function guidedSteps(form, steps, scope, finish, submit, total=steps.length) {
    const key='veltra_wizard_v1_'+section+'_'+scope;
    let saved;try{saved=JSON.parse(sessionStorage.getItem(key)||'null');}catch{}
    let current=Number.isInteger(saved?.step)?Math.max(0,Math.min(saved.step,steps.length-1)):0;
    const progress=el('p');progress.setAttribute('role','status');
    const controls=el('div',undefined,'ops-actions'),back=button('Back',()=>show(current-1)),next=button('Next',()=>{
      const inputs=steps[current].querySelectorAll('input,select,textarea');
      for(const input of inputs){input.setCustomValidity('');if(input.dataset.php){try{VeltraUI.phpInput(input.value,input.dataset.php==='zero');}catch(error){input.setCustomValidity(error.message);}}if(!input.reportValidity())return;}
      show(current+1);
    });
    const inputs=[...form.querySelectorAll('input,select,textarea')];
    if(saved?.values)inputs.forEach((input,i)=>{if(typeof saved.values[i]==='string')input.value=saved.values[i];});
    function save(){sessionStorage.setItem(key,JSON.stringify({step:current,values:inputs.map(i=>i.value)}));}
    function show(index){current=index;steps.forEach((step,i)=>{step.hidden=i!==current;step.disabled=i!==current;});
      progress.textContent='Step '+(current+1)+' of '+total+' / '+steps[current].querySelector('legend').textContent;
      back.hidden=current===0;next.hidden=current===steps.length-1;submit.hidden=current!==steps.length-1;
      finish();save();progress.tabIndex=-1;progress.focus();}
    form.addEventListener('input',save);form.addEventListener('change',save);
    add(controls,back,next,submit);form.prepend(progress);form.append(controls);show(current);
    return {ready:()=>current===steps.length-1,clear:()=>sessionStorage.removeItem(key)};
  }
  function wizardStep(title,...children){const step=el('fieldset');add(step,el('legend',title),...children);return step;}
  function technicalRecord(record) {
    const details=el('details',undefined,'ops-technical');
    details.append(el('summary','Technical Details'),el('pre',JSON.stringify(record,null,2)));
    return details;
  }
  // Exact field allowlist: user content and API payloads are never rewritten.
  function detail(title, obj){
    $('detail-title').textContent=title;const root=$('detail-content');root.replaceChildren();
    const dl=el('dl',undefined,'ops-detail'),technical={};
    const identifiers=new Set(['ID','Payment','Payment ID','Payment IDs','Actor','Merchant','Endpoint','Reviewer','History']);
    for(const [key,value] of Object.entries(obj)) {
      if(identifiers.has(key)){technical[key]=value;continue;}
      if(key==='Lines' && Array.isArray(value)) {
        const list=el('section');list.append(el('h3','Invoice Items'));
        for(const line of value)list.append(rec(line.description||'Invoice Item','Quantity '+line.quantity+' / Unit Price '+money(line.unit_amount)+' / Total '+money(line.amount)));
        root.append(list);technical['Line Records']=value;continue;
      }
      add(dl,el('dt',key),el('dd',value===null||value===undefined?'Not recorded':(['Status','State','Identity State'].includes(key)?VeltraBrand.status(value):value)));
    }
    root.prepend(dl);if(Object.keys(technical).length)root.append(technicalRecord(technical));const kind={customers:'customer',disputes:'dispute',billing:'invoice'}[section];if(kind&&obj.ID){const link=el('a','Ask Veltra About This Record');link.href='/ask?type='+kind+'&record='+encodeURIComponent(obj.ID);root.append(link);}
    if(!$('detail-dialog').open)$('detail-dialog').showModal();return root;
  }
  $('close-detail').onclick=()=>$('detail-dialog').close();
  $('detail-dialog').addEventListener('close',()=>$('detail-content').replaceChildren());
  $('menu').onclick=()=>{const opened=document.body.classList.toggle('menu-open');$('menu').setAttribute('aria-expanded',String(opened));};
  document.addEventListener('keydown',e=>{if(e.key==='Escape'){document.body.classList.remove('menu-open');$('menu').setAttribute('aria-expanded','false');}});
  async function api(path,opts={}) {
    const token=authToken();if(!token){VeltraSession.leave();throw Error(VeltraBrand.text("Sign in to access merchant operations."));}
    const headers={'Content-Type':'application/json',Authorization:'Bearer '+token,...opts.headers};
    let resp;try{resp=await fetch(path,{...opts,headers});}catch{throw Error('Could not reach Veltra. Check your connection and retry.');}let result;try{result=await resp.json();}catch{result={};}
    if((resp.status===401&&String(result.detail).startsWith('Session is invalid'))||(resp.status===403&&result.detail==='Membership is disabled')){localStorage.removeItem('veltra_token');VeltraSession.leave();throw Error(VeltraBrand.text("Your session has expired. Sign in again."));}
    if(!resp.ok){const error=Error(VeltraUI.error(result.detail,resp.status));error.status=resp.status;throw error;}
    const listPaths=['/v1/customers','/v1/payment_intents','/v1/disputes','/v1/settlements','/v1/risk/reviews','/v1/risk/assessments','/v1/risk/rules','/v1/graph/relationships','/v1/insights/forecasts','/v1/webhook_endpoints','/v1/events','/v1/security/members','/v1/admin/identity','/v1/admin/merchants'];
    if((!opts.method||opts.method==='GET')&&(listPaths.includes(path.split('?')[0])||/^\/v1\/webhook_endpoints\/[^/]+\/deliveries$/.test(path))&&!Array.isArray(result))throw Error(VeltraBrand.text("The service returned an unexpected data format. Refresh or contact the sandbox operator."));
    return result;
  }
  const post=(path,payload,headers={})=>api(path,{method:'POST',body:JSON.stringify(payload),headers});
  async function guarded(b, message, action){if(b.disabled)return;b.disabled=true;message.textContent='Working…';try{const result=await action();message.textContent=result||'Completed.';}catch(e){message.textContent=e.message;}finally{b.disabled=false;}}
  function confirmText(text){return window.confirm(text+VeltraBrand.text("\n\nSynthetic sandbox only. No real financial processing."));}
  // Mutations and manual refreshes can overlap; render each snapshot once.
  let renderQueue=Promise.resolve();
  function boot(){const job=renderQueue.then(renderPage,renderPage);renderQueue=job;return job;}
  async function renderPage(){
    $('loading').hidden=false;$('error').hidden=true;$('content').replaceChildren();
    try{const me=await api('/v1/me');VeltraSession.ready();$('merchant-name').textContent=me.merchant_name||VeltraBrand.text("Merchant workspace");
      const handlers={customers,disputes,reconcile,risk,insights,developers,billing,identity,connect,automate,administration,privacy,security};await handlers[section](me);
    }catch(e){if(document.documentElement.classList.contains('session-locked'))VeltraSession.leave();$('error').textContent=e.message;$('error').hidden=false;}
    finally{$('loading').hidden=true;}
  }
  $('logout').onclick=async()=>{if($('logout').disabled)return;$('logout').disabled=true;try{await post('/v1/auth/logout',{});localStorage.removeItem('veltra_token');VeltraSession.leave();}catch(error){$('error').hidden=false;$('error').textContent=error.message;}finally{$('logout').disabled=false;}};
  $('refresh').onclick=boot;
  async function customers(){const list=await api('/v1/customers');const root=$('content');const layout=el('div',undefined,'ops-grid');const formPanel=box('Add Customer',VeltraBrand.text("Only synthetic contact details are permitted."));const form=el('form',undefined,'ops-form');const name=field('Customer Name'),email=field('Email','email');name.input.maxLength=160;email.input.maxLength=254;
    const message=feedback(form);const submit=button('Create Customer',()=>{});submit.type='submit';add(form,name.wrap,email.wrap,submit,message);form.addEventListener('submit',e=>{e.preventDefault();guarded(submit,message,async()=>{const x=await post('/v1/customers',{name:name.input.value,email:email.input.value});form.reset();await boot();return 'Customer Created Successfully.';});});formPanel.append(form);
    const records=box('Customers',`${list.length} Merchant-Scoped Record(s)`);const holder=el('div',undefined,'ops-list');list.forEach(c=>{const r=rec(c.name,c.email);r.append(button('View Details',()=>detail('Customer', {ID:c.id,Name:c.name,Email:c.email,Created:displayDate(c.created_at)}),true));holder.append(r);});records.append(holder);if(!list.length)records.append(empty(VeltraBrand.text("No customers yet. Create a synthetic customer.")));add(layout,formPanel,records);root.append(layout);
  }
  async function disputes(me){const [list,payments]=await Promise.all([api('/v1/disputes'),api('/v1/payment_intents')]);const root=$('content');const layout=el('div',undefined,'ops-grid');const records=box('Dispute Cases',`${list.length} Cases • Evidence Is Append-Only`);const holder=el('div',undefined,'ops-list');
    list.forEach(c=>{const r=rec('Dispute / '+money(c.amount,c.currency),c.reason,c.status);r.append(button('Review Case',async()=>{try{const row=await api('/v1/disputes/'+encodeURIComponent(c.id));const panel=detail('Dispute Details',{ID:row.id,Payment:row.payment_intent_id,Amount:money(row.amount,row.currency),Status:row.status,Reason:row.reason,"Response Due":displayDate(row.response_due_at)});const evidence=box('Evidence History');if(!row.evidence?.length)evidence.append(empty(VeltraBrand.text("No evidence submitted.")));(row.evidence||[]).forEach(v=>evidence.append(rec(VeltraBrand.status(v.evidence_type),v.description+' · '+displayDate(v.created_at))));panel.append(evidence);if(row.status==='needs_response'&&['owner','finance'].includes(me.role)){const form=el('form',undefined,'ops-form');const type=field('Evidence Type'),desc=field('Evidence Description','textarea');const message=feedback(form);const b=button('Add Evidence',()=>{});b.type='submit';add(form,type.wrap,desc.wrap,b,message);form.addEventListener('submit',e=>{e.preventDefault();guarded(b,message,async()=>{await post('/v1/disputes/'+encodeURIComponent(row.id)+'/evidence',{evidence_type:type.input.value,description:desc.input.value});$('detail-dialog').close();await boot();return VeltraBrand.text("Evidence recorded.");});});panel.append(form);}}catch(e){$('error').textContent=e.message;$('error').hidden=false;}},true));holder.append(r);});records.append(holder);if(!list.length)records.append(empty(VeltraBrand.text("No dispute cases.")));
    const newPanel=box('Open Synthetic Dispute',VeltraBrand.text("Select a captured test card payment or legacy card simulation. A dispute challenges a card payment; refunds and bank-transfer mismatches use different workflows. Submit only synthetic evidence."));const form=el('form',undefined,'ops-form');const selectWrap=el('label','Succeeded Payment');const select=el('select');select.required=true;const captured=payments.filter(x=>x.status==='succeeded');const candidates=await Promise.all(captured.map(async p=>{const [attempts,record]=await Promise.all([api('/v1/payment_intents/'+encodeURIComponent(p.id)+'/attempts'),api('/v1/payment_intents/'+encodeURIComponent(p.id))]);const remaining=p.amount-record.refunded_amount;return remaining>0&&(!attempts.length||attempts.some(a=>a.status==='succeeded'&&a.method_id==='card'))?{...p,remaining}:null;}));const ok=candidates.filter(Boolean);ok.forEach(p=>{const opt=el('option',(p.description||'Payment')+' / '+money(p.amount)+' / '+displayDate(p.created_at));opt.value=p.id;select.append(opt)});selectWrap.append(select);const scope=me.merchant_id+'_'+encodeURIComponent(me.email);
    const referenceKey='veltra_dispute_reference_'+scope;
    let reference=sessionStorage.getItem(referenceKey);if(!reference){reference='syn_dispute_'+crypto.randomUUID();sessionStorage.setItem(referenceKey,reference);}
    const amount=phpField('Dispute Amount (PHP)'),reason=selectField('Dispute Reason',[['unrecognized','Unrecognized Test Payment'],['duplicate','Duplicate Test Payment'],['not_received','Test Goods Not Received']]);
    const evidence=selectField('Synthetic Evidence',[['receipt','Example Test Receipt'],['delivery','Example Test Delivery Record']]);
    const paymentSummary=el('p'),reviewSummary=el('p');
    function summarize(){const p=ok.find(p=>p.id===select.value);paymentSummary.textContent=p?(p.description||'Test Payment')+' / '+money(p.amount)+' gross / '+money(p.remaining)+' remaining after refunds / '+p.status:'No eligible payment';reviewSummary.textContent=paymentSummary.textContent+' / '+reason.input.selectedOptions[0].textContent+' / PHP '+amount.input.value+' / '+evidence.input.selectedOptions[0].textContent;}
    const steps=[wizardStep('Select Eligible Payment',selectWrap),wizardStep('Review Payment Details',paymentSummary),wizardStep('Choose Dispute Reason',reason.wrap),wizardStep('Enter Amount In PHP',amount.wrap),wizardStep('Provide Synthetic Evidence',evidence.wrap,el('p','Generated test evidence only. No bank or card-network case is created.')),wizardStep('Review And Confirm',reviewSummary)];
    const msg=feedback(form),sub=button('Create Dispute',()=>{});sub.type='submit';add(form,...steps,msg);
    const wizard=guidedSteps(form,steps,scope,summarize,sub);form.addEventListener('change',summarize);summarize();
    if(!ok.length)form.append(empty(VeltraBrand.text("No eligible captured test card payments. Create a test card payment before opening a dispute.")));sub.disabled=!ok.length;
    form.addEventListener('submit',e=>{e.preventDefault();if(!wizard.ready())return;guarded(sub,msg,async()=>{
      const b={payment_intent_id:select.value,processor_reference:reference,amount:amount.units(),reason:reason.input.value,evidence:[{evidence_type:evidence.input.value,description:'Synthetic example '+evidence.input.value+' for this test payment.'}]};
      const result=await post('/v1/disputes',b);wizard.clear();sessionStorage.removeItem(referenceKey);await boot();return 'Dispute Created';
    });});if(['owner','finance'].includes(me.role)){newPanel.append(form);}else{newPanel.append(el('p','This membership can inspect cases. Creating cases and appending evidence require financial permission.'));}add(layout,records,newPanel);root.append(layout);
  }
  async function reconcile(me){const batches=await api('/v1/settlements');const root=$('content');const layout=el('div',undefined,'ops-grid');const records=box('Settlement Batches',`${batches.length} Synthetic Import(s) / Latest 100 Imports`);if(batches.length){const totals=box('Comparison Overview','Counts cover imported evidence only. Payments absent from a file are not automatically classified as missing.');for(const [key,label] of [['row_count','Imported Settlement Records'],['matched_count','Matched Payments'],['missing_count','Missing Or Unmatched Records'],['mismatch_count','Amount Differences'],['duplicate_count','Duplicate Records']])totals.append(rec(label,batches.reduce((sum,b)=>sum+b[key],0)));totals.append(rec('Records Requiring Investigation',batches.reduce((sum,b)=>sum+b.missing_count+b.mismatch_count+b.duplicate_count,0)));root.append(totals);}const holder=el('div',undefined,'ops-list');batches.forEach(b=>{const r=rec('Imported Test Evidence',`${b.row_count} Rows · ${displayDate(b.created_at)}`);const stats=el('div',undefined,'ops-controls');[['matched',b.matched_count],['missing',b.missing_count],['duplicate',b.duplicate_count],['mismatch',b.mismatch_count]].forEach(([k,v])=>stats.append(status(k+': '+v)));r.append(stats);r.append(button('Inspect Rows',async()=>{try{const x=await api('/v1/settlements/'+encodeURIComponent(b.id));const content=detail('Settlement '+x.source_id,{Source:x.source_id,Rows:x.row_count,Matched:x.matched_count,Missing:x.missing_count,Duplicates:x.duplicate_count,Mismatches:x.mismatch_count});const list=box('Comparison Results','Matched test records are not proof of real settlement or bank receipt.');(x.rows||[]).forEach(z=>{const entry=rec('Imported Payment / '+money(z.amount,z.currency),'Expected '+(z.expected_amount===null?'Not recorded':money(z.expected_amount,z.currency))+' / '+z.reason,z.status);entry.append(el('p','Difference: '+(z.expected_amount===null?'Cannot compare':money(z.amount-z.expected_amount,z.currency))));if(z.payment_intent_id&&z.expected_amount!==null){const link=el('a','View Recorded Payment');link.href='/payments?payment='+encodeURIComponent(z.payment_intent_id);entry.append(link);}if(['owner','developer','finance'].includes(me.role))entry.append(technicalRecord(z));list.append(entry);});content.append(list);}catch(e){$('error').textContent=e.message;$('error').hidden=false;}},true));holder.append(r);});records.append(holder);if(!batches.length)records.append(empty(VeltraBrand.text("No settlement records available. Import a test file or generate a test settlement to start a comparison. Nothing has been reconciled yet.")));
    const formPanel=box('Import Synthetic Settlement Batch',VeltraBrand.text("Provide JSON rows. This imports only synthetic data, never a real settlement file."));const form=el('form',undefined,'ops-form');const source=field('Unique Source ID');const rows=field(VeltraBrand.text("Settlement Rows (JSON)"),'textarea');rows.input.value='[\n  {"external_id":"example-row-1","payment_intent_id":"PAYMENT_ID","amount":10000,"currency":"PHP"}\n]';rows.input.rows=7;const msg=feedback(form),sub=button(VeltraBrand.text("Import Settlement Batch"),()=>{});sub.type='submit';add(form,source.wrap,rows.wrap,sub,msg);form.addEventListener('submit',e=>{e.preventDefault();guarded(sub,msg,async()=>{let parsed;try{parsed=JSON.parse(rows.input.value);}catch{throw Error(VeltraBrand.text("Enter valid JSON."));}if(!Array.isArray(parsed)||!parsed.length)throw Error(VeltraBrand.text("Rows must be a nonempty array."));if(!confirmText(VeltraBrand.text("Import this synthetic settlement batch?")))return VeltraBrand.text("Import canceled.");const x=await post('/v1/settlements/import',{source_id:source.input.value,rows:parsed});await boot();return 'Settlement batch imported.';});});const advanced=el('details');advanced.append(el('summary','Developer JSON Import'),formPanel);if(['owner','developer','finance'].includes(me.role))advanced.append(form);else advanced.hidden=true;if(!['owner','finance'].includes(me.role)){sub.disabled=true;source.input.readOnly=true;rows.input.readOnly=true;}add(layout,records);root.append(layout);await guidedSettlement(root,me);root.append(advanced);
  }
  async function guidedSettlement(root,me) {
    const intro=box('Compare Payments With Test Evidence','Reconciliation compares recorded captures with separately supplied settlement evidence. Generated examples exercise the comparison only; they are not independent verification or bank settlement.');root.prepend(intro);
    intro.append(el('p',VeltraUI.message('settlement_review')));
    if(!['owner','finance'].includes(me.role)){intro.append(empty('Your role can view available records. An authorized finance member can import test evidence.'));return;}
    const payments=await api('/v1/payment_intents'),eligible=payments.filter(p=>p.status==='succeeded'&&p.currency==='PHP');
    const panel=box('Prepare Test Evidence','Choose a synthetic CSV up to 1 MB and 1,000 records. Required columns: record, payment, amount_php. Amounts use PHP decimals. Preview before confirming.');
    const file=field('Choose A Test File','file',false);file.input.accept='.csv,text/csv';
    const scenario=selectField('Test Comparison Scenario',[['matched','Matching Example'],['mismatch','Amount Difference'],['duplicate','Duplicate Record'],['missing','Unknown Payment']]);
    const preview=el('section'),msg=feedback(panel);let prepared=null;
    const confirm=button('Confirm Test Import',()=>guarded(confirm,msg,async()=>{
      if(!prepared)throw Error('Preview test records before importing.');
      if(!confirmText('Import the reviewed synthetic evidence?'))return 'Import canceled.';
      await post('/v1/settlements/import',prepared);await boot();return 'Test evidence imported.';
    }));confirm.disabled=true;
    const clear=()=>{prepared=null;confirm.disabled=true;preview.replaceChildren();};
    function show(rows,source) {
      clear();let total=0n;const seen=new Set(),seenPayments=new Set();let duplicates=0,unknown=0;
      const known=new Set(eligible.map(p=>p.id));
      rows.forEach(r=>{total+=BigInt(r.amount);if(seen.has(r.external_id)||seenPayments.has(r.payment_intent_id))duplicates++;seen.add(r.external_id);seenPayments.add(r.payment_intent_id);if(!known.has(r.payment_intent_id))unknown++;});
      preview.append(el('h3','Review Import'),el('p',rows.length+' records / Total '+money(Number(total))+' / Duplicate references: '+duplicates+' / References outside the captured payment list: '+unknown));
      preview.append(el('p','This payment list is limited to the latest API results. The server validates tenant ownership and classifies every imported row. Unknown references remain unmatched.'));
      rows.slice(0,20).forEach(r=>{const payment=payments.find(p=>p.id===r.payment_intent_id);preview.append(rec(payment?.description||'Test Payment Reference',money(r.amount)+' / '+r.external_id));});
      if(rows.length>20)preview.append(empty('Showing the first 20 records. All records contribute to the totals.'));
      prepared={source_id:source,rows};confirm.disabled=false;
    }
    const generate=button('Generate A Test Settlement',()=>guarded(generate,msg,async()=>{
      clear();if(!eligible.length)throw Error('Capture a synthetic payment first, then return to generate test evidence.');
      const id=crypto.randomUUID();let p=null;for(const candidate of eligible){const current=await api('/v1/payment_intents/'+encodeURIComponent(candidate.id));if(current.amount>current.refunded_amount){p={...current,amount:current.amount-current.refunded_amount};break;}}if(!p)throw Error('No remaining captured test amount is available after refunds.');const rows=[{external_id:'example-'+id,payment_intent_id:p.id,amount:p.amount,currency:'PHP'}];
      if(scenario.input.value==='mismatch')rows[0].amount=p.amount>1?p.amount-1:p.amount+1;
      if(scenario.input.value==='duplicate')rows.push({...rows[0]});
      if(scenario.input.value==='missing')rows[0].payment_intent_id=crypto.randomUUID();
      show(rows,'generated-test-'+id);return 'Generated from a recorded capture for testing only. Review before importing.';
    }));
    const mapping=el('div',undefined,'ops-form');
    file.input.addEventListener('change',async()=>{
      clear();mapping.replaceChildren();msg.textContent='';
      try{const f=file.input.files[0];if(!f)return;if(f.size>1048576)throw Error('Choose a test CSV file smaller than 1 MB.');
        const csv=VeltraUI.settlementCSV(await f.text());
        const choices=csv.headers.map((v,i)=>[String(i),v]);
        const record=selectField('Record Column',choices),payment=selectField('Payment Column',choices),amount=selectField('PHP Amount Column',choices);
        [[record,'record'],[payment,'payment'],[amount,'amount_php']].forEach(([f,name])=>{const i=csv.headers.indexOf(name);if(i>=0)f.input.value=String(i);});
        const previewButton=button('Preview Test Records',()=>guarded(previewButton,msg,async()=>{
          clear();const indices=[record,payment,amount].map(f=>Number(f.input.value));if(new Set(indices).size!==3)throw Error('Choose a different column for each field.');
          const rows=csv.rows.map((r,i)=>{const external=r[indices[0]].trim(),reference=r[indices[1]].trim();if(!external||external.length>128||!reference||reference.length>36)throw Error('Record '+(i+1)+' has an invalid payment or record reference.');return {external_id:external,payment_intent_id:reference,amount:VeltraUI.phpInput(r[indices[2]]),currency:'PHP'};});
          const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(rows)));
          const fingerprint=Array.from(new Uint8Array(digest),byte=>byte.toString(16).padStart(2,'0')).join('');
          show(rows,'csv-test-'+fingerprint);return 'Preview ready. Check the amounts and references before confirming.';
        }));
        [record,payment,amount].forEach(f=>{mapping.append(f.wrap);f.input.addEventListener('change',clear);});mapping.append(previewButton);
      }catch(e){msg.textContent=e.message;}
    });
    scenario.input.addEventListener('change',clear);
    add(panel,file.wrap,mapping,scenario.wrap,generate,preview,confirm);root.append(panel);
  }
  async function risk(){const [reviews,assessments,rules,edges]=await Promise.all([api('/v1/risk/reviews?status=all'),api('/v1/risk/assessments'),api('/v1/risk/rules'),api('/v1/graph/relationships')]);const root=$('content');const summary=el('div',undefined,'ops-grid three');const values=[[VeltraBrand.text("Pending reviews"),reviews.filter(r=>r.status==='pending').length],['Assessments',assessments.length],[VeltraBrand.text("Evidence links"),edges.length]];values.forEach(([k,v])=>{const p=box(k);p.append(el('div',v,'ops-number'));summary.append(p)});root.append(summary);const layout=el('div',undefined,'ops-grid');const cases=box('Human Risk Reviews',VeltraBrand.text("Scores are deterministic policy outputs, not calibrated fraud probabilities."));const list=el('div',undefined,'ops-list');reviews.forEach(r=>{const entry=rec('Payment Review',displayDate(r.created_at),r.status);entry.append(button('Review',()=>{const panel=detail(VeltraBrand.text("Risk review"),{ID:r.id,Payment:r.payment_intent_id,Status:r.status,Actor:r.reviewed_by||'—',Note:r.decision_note||'—'});const assessment=assessments.find(a=>a.id===r.assessment_id);if(assessment){panel.append(el('p','Recorded assessment: '+displayDate(assessment.created_at)+' / '+assessment.score+' policy points. This is a review flag, not confirmed fraud.'));assessment.reasons.forEach(reason=>panel.append(el('p',reason.name+' / Observed '+reason.observed+' / Threshold '+reason.threshold+' / Version '+reason.version)));}if(r.status!=='pending')return;const f=el('form',undefined,'ops-form');const note=field('Required Decision Note','textarea');note.input.minLength=3;const actions=el('div',undefined,'ops-controls');const msg=feedback(f);for(const outcome of ['approved','rejected']){const b=button(outcome==='approved'?'Approve':'Reject',()=>guarded(b,msg,async()=>{if(!note.input.value.trim()||note.input.value.trim().length<3)throw Error(VeltraBrand.text("Provide a decision note of at least three characters."));if(!confirmText(VeltraBrand.text("Record this risk review decision?")))return VeltraBrand.text("Decision canceled.");await post('/v1/risk/reviews/'+encodeURIComponent(r.id)+'/decision',{outcome,note:note.input.value});$('detail-dialog').close();await boot();return VeltraBrand.text("Review decision recorded.")}),outcome==='rejected');actions.append(b)}add(f,note.wrap,actions,msg);panel.append(f);},true));list.append(entry)});cases.append(list);if(!reviews.length)cases.append(empty(VeltraBrand.text("No risk review cases.")));
    const graph=box('Graph Evidence',`${edges.length} Merchant-Scoped, Persisted Source Link(s)`);const graphActions=el('div',undefined,'ops-controls');const msg=feedback(graph);const sync=button('Build Payment Relationships',()=>guarded(sync,msg,async()=>{const v=await post('/v1/graph/build',{});await boot();return `Created ${v.created_count} Relationship(s).`; }));graphActions.append(sync);graph.append(graphActions);edges.slice(0,12).forEach(x=>{const row=rec('Recorded Relationship',x.evidence?.summary||VeltraBrand.status(x.relation));row.append(technicalRecord(x));graph.append(row);});if(!edges.length)graph.append(empty(VeltraBrand.text("No stored edges yet. Graph relationships are not evidence of fraud by themselves.")));graph.append(el('h2','Versioned Rules'));rules.slice(0,8).forEach(x=>graph.append(rec(x.name,`${x.rule_type==='amount_threshold'?'Payment Amount / '+money(x.threshold):'Payment Activity / '+x.threshold+' payments'} / ${x.points} Points / Version ${x.version}`)));add(layout,cases,graph);root.append(layout);
    const results=box('Risk Assessments',VeltraBrand.text("Versioned rule results and their recorded reasons."));
    if(!assessments.length)results.append(empty(VeltraBrand.text("No risk assessments yet.")));
    assessments.forEach(a=>{const row=rec('Payment Assessment','Policy Points: '+a.score,a.decision);row.append(technicalRecord({Payment:a.payment_intent_id}));
      a.reasons.forEach(reason=>{const rule=rules.find(r=>r.rule_key===reason.rule_key&&r.version===reason.version),amount=rule?.rule_type==='amount_threshold';row.append(el('p',reason.name+' / Version '+reason.version+' / Observed '+(amount?money(reason.observed):reason.observed+' payments')+' / Threshold '+(amount?money(reason.threshold):reason.threshold+' payments')+(rule?.window_minutes?' / In the '+rule.window_minutes+' minutes through the assessed payment':'')+' / '+reason.points+' policy points'));});
      if(!a.reasons.length)row.append(empty(VeltraBrand.text("No enabled rule triggered.")));results.append(row);});root.append(results);
  }
  async function insights(){const reports=await api('/v1/insights/forecasts');const root=$('content');const layout=el('div',undefined,'ops-grid');const records=box('Evidence-Backed Scenarios',VeltraBrand.text("Repeats the trailing net amount; the range is NOT a calibrated confidence interval."));if(!reports.length)records.append(empty(VeltraBrand.text("No insight snapshots.")));reports.forEach(r=>{const x=rec('Next '+r.horizon_days+' Days · '+money(r.forecast_amount),`${r.observed_payment_count} Observed Payment(s) · ${displayDate(r.created_at)}`);x.append(el('p',VeltraBrand.text("Illustrative range: ")+money(r.range?.lower)+'–'+money(r.range?.upper)));x.append(button('Inspect Evidence',()=>detail(VeltraBrand.text("Forecast evidence"),{ID:r.id,Formula:r.evidence?.formula||'—',Uncertainty:r.uncertainty,Observed:money(r.observed_net_amount),'Payment IDs':(r.evidence?.payment_ids||[]).join(', ')||'—'}),true));records.append(x)});
    const create=box('Create Deterministic Scenario',VeltraBrand.text("Select a lookback horizon. No machine-learning accuracy is claimed."));const form=el('form',undefined,'ops-form');const label=el('label','Lookback Horizon');const sel=el('select');[7,30,90].forEach(n=>{let opt=el('option',n+' Days');opt.value=String(n);if(n===30)opt.selected=true;sel.append(opt)});label.append(sel);const msg=feedback(form),sub=button('Generate Scenario',()=>{});sub.type='submit';add(form,label,sub,msg);form.addEventListener('submit',e=>{e.preventDefault();guarded(sub,msg,async()=>{await post('/v1/insights/forecast',{horizon_days:Number(sel.value)});await boot();return VeltraBrand.text("Scenario recorded.");});});create.append(form);add(layout,records,create);root.append(layout);
  }
  async function developers(){const [endpoints,events]=await Promise.all([api('/v1/webhook_endpoints'),api('/v1/events')]);const root=$('content');const intro=box('Developer Tools',VeltraBrand.text("Use generated test credentials and the /docs OpenAPI endpoint. Never publish signing secrets."));const links=el('div',undefined,'ops-links');const guide=el('a',VeltraBrand.text("OpenAPI documentation →"));guide.href='/docs';guide.target='_blank';guide.rel='noopener';links.append(guide);intro.append(links);root.append(intro);
    const layout=el('div',undefined,'ops-grid');const webhooks=box('Webhook Endpoints',`${endpoints.length} Configured Loopback Receiver(s)`);endpoints.forEach(ep=>{const entry=rec(short(ep.id),ep.url||VeltraBrand.text("Configured endpoint"),ep.enabled===false?'inactive':'active');entry.append(button('Inspect Deliveries',async()=>{try{const data=await api('/v1/webhook_endpoints/'+encodeURIComponent(ep.id)+'/deliveries');const panel=detail(VeltraBrand.text("Webhook deliveries"),{Endpoint:ep.id,URL:ep.url});const list=box('Delivery History');if(!data.length)list.append(empty(VeltraBrand.text("No delivery attempts.")));data.forEach(item=>list.append(rec(short(item.event_id),JSON.stringify({status:item.status,attempts:item.attempt_count,error:item.last_error,history:item.attempts}))));panel.append(list);}catch(e){$('error').textContent=e.message;$('error').hidden=false;}},true));webhooks.append(entry)});if(!endpoints.length)webhooks.append(empty(VeltraBrand.text("No local webhook endpoints configured.")));
    const ev=box('Outbox Events',`${events.length} Merchant-Scoped Event(s)`);events.slice(0,20).forEach(e=>ev.append(rec(e.event_type||e.type||'Event',short(e.id)+' · '+displayDate(e.created_at))));if(!events.length)ev.append(empty(VeltraBrand.text("No events yet.")));add(layout,webhooks,ev);root.append(layout);
  }
  function selectField(label, options) {
    const wrap=el('label',label),input=el('select');input.required=true;
    for(const [value,text] of options){const opt=el('option',text);opt.value=value;input.append(opt);}
    wrap.append(input);return {wrap,input};
  }
  function actionForm(title, fields, caption, action) {
    const panel=box(title),form=el('form',undefined,'ops-form');
    const submit=button(caption,()=>{});submit.type='submit';
    const msg=feedback(form);add(form,...fields.map(f=>f.wrap),submit,msg);
    form.onsubmit=e=>{e.preventDefault();guarded(submit,msg,()=>action());};panel.append(form);return panel;
  }
  // Keep a creation key and its exact payload after an uncertain response, including reloads.
  async function idempotent(path, payload, terminalConflict=false) {
    const scope='veltra_pending:'+authToken()+':'+path;
    let request=JSON.parse(sessionStorage.getItem(scope)||'null');
    if(request && JSON.stringify(request.payload)!==JSON.stringify(payload))throw Error(VeltraBrand.text("Retry the unchanged request first to recover its outcome."));
    if(!request){request={key:crypto.randomUUID(),payload};sessionStorage.setItem(scope,JSON.stringify(request));}
    try{
      const result=await post(path,request.payload,{'Idempotency-Key':request.key});
      sessionStorage.removeItem(scope);return result;
    }catch(error){if([400,403,404,422].includes(error.status)||(terminalConflict&&error.status===409))sessionStorage.removeItem(scope);throw error;}
  }
  async function invoiceDetails(invoiceId,me){
    const path='/v1/invoices/'+encodeURIComponent(invoiceId);
    const [i,history]=await Promise.all([api(path),api(path+'/credit-notes')]);
    const panel=detail('Invoice '+i.invoice_number,{
      'Original Amount':money(i.original_amount),'Recorded Credits':money(i.credited_amount),
      'Current Amount Due':money(i.amount_due),'Captured Payment':money(i.captured_amount),
      Status:i.status,Lines:i.lines,'Billing Period':displayDate(i.period_start)+' / '+displayDate(i.period_end)
    });
    const records=box('Credit Note History','Latest 100 adjustments. These reduce invoice debt; no refund or customer wallet credit is created.');
    if(!history.length)records.append(empty('No credit notes issued.'));
    for(const note of history){const row=rec(note.number,money(note.amount)+' / '+displayDate(note.created_at),note.status);
      row.append(el('p',note.reason),button('Open Credit Note',async()=>{try{
        const n=await api('/v1/credit-notes/'+encodeURIComponent(note.id));
        detail('Credit Note '+n.number,{Amount:money(n.amount),Reason:n.reason,Status:n.status,
          'Issued At':displayDate(n.created_at),'Financial Effect':'Unpaid invoice amount reduced','Refund':'Not requested by this credit note'});
      }catch(e){feedback(row).textContent=e.message;}},true));records.append(row);
    }panel.append(records);
    if(!['open','past_due'].includes(i.status)){
      panel.append(el('p',i.status==='paid'?'Paid-invoice credits require an approved accounting contract. Refunds remain a separate authorized payment workflow.':'This invoice is closed for further adjustments.'));return;
    }
    if(!['owner','finance'].includes(me.role))return;
    const form=el('form',undefined,'ops-form'),amount=phpField('Adjustment Amount (PHP)'),reason=field('Adjustment Reason','textarea');
    reason.input.minLength=5;reason.input.maxLength=500;
    const review=button('Review Adjustment',()=>{}),confirm=button('Confirm Credit Note',()=>{}),message=feedback(form),summary=el('p');
    review.type='submit';confirm.hidden=true;let reviewed=null;
    add(form,el('h3','Adjust An Invoice'),amount.wrap,reason.wrap,review,summary,confirm);
    form.addEventListener('input',()=>{reviewed=null;confirm.hidden=true;summary.textContent='';});
    form.addEventListener('submit',e=>{e.preventDefault();guarded(review,message,async()=>{
      const units=amount.units();if(units>i.amount_due)throw Error('Adjustment exceeds the remaining amount due.');
      if(reason.input.value.trim().length<5)throw Error('Provide a reason of at least five characters.');
      reviewed={amount:units,currency:i.currency,reason:reason.input.value.trim()};
      summary.textContent='Original invoice: '+money(i.original_amount)+' / Previous adjustments: '+money(i.credited_amount)+
        ' / New adjustment: '+money(units)+' / Remaining after adjustment: '+money(i.amount_due-units)+'. No refund will be created.';
      confirm.hidden=false;return 'Review the amount and reason, then confirm.';
    });});
    confirm.addEventListener('click',()=>guarded(confirm,message,async()=>{
      if(!reviewed)throw Error('Review the adjustment first.');
      await idempotent(path+'/credit-notes',reviewed,true);await boot();await invoiceDetails(invoiceId,me);
      feedback($('detail-content')).textContent='Credit note issued. The remaining balance has been updated.';
    }));panel.append(form);
  }
  async function billing(me){
    const [customers,products,prices,invoices,subs,clock]=await Promise.all(
      ['/v1/customers','/v1/products','/v1/prices','/v1/invoices','/v1/subscriptions','/v1/billing/clock'].map(p=>api(p)));
    const root=$('content'),metrics=el('div',undefined,'metrics');
    const now=new Date(VeltraUI.timestamp(clock.current_time)),end=new Date(+now+7*86400000);
    for(const [title,value,note] of [
      [VeltraBrand.text("Active subscriptions"),subs.filter(s=>s.status==='active').length,VeltraBrand.text("Renewals tracked")],
      [VeltraBrand.text("Outstanding invoices"),money(invoices.reduce((n,i)=>n+i.amount_due,0)),VeltraBrand.text("Review payment attempts")],
      ['Products',products.length,VeltraBrand.text("Sandbox catalog")],
      [VeltraBrand.text("Upcoming renewals"),subs.filter(s=>s.status==='active'&&!s.cancel_at_period_end&&VeltraUI.timestamp(s.current_period_end)>=now&&VeltraUI.timestamp(s.current_period_end)<=end).length,VeltraBrand.text("Next 7 sandbox days")]]){
      const metric=el('section',undefined,'panel metric');add(metric,el('i'),el('h2',VeltraBrand.status(title)),el('strong',value),el('small',note));metrics.append(metric);
    }root.append(metrics);
    const lists=el('div',undefined,'overview-grid');
    const subscriptions=box('Subscriptions'),bills=box('Recent Invoices');
    if(!subs.length)subscriptions.append(empty(VeltraBrand.text("No subscriptions yet.")));
    subs.forEach(s=>{const price=prices.find(p=>p.id===s.price_id),customer=customers.find(c=>c.id===s.customer_id);
      const periodLabel=s.status==='canceled'?'Canceled ':s.cancel_at_period_end?'Ends ':'Renews ';
      const row=rec(customer?.name||'Customer details unavailable',(price?money(price.unit_amount)+' / '+VeltraBrand.status(price.interval)+' · ':'')+periodLabel+displayDate(s.status==='canceled'?s.canceled_at:s.current_period_end),s.status);
      row.append(el('p','Retry: '+displayDate(s.next_payment_attempt_at)+VeltraBrand.text(" · Cancel at period end: ")+(s.cancel_at_period_end?'Yes':'No')));
      const inspect=button('Renewal Preview And Change History',async()=>{
        try{const path='/v1/subscriptions/'+encodeURIComponent(s.id);
          const [preview,history]=await Promise.all([api(path+'/renewal-preview'),api(path+'/changes')]);
          const panel=detail('Renewal Preview',{'Next boundary':displayDate(preview.effective_at),
            'Estimated renewal':preview.amount===null?'Unavailable':money(preview.amount),
            Interval:preview.interval,'Renewal blocked by':preview.renewal_blocked_by||'None',
            Explanation:preview.explanation,
            'Scheduled change warning':preview.scheduled_change_warning||'None'});
          const changes=box('Recent Changes (Up To 100)');
          if(!history.length)changes.append(empty('No scheduled changes yet.'));
          for(const change of history){const target=prices.find(p=>p.id===change.to_price_id);
            changes.append(rec(target?money(target.unit_amount)+' / '+VeltraBrand.status(target.interval):'Price details unavailable',
              'Effective '+displayDate(change.effective_at)+(change.reason?' · '+VeltraBrand.status(change.reason):''),change.status));
          }panel.append(changes);
        }catch(error){detail('Renewal Preview',{Error:error.message});}
      },true);row.append(inspect);
      if(s.status!=='canceled'){
        const msg=feedback(row);
        if(!s.cancel_at_period_end){
          const target=selectField('Next-Cycle Price',prices.filter(p=>p.active&&p.interval!=='one_time'&&p.id!==s.price_id).map(p=>[p.id,(products.find(x=>x.id===p.product_id)?.name||'Product')+' · '+money(p.unit_amount)+' / '+VeltraBrand.status(p.interval)]));
          row.append(actionForm('Change At Next Renewal',[target],'Schedule Next-Cycle Change',async()=>{
            await idempotent('/v1/subscriptions/'+encodeURIComponent(s.id)+'/changes',{price_id:target.input.value},true);await boot();return 'Change scheduled. Current invoices are unchanged.';
          }));
          const clear=button('Cancel Scheduled Change',()=>guarded(clear,msg,async()=>{
            await post('/v1/subscriptions/'+encodeURIComponent(s.id)+'/changes/cancel',{});await boot();return 'Scheduled change canceled.';
          }),true);row.append(clear);
        }
        for(const [label,action,payload] of [
          [VeltraBrand.text("Use success on next retry"),'scenario',{payment_token:'tok_success'}],
          [VeltraBrand.text("Cancel at period end"),'cancel',{at_period_end:true}],[VeltraBrand.text("Cancel now"),'cancel',{at_period_end:false}]]){
          const b=button(label,()=>guarded(b,msg,async()=>{if(!confirmText(label+'?'))return 'Canceled.';await post('/v1/subscriptions/'+encodeURIComponent(s.id)+'/'+action,payload);await boot();}),true);row.append(b);
        }
      }subscriptions.append(row);
    });
    if(!invoices.length)bills.append(empty(VeltraBrand.text("No invoices yet.")));
    invoices.forEach(i=>{const row=rec(i.invoice_number,money(i.total,i.currency),i.status);
      const linkedSubscription=subs.find(s=>s.id===i.subscription_id);
      const retryLabel=linkedSubscription?.status==='canceled'?'Automatic retries stopped':'Retry: '+displayDate(i.next_payment_attempt_at);
      row.append(el('p','Attempts: '+i.attempt_count+' · '+retryLabel));
      row.append(el('p','Amount due: '+money(i.amount_due)+' / Credits: '+money(i.credited_amount)));
      row.append(button('Invoice Details',async()=>{try{await invoiceDetails(i.id,me);}catch(e){$('error').textContent=e.message;$('error').hidden=false;}},true));
      const msg=feedback(row);
      if(['open','past_due'].includes(i.status))for(const scenario of ['tok_success','tok_declined']){
        const b=button(scenario==='tok_success'?VeltraBrand.text("Simulate invoice success"):VeltraBrand.text("Simulate invoice decline"),()=>guarded(b,msg,async()=>{
          await idempotent('/v1/invoices/'+encodeURIComponent(i.id)+'/pay',{payment_token:scenario});await boot();
        }),true);row.append(b);
      }
      if(['open','past_due'].includes(i.status)&&!i.subscription_id){const cancel=button('Cancel Unpaid Invoice',()=>guarded(cancel,msg,async()=>{
        const reason=prompt('Reason for canceling this unpaid test invoice');if(!reason)return 'Canceled.';
        await post('/v1/invoices/'+encodeURIComponent(i.id)+'/cancel',{reason});await boot();
      }),true);row.append(cancel);}
      const download=button('Download Invoice CSV',()=>guarded(download,msg,async()=>{
        const response=await fetch('/v1/invoices/'+encodeURIComponent(i.id)+'/download',{headers:{Authorization:'Bearer '+authToken()}});
        if(!response.ok)throw Error('The invoice could not be downloaded. Please try again.');
        const url=URL.createObjectURL(await response.blob()),link=el('a');link.href=url;link.download=i.invoice_number+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
      }),true);row.append(download);bills.append(row);
    });add(lists,subscriptions,bills);root.append(lists);
    await billingNotifications(root,me);
    const forms=el('div',undefined,'ops-grid');
    const name=field('Product Name'),description=field('Product Description','text',false),amount=phpField('Price (PHP)'),interval=selectField('Billing Interval',[['one_time',VeltraBrand.text("One time")],['monthly','Monthly'],['yearly','Yearly']]);
    amount.input.min='1';amount.input.step='1';
    let productId=null,productPayload=null;
    forms.append(actionForm('Create Product And Price',[name,description,amount,interval],'Create Product And Price',async()=>{
      const units=amount.units();
      const payload=JSON.stringify({name:name.input.value,description:description.input.value});
      if(!productId||productPayload!==payload){productId=(await post('/v1/products',JSON.parse(payload))).id;productPayload=payload;}
      await post('/v1/prices',{product_id:productId,unit_amount:units,interval:interval.input.value,currency:'PHP'});productId=null;await boot();return VeltraBrand.text("Price created.");
    }));
    const choices=customers.map(c=>[c.id,c.name+' · '+c.email]);
    const customer=selectField('Invoice Customer',choices),price=selectField('Invoice Price',prices.filter(p=>p.interval==='one_time').map(p=>[p.id,money(p.unit_amount)])),quantity=field('Quantity','number');quantity.input.value='1';quantity.input.min='1';quantity.input.max='1000';
    forms.append(actionForm('Create Invoice',[customer,price,quantity],'Create Invoice',async()=>{await idempotent('/v1/invoices',{customer_id:customer.input.value,lines:[{price_id:price.input.value,quantity:Number(quantity.input.value)}]});await boot();return VeltraBrand.text("Invoice created.");}));
    const subcustomer=selectField('Subscription Customer',choices),recurring=selectField('Recurring Price',prices.filter(p=>p.interval!=='one_time').map(p=>[p.id,money(p.unit_amount)+' / '+VeltraBrand.status(p.interval)])),scenario=selectField('Payment Scenario',[['tok_success',VeltraBrand.text("Simulate success")],['tok_declined',VeltraBrand.text("Simulate decline")]]);
    forms.append(actionForm('Start Subscription',[subcustomer,recurring,scenario],'Create Subscription',async()=>{await idempotent('/v1/subscriptions',{customer_id:subcustomer.input.value,price_id:recurring.input.value,payment_token:scenario.input.value});await boot();return VeltraBrand.text("Subscription created.");}));
    const days=field('Advance Days','number');days.input.min='1';days.input.max='3650';days.input.value='30';
    const clockPanel=actionForm('Sandbox Clock',[days],'Advance Clock',async()=>{if(!confirmText(VeltraBrand.text("Advance the sandbox clock and process due renewals?")))return 'Canceled.';await post('/v1/billing/clock/advance',{days:Number(days.input.value)});await boot();});clockPanel.append(el('p',VeltraBrand.text("Current simulated time: ")+displayDate(clock.current_time)));forms.append(clockPanel);
    const customerLink=box('Create Billing Customer');const link=el('a',VeltraBrand.text("Manage customers →"));link.href='/customers';customerLink.append(link);forms.append(customerLink);root.append(forms);
  }
  async function billingNotifications(root,me){
    const panel=box('Billing Notification History','Synthetic local mailbox only. No email, SMS or push is sent. Messages are not proof of real payment.');
    const preference=await api('/v1/billing/notifications/preferences');
    panel.append(el('p','Synthetic delivery: '+(preference.enabled?'Enabled':'Disabled')));
    const msg=feedback(panel);
    if(['owner','finance'].includes(me.role)){
      const toggle=button(preference.enabled?'Disable Synthetic Notifications':'Enable Synthetic Notifications',()=>guarded(toggle,msg,async()=>{
        await post('/v1/billing/notifications/preferences',{enabled:!preference.enabled});await boot();return 'Synthetic preference saved.';
      }),true);panel.append(toggle);
    }
    const holder=el('div',undefined,'ops-list');panel.append(holder);root.append(panel);
    async function load(after=''){
      const result=await api('/v1/billing/notifications'+(after?'?after='+encodeURIComponent(after):''));
      if(!result.data.length&&!after)holder.append(empty('No billing notifications recorded yet.'));
      for(const n of result.data){
        const row=rec(n.subject,n.object_reference+' / '+displayDate(n.created_at)+' / Synthetic',n.status);
        row.append(el('p','Attempts: '+n.attempt_count+(n.last_error?' / '+n.last_error:'')));
        const feedbackMessage=feedback(row);
        const preview=button('Preview Synthetic Message',()=>guarded(preview,feedbackMessage,async()=>{
          const message=await api('/v1/billing/notifications/'+encodeURIComponent(n.id));
          const detailPanel=detail('Synthetic Billing Message',{Subject:message.subject,Reference:message.object_reference,
            Recipient:message.recipient,Status:message.status,'Template version':message.template_version,
            Created:displayDate(message.created_at),Delivered:displayDate(message.delivered_at)});
          const messageBody=el('p',message.body);messageBody.style.whiteSpace='pre-line';detailPanel.append(messageBody);
          const attempts=box('Delivery Attempts');
          if(!message.attempts.length)attempts.append(empty('No delivery attempt yet. The outbound worker processes pending messages.'));
          message.attempts.forEach(a=>attempts.append(rec('Attempt '+a.attempt,displayDate(a.attempted_at)+(a.error?' / '+a.error:''),a.status)));
          detailPanel.append(attempts);
          if(n.invoice_id)detailPanel.append(button('Related Invoice',async()=>{try{await invoiceDetails(n.invoice_id,me);}catch(e){detail('Invoice',{Error:e.message});}},true));
          if(n.credit_note_id)detailPanel.append(button('Related Credit Note',async()=>{try{const c=await api('/v1/credit-notes/'+encodeURIComponent(n.credit_note_id));detail('Credit Note',{Number:c.number,Amount:money(c.amount),Status:c.status});}catch(e){detail('Credit Note',{Error:e.message});}},true));
          return 'Preview opened. No external delivery.';
        }),true);row.append(preview);
        if(n.status==='dead_letter'&&['owner','finance'].includes(me.role)){
          const replay=button('Replay Synthetic Delivery',()=>guarded(replay,feedbackMessage,async()=>{
            await post('/v1/billing/notifications/'+encodeURIComponent(n.id)+'/replay',{});await boot();return 'Synthetic replay queued.';
          }),true);row.append(replay);
        }holder.append(row);
      }
      if(result.next){const more=button('More Notifications',()=>guarded(more,msg,async()=>{more.remove();await load(result.next);}),true);panel.append(more);}
    }
    await load();
  }
  async function identity(me){
    const [state,history]=await Promise.all([api('/v1/identity'),api('/v1/identity/history')]);
    const root=$('content'),banner=box('Synthetic Verification Only',VeltraBrand.text("Never enter real names, government IDs or documents. Restrictions are enforced by the backend."));banner.classList.add('ops-help');banner.append(status(state.state));root.append(banner);
    if(!['NOT_STARTED','VERIFIED'].includes(state.state))banner.append(el('p',VeltraUI.message('identity_restricted')));
    const layout=el('div',undefined,'overview-grid');
    const business=selectField('Test Business Information',[['retail','Example Test Retail Business'],['services','Example Test Services Business']]),individual=selectField('Test Representative Information',[['manager','Example Test Manager'],['owner','Example Test Owner Representative']]),ownership=selectField('Test Ownership Information',[['single','Example Test Sole Owner'],['shared','Example Test Shared Ownership']]);
    const submit=box('Guided Synthetic Verification'),form=el('form',undefined,'ops-form');
    const scope=me.merchant_id+'_'+encodeURIComponent(me.email),referenceKey='veltra_identity_reference_'+scope;
    let reference=sessionStorage.getItem(referenceKey);if(!reference){reference=crypto.randomUUID().replaceAll('-','');sessionStorage.setItem(referenceKey,reference);}
    const summary=el('p'),consequence=el('p','Submitting restricts test capture until an authorized reviewer approves. Refunds remain available. Synthetic approval never authorizes real payments.');
    const steps=[wizardStep('About Verification',el('p','Use controlled synthetic examples only. No real names, IDs or documents are collected.')),wizardStep('Business Information',business.wrap),wizardStep('Representative Information',individual.wrap),wizardStep('Ownership Information',ownership.wrap),wizardStep('Review Details',summary),wizardStep('Submit For Review',consequence)];
    const sub=button('Submit For Review',()=>{});sub.type='submit';const msg=feedback(form);add(form,...steps,msg);
    const wizard=guidedSteps(form,steps,scope,()=>{summary.textContent=[business,individual,ownership].map(f=>f.input.selectedOptions[0].textContent).join(' / ');},sub,7);
    const allowed=['NOT_STARTED','ADDITIONAL_INFORMATION_REQUIRED','REJECTED','EXPIRED'].includes(state.state)&&me.role==='owner';
    if(allowed){submit.append(form);}else{submit.append(el('p','Track Review: '+VeltraBrand.status(state.state)+'. Only the merchant owner can submit when the recorded state permits it.'));}
    form.addEventListener('submit',e=>{e.preventDefault();if(!wizard.ready())return;guarded(sub,msg,async()=>{
      const current=await api('/v1/identity');
      const payload={business_label:'syn_business_'+business.input.value+'_'+reference,individual_reference:'syn_person_'+individual.input.value+'_'+reference,ownership_reference:'syn_owner_'+ownership.input.value+'_'+reference};
      if(current.business_label!==payload.business_label){await post('/v1/identity/submit',payload);}
      wizard.clear();sessionStorage.removeItem(referenceKey);await boot();return 'Submitted for synthetic review.';
    });});
    if(state.enrolled){const tracking=el('p','Step 7 of 7 / Track Review: '+VeltraBrand.status(state.state));tracking.setAttribute('role','status');submit.prepend(tracking);}
    submit.append(el('p',state.charge_capability==='active'?'Test payment capture is available.':'Test payment capture is temporarily restricted. Review the recorded status and requirements below.'));
    submit.append(el('p',!state.enrolled?'No verification request submitted. This workspace retains legacy simulation access; this is not verification.':'A synthetic review does not establish real KYC, charge eligibility or payout eligibility.'));
    const requirements={synthetic_business:'Test Business Information',synthetic_individual:'Test Representative Information',synthetic_ownership:'Test Ownership Information'};
    submit.append(el('h3','Current Requirements'));
    state.requirements.forEach(r=>submit.append(el('p',requirements[r]||'Additional test information required')));
    submit.append(el('p','Next: an authorized reviewer may request information or record a decision. No approval time is promised.'));
    const review=box('Review History');if(!history.length)review.append(empty(VeltraBrand.text("No review records yet.")));
    history.forEach(r=>{const row=rec(VeltraBrand.status(r.previous_state)+' / '+VeltraBrand.status(r.state),r.reason+' / '+VeltraBrand.status(r.role)+' / '+displayDate(r.created_at));row.append(technicalRecord(r));review.append(row);});
    add(layout,submit,review);root.append(layout);
    if(me.role==='platform_reviewer'){
      const queue=await api('/v1/admin/identity?purpose=sandbox_capture');
      const cases=box('Purpose-Scoped Review Queue',VeltraBrand.text("Sandbox capture verification only. At most 100 cases are shown."));
      if(!queue.length)cases.append(empty(VeltraBrand.text("No eligible verification cases.")));
      const merchant=field('Merchant ID'),action=selectField('Review Action',['assign','request_information','approve','reject','restrict','reopen','expire'].map(x=>[x,VeltraBrand.status(x)])),reason=field('Review Reason','textarea');reason.input.minLength=5;reason.input.maxLength=500;
      const requested=selectField('Requested Requirement',[['synthetic_business',VeltraBrand.text("Business reference")],['synthetic_individual',VeltraBrand.text("Individual reference")],['synthetic_ownership',VeltraBrand.text("Ownership reference")]]);
      queue.forEach(c=>{const row=rec(c.business_label,c.merchant_id,c.state);row.append(button('Inspect Verification Case',async()=>{
        try{const data=await api('/v1/admin/identity/'+encodeURIComponent(c.merchant_id)+'?purpose=sandbox_capture');
          merchant.input.value=c.merchant_id;
          detail(VeltraBrand.text("Verification case"),{Merchant:c.merchant_id,State:data.state,Reviewer:data.reviewer_id,Requirements:data.requirements.join(', '),History:data.history});
        }catch(e){$('error').textContent=e.message;$('error').hidden=false;}
      },true));cases.append(row);});root.append(cases);
      root.append(actionForm('Platform Review',[merchant,action,reason,requested],'Record Review Decision',async()=>{
        if(!confirmText(VeltraBrand.text("Record this identity review decision?")))return 'Canceled.';
        const payload={action:action.input.value,reason:reason.input.value};
        if(action.input.value==='request_information')payload.requirements=[requested.input.value];
        const result=await post('/v1/admin/identity/'+encodeURIComponent(merchant.input.value)+'/review',payload);await boot();return 'Recorded: '+VeltraBrand.status(result.state);
      }));
    }
  }
  async function connect(){
    const [accounts,history,payments]=await Promise.all([api('/v1/connect/accounts'),api('/v1/connect/history'),api('/v1/payment_intents')]);
    const root=$('content'),summary=box('How A Simulated Split Works',VeltraBrand.text("One captured payment → balanced allocations. No real funds move. Refunds compensate the original split; payouts remain simulated records."));
    const totals=el('div',undefined,'ops-grid three');
    for(const [label,amount] of [[VeltraBrand.text("Payment allocations"),history.allocations.reduce((n,a)=>n+a.amount,0)],[VeltraBrand.text("Platform allocation"),history.allocations.reduce((n,a)=>n+a.platform_fee,0)],[VeltraBrand.text("Seller allocation"),history.allocations.reduce((n,a)=>n+a.seller_amount,0)]]){
      const panel=rec(label,money(amount));totals.append(panel);
    }summary.append(totals);root.append(summary);
    const list=box('Connected Accounts',VeltraBrand.text("Synthetic seller records. A negative available balance records debt after a refund of an already paid allocation."));
    if(!accounts.length)list.append(empty(VeltraBrand.text("No connected accounts yet.")));
    accounts.forEach(a=>{
      const row=rec(a.reference,'Available '+money(a.balance.available)+' · Allocated '+money(a.balance.allocated)+' · Refunded '+money(a.balance.compensated)+VeltraBrand.text(" · Paid out ")+money(a.balance.paid_out),a.state);
      const msg=feedback(row);
      for(const state of ['verified','restricted']){const b=button(state==='verified'?VeltraBrand.text("Simulate verification"):VeltraBrand.text("Restrict seller"),()=>guarded(b,msg,async()=>{
        const reason=prompt(VeltraBrand.text("Reason for this synthetic seller state change"));if(!reason)return 'Canceled.';
        await post('/v1/connect/accounts/'+encodeURIComponent(a.id)+'/onboarding',{state,reason});await boot();
      }),true);row.append(b);}
      list.append(row);
    });root.append(list);
    const forms=el('div',undefined,'ops-grid'),reference=field('Synthetic Seller Reference');reference.input.pattern='syn_seller_[a-zA-Z0-9_-]{1,64}';reference.input.value='syn_seller_'+crypto.randomUUID().replaceAll('-','');
    const sellerDetails=el('details');sellerDetails.append(el('summary','Technical Seller Reference'),reference.wrap);reference.wrap=sellerDetails;
    forms.append(actionForm('New Connected Account',[reference],'Create Connected Account',async()=>{await post('/v1/connect/accounts',{reference:reference.input.value});await boot();}));
    const seller=selectField('Allocation Seller',accounts.filter(a=>a.state==='verified').map(a=>[a.id,a.reference]));
    const payment=selectField('Captured Payment',payments.filter(p=>p.status==='succeeded').map(p=>[p.id,(p.description||'Payment')+' / '+money(p.amount)+' / '+displayDate(p.created_at)]));
    const fee=phpField('Platform Fee (PHP)',true);fee.input.value='0';fee.input.min='0';fee.input.step='1';
    forms.append(actionForm('Allocate Captured Payment',[seller,payment,fee],'Record Balanced Allocation',async()=>{
      if(!confirmText(VeltraBrand.text("Allocate this captured sandbox payment?")))return 'Canceled.';
      await idempotent('/v1/connect/allocations',{account_id:seller.input.value,payment_intent_id:payment.input.value,platform_fee:fee.units()});await boot();
    }));
    const receiver=selectField('Payout Seller',accounts.filter(a=>a.state==='verified').map(a=>[a.id,a.reference]));
    const amount=phpField('Payout Amount (PHP)');amount.input.min='1';amount.input.step='1';
    forms.append(actionForm('Simulated Payout',[receiver,amount],'Record Simulated Payout',async()=>{
      if(!confirmText(VeltraBrand.text("Record a simulated payout? No bank transfer occurs.")))return 'Canceled.';
      await idempotent('/v1/connect/accounts/'+encodeURIComponent(receiver.input.value)+'/payouts',{amount:amount.units()});await boot();
    }));root.append(forms);
    const records=box('Allocation And Audit History');
    for(const [kind,rows] of Object.entries(history)){
      records.append(el('h3',VeltraBrand.status(kind)));if(!rows.length)records.append(empty(VeltraBrand.text("No records yet.")));
      rows.forEach(r=>{const row=rec(VeltraBrand.status(kind),[Number.isSafeInteger(r.amount)?money(r.amount):null,r.reason,r.created_at?displayDate(r.created_at):null].filter(Boolean).join(' / '),r.status);row.append(technicalRecord(r));records.append(row);});
    }root.append(records);
  }
  function automationState(value) {
    let state;try{state=JSON.parse(value);}catch{return 'State unavailable';}
    if(!state||typeof state!=='object')return 'State unavailable';
    if(typeof state.status==='string')return VeltraBrand.status(state.status);
    if(typeof state.stopped==='boolean')return state.stopped?'Stopped':'Enabled';
    if(Number.isInteger(state.version))return 'Policy Version '+state.version+(typeof state.enabled==='boolean'?(state.enabled?' / Enabled':' / Paused'):'');
    return 'No previous state';
  }
  async function automate(){
    const data=await api('/v1/automate'),root=$('content');
    const safeguards=box('Execution Safeguards',VeltraBrand.text("Only non-financial scenario generation is supported. Every execution needs owner approval. Policy versions and audit records are immutable."));
    safeguards.append(status(data.stopped?'stopped':'enabled'));
    const msg=feedback(safeguards),kill=button(data.stopped?VeltraBrand.text("Resume automation"):VeltraBrand.text("Stop all automation"),()=>guarded(kill,msg,async()=>{
      const reason=prompt(VeltraBrand.text("Reason for changing the automation kill switch"));if(!reason)return 'Canceled.';
      await post('/v1/automate/control',{stopped:!data.stopped,reason});await boot();
    }),!data.stopped);safeguards.append(kill);root.append(safeguards);
    const layout=el('div',undefined,'ops-grid'),rules=box('Automation Rules',VeltraBrand.text("Create a new version with the same key to supersede an existing policy."));
    if(!data.rules.length)rules.append(empty(VeltraBrand.text("No automation rules yet.")));
    data.rules.forEach(r=>{const row=rec((r.trigger==='payment_intent.succeeded'?'Successful Payment Scenario':'Refund Scenario')+' / Version '+r.version,(r.trigger==='payment_intent.succeeded'?'After A Successful Test Payment':'After A Test Refund')+' / Minimum '+money(r.minimum_amount)+' / Generate A '+r.horizon_days+'-Day Scenario',r.enabled?'enabled':'paused');row.append(technicalRecord({rule_key:r.rule_key,version:r.version}));rules.append(row);});
    const key=field('Rule Key');key.input.value='scenario_'+crypto.randomUUID().replaceAll('-','');
    const policy=selectField('Policy To Configure',[['new','Create A New Scenario Policy'],...data.rules.map(r=>[r.rule_key,'Update '+(r.trigger==='payment_intent.succeeded'?'Successful Payment':'Refund')+' Policy / v'+r.version])]);
    const identifiers=el('details');identifiers.append(el('summary','Technical Rule Identifier'),key.wrap);key.wrap=identifiers;
    const trigger=selectField('Trigger',[['payment_intent.succeeded',VeltraBrand.text("Payment succeeded")],['refund.succeeded',VeltraBrand.text("Refund succeeded")]]);
    const minimum=phpField('Minimum Amount (PHP)',true);minimum.input.min='0';minimum.input.step='1';minimum.input.value='0';
    const horizon=selectField('Scenario Horizon',[[7,'7 Days'],[30,'30 Days'],[90,'90 Days']]),enabled=selectField('Policy Status',[['true','Enabled'],['false','Paused']]),reason=field('Policy Reason','textarea');reason.input.minLength=5;
    const action=selectField('Action',[['scenario','Generate A Nonfinancial Scenario']]),approval=selectField('Approval Requirement',[['owner','Owner Approval For Every Execution']]);
    policy.input.addEventListener('change',()=>{const r=data.rules.find(r=>r.rule_key===policy.input.value);key.input.value=r?r.rule_key:'scenario_'+crypto.randomUUID().replaceAll('-','');if(r){trigger.input.value=r.trigger;minimum.input.value=VeltraUI.phpDecimal(r.minimum_amount);horizon.input.value=String(r.horizon_days);enabled.input.value=String(r.enabled);}});
    const form=actionForm('Create Policy Version',[policy,trigger,minimum,action,horizon,approval,enabled,reason,key],'Save Policy Version',async()=>{
      await post('/v1/automate/rules',{rule_key:key.input.value,trigger:trigger.input.value,minimum_amount:minimum.units(),horizon_days:Number(horizon.input.value),enabled:enabled.input.value==='true',reason:reason.input.value});await boot();
    });add(layout,rules,form);root.append(layout);
    const runs=box('Execution Records',VeltraBrand.text("The tenant-scoped worker discovers events and executes approved records. Start it with the documented CLI worker command."));
    const queueMsg=feedback(runs),scan=button('Discover Eligible Events',()=>guarded(scan,queueMsg,async()=>{await post('/v1/automate/enqueue',{});await boot();}));runs.append(scan);
    if(!data.executions.length)runs.append(empty(VeltraBrand.text("No execution records yet.")));
    data.executions.forEach(r=>{const row=rec('Scenario Execution','Attempts: '+r.attempts+(r.created_at?' / '+displayDate(r.created_at):''),r.status);row.append(technicalRecord(r));
      if(r.status==='awaiting_approval'){
        const message=feedback(row);
        for(const decision of ['approve','reject']){const b=button(decision==='approve'?VeltraBrand.text("Approve execution"):VeltraBrand.text("Reject execution"),()=>guarded(b,message,async()=>{
          const note=prompt(VeltraBrand.text("Reason for this execution decision"));if(!note)return 'Canceled.';
          await post('/v1/automate/executions/'+encodeURIComponent(r.id)+'/decision',{decision,reason:note});await boot();
        }),decision==='reject');row.append(b);}
      }runs.append(row);
    });root.append(runs);
    const log=box('Automation Audit History');if(!data.audit.length)log.append(empty(VeltraBrand.text("No audit records yet.")));
    data.audit.forEach(a=>{const row=rec(a.reason,VeltraBrand.status(a.role)+' / '+displayDate(a.created_at)+' / '+automationState(a.previous_state)+' / '+automationState(a.resulting_state));row.append(technicalRecord(a));log.append(row);});root.append(log);
  }
  async function administration(me){
    const root=$('content');if(me.role!=='platform_admin'){root.append(box('Platform Administrator Required',VeltraBrand.text("Ordinary merchant sessions have no platform-wide administrative access. Identity reviewers use the separate Identity queue.")));return;}
    const fees=await api('/v1/admin/fees'), revenue=box('Platform Fee Revenue','Sandbox ledger records only. No funds collected. Provider costs, taxes and net earnings are unknown.');
    revenue.append(rec('Gross Payment Volume',money(fees.gross_payment_volume)),rec('Eligible Captured Volume',money(fees.eligible_captured_volume)),rec('Total Platform Fees',money(fees.total_platform_fees)),rec('Refunded Platform Fees',money(fees.refunded_platform_fees)),rec('Net Retained Platform Fees',money(fees.net_retained_platform_fees)));
    for(const merchant of fees.revenue_by_merchant){
      const evidence=el('details');evidence.append(el('summary',merchant.merchant_name+' | '+money(merchant.net_retained_platform_fees)));
      const pre=el('pre',JSON.stringify(merchant,null,2));pre.style.whiteSpace='pre-wrap';pre.style.overflowWrap='anywhere';evidence.append(pre);revenue.append(evidence);
    }
    root.append(revenue);
    const status=await api('/v1/admin/integrations'), integrations=box('Integration Status','External Calls Disabled · Live Payments Disabled');
    integrations.append(rec('Ask Veltra','Local Deterministic Assistant'));
    if(status.last_error_category)integrations.append(rec('Configuration Error','Review Server Configuration'));
    if(!status.providers.length)integrations.append(empty('No Providers Configured'));
    status.providers.forEach(p=>integrations.append(rec(p.provider,(p.configured?'Configured':'Unconfigured')+' · Disabled · Unverified')));root.append(integrations);
    const merchants=await api('/v1/admin/merchants?purpose=sandbox_operations'),list=box('Merchant Oversight',VeltraBrand.text("At most 100 merchants are shown. Every inspection requires a reason and records an audit event."));
    merchants.forEach(m=>{const row=rec(m.name,m.id),msg=feedback(row);
      const inspect=button('Inspect Merchant',()=>guarded(inspect,msg,async()=>{
        const reason=prompt(VeltraBrand.text("Operational purpose and reason for inspecting this merchant"));if(!reason)return 'Canceled.';
        const data=await post('/v1/admin/merchants/'+encodeURIComponent(m.id)+'/inspect',{reason});
        const panel=detail('Merchant '+m.name,{ID:m.id,"Identity State":data.identity_state});
        for(const [key,rows] of Object.entries(data))if(Array.isArray(rows)){const section=box(key.replaceAll('_',' '));if(!rows.length)section.append(empty(VeltraBrand.text("No records.")));rows.forEach(r=>section.append(rec(r.id||r.event_id||key,JSON.stringify(r))));panel.append(section);}
        const entity=selectField('Investigation Entity Type',[['merchant','Merchant'],['dispute','Dispute'],['settlement','Settlement'],['risk_review',VeltraBrand.text("Risk review")],['automation','Automation']]);
        const id=field('Affected Entity ID');id.input.value=m.id;
        const outcome=selectField('Investigation Outcome',[['open','Open'],['reviewed','Reviewed'],['escalated','Escalated']]),note=field('Investigation Reason','textarea');note.input.minLength=5;
        panel.append(actionForm('Record Investigation',[entity,id,outcome,note],'Record Investigation',async()=>{await post('/v1/admin/merchants/'+encodeURIComponent(m.id)+'/investigations',{entity_type:entity.input.value,entity_id:id.input.value,outcome:outcome.input.value,reason:note.input.value});return VeltraBrand.text("Investigation recorded.");}));
      }),true);row.append(inspect);list.append(row);
    });root.append(list);
  }
  async function privacy(){
    const [data,customers]=await Promise.all([api('/v1/privacy'),api('/v1/customers')]),root=$('content');
    root.append(box('Retention Policy',data.policy_status+' '+data.supported_deletion));
    const inventory=box('Data Inventory');data.inventory.forEach(r=>{const category={credentials:'Access And Integration Records',financial:'Financial Records',synthetic_contact:'Test Contact Records',operational:'Workspace Records'}[r.category]||'Workspace Records';const row=rec(VeltraUI.recordLabel(r.table),category+' / '+r.retention);row.append(technicalRecord(r));inventory.append(row);});root.append(inventory);
    const reason=field('Privacy Action Reason','textarea');reason.input.minLength=5;
    root.append(actionForm('Export Synthetic Merchant Data',[reason],'Download Data Export',async()=>{
      const data=await post('/v1/privacy/export',{reason:reason.input.value}),url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'})),link=el('a');
      link.href=url;link.download='veltra-synthetic-export.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);return VeltraBrand.text("Export downloaded.");
    }));
    const exportReason=field('Paginated Export Reason','textarea');exportReason.input.minLength=5;
    const exportPanel=box('Export In Pages','Each download contains up to 100 records. Access expires after 20 minutes. Pages reflect current records and are not a database snapshot. Identity and security records are excluded.'),pageArea=el('div');
    let exportSession=null,cursor='',exportTable=null;
    exportPanel.append(actionForm('Prepare Merchant Export',[exportReason],'Prepare Export',async()=>{
      exportSession=await post('/v1/privacy/exports',{reason:exportReason.input.value});cursor='';pageArea.replaceChildren();
      exportTable=selectField('Export Record Type',exportSession.tables.map(t=>[t,VeltraUI.recordLabel(t)]));
      exportTable.input.onchange=()=>{cursor='';};pageArea.append(exportTable.wrap);
      const msg=feedback(pageArea),download=button('Download Next Page',()=>guarded(download,msg,async()=>{
        const result=await api('/v1/privacy/exports/'+encodeURIComponent(exportSession.id)+'/'+encodeURIComponent(exportTable.input.value)+'?limit=100&after='+encodeURIComponent(cursor));
        const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'})),link=el('a');link.href=url;link.download='veltra-export-page.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
        cursor=result.next||'';return VeltraUI.message('privacy_export')+' '+result.data.length+' records. '+(result.next?'Another page is available.':'End of this record type.');
      }));pageArea.append(download);return VeltraUI.message('privacy_export');
    }),pageArea);root.append(exportPanel);
    const requestPanel=box('Verified Customer Request','Use only synthetic contacts and authority evidence. Verification requires your password and enrolled MFA. Holds block contact anonymization; financial history remains intact.'),requestArea=el('div');
    const subject=selectField('Request Customer',customers.map(c=>[c.id,c.name+' / '+c.email])),kind=selectField('Requested Action',[['customer_export','Export Customer Records'],['contact_anonymization','Anonymize Contact']]),requestReason=field('Customer Request Reason','textarea');requestReason.input.minLength=5;
    requestPanel.append(actionForm('Prepare Customer Request',[subject,kind,requestReason],'Create Request',async()=>{
      const created=await post('/v1/privacy/requests',{customer_id:subject.input.value,kind:kind.input.value,reason:requestReason.input.value});requestArea.replaceChildren();
      const password=field('Confirm Your Password','password'),code=field('MFA Or Recovery Code','text',false),note=field('Authority Review Reason','textarea');note.input.minLength=5;
      requestArea.append(actionForm('Verify Synthetic Request',[password,code,note],'Verify Authority',async()=>{
        try{await post('/v1/privacy/requests/'+encodeURIComponent(created.id)+'/verify',{password:password.input.value,code:code.input.value,reason:note.input.value,evidence_reference:'syn_controlled_authority'});}
        finally{password.input.value='';code.input.value='';}
        requestArea.replaceChildren();const msg=feedback(requestArea),fulfill=button(created.kind==='customer_export'?'Prepare Customer Export':'Confirm Contact Anonymization',()=>guarded(fulfill,msg,async()=>{
          if(created.kind==='customer_export'){
            const session=await post('/v1/privacy/exports',{request_id:created.id,reason:'Verified synthetic customer access request'});
            for(const table of session.tables){let after='';const download=button('Download '+VeltraUI.recordLabel(table)+' Page',()=>guarded(download,msg,async()=>{
              const page=await api('/v1/privacy/exports/'+encodeURIComponent(session.id)+'/'+table+'?limit=100&after='+encodeURIComponent(after));
              const link=el('a'),url=URL.createObjectURL(new Blob([JSON.stringify(page,null,2)],{type:'application/json'}));link.href=url;link.download='veltra-customer-'+table+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
              after=page.next||'';return page.data.length+' records downloaded. '+(page.next?'Choose Download again for the next page.':'End of this record type.');
            }));requestArea.append(download);}
            return VeltraUI.message('privacy_export');
          }
          if(!confirmText('Anonymize this verified synthetic contact? This cannot be undone.'))return 'Canceled.';
          await post('/v1/privacy/requests/'+encodeURIComponent(created.id)+'/fulfill',{reason:'Verified synthetic contact anonymization'});await boot();
        }));requestArea.append(fulfill);return 'Authority verified. Review the final action.';
      }));return 'Synthetic request recorded. Verify authority before fulfillment.';
    }),requestArea);root.append(requestPanel);
    const contacts=box('Eligible Contact Anonymization',VeltraBrand.text("Financial references and immutable history remain intact. Only synthetic customer name/email fields are anonymized."));
    customers.forEach(c=>{const row=rec(c.name,c.email),msg=feedback(row),b=button('Anonymize Contact',()=>guarded(b,msg,async()=>{
      const reason=prompt(VeltraBrand.text("Reason for anonymizing this synthetic contact"));if(!reason)return 'Canceled.';
      if(!confirmText(VeltraBrand.text("Permanently anonymize this synthetic customer contact?")))return 'Canceled.';
      await post('/v1/privacy/customers/'+encodeURIComponent(c.id)+'/anonymize',{reason});await boot();
    }),true);row.append(b);contacts.append(row);});root.append(contacts);
    const log=box('Privacy Audit Records');data.audit.forEach(a=>{const row=rec(VeltraBrand.status(a.action.replaceAll('.',' ')),a.reason+' / '+displayDate(a.created_at));row.append(technicalRecord(a));log.append(row);});root.append(log);
  }
  async function security(me){
    const data=await api('/v1/security'),root=$('content');
    const emailPanel=box('Email Verification','Confirms access to a synthetic mailbox; does not grant payment permissions or establish KYC.');
    const emailLink=el('a','Manage Email Verification');emailLink.href='/access?screen=email-verification&next=/security';emailPanel.append(emailLink);root.append(emailPanel);
    const mfa=box('Multi-Factor Authentication',data.mfa_enabled?VeltraBrand.text("MFA is enabled. Codes cannot be reused."):VeltraBrand.text("MFA is not enabled. Setup requires an operator-configured encryption key."));
    if(!data.mfa_enabled){
      const link=el('a','Set Up MFA');link.href='/access?screen=enroll&next=/security';mfa.append(link);
    }else{
      const password=field('Current Password','password'),code=field('Authenticator Or Recovery Code','text');
      const enrollment=actionForm('Manage MFA',[password,code],'Disable MFA',async()=>{
        await post('/v1/security/mfa/disable',{password:password.input.value,code:code.input.value});password.input.value='';code.input.value='';await boot();
      });mfa.append(enrollment);
    }
    root.append(mfa);
    const sessions=box('Your Sessions');data.sessions.forEach(s=>{const row=rec('Account Session','Expires '+displayDate(s.expires_at)),msg=feedback(row),b=button('Revoke Session',()=>guarded(b,msg,async()=>{
      if(!confirmText(VeltraBrand.text("Revoke this session?")))return 'Canceled.';await post('/v1/security/sessions/'+encodeURIComponent(s.id)+'/revoke',{reason:'Revoked from account security settings'});await boot();
    }),true);row.append(b,technicalRecord({Session:s.id}));sessions.append(row);});root.append(sessions);
    if(me.role==='owner'){
      const keys=box('Scoped API Keys',VeltraBrand.text("Existing secrets are never displayed. New secrets appear once. Keys expire within 90 days."));
      const secretProof=()=>new Promise((resolve,reject)=>{
        const panel=detail(VeltraBrand.text("Confirm credential change"),{}),form=el('form',undefined,'ops-form');
        const password=field('Confirm Account Password','password'),code=field('Fresh Authenticator Or Recovery Code','text',data.mfa_enabled);
        const submit=button('Confirm Credential Change',()=>{});submit.type='submit';add(form,password.wrap,code.wrap,submit);panel.append(form);
        const canceled=()=>reject(Error(VeltraBrand.text("Credential change canceled.")));$('detail-dialog').addEventListener('close',canceled,{once:true});
        form.onsubmit=e=>{e.preventDefault();const proof={password:password.input.value,code:code.input.value};
          $('detail-dialog').removeEventListener('close',canceled);$('detail-dialog').close();resolve(proof);};
      });
      data.keys.forEach(k=>{const row=rec(k.name,k.prefix+'… · '+k.scopes.join(', ')+' · Expires '+displayDate(k.expires_at),k.revoked?'revoked':'active'),msg=feedback(row);
        if(!k.revoked){const rotate=button('Rotate Key',()=>guarded(rotate,msg,async()=>{
          const result=await post('/v1/security/keys/'+encodeURIComponent(k.id)+'/rotate',{name:k.name,scopes:k.scopes,days:30,...(await secretProof())});await boot();detail(VeltraBrand.text("Save new key once"),{"New Secret":result.new_secret});
        }),true),revoke=button('Revoke Key',()=>guarded(revoke,msg,async()=>{await post('/v1/security/keys/'+encodeURIComponent(k.id)+'/revoke',await secretProof());await boot();}),true);add(row,rotate,revoke);}keys.append(row);
      });
      const name=field('Key Name'),scope=selectField('Credential Scope',data.allowed_scopes.map(s=>[s,s])),days=field('Key Lifetime (Days)','number');days.input.value='30';days.input.min='1';days.input.max='90';
      keys.append(actionForm('Create Scoped Key',[name,scope,days],'Create Key',async()=>{
        const result=await post('/v1/security/keys',{name:name.input.value,scopes:[scope.input.value],days:Number(days.input.value),...(await secretProof())});await boot();detail(VeltraBrand.text("Save new key once"),{"New Secret":result.new_secret});
      }));root.append(keys);
      const members=await api('/v1/security/members'),access=box('Merchant Memberships',VeltraBrand.text("Roles apply within this merchant. Platform roles cannot be assigned here. Multi-merchant membership is not supported."));
      members.forEach(m=>{const row=rec(m.email,'Merchant Membership',m.role),msg=feedback(row);
        if(!['owner','platform_admin','platform_reviewer'].includes(m.role)){
          const b=button('Change Member Role',()=>guarded(b,msg,async()=>{
            const role=prompt('Role: viewer, developer, finance, privacy_officer or disabled');if(!role)return 'Canceled.';
            const reason=prompt(VeltraBrand.text("Reason for access change"));if(!reason)return 'Canceled.';
            await post('/v1/security/members/'+encodeURIComponent(m.id)+'/role',{role,reason});await boot();
          }),true);row.append(b);
        }row.append(technicalRecord({Membership:m.id}));access.append(row);
      });
      const email=field('Member Email','email'),initial=field('Initial Member Password','password');initial.input.minLength=12;
      const role=selectField('Member Role',['viewer','developer','finance','privacy_officer'].map(r=>[r,VeltraBrand.status(r)])),reason=field('Membership Reason','textarea');reason.input.minLength=5;
      access.append(actionForm('Create Merchant Membership',[email,initial,role,reason],'Add Member',async()=>{
        await post('/v1/security/members',{email:email.input.value,password:initial.input.value,role:role.input.value,reason:reason.input.value});initial.input.value='';await boot();
      }));const reviewMsg=feedback(access),review=button('Record Access Review',()=>guarded(review,reviewMsg,async()=>{
        const reason=prompt(VeltraBrand.text("Access review findings and reason"));if(!reason)return 'Canceled.';
        await post('/v1/security/access_reviews',{reason});await boot();
      }),true);access.append(review);root.append(access);
    }
    const logs=box('Security Logs',VeltraBrand.text("Login limit: 10 attempts per email/minute. Authenticated limit: 600 requests per credential/minute."));
    data.logs.forEach(l=>{const row=rec(VeltraBrand.status(l.action.replaceAll('.',' ')),VeltraBrand.status(l.role)+' / '+l.reason+' / '+displayDate(l.created_at));row.append(technicalRecord(l));logs.append(row);});root.append(logs);
  }
  boot();
})();
