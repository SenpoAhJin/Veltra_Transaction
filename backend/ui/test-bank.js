'use strict';
const bankLink=location.pathname.split('/')[2];
const returnPath='/checkout/'+encodeURIComponent(bankLink);
document.querySelector('#bank-return').onclick=()=>location.assign(returnPath);
for(const [id,action] of [['bank-approve','approve'],['bank-fail','fail']]) {
  document.getElementById(id).onclick=async()=>{
    document.querySelectorAll('button').forEach(button=>button.disabled=true);
    try {
      const response=await fetch('/v1/checkout/'+encodeURIComponent(bankLink)+'/actions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});
      if(!response.ok)throw Error('The approval outcome could not be confirmed. Return to checkout to recover the recorded state.');
      location.assign(returnPath);
    } catch(error){document.querySelector('#bank-status').textContent=error.message;document.querySelector('#bank-return').disabled=false;}
  };
}
