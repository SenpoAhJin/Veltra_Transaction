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
  const states = new Set(['ANSWER_AVAILABLE','NO_MATCHING_RECORDS','INSUFFICIENT_EVIDENCE','UNSUPPORTED_QUESTION','TEMPORARILY_UNAVAILABLE','EDUCATIONAL']);
  function responsePolicy(result) {
    const supplied=result.presentation;
    return supplied && states.has(supplied.state) && typeof supplied.answer==='string'
      ? supplied : {state:result.summary?.count===0?'NO_MATCHING_RECORDS':'ANSWER_AVAILABLE',answer:result.answer,explanation:null};
  }
  function IntelligenceSummary(result) {const n=el('div',undefined,'intelligence-section');n.append(el('p',responsePolicy(result).answer,'intelligence-main'));return n;}
  function IntelligenceUncertainty(values) {
    const n=el('div',undefined,'intelligence-uncertainty');
    for(const value of [...new Set(list(values).filter(v=>typeof v==='string' && v.trim()))])n.append(el('p',value));
    return n;
  }
  function IntelligenceExplanation(result) {
    const n=el('div',undefined,'intelligence-section'),p=responsePolicy(result);
    if(p.explanation && p.explanation!==p.answer)n.append(el('p',p.explanation));
    return n;
  }
  function IntelligenceRecommendation(result) {
    const n=el('div',undefined,'intelligence-section');
    const fact=list(result.facts).find(f=>destination(f.url)),url=destination(fact?.url);
    if(url){const a=el('a','View '+title(fact.type || 'Record'),'intelligence-action');a.href=url;n.append(a);}
    return n;
  }
  const fields={reference:'Source Reference',source_table:'Source Table',observed_at:'Observed At',status:'Status',amount_minor:'Amount In Minor Units',expected_amount_minor:'Expected Amount In Minor Units',seller_amount_minor:'Seller Amount In Minor Units',platform_fee_minor:'Platform Fee In Minor Units',currency:'Currency',attempt_count:'Attempt Count',retry_at:'Recorded Retry Time',requirements:'Requirements',charge_capability:'Charge Capability',score:'Policy Points',reasons:'Recorded Reasons',policy_version:'Policy Version',review:'Human Review',attempts:'Attempts',attempt:'Attempt',response_code:'Response Code',source:'Source',relation:'Relationship',target:'Target',basis:'Basis'};
  function readable(value){if(Array.isArray(value))return value.map(readable).join(' · ');if(value && typeof value==='object')return Object.entries(value).filter(([k])=>['id','status','name','required'].includes(k)).map(([k,v])=>title(k)+': '+readable(v)).join(' · ');return value===null?'Not recorded':String(value);}
  function evidenceRow(record){const dl=el('dl');for(const [key,label] of Object.entries(fields))if(record[key]!==undefined){const value=key.endsWith('_minor')?amount(record[key],record.currency):['observed_at','retry_at'].includes(key)?VeltraUI.absolute(record[key]):key==='status'?VeltraBrand.status(record[key]):readable(record[key]);dl.append(el('dt',key.endsWith('_minor')?label.replace(' In Minor Units',''):label),el('dd',value??'Not recorded'));};return dl;}
  function IntelligenceSourceMetadata(result) {
    const dl=el('dl');
    for(const [key,label] of Object.entries({source:'Source',scope:'Account Scope',period:'Period',computed_at:'Calculated At',timezone:'Timezone',policy_version:'Policy Version'}))
      if(result[key]!==undefined)dl.append(el('dt',label),el('dd',key==='computed_at'?VeltraUI.absolute(result[key]):readable(result[key])));
    return dl;
  }
  function IntelligenceEvidence(result) {
    const n=el('div',undefined,'intelligence-section'),details=el('details');details.append(el('summary','View Details'));
    for(const fact of list(result.facts))details.append(evidenceRow(fact));
    for(const rule of list(result.rule_results))details.append(el('p',String(rule).replace(/^[A-Z_]+:\s*/,'')));
    for(const edge of list(result.relationships))details.append(evidenceRow(edge));
    if(result.summary){const dl=el('dl');for(const [key,label] of Object.entries({count:'Matching Records',amount_minor:'Total In Minor Units',currency:'Currency',status:'Included Status'}))if(result.summary[key]!==undefined)dl.append(el('dt',label),el('dd',readable(result.summary[key])));details.append(dl);}
    const explanation=responsePolicy(result).explanation;
    const limitations=list(result.unknowns).filter(v=>v!==explanation && v!==responsePolicy(result).answer);
    if(limitations.length)details.append(IntelligenceUncertainty(limitations));
    const metadata=IntelligenceSourceMetadata(result);if(metadata.childNodes.length)details.append(metadata);
    if(details.childNodes.length>1)n.append(details);return n;
  }
  function IntelligenceLoadingState(){const n=el('p','Reading your records...','intelligence-loading');n.setAttribute('role','status');return n;}
  function IntelligenceErrorState(message,status){const n=section('Answer Unavailable');n.dataset.state=status===422?'UNSUPPORTED_QUESTION':'TEMPORARILY_UNAVAILABLE';n.setAttribute('role','alert');n.append(el('p',message));return n;}
  function IntelligenceAnswerCard(result) {
    if(!result || typeof result.answer!=='string' || !['facts','unknowns','recommendations','rule_results','relationships'].every(k=>Array.isArray(result[k])) || result.facts.some(f=>!f||typeof f!=='object'))throw Error('The Answer Could Not Be Displayed Safely. Please Retry.');
    const n=el('article',undefined,'intelligence-answer-card');n.dataset.state=responsePolicy(result).state;n.append(IntelligenceSummary(result));
    const metrics=section('Important Financial Figures'),grid=el('div',undefined,'intelligence-metrics');
    const add=(label,value)=>{if(value!==undefined && value!==null)grid.append(IntelligenceMetric(label,value));};
    if(result.summary){/* Exact totals are already in the answer and remain available in details. */
      if(!result.presentation){add('Recorded Count',Number.isSafeInteger(result.summary.count)?result.summary.count:null);add('Recorded Amount',amount(result.summary.amount_minor,result.summary.currency));}}
    else {const f=result.facts[0]||{};for(const [key,label] of Object.entries({amount_minor:f.expected_amount_minor!==undefined?'Imported Amount':'Payment Amount',expected_amount_minor:'Expected Amount',seller_amount_minor:'Seller Allocation',platform_fee_minor:'Platform Allocation'}))if(f[key]!==undefined)add(label,amount(f[key],f.currency));
      if(Number.isSafeInteger(f.expected_amount_minor)&&Number.isSafeInteger(f.amount_minor))add('Difference',amount(f.amount_minor-f.expected_amount_minor,f.currency));
      if([f.seller_amount_minor,f.platform_fee_minor,f.amount_minor].every(Number.isSafeInteger))add('Records Balance',BigInt(f.seller_amount_minor)+BigInt(f.platform_fee_minor)===BigInt(f.amount_minor)?'Yes':'No');
      if(f.review)add('Human Review',readable(f.review));
      if(list(f.requirements).length)add('Outstanding Requirements',readable(f.requirements));
      if(f.charge_capability!==undefined)add('Charge Capability',readable(f.charge_capability));
      for(const [key,label] of Object.entries({retry_at:'Recorded Retry Time',attempts:'Execution Attempts',score:'Policy Points'}))add(label,key==='retry_at' && f[key]!==undefined?VeltraUI.absolute(f[key]):f[key]);
    }
    if(grid.childNodes.length){metrics.append(grid);n.append(metrics);}for(const part of [IntelligenceExplanation(result),IntelligenceRecommendation(result),IntelligenceEvidence(result)])if(part.childNodes.length)n.append(part);return n;
  }
  return {responsePolicy,IntelligenceAnswerCard,IntelligenceSummary,IntelligenceMetric,IntelligenceExplanation,IntelligenceRecommendation,IntelligenceEvidence,IntelligenceUncertainty,IntelligenceSourceMetadata,IntelligenceLoadingState,IntelligenceErrorState};
})();
