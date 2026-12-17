'use strict';
(() => {
  const nav=document.querySelector('#sidebar nav');if(!nav)return;
  // Wrapped mobile headers can be taller than the desktop header.
  const header=document.querySelector('header');
  new ResizeObserver(() => document.documentElement.style.setProperty('--veltra-header-height', header.getBoundingClientRect().height+'px')).observe(header);
  nav.querySelectorAll('[aria-current]').forEach(n=>n.removeAttribute('aria-current'));
  const ask=document.createElement('a');ask.href='/ask';ask.textContent='Ask Veltra';nav.append(ask);
  const methods=document.createElement('a');methods.href='/payment-methods';methods.textContent='Payment Methods';nav.append(methods);
  const groups=[['Home',['/','/ask']],['Money',['/payments','/payment-links','/customers','/billing','/connect','/reconcile']],['Intelligence & Reviews',['/risk','/insights','/disputes','/identity','/automate']],['Workspace',['/developers','/privacy','/security']],['Administration',['/administration']]];
  for(const [title,paths] of groups){
    const details=document.createElement('details'),summary=document.createElement('summary');details.className='nav-group';summary.textContent=title;details.append(summary);
    for(const path of paths){const link=nav.querySelector(`a[href="${path}"]`);if(link){details.append(link);if(path===location.pathname){link.setAttribute('aria-current','page');details.open=true;}}}
    if(title==='Home'||title==='Money')details.open=true;
    nav.append(details);
  }
  nav.querySelectorAll('.nav-label').forEach(n=>n.hidden=true);
  // Visibility is a convenience; every platform endpoint still checks its role.
  const token=localStorage.getItem('veltra_token');
  const admin=nav.querySelector('a[href="/administration"]');
  if(admin)admin.closest('details').hidden=true;
  if(token)fetch('/v1/me',{headers:{Authorization:'Bearer '+token}}).then(r=>r.ok?r.json():null).then(me=>{
    if(admin&&me)admin.closest('details').hidden=me.role!=='platform_admin';
  }).catch(()=>{});
  const toggle=document.createElement('button');toggle.type='button';toggle.textContent='Collapse Navigation';toggle.className='nav-button desktop-nav-toggle';toggle.setAttribute('aria-expanded','true');toggle.setAttribute('aria-controls','sidebar');
  toggle.onclick=()=>{const collapsed=document.body.classList.toggle('nav-collapsed');document.getElementById('sidebar').inert=collapsed;toggle.textContent=collapsed?'Expand Navigation':'Collapse Navigation';toggle.setAttribute('aria-expanded',String(!collapsed));};
  matchMedia('(min-width:768px)').addEventListener('change',e=>{if(!e.matches&&document.body.classList.contains('nav-collapsed'))toggle.click();});
  document.querySelector('header').append(toggle);
  if(location.pathname!=='/'&&location.pathname!=='/payments'&&location.pathname!=='/ask'){
    const link=document.createElement('a');link.textContent=VeltraBrand.text("Ask Veltra about a record");link.href='/ask';document.querySelector('main').prepend(link);
    // Detail dialogs expose record identifiers as text; offer explicit context
    // selection without interpreting arbitrary descriptions as instructions.
    const kinds={billing:'invoice',reconcile:'exception',risk:'risk',identity:'verification',connect:'account',automate:'automation',developers:'webhook',customers:'customer',disputes:'dispute'};
    const kind=kinds[location.pathname.slice(1)];
    if(kind){const form=document.createElement('form');form.className='context-assistance';const label=document.createElement('label');label.textContent='Technical Record ID';const input=document.createElement('input');input.placeholder='Record ID';input.required=true;input.maxLength=128;label.append(input);const button=document.createElement('button');button.textContent='Explain Record';form.append(label,button);form.onsubmit=e=>{e.preventDefault();location.href='/ask?type='+kind+'&record='+encodeURIComponent(input.value.trim());};const advanced=document.createElement('details'),summary=document.createElement('summary');summary.textContent=VeltraBrand.text('Explain a record in this workspace');advanced.append(summary,form);document.querySelector('main').prepend(advanced);}
    const params=new URLSearchParams(location.search);
    if(params.has('record')&&params.has('type')&&token){
      const panel=document.createElement('section');panel.className='panel';panel.setAttribute('aria-label',VeltraBrand.text("Selected record"));panel.textContent=VeltraBrand.text("Loading selected record...");document.querySelector('main').prepend(panel);
      fetch('/v1/intelligence/ask',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({question:'Explain this record',context:{type:params.get('type'),id:params.get('record')}})})
        .then(async r=>{const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:VeltraBrand.text("Selected record unavailable"));return data;})
        .then(data=>{panel.replaceChildren();const h=document.createElement('h2');h.textContent=VeltraBrand.text("Selected record: ")+data.facts[0].id;const p=IntelligenceUI.IntelligenceAnswerCard(data);const a=document.createElement('a');a.textContent=VeltraBrand.text("Explain this record in Ask Veltra");a.href='/ask?type='+encodeURIComponent(params.get('type'))+'&record='+encodeURIComponent(params.get('record'));panel.append(h,p,a);})
        .catch(e=>panel.textContent=e.message);
    }
  }
})();
