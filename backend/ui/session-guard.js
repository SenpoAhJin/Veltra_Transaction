/* All data access remains server-authorized; hide stale DOM on logout/back. */
window.VeltraSession=(()=>{
  const initial=localStorage.getItem('veltra_token');
  function hide(){document.documentElement.classList.add('session-locked');}
  function leave(){hide();location.replace('/access?screen=signin&next='+encodeURIComponent(location.pathname+location.search));}
  window.addEventListener('storage',e=>{if(e.key==='veltra_token'&&e.newValue!==initial){hide();location.reload();}});
  window.addEventListener('pagehide',hide);
  window.addEventListener('pageshow',e=>{if(e.persisted){hide();location.reload();}});
  return {leave,ready:()=>document.documentElement.classList.remove('session-locked')};
})();
