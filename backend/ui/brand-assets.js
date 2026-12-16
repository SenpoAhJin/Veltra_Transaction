"use strict";
// All views share the verified original Canva artwork. No user content is inspected.
window.VeltraLogo=Object.freeze({
  create(surface='light') {
    const image=document.createElement('img');
    image.className='veltra-logo';image.alt='Veltra';image.width=128;image.height=40;
    image.src='/assets/brand/logo-'+(surface==='dark'?'dark':'light')+'.svg';
    image.addEventListener('error',()=>{image.replaceWith(document.createTextNode('Veltra'));},{once:true});
    return image;
  },
  install(root=document) {
    for(const host of root.querySelectorAll('.brand,.mobile-brand,.access-wordmark,.demo-wordmark')) {
      if(host.querySelector('.veltra-logo'))continue;
      const surface=host.classList.contains('mobile-brand')?'light':'dark';
      if(!host.hasAttribute('aria-label'))host.setAttribute('aria-label','Veltra');
      host.replaceChildren(this.create(surface));
    }
  }
});
VeltraLogo.install();
