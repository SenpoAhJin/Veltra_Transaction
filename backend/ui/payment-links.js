'use strict';
// Merchant-facing frontend only. Money amounts, payment status, fees and settlement remain backend authoritative.
(() => {
  const $ = id => document.getElementById(id);
  const getToken = () => localStorage.getItem('veltra_token') || '';
  const money = amount => Number.isSafeInteger(amount) ? '₱' + (amount/100).toLocaleString('en-PH',{minimumFractionDigits:2,maximumFractionDigits:2}) : 'Not Available';
  const statusLabel = value => String(value||'Not Available').replaceAll('_',' ').replace(/\b[a-z]/g,part=>part.toUpperCase());
  let active = false, merchant = null, loading = false, offset = 0;
  const pageSize = 20;
  let pending = null;
  const say = (id,msg,isError=false) => {$(id).textContent=msg;$(id).dataset.error=String(isError);};
  function logoutNotice(msg='Sign In To Manage Your Payment Links.') {
    active=false;merchant=null;$('signin').hidden=false;$('create').disabled=true;$('refresh').disabled=true;
    $('merchant-name').textContent='Merchant Sign-In Required';
    $('detail').close();$('detail-body').replaceChildren();$('previous').disabled=true;$('next').disabled=true;
    $('list').replaceChildren();const div=document.createElement('div');div.className='empty';div.textContent=msg;$('list').append(div);
  }
  async function api(path, method='GET', body=undefined, key=null) {
    const token=getToken();if(!token){logoutNotice();throw Error('Sign In To Continue.');}
    let response;
    try {response=await fetch(path,{method,headers:{'Authorization':'Bearer '+token,...(key?{'Idempotency-Key':key}:{}),...(body===undefined?{}:{'Content-Type':'application/json'})},body:body===undefined?undefined:JSON.stringify(body)});}
    catch{throw Error('Could Not Reach Veltra. Check Your Connection And Retry.');}
    if(token!==getToken()){logoutNotice('Your Session Changed. Sign In Again.');throw Error('Your Session Changed.');}
    if(response.status===401){localStorage.removeItem('veltra_token');logoutNotice('Your Session Expired. Sign In Again.');throw Error('Your Session Expired.');}
    let data;try{data=await response.json();}catch{throw Error('The Service Returned An Unreadable Response.');}
    if(response.status===403&&method==='GET'){logoutNotice('Your Membership Does Not Allow Access.');}
    if(!response.ok)throw Error(response.status===403?'You Do Not Have Permission To Complete This Action.':response.status===409?'This Retry Key Has Different Details. Restore The Original Details Or Start A New Link.':response.status===422?'Check The Amount, Description And Expiry.':response.status===429?'Too Many Requests. Try Again Later.':'Unable To Complete The Request. Try Again.');
    if(!active && path!=='/v1/me')throw Error('Sign In To Continue.');
    return data;
  }
  function pesos(value){const raw=String(value).trim();if(!/^(?:0|[1-9]\d{0,8})(?:\.\d{1,2})?$/.test(raw))return null;const [whole,fraction='']=raw.split('.');const n=Number(whole)*100+Number(fraction.padEnd(2,'0'));return Number.isSafeInteger(n)&&n>0&&n<=10000000000?n:null;}
  function preview(){const cents=pesos($('amount').value);const fee=cents===null?null:Math.floor((cents*200+5000)/10000);$('preview-gross').textContent=money(cents);$('preview-fee').textContent=money(fee);$('preview-merchant').textContent=money(cents===null?null:cents-fee);$('amount').setAttribute('aria-invalid',String(cents===null));}
  async function init(){if(!getToken()){logoutNotice();return;}try{const me=await api('/v1/me');merchant=me;active=true;try{pending=JSON.parse(sessionStorage.getItem('veltra_link_pending:'+me.merchant_id)||'null');}catch{pending=null;}$('signin').hidden=true;$('merchant-name').textContent=String(me.merchant_name||'Merchant')+' · Sandbox';$('create').disabled=!['owner','finance','platform_admin'].includes(me.role);$('refresh').disabled=false;await refresh();const selected=new URLSearchParams(location.search).get('record');if(selected)await showDetail(selected);}catch(e){if(getToken())say('list-status',e.message,true);}}
  function linkButton(name,url){const a=document.createElement('a');a.href=url;a.textContent=name;a.rel='noopener noreferrer';a.target='_blank';return a;}
  async function showDetail(linkId){try{const detail=await api('/v1/payment_links/'+encodeURIComponent(linkId));$('detail-body').replaceChildren();for(const [label,value] of [['Description',detail.description],['Link Status',statusLabel(detail.status)],['Amount',money(detail.amount)],['Created',detail.created_at],['Expiry',detail.expires_at||'No Expiry'],['Price',detail.price_id||'No Associated Price'],['Payment',detail.payment_intent_id||'No Payment Attempt']]){const p=document.createElement('p');p.textContent=label+': '+value;$('detail-body').append(p);}const ask=document.createElement('a');ask.href='/ask?type=payment_link&record='+encodeURIComponent(linkId);ask.textContent='Ask Veltra About This Link';$('detail-body').append(ask);$('detail').showModal();}catch(e){say('list-status',e.message,true);}}
  function linkRow(link){const item=document.createElement('article');item.className='link-row';const heading=document.createElement('div');heading.className='link-top';const title=document.createElement('strong');title.textContent=link.description||'Checkout Link';const status=document.createElement('span');status.className='status '+(link.status==='paid'?'paid':link.status==='failed'?'failed':'');status.textContent=statusLabel(link.status);heading.append(title,status);const info=document.createElement('p');info.textContent=money(link.amount)+' · '+String(link.id);const actions=document.createElement('div');actions.className='link-actions';const url=typeof link.url==='string'&&/^\/checkout\/[a-zA-Z0-9-]+$/.test(link.url)?link.url:null;if(url){actions.append(linkButton('Open Checkout',url));const copy=document.createElement('button');copy.type='button';copy.textContent='Copy Link';copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(new URL(url,location.origin).href);say('list-status','Checkout Link Copied.');}catch{say('list-status','Clipboard Access Is Unavailable. Open Checkout And Copy The Browser Address.',true);}});actions.append(copy);}if(link.payment_intent_id){const detail=document.createElement('a');detail.href='/payments?payment='+encodeURIComponent(link.payment_intent_id);detail.textContent='View Payment';detail.target='_self';actions.append(detail);}const view=document.createElement('button');view.type='button';view.textContent='View Link';view.onclick=()=>showDetail(link.id);actions.append(view);
    if(link.available && ['owner','finance','platform_admin'].includes(merchant?.role)){const disable=document.createElement('button');disable.type='button';disable.textContent='Disable Link';disable.onclick=async()=>{if(!confirm('Disable this checkout link? Customers will no longer be able to start a payment.'))return;disable.disabled=true;try{await api('/v1/payment_links/'+encodeURIComponent(link.id)+'/disable','POST');await refresh();}catch(e){say('list-status',e.message,true);disable.disabled=false;}};actions.append(disable);}
    item.append(heading,info,actions);return item;}
  async function refresh(){if(!active||loading)return;loading=true;$('refresh').disabled=true;try{const params=new URLSearchParams({limit:String(pageSize+1),offset:String(offset),q:$('search').value.trim()});if($('filter').value!=='all')params.set('status',$('filter').value);const links=await api('/v1/payment_links?'+params);if(!Array.isArray(links))throw Error('Payment Links Could Not Be Loaded.');const filter=$('filter').value;const selected=links.slice(0,pageSize);$('previous').disabled=offset===0;$('next').disabled=links.length<=pageSize;$('list').replaceChildren();if(!selected.length){const blank=document.createElement('div');blank.className='empty';blank.textContent=filter==='all'?'No Payment Links Yet. Create Your First Checkout Above.':'No Payment Links Match This Status.';$('list').append(blank);}else for(const link of selected.slice(0,200))$('list').append(linkRow(link));say('list-status',`${selected.length} Payment Link${selected.length===1?'':'s'} Displayed.`);}catch(e){say('list-status',e.message,true);}finally{loading=false;$('refresh').disabled=!active;}}
  $('amount').addEventListener('input',preview);
  $('refresh').addEventListener('click',refresh);
  $('filter').addEventListener('change',()=>{offset=0;refresh();});
  $('search').addEventListener('change',()=>{offset=0;refresh();});
  $('previous').onclick=()=>{if(loading)return;offset=Math.max(0,offset-pageSize);refresh();};
  $('next').onclick=()=>{if(loading)return;offset+=pageSize;refresh();};
  addEventListener('storage',e=>{if(e.key==='veltra_token'){logoutNotice('Your Session Changed. Reload To Continue.');}});
  addEventListener('pagehide',()=>logoutNotice());
  addEventListener('pageshow',e=>{if(e.persisted)location.reload();});
  $('create-form').addEventListener('submit',async event=>{event.preventDefault();if(!active||$('create').disabled)return;const amount=pesos($('amount').value),description=$('description').value.trim();if(amount===null||!description||description.length>160){say('create-status','Enter A Valid Positive PHP Amount And Product Description.',true);return;}$('create').disabled=true;say('create-status','Creating Checkout…');try{const expires=$('expires').value;const payload={amount,description,...(expires?{expires_at:new Date(expires).toISOString()}: {})};const signature=JSON.stringify(payload);if(!pending||pending.signature!==signature)pending={signature,key:crypto.randomUUID()};sessionStorage.setItem('veltra_link_pending:'+merchant.merchant_id,JSON.stringify(pending));const link=await api('/v1/payment_links','POST',payload,pending.key);if(!link||typeof link.id!=='string')throw Error('The Service Did Not Return A Valid Link.');pending=null;sessionStorage.removeItem('veltra_link_pending:'+merchant.merchant_id);offset=0;say('create-status','Checkout Link Created. Open It In The List To Run A Synthetic Payment.');await refresh();}catch(e){say('create-status',e.message,true);}finally{$('create').disabled=!active||!['owner','finance','platform_admin'].includes(merchant?.role);}});
  preview();init();
})();
