'use strict';
/* Credentials and enrollment material exist only in this page's memory/DOM.
   The existing login service verifies password + MFA on every submission. */
(() => {
  const $=id=>document.getElementById(id), root=$('access-content');
  const node=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
  let token=localStorage.getItem('veltra_token'), credentials=null, enrollmentPassword=null, busy=false, expiryTimer;
  let me=null, orientation=null, screen='welcome';
  const params=new URLSearchParams(location.search);
  const challenge=new URLSearchParams(location.hash.slice(1));
  let resetToken=challenge.get('password_reset'),verifyToken=challenge.get('verify_email');
  if(location.hash)history.replaceState(null,'',location.pathname+location.search);
  window.addEventListener('hashchange',()=>{
    const incoming=new URLSearchParams(location.hash.slice(1));
    resetToken=incoming.get('password_reset');verifyToken=incoming.get('verify_email');
    history.replaceState(null,'',location.pathname+location.search);
    if(resetToken)show('password-reset');else if(verifyToken)show('verify-email');
  });
  function destination(value){
    if(typeof value!=='string'||!/^\/(?:|payment-demo|payment-links|payments|ask|customers|billing|disputes|reconcile|risk|insights|developers|identity|connect|automate|administration|privacy|security)(?:\?|$)/.test(value))return '/';
    const url=new URL(value,location.origin);
    if(url.origin!==location.origin||url.hash)return '/';
    if([...url.searchParams].some(([k,v])=>!['record','type'].includes(k)||!v||!/^[\w:-]+$/.test(v)))return '/';
    return url.pathname+url.search;
  }
  const next=destination(params.get('next'));
  function clearTransient(){credentials=null;enrollmentPassword=null;clearTimeout(expiryTimer);}
  function expireTransient(){clearTimeout(expiryTimer);expiryTimer=setTimeout(()=>{clearTransient();show(token?'enroll':'signin');$('authmsg').textContent='This verification step expired. Please start again.';},5*60*1000);}
  async function request(path,body,authenticated=false){
    let response;
    try{response=await fetch(path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json',...(authenticated&&token?{Authorization:'Bearer '+token}:{})},...(body===undefined?{}:{body:JSON.stringify(body)})});}
    catch{throw Error('The service could not be reached. Check your connection and retry.');}
    let data;try{data=await response.json();}catch{throw Error('The service returned an unreadable response. Please retry.');}
    if(!response.ok){
      if(authenticated&&((response.status===401&&(path==='/v1/me'||String(data.detail).startsWith('Session is invalid')))||(response.status===403&&data.detail==='Membership is disabled'))){token=null;localStorage.removeItem('veltra_token');clearTransient();show('signin');}
      const message=response.status===429?'Too many attempts. Please retry in '+(response.headers.get('Retry-After')||'60')+' seconds.':response.status>=500?'Account access is temporarily unavailable. Please retry or contact your sandbox operator.':VeltraUI.error(data.detail,response.status);
      const error=Error(message);error.status=response.status;error.mfa=response.headers.get('X-Veltra-MFA-Required')==='true';throw error;
    }
    return data;
  }
  async function guarded(work){
    if(busy)return;busy=true;$('authmsg').textContent='';$('access-status').textContent='Please wait...';$('auth').setAttribute('aria-busy','true');
    const buttons=[...root.querySelectorAll('button')];buttons.forEach(b=>b.disabled=true);
    try{await work();}catch(error){$('authmsg').textContent=error.message;root.querySelectorAll('input').forEach(i=>i.setAttribute('aria-describedby',((i.id==='password'&&screen==='register')?'password-guidance ':'')+'authmsg'));}
    finally{busy=false;buttons.forEach(b=>b.disabled=false);$('access-status').textContent='';$('auth').setAttribute('aria-busy','false');}
  }
  function button(text,work,secondary=false){const b=node('button',text);b.type='button';if(secondary)b.className='secondary';b.onclick=()=>{if(!busy)work();};return b;}
  function field(form,label,id,type='text',minLength){
    const wrap=node('label',label),input=node('input');wrap.htmlFor=id;input.id=id;input.type=type;input.required=true;input.maxLength=id==='merchant'?160:type==='password'?200:id==='otp'?100:254;
    input.autocomplete=id==='merchant'?'organization':id==='email'?'username':id==='otp'?'one-time-code':screen==='register'?'new-password':'current-password';
    input.setAttribute('aria-describedby','authmsg');if(minLength)input.minLength=minLength;
    if(type==='password'){
      const row=node('div');row.className='password-control';row.append(input);
      const toggle=button('Show',()=>{input.type=input.type==='password'?'text':'password';toggle.textContent=input.type==='password'?'Show':'Hide';toggle.setAttribute('aria-label',(input.type==='password'?'Show ':'Hide ')+label);},true);
      toggle.setAttribute('aria-label','Show '+label);toggle.setAttribute('aria-controls',id);row.append(toggle);const group=node('div');group.className='password-field';group.append(wrap,row);form.append(group);return input;
    }else wrap.append(input);
    form.append(wrap);return input;
  }
  function form(submitText,work){const f=node('form');f.id='auth-form';f.onsubmit=e=>{e.preventDefault();guarded(()=>work(f));};root.append(f);const submit=node('button',submitText);submit.type='submit';return {f,submit};}
  function title(text,description){root.append(Object.assign(node('h2',text),{id:'access-title',tabIndex:-1}));if(description)root.append(node('p',description));document.title='Veltra · '+text;}
  function back(){root.append(button('Back To Sign In',()=>{clearTransient();show('signin');},true));}
  function workspace(){clearTransient();location.replace(me?.role==='platform_admin'?'/administration':next);}
  async function restore(){me=await request('/v1/me',undefined,true);orientation=await request('/v1/onboarding',undefined,true);}
  async function established(result){
    if(typeof result.access_token!=='string')throw Error('A session could not be established. Please sign in again.');
    clearTransient();token=result.access_token;localStorage.setItem('veltra_token',token);await restore();
    if(orientation.applicable&&!orientation.completed)show('onboarding');else workspace();
  }
  async function advance(action){orientation=await request('/v1/onboarding',{action},true);if(orientation.completed)workspace();else show('onboarding');}
  function show(target){
    screen=target;root.replaceChildren();$('authmsg').textContent='';
    if(!['mfa','recovery','enable'].includes(target))clearTransient();
    if(target==='welcome'){
      title('Welcome To Veltra','Sign in to your merchant workspace or create a sandbox account.');
      const actions=node('div');actions.className='access-actions';actions.append(button('Sign In',()=>show('signin')),button('Create Account',()=>show('register'),true));root.append(actions);
    }else if(target==='signin'||target==='register'){
      const registering=target==='register';title(registering?'Create Your Veltra Account':'Sign In To Veltra',registering?'Create a merchant-owned sandbox workspace using synthetic information.':'Use your work email and password.');
      const {f,submit}=form(registering?'Create Account':'Sign In',async()=>{
        const email=$('email').value.trim(),password=$('password').value;
        if(registering){
          if(password!==$('confirm-password').value){$('confirm-password').setAttribute('aria-invalid','true');throw Error('Your passwords do not match.');}
          $('confirm-password').removeAttribute('aria-invalid');
          await established(await request('/v1/auth/register',{merchant_name:$('merchant').value.trim(),email,password}));
        }else{
          try{await established(await request('/v1/auth/login',{email,password}));}
          catch(error){if(error.mfa){credentials={email,password};$('password').value='';expireTransient();show('mfa');}else throw error;}
        }
      });
      if(registering)field(f,'Business Name','merchant','text',2);
      field(f,registering?'Work Email Address':'Email Address','email','email');field(f,'Password','password','password',registering?12:1);
      if(registering){const guide=node('small','Use at least 12 characters. Choose a unique password.');guide.id='password-guidance';f.append(guide);$('password').setAttribute('aria-describedby','password-guidance authmsg');field(f,'Confirm Password','confirm-password','password',12);}
      f.append(submit);root.append(button(registering?'Back To Sign In':'Create An Account',()=>show(registering?'signin':'register'),true));
      if(!registering)root.append(button('Account Recovery',()=>show('recovery-info'),true));
    }else if(target==='mfa'||target==='recovery'){
      if(!credentials){show('signin');$('authmsg').textContent='Sign in with your password before entering a verification code.';return;}
      const recovery=target==='recovery';title(recovery?'Recover MFA Access':'Verify Your Sign-In',recovery?'Enter one of the recovery codes you saved during MFA setup. Each code works once.':'Enter a fresh code from your authenticator app.');
      const {f,submit}=form('Verify Account',async()=>{const result=await request('/v1/auth/login',{...credentials,code:$('otp').value.trim()});await established(result);});
      const input=field(f,recovery?'Recovery Code':'Authenticator Code','otp');input.inputMode=recovery?'text':'numeric';f.append(submit);
      root.append(button(recovery?'Use An Authenticator Code':'Use A Recovery Code',()=>show(recovery?'mfa':'recovery'),true));back();
    }else if(target==='recovery-info'){
      title('Account Recovery','MFA recovery codes work with your account password. Sign in first, then choose Use A Recovery Code when asked to verify.');
      const {f,submit}=form('Request Password Reset',async()=>{
        const result=await request('/v1/auth/password-recovery',{email:$('email').value.trim()});
        $('authmsg').textContent=VeltraUI.message('recovery_sent');
      });field(f,'Email Address','email','email');f.append(submit);
      root.append(node('p','Synthetic delivery only: ask your local sandbox operator for the link in the private test mailbox. No real email is sent. Links expire after 20 minutes. Enrolled MFA is still required.'));back();
    }else if(target==='password-reset'){
      title('Choose A New Password','This single-use link expires after 20 minutes. Your existing sessions will be revoked.');
      const {f,submit}=form('Change Password',async()=>{
        if($('password').value!==$('confirm-password').value)throw Error('Your passwords do not match.');
        await request('/v1/auth/password-reset',{token:resetToken,password:$('password').value,code:$('otp').value.trim()});
        resetToken=null;token=null;localStorage.removeItem('veltra_token');show('signin');$('authmsg').textContent=VeltraUI.message('password_changed');
      });field(f,'New Password','password','password',12);field(f,'Confirm Password','confirm-password','password',12);
      field(f,'MFA Or Recovery Code (If Enrolled)','otp').required=false;f.append(submit);back();
    }else if(target==='verify-email'){
      title('Verify Your Email','This confirms access to a synthetic mailbox. It does not verify your identity or business.');
      root.append(button('Confirm Email',()=>guarded(async()=>{await request('/v1/auth/verify-email',{token:verifyToken});verifyToken=null;show('signin');$('authmsg').textContent=VeltraUI.message('email_verified');})));back();
    }else if(target==='email-verification'){
      title('Email Verification','Request a single-use local synthetic mailbox link. This does not change payment permissions or KYC status.');
      root.append(button('Request Verification Link',()=>guarded(async()=>{const result=await request('/v1/auth/email-verification',{},true);$('authmsg').textContent=result.message;})),button('Back To Workspace',workspace,true));
    }else if(target==='onboarding'){
      title('Welcome To Your Workspace',me.merchant_name);const step=orientation.step;
      const progress=node('p','Step '+(Math.min(step,3)+1)+' Of 4 · Optional Sandbox Orientation');progress.className='onboarding-progress';root.append(progress);
      if(step===0){root.append(node('h3','Confirm Merchant Information'),node('p','Business: '+me.merchant_name),node('p','Owner: '+me.email),node('p','This workspace belongs to your merchant account. This orientation does not verify a business or grant live payment capabilities.'));root.append(button('Confirm And Continue',()=>guarded(()=>advance('confirm_merchant'))));}
      else if(step===1){root.append(node('h3','Explore The Sandbox'),node('p','Create synthetic payments, inspect recorded outcomes, and explore merchant-scoped records. No real money moves. Never enter real card credentials or customer information.'));root.append(button('Continue To Account Security',()=>guarded(()=>advance('review_sandbox'))));}
      else if(step===2){root.append(node('h3','Secure Your Account'),node('p','MFA adds an authenticator code to sign-in. You can enroll now or manage it later in Security Settings.'));root.append(button('Set Up MFA',()=>show('enroll')),button('Continue Without MFA Setup',()=>guarded(()=>advance('review_security')),true));}
      else{root.append(node('h3','Your Sandbox Is Ready'),node('p','Open the dashboard to explore your records. Choose Create Payment there to make your first synthetic payment.'));root.append(button('Continue To Workspace',()=>guarded(()=>advance('complete'))));}
      root.append(button('Skip For Now',()=>guarded(()=>advance('skip')),true));
    }else if(target==='enroll'){
      title('Set Up MFA','Use an authenticator app that supports TOTP. You will receive recovery codes once during setup.');
      const {f,submit}=form('Start MFA Setup',async()=>{
        enrollmentPassword=$('password').value;
        const result=await request('/v1/security/mfa/setup',{password:enrollmentPassword},true);expireTransient();show('enable');
        const secret=node('p',result.new_secret);secret.className='enrollment-secret';secret.id='enrollment-secret';
        const codes=node('pre',result.new_recovery_codes.join('\n'));codes.className='recovery-codes';codes.id='recovery-codes';
        const material=node('section');material.setAttribute('aria-label','New Authenticator Credentials');material.append(node('h3','Save Your Setup Details Once'),node('p','Add a TOTP account named Veltra to your authenticator using this setup key. Save these one-use recovery codes securely before continuing.'),secret,codes);
        material.append(button('Save Recovery Codes',()=>{const blob=new Blob([codes.textContent+'\n'],{type:'text/plain'}),url=URL.createObjectURL(blob),a=node('a');a.href=url;a.download='veltra-mfa-recovery-codes.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);},true));root.insertBefore(material,root.querySelector('form'));
      });field(f,'Current Password','password','password',1);f.append(submit);root.append(button('Back To Workspace',workspace,true));
    }else if(target==='enable'){
      title('Confirm MFA Setup','Enter a fresh authenticator code to activate MFA. Other sessions will be revoked.');
      const {f,submit}=form('Enable MFA',async()=>{
        if(!enrollmentPassword){show('enroll');throw Error('MFA setup expired. Start again.');}
        await request('/v1/security/mfa/enable',{password:enrollmentPassword,code:$('otp').value.trim()},true);clearTransient();show('enabled');
      });field(f,'Authenticator Code','otp').inputMode='numeric';f.append(submit);root.append(button('Cancel Setup',()=>show('enroll'),true));
    }else if(target==='enabled'){
      title('MFA Is Enabled','Use a fresh authenticator code or one-use recovery code at your next sign-in. Setup details are no longer displayed.');
      root.append(button('Continue',()=>guarded(async()=>{await restore();if(orientation.applicable&&!orientation.completed){if(orientation.step===2)orientation=await request('/v1/onboarding',{action:'review_security'},true);show('onboarding');}else workspace();})));
    }
    const languageLabel=node('label','Message Language'),language=node('select');
    language.setAttribute('aria-label','Message Language');
    for(const [value,label] of [['en','English'],['tl','Tagalog'],['mix','Taglish']]){const option=node('option',label);option.value=value;language.append(option);}
    language.value=localStorage.getItem('veltra_guidance_language')||'en';language.onchange=()=>{localStorage.setItem('veltra_guidance_language',language.value);};languageLabel.append(language);root.append(languageLabel);
    window.scrollTo(0,0);
  }
  window.addEventListener('pagehide',()=>{clearTransient();root.replaceChildren();});
  window.addEventListener('pageshow',e=>{if(e.persisted)location.reload();});
  window.addEventListener('storage',e=>{if(e.key==='veltra_token')location.reload();});
  guarded(async()=>{
    if(resetToken){show('password-reset');return;}
    if(verifyToken){show('verify-email');return;}
    if(token&&params.get('screen')==='email-verification'){await restore();show('email-verification');return;}
    if(token){try{await restore();}catch(error){show('signin');throw error;}if(resetToken||verifyToken){show(resetToken?'password-reset':'verify-email');return;}if(params.get('screen')==='enroll')show('enroll');else if(orientation.applicable&&!orientation.completed)show('onboarding');else workspace();}
    else show(['signin','register','recovery-info'].includes(params.get('screen'))?params.get('screen'):'welcome');
  });
})();
