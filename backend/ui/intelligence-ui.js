/* Read-only presentation: every source value is rendered as text. */
window.IntelligenceUI = (() => {
  const el = (tag, text, cls) => {const n=document.createElement(tag); if(text !== undefined)n.textContent=String(text);if(cls)n.className=cls;return n;};
  const list = value => Array.isArray(value) ? value : [];
  const title = value => String(value).replaceAll('_',' ').replace(/\b\w/g, c=>c.toUpperCase());
  const section = heading => {const n=el('section',undefined,'intelligence-section');n.append(el('h3',heading));return n;};
  const amount = (value,currency) => {
    if(!Number.isSafeInteger(value) || !/^[A-Z]{3}$/.test(currency || ''))return null;
    const v=BigInt(value),abs=v<0n?-v:v;
    return `${currency} ${v<0n?'-':''}${(abs/100n).toLocaleString('en-US')}.${String(abs%100n).padStart(2,'0')}`;
  };
  function destination(value) {
    if(typeof value !== 'string' || !/^\/(payments|billing|reconcile|risk|identity|connect|automate|developers|customers|subscriptions|disputes)(\?|$)/.test(value))return null;
    const url=new URL(value,location.origin);
    if(url.origin!==location.origin || url.hash)return null;
    const allowed=new Set(['record','type']);
    if([...url.searchParams].some(([k,v])=>!allowed.has(k)||!v||!/^[\w:-]+$/.test(v)))return null;
    return url.pathname+url.search;
  }
  function IntelligenceMetric(label,value) {const n=el('div',undefined,'intelligence-metric');n.append(el('span',label),el('strong',value));return n;}
  function IntelligenceSummary(result) {const n=section('Main Answer');n.append(el('span','FACT','intelligence-label'),el('p',result.answer,'intelligence-main'));return n;}
  function IntelligenceUncertainty(values) {const n=el('div',undefined,'intelligence-uncertainty');for(const value of list(values))n.append(el('p','UNKNOWN · '+value));return n;}
  function IntelligenceExplanation(result) {
    const n=section('What This Means');
    n.append(el('p',result.summary?.count===0 ? 'No Matching Records In This Period. An Absence Of Records Does Not Establish An External Failure.' : result.summary ? 'Totals Include All Matching Records In The Selected Period. Supporting Records May Be Limited.' : 'This Is A Recorded State. Review The Evidence And Applicable Rules Before Making A Decision.'));
    n.append(IntelligenceUncertainty(result.unknowns));return n;
  }
  function IntelligenceRecommendation(result) {
    const n=section('Recommended Next Step');n.append(el('span','RECOMMENDATION','intelligence-label'));
    for(const text of list(result.recommendations))n.append(el('p',text));
    const fact=list(result.facts)[0],url=destination(fact?.url);
    if(url){const a=el('a','View '+title(fact.type || 'Record'),'intelligence-action');a.href=url;n.append(a);}
    else if(result.summary){const a=el('a','View Payments','intelligence-action');a.href='/payments';n.append(a);}
    n.append(el('small','Recommendations Require Human Review And Existing Permissions.'));return n;
  }
  const fields={reference:'Source Reference',source_table:'Source Table',observed_at:'Observed At',status:'Status',amount_minor:'Amount In Minor Units',expected_amount_minor:'Expected Amount In Minor Units',seller_amount_minor:'Seller Amount In Minor Units',platform_fee_minor:'Platform Fee In Minor Units',currency:'Currency',attempt_count:'Attempt Count',retry_at:'Recorded Retry Time',requirements:'Requirements',charge_capability:'Charge Capability',score:'Policy Points',reasons:'Recorded Reasons',policy_version:'Policy Version',review:'Human Review',attempts:'Attempts',attempt:'Attempt',response_code:'Response Code',source:'Source',relation:'Relationship',target:'Target',basis:'Basis'};
  function readable(value){if(Array.isArray(value))return value.map(readable).join(' · ');if(value && typeof value==='object')return Object.entries(value).filter(([k])=>['id','status','name','required'].includes(k)).map(([k,v])=>title(k)+': '+readable(v)).join(' · ');return value===null?'Unknown':String(value);}
  function evidenceRow(record){const dl=el('dl');for(const [key,label] of Object.entries(fields))if(record[key]!==undefined)dl.append(el('dt',label),el('dd',readable(record[key])));return dl;}
  function IntelligenceEvidence(result) {
    const n=section('Supporting Evidence'),details=el('details');details.append(el('summary','Evidence & Calculation Details'));
    for(const fact of list(result.facts))details.append(evidenceRow(fact));
    for(const rule of list(result.rule_results))details.append(el('p','RULE RESULT · '+rule));
    for(const edge of list(result.relationships))details.append(evidenceRow(edge));
    if(!list(result.facts).length)details.append(el('p','No Supporting Records Returned.'));
    details.append(IntelligenceUncertainty(result.unknowns));n.append(details);return n;
  }
  function IntelligenceSourceMetadata(result) {
    const n=section('Source And Calculation Information'),details=el('details');details.append(el('summary','Source Information'));
    const dl=el('dl');for(const [key,label] of Object.entries({source:'Source',period:'Period',computed_at:'Computed At',timezone:'Timezone',policy_version:'Policy Version',provider:'Provider',external_data_shared:'External Data Shared',read_only:'Read Only',livemode:'Live Mode'}))if(result[key]!==undefined)dl.append(el('dt',label),el('dd',readable(result[key])));
    details.append(dl);n.append(el('small',result.provider==='local_deterministic'?'Local Deterministic Provider':'Provider Information In Details'),details);return n;
  }
  function IntelligenceLoadingState(){const n=el('p','Reading Authorized Evidence…','intelligence-loading');n.setAttribute('role','status');return n;}
  function IntelligenceErrorState(message){const n=section('Answer Unavailable');n.setAttribute('role','alert');n.append(el('p',message),el('p','Ask About Payment Totals, Failures Or Refunds For Today, Yesterday Or All Time. Select A Record For Other Workflows. Your Question Is Available To Edit And Retry.'));return n;}
  function IntelligenceAnswerCard(result) {
    if(!result || typeof result.answer!=='string' || !['facts','unknowns','recommendations','rule_results','relationships'].every(k=>Array.isArray(result[k])) || result.facts.some(f=>!f||typeof f!=='object'))throw Error('The Answer Could Not Be Displayed Safely. Please Retry.');
    const n=el('article',undefined,'intelligence-answer-card');n.append(IntelligenceSummary(result));
    const metrics=section('Important Financial Figures'),grid=el('div',undefined,'intelligence-metrics');
    const add=(label,value)=>{if(value!==undefined && value!==null)grid.append(IntelligenceMetric(label,value));};
    if(result.summary){add('Recorded Count',Number.isSafeInteger(result.summary.count)?result.summary.count:null);add('Recorded Amount',amount(result.summary.amount_minor,result.summary.currency));add('Period',result.period);}
    else {const f=result.facts[0]||{};add('Recorded Status',f.status === undefined ? undefined : title(f.status));for(const [key,label] of Object.entries({amount_minor:f.expected_amount_minor!==undefined?'Imported Amount':'Payment Amount',expected_amount_minor:'Expected Amount',seller_amount_minor:'Seller Allocation',platform_fee_minor:'Platform Allocation'}))if(f[key]!==undefined)add(label,amount(f[key],f.currency));
      if(Number.isSafeInteger(f.expected_amount_minor)&&Number.isSafeInteger(f.amount_minor))add('Difference',amount(f.amount_minor-f.expected_amount_minor,f.currency));
      if([f.seller_amount_minor,f.platform_fee_minor,f.amount_minor].every(Number.isSafeInteger))add('Records Balance',BigInt(f.seller_amount_minor)+BigInt(f.platform_fee_minor)===BigInt(f.amount_minor)?'Yes':'No');
      if(f.review)add('Human Review',readable(f.review));
      if(f.requirements)add('Outstanding Requirements',readable(f.requirements));
      if(f.charge_capability!==undefined)add('Charge Capability',readable(f.charge_capability));
      for(const [key,label] of Object.entries({retry_at:'Recorded Retry Time',attempts:'Execution Attempts',score:'Policy Points'}))add(label,f[key]);
    }
    if(grid.childNodes.length){metrics.append(grid);n.append(metrics);}n.append(IntelligenceExplanation(result),IntelligenceRecommendation(result),IntelligenceEvidence(result),IntelligenceSourceMetadata(result));return n;
  }
  return {IntelligenceAnswerCard,IntelligenceSummary,IntelligenceMetric,IntelligenceExplanation,IntelligenceRecommendation,IntelligenceEvidence,IntelligenceUncertainty,IntelligenceSourceMetadata,IntelligenceLoadingState,IntelligenceErrorState};
})();
