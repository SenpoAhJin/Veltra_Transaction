#!/usr/bin/env python3
"""Safe, repeatable Veltra intelligent workspace UI upgrade.

Changes only the existing HTML/CSS/JS workspace assets. No financial backend edits.
"""
from __future__ import annotations
import argparse
import difflib
from pathlib import Path
import shutil
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
ASSETS = ['workspace.html', 'workspace.css', 'workspace.js']
MARKERS = {'workspace.html': 'data-veltra-intelligence="v1"', 'workspace.css': '/* VELTRA_INTELLIGENCE_V1 */', 'workspace.js': '/* VELTRA_INTELLIGENCE_V1 */'}

HERO = '''<div id="overview"><section class="workspace-hero panel" data-veltra-intelligence="v1" aria-labelledby="workspace-welcome"><div class="hero-top"><div><p class="hero-eyebrow">VELTRA WORKSPACE</p><h2 id="workspace-welcome">What would you like to do today?</h2><p>Find a record, ask a financial question, or open a task. All information comes from your authorized sandbox.</p></div><span class="hero-mode">SANDBOX ONLY</span></div><form id="workspace-search-form" role="search"><label for="workspace-search">Search your workspace</label><div class="hero-search-row"><input id="workspace-search" type="search" maxlength="160" placeholder="Payment reference, customer, or task…" autocomplete="off"><button type="submit">Find</button></div></form><div id="workspace-search-results" class="workspace-search-results" aria-live="polite" hidden></div><div class="workspace-shortcuts" aria-label="Common tasks"><a href="/payments">Payments</a><a href="/billing">Billing</a><a href="/reconcile">Reconciliation</a><a href="/risk">Risk reviews</a></div><div id="assistant-slot"></div></section><div class="metrics">'''

CSS = r'''
/* VELTRA_INTELLIGENCE_V1 */
.workspace-hero{padding:26px;background:linear-gradient(135deg,#112542,#182c4d);color:#fff;margin-bottom:22px}
.workspace-hero h2{font-size:clamp(19px,2.6vw,28px);color:#fff;line-height:1.25;margin:0 0 6px}
.workspace-hero p{color:#cbd7e7;margin:0 0 14px}.workspace-hero .hero-eyebrow{font-size:10px;letter-spacing:.1em;color:#b9ccf0;font-weight:700;margin-bottom:9px}
.hero-top{display:flex;justify-content:space-between;align-items:flex-start;gap:14px}.hero-mode{display:inline-block;white-space:nowrap;background:#29476c;border-radius:18px;color:#e2eafa;padding:8px 12px;font-size:10px;font-weight:700}
.workspace-hero #workspace-search-form label{color:#eaf1fc;font-size:12px;font-weight:600}
.hero-search-row{display:flex;gap:8px;margin-top:8px}.hero-search-row input{background:white;color:#17243b;border:1px solid #c8d8f0;min-width:0}.hero-search-row button{min-width:92px}
.workspace-shortcuts{display:flex;flex-wrap:wrap;gap:9px;margin:15px 0 0}.workspace-shortcuts a{display:inline-flex;align-items:center;padding:10px 13px;background:#2c4164;color:white;border-radius:9px;font-size:12px;font-weight:600;min-height:44px}.workspace-shortcuts a:hover{background:#3b5684}
.workspace-hero .assistant{margin:17px 0 0;background:#fff;color:#18243a;padding:19px;border-radius:12px}.workspace-hero .assistant h2{font-size:17px;color:#18243a}.workspace-hero .assistant p{color:#65748c}.workspace-hero .assistant form{display:flex;gap:10px;align-items:end}.workspace-hero .assistant label{flex:1;color:#596a83}
.workspace-search-results{background:#fff;color:#18243a;border-radius:10px;padding:12px;margin-top:11px}.workspace-search-results h3{margin:0 0 8px;font-size:13px}.workspace-search-results a,.workspace-search-results button{display:block;width:100%;background:#f4f7fb;border-radius:7px;padding:12px;text-align:left;color:#204b9c;font-weight:600;margin-top:5px;min-height:44px}.workspace-search-results p{color:#596a83;margin:4px}
#overview .metrics .metric:nth-child(3){display:none}#overview .metrics{grid-template-columns:repeat(3,minmax(0,1fr))}
.workspace-details{background:white;border-radius:13px;margin:0 0 18px;padding:0;overflow:hidden}.workspace-details summary{cursor:pointer;font-weight:700;font-size:14px;padding:17px 20px;min-height:51px;list-style-position:inside}.workspace-details summary:hover{background:#f6f8fc}.workspace-details>section,.workspace-details>.panel{margin:0;box-shadow:none}.workspace-details .overview-grid{display:block}
#overview .overview-grid{grid-template-columns:1fr}#overview .overview-grid>.panel:last-child{max-width:none}
.nav-group{margin:7px 0}.nav-group summary{padding:12px 13px;color:#aabbd4;cursor:pointer;font-size:11px;text-transform:uppercase;letter-spacing:.05em;font-weight:700;min-height:42px;list-style-position:inside}.nav-group[open] summary{color:#fff}.nav-group a{margin-left:8px}
.nav-group summary:focus-visible{outline:3px solid #e4b56a;outline-offset:1px}
@media(max-width:760px){.workspace-hero{padding:18px}.hero-top{display:block}.hero-mode{margin:0 0 15px}.hero-search-row{flex-direction:column}.hero-search-row button{width:100%}.workspace-hero .assistant form{display:grid}.workspace-shortcuts a{flex:1 1 calc(50% - 10px);justify-content:center}#overview .metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.workspace-hero .assistant{padding:14px}}
@media(max-width:360px){#overview .metrics{grid-template-columns:1fr}}
'''

JS = r'''
/* VELTRA_INTELLIGENCE_V1 */
(function initIntelligentWorkspace(){
  // Maintain the existing authenticated financial assistant and its safe backend route.
  const onOverview = !isPayments;
  if(!onOverview)return;
  const hero = document.getElementById('assistant-slot');
  const assistant = document.querySelector('.assistant');
  if(hero && assistant){hero.appendChild(assistant);assistant.setAttribute('aria-label','Ask Veltra financial assistant');}
  // Preserve all existing data-driven rendering and IDs; detailed tables and
  // historical charts become available on demand instead of dominating Home.
  const chartBlock = document.querySelector('#overview .overview-grid > section:first-child');
  if(chartBlock){const disclosure=document.createElement('details');disclosure.className='workspace-details';const label=document.createElement('summary');label.textContent='View payment activity chart';disclosure.append(label,chartBlock);document.querySelector('#overview .overview-grid').before(disclosure);}
  const table = document.getElementById('payments')?.closest('section.panel');
  if(table){const disclosure=document.createElement('details');disclosure.className='workspace-details';const label=document.createElement('summary');label.textContent='View recent transactions';disclosure.append(label,table);document.querySelector('#overview').after(disclosure);}
  // Native details provide accessible, reversible grouping of existing navigation links.
  const nav = document.querySelector('#sidebar nav');
  if(nav && !nav.querySelector('.nav-group')){
    const groups=[['Home',['/']],['Money',['/payments','/customers','/billing','/connect','/reconcile']],['Intelligence & reviews',['/risk','/insights','/disputes','/identity','/automate']],['Workspace',['/developers','/privacy','/security']],['Platform administration',['/administration']]];
    for(const [title,paths] of groups){const details=document.createElement('details');details.className='nav-group';const summary=document.createElement('summary');summary.textContent=title;details.append(summary);for(const path of paths){const link=nav.querySelector('a[href="'+path+'"]');if(link)details.append(link);}if(details.querySelector('a')){details.open=title==='Home'||title==='Money';nav.append(details);}}
    nav.querySelectorAll('.nav-label').forEach(label=>{if(label.textContent!=='FINANCIAL WORKSPACE')label.hidden=true;});
  }
  const form=document.getElementById('workspace-search-form');
  const input=document.getElementById('workspace-search');
  const root=document.getElementById('workspace-search-results');
  if(!form||!input||!root)return;
  function action(text,cb){const n=document.createElement('button');n.type='button';n.textContent=text;n.addEventListener('click',cb);root.append(n);}
  function link(text,url){const n=document.createElement('a');n.textContent=text;n.href=url;root.append(n);}
  form.addEventListener('submit',e=>{
    e.preventDefault();root.replaceChildren();root.hidden=false;
    if(document.getElementById('app').hidden){root.textContent='Sign in to search your authorized sandbox records.';return;}
    const q=input.value.trim().toLowerCase();if(!q){root.textContent='Enter a payment reference, customer name, or task.';return;}
    const title=document.createElement('h3');title.textContent='Results in your workspace';root.append(title);
    let found=0;
    // Search only records already loaded under current merchant authorization.
    for(const p of payments.filter(v=>[v.id,v.description,customerName(v.customer_id)].join(' ').toLowerCase().includes(q)).slice(0,5)){
      action('Payment '+p.id.slice(0,12)+' · '+p.status,()=>showDetail(p.id));found++;
    }
    for(const c of customers.filter(v=>[v.id,v.name,v.email].join(' ').toLowerCase().includes(q)).slice(0,5)){
      link('Customer '+c.name+' · view customers','/customers');found++;
    }
    const areas=[['invoices','/billing'],['invoice','/billing'],['subscription','/billing'],['refund','/payments'],['payment','/payments'],['risk','/risk'],['dispute','/disputes'],['settlement','/reconcile'],['reconciliation','/reconcile'],['verify','/identity'],['verification','/identity'],['webhook','/developers'],['api','/developers'],['connect','/connect'],['automation','/automate'],['privacy','/privacy']];
    const used=new Set();for(const [name,url] of areas){if((name.includes(q)||q.includes(name))&&!used.has(url)){link('Open '+name+' workspace',url);used.add(url);found++;}}
    if(!found){const p=document.createElement('p');p.textContent='No matches in the currently loaded records. Try a specific payment ID or open a module to search its complete records.';root.append(p);}
  });
})();
'''

def transform_html(s: str) -> str:
    needle='<div id="overview"><div class="metrics">'
    if s.count(needle)!=1: raise ValueError('Expected existing overview container not found exactly once')
    return s.replace(needle,HERO,1)

def transform_css(s: str) -> str: return s.rstrip()+'\n'+CSS+'\n'
def transform_js(s: str) -> str: return s.rstrip()+'\n'+JS+'\n'
TRANSFORM={'workspace.html':transform_html,'workspace.css':transform_css,'workspace.js':transform_js}

def apply(project: Path, dry_run: bool=False) -> list[str]:
    directory=project/'backend'/'ui'
    if not (project/'backend'/'app.py').is_file():raise ValueError('Not a Veltra source root (backend/app.py missing)')
    source={p:(directory/p).read_text(encoding='utf-8') for p in ASSETS}
    changed={}
    for p,s in source.items():
        if MARKERS[p] in s:continue
        if p=='workspace.js' and "const isPayments = location.pathname === '/payments';" not in s:raise ValueError('Unsupported workspace.js architecture; merge manually')
        if p=='workspace.html' and 'id="ask-form"' not in s:raise ValueError('Assistant form missing; merge manually')
        if p=='workspace.css' and '#sidebar' not in s:raise ValueError('Sidebar stylesheet missing; merge manually')
        changed[p]=TRANSFORM[p](s)
    if not changed:return []
    if dry_run:return list(changed)
    backups=project/'.artifacts'/('intelligent-workspace-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    backups.mkdir(parents=True,exist_ok=False)
    for p in changed:shutil.copy2(directory/p,backups/p)
    try:
        for p,s in changed.items(): (directory/p).write_text(s,encoding='utf-8')
    except Exception:
        for p in changed:shutil.copy2(backups/p,directory/p)
        raise
    return list(changed)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--project',type=Path,default=Path.cwd())
    a.add_argument('--dry-run',action='store_true')
    args=a.parse_args()
    try: changed=apply(args.project.resolve(),args.dry_run)
    except (ValueError,OSError) as exc:print('Not applied:',exc,file=sys.stderr);return 2
    print(('Would update: ' if args.dry_run else 'Updated: ')+(', '.join(changed) if changed else 'none (already installed)'))
    return 0
if __name__=='__main__':raise SystemExit(main())
