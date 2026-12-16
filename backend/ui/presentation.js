"use strict";
// Presentation only. The workspace currently supports Philippine Time explicitly.
const veltraDate = value => new Date(typeof value==='string' && /^\d{4}-\d{2}-\d{2}T/.test(value) && !/(Z|[+-]\d{2}:\d{2})$/.test(value) ? value+'Z' : value);
window.VeltraUI = Object.freeze({
  timezone: 'Asia/Manila',
  currency(amount, currency='PHP') { return Number.isSafeInteger(amount) ? new Intl.NumberFormat('en-PH',{style:'currency',currency}).format(amount/100) : 'Not available'; },
  date(value) { if (!value) return 'Not recorded'; const d=veltraDate(value); return Number.isNaN(+d)?'Not recorded':new Intl.DateTimeFormat('en-PH',{timeZone:'Asia/Manila',year:'numeric',month:'long',day:'numeric'}).format(d); },
  time(value) { const d=veltraDate(value); return Number.isNaN(+d)?'Not recorded':new Intl.DateTimeFormat('en-PH',{timeZone:'Asia/Manila',hour:'numeric',minute:'2-digit'}).format(d); },
  absolute(value) { return value ? this.date(value)+' at '+this.time(value)+' (Philippine Time)' : 'Never expires'; },
  relative(value, now=Date.now()) { const days=Math.ceil((veltraDate(value)-now)/86400000); return days>0 ? 'Expires in '+days+' day'+(days===1?'':'s') : 'Expired'; },
  status(value) { return ({succeeded:'Payment Successful',paid:'Paid',active:'Active',failed:'Payment Failed',processing:'Processing',requires_action:'Action Required',expired:'Expired',disabled:'Disabled'})[value] || 'Status unavailable'; },
  reference(value) { return typeof value==='string' ? value : 'Not recorded'; },
  expiry(preset, value, now=Date.now()) {
    if(preset==='never') return null;
    if(['1','7','30'].includes(preset)) return new Date(now+Number(preset)*86400000).toISOString();
    if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) throw Error('Choose a valid date and time.');
    const date=new Date(value+':00+08:00');
    if(Number.isNaN(+date) || new Date(+date+8*3600000).toISOString().slice(0,16)!==value || +date<=now) throw Error('Choose a valid future date and time.');
    return date.toISOString();
  }
});
