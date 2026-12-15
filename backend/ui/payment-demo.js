'use strict';
const $=s=>document.querySelector(s);
const merchantToken=localStorage.getItem('veltra_token')||'';
const stateKey='veltra_fee_demo_'+merchantToken.slice(-16);
let state=JSON.parse(sessionStorage.getItem(stateKey)||'null');
async function api(path,body,key){
 const headers={'Authorization':'Bearer '+localStorage.getItem('veltra_token'),'Content-Type':'application/json'};
 if(key)headers['Idempotency-Key']=key;
 const r=await fetch(path,{method:body?'POST':'GET',headers,body:body?JSON.stringify(body):undefined});
 const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Request failed');return data;
}
function showLink(){if(state){$('#checkout').href=state.url;$('#checkout').hidden=false;}}
async function run(fn){try{await fn();}catch(e){$('#status').textContent=e.message;}}
$('#prepare').onclick=()=>run(async()=>{
 if(state){showLink();$('#status').textContent='Existing demo restored. Open the checkout or refresh its evidence.';return;}
 $('#prepare').disabled=true;
 try{
 const name=$('#demo-product').value,amount=Number($('#demo-amount').value);
 if(!Number.isSafeInteger(amount)||amount<=0)throw Error('Enter positive integer centavos');
 const product=await api('/v1/products',{name,description:'Synthetic payment demo'});
 const price=await api('/v1/prices',{product_id:product.id,unit_amount:amount});
 const link=await api('/v1/payment_links',{amount:price.unit_amount,description:product.name,price_id:price.id});
 state={...link,product_id:product.id,price_id:price.id};sessionStorage.setItem(stateKey,JSON.stringify(state));
 showLink();$('#status').textContent='Product Created | Checkout Link Generated. Open checkout and confirm a synthetic payment.';
 }finally{$('#prepare').disabled=false;}
});
let payment;
$('#refresh').onclick=()=>run(async()=>{
 if(!state)throw Error('Prepare a checkout first');
 const receipt=await api('/v1/checkout/'+state.id+'/receipt');payment=receipt.receipt_id;
 const summary=await api('/v1/fees/summary');
 $('#evidence').replaceChildren();
 const a=summary.allocations.find(a=>a.payment_intent_id===payment);
 const values={'Payment Status':receipt.status,'Customer Paid':receipt.amount,'Veltra Platform Fee':a?.platform_fee,'Merchant Allocation':a?.seller_amount,'Net Retained Platform Fees':summary.net_retained_platform_fees};
 for(const [key,value] of Object.entries(values)){const p=document.createElement('p');p.textContent=key+': '+(typeof value==='number'?'PHP '+(value/100).toFixed(2):value??'Pending');$('#evidence').append(p);}
 const journey=payment?await api('/v1/fees/payments/'+payment):null;
 $('#journey').replaceChildren();
 for(const e of journey?.events||[]){const step=document.createElement('li');step.textContent=e.type.replaceAll('_',' ')+' | '+e.created_at;$('#journey').append(step);}
 $('#unsupported').textContent='Unsupported Events: '+(journey?.unsupported_events||[]).join(', ');
 $('#technical').textContent=JSON.stringify({summary,journey},null,2);$('#refund').hidden=!payment||summary.net_retained_platform_fees===0;
});
$('#refund').onclick=()=>run(async()=>{
 if(!confirm('Refund this entire sandbox payment? No real money moves.'))return;
 const p=await api('/v1/payment_intents/'+payment);
 const remaining=p.amount-p.refunded_amount;
 if(remaining)await api('/v1/payment_intents/'+payment+'/refunds',{amount:remaining},'demo-refund-'+payment);
 $('#refresh').click();
});
$('#platform').onclick=()=>run(async()=>{$('#platform-result').textContent=JSON.stringify(await api('/v1/admin/fees/'+encodeURIComponent($('#merchant-ref').value)),null,2);});
showLink();

$('#new-demo').onclick=()=>{if(confirm('Prepare a separate synthetic checkout? Existing payments and records are retained.')){state=null;sessionStorage.removeItem(stateKey);$('#checkout').hidden=true;$('#status').textContent='Ready to prepare another synthetic checkout.';}};
