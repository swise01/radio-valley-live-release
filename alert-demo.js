'use strict';
(() => {
 const frame=document.getElementById('wallboard');
 const buttons=[...document.querySelectorAll('[data-alert]')];
 const tools=document.getElementById('preview-video-tools'),load=document.getElementById('awn-load');
 const actions={
  advisory:'Example action: cover frost-sensitive plants.',
  watch:'Example action: monitor official updates and know where you’ll shelter if a warning is issued.',
  warning:'Example action: move inside a sturdy building and stay away from windows.'
 };
 const status=document.getElementById('alert-demo-state');
 let level='normal',oldScene=null,oldFrame=null,syncId=0;
 function updateShippingAction(token,attempt=0){
  if(token!==syncId)return;
  const d=frame.contentDocument;if(!d||!d.getElementById('preview-alert'))return;
  const el=level==='warning'?d.getElementById('installed-alert-copy'):d.getElementById('installed-strip-meta');
  const visible=level==='warning'?!d.getElementById('installed-alert-screen')?.hidden:d.querySelector('body > header')?.dataset.alertTier===level;
  if(!el||!visible){if(attempt<30)setTimeout(()=>updateShippingAction(token,attempt+1),100);return}
  if(el.querySelector('[data-demo-action]'))return;
  const p=d.createElement(level==='warning'?'p':'span');
  p.dataset.demoAction='true';p.textContent=(level==='warning'?'TEST ONLY · ':' · ')+actions[level];
  el.append(p);
 }
 const publicVideo='https://www.youtube-nocookie.com/embed/ejbYGCblQWY?autoplay=1&mute=1&playsinline=1';
 function stopVideo(d){
  if(!d)return;
  const sh=d.querySelector('#installed-warning-video.demo-awn');
  if(sh){sh.hidden=true;sh.classList.remove('demo-awn');d.getElementById('installed-warning-player')?.replaceChildren()}
  const wy=d.getElementById('nwsVideoFrame');
  if(wy?.hasAttribute('src'))wy.removeAttribute('src');
  const dock=d.getElementById('nwsVideoDock');
  if(dock){dock.classList.remove('show');dock.setAttribute('aria-hidden','true')}
  d.querySelector('.nws-alert-scene')?.classList.add('warning-copy-wide');
 }
 function wireNative(){
  const d=frame.contentDocument,w=frame.contentWindow;
  if(!d?.body)return;
  if(d!==oldFrame){oldFrame=d;oldScene=null}
  d.documentElement.dataset.demoAlert=level;
  const nativeSelect=d.getElementById('preview-alert');
  if(nativeSelect){if(nativeSelect.value!==level){nativeSelect.value=level;nativeSelect.dispatchEvent(new w.Event('change',{bubbles:true}))}if(level!=='normal')updateShippingAction(syncId);return}
  const board=w.RVL_TEST;
  if(!board?.state)return;
  const pin=d.getElementById('nwsAlertPin');if(pin){pin.classList.toggle('show',level==='watch'||level==='advisory');pin.classList.toggle('watch',level==='watch');pin.classList.toggle('demo-nws',level!=='normal');pin.setAttribute('aria-hidden',String(!['watch','advisory'].includes(level)));const tag=d.getElementById('nwsPinTag'),copy=d.getElementById('nwsPinText');if(tag)tag.textContent='TEST ONLY';if(copy)copy.textContent=actions[level]||''}
  const mast=d.querySelector('.topbar'),mastAlert=d.getElementById('stormMasthead'),warning=d.querySelector('.nws-alert-scene');
  const active=level!=='normal',full=level==='warning',watch=level==='watch',advisory=level==='advisory';
  const title=full?'Severe Thunderstorm Warning':advisory?'Frost Advisory':'Severe Thunderstorm Watch';
  const write=(id,value)=>{const el=d.getElementById(id);if(el)el.textContent=value};
  for(const [name,on] of [['has-storm-masthead',active],['has-nws-warning',full],['rvl-test-presentation',active]])d.body.classList.toggle(name,on);
  for(const [name,on] of [['storm-live',active],['storm-watch',watch],['storm-advisory',advisory],['storm-warning',full],['storm-demo',active],['hazard-thunderstorm',active]])mast.classList.toggle(name,on);
  mastAlert.setAttribute('aria-hidden',String(!active));
  write('stormMastheadTag',full?'TEST ONLY · NO ACTIVE WARNING':advisory?'TEST ONLY · SIMULATED ADVISORY':'TEST ONLY · SIMULATED WATCH');
  write('stormMastheadTitle',active?title:'');
  if(full){
    if(oldScene===null)oldScene=board.state.index===10?0:board.state.index;
    board.state.alertHold=true;
    warning.classList.add('warning-copy-wide');
    write('nwsSceneSource','TEST ONLY · NO ACTIVE WARNING');write('nwsSceneHeadline',title);
    write('nwsSceneArea','Affected area: fictional sample region');write('nwsSceneExpiry','PRIVATE DEMO · NO ACTION REQUIRED');
    write('nwsInstructionLabel','TEST ONLY · EXAMPLE ACTION');write('nwsSceneInstruction',actions.warning+' This is a demo; no action is required.');
    if(!warning.classList.contains('active'))board.setScene(10);
  }else if(oldScene!==null){board.state.alertHold=false;board.setScene(oldScene);oldScene=null}
 }
 function apply(next){
  if(next!=='warning')stopVideo(frame.contentDocument);
  level=next;syncId++;
  if(status)status.textContent=level==='normal'?'Rehearsal off':('Test: '+level+' active');
  for(const b of buttons)b.setAttribute('aria-pressed',String(b.dataset.alert===level));
  tools.hidden=level!=='warning';load.disabled=false;
  wireNative();
 }
 for(const b of buttons)b.addEventListener('click',()=>apply(b.dataset.alert));
 frame.addEventListener('load',()=>apply(level));
 load.addEventListener('click',()=>{
  if(level!=='warning')return;
  const d=frame.contentDocument;if(!d)return;
  const holder=d.getElementById('installed-warning-player');
  if(holder){
   const panel=d.getElementById('installed-warning-video');
   panel.classList.add('demo-awn');panel.hidden=false;
   const mute=d.getElementById('installed-warning-mute');if(mute)mute.hidden=true;
   const status=d.getElementById('installed-warning-status');if(status)status.textContent='Independent Alabama Weather Network video · starts muted';
   const player=d.createElement('iframe');player.src=publicVideo;player.title='Alabama Weather Network';player.allow='autoplay; encrypted-media; fullscreen; picture-in-picture';player.referrerPolicy='strict-origin-when-cross-origin';
   holder.replaceChildren(player);
  }else{
   const player=d.getElementById('nwsVideoFrame'),dock=d.getElementById('nwsVideoDock');
   if(!player||!dock)return;
   d.querySelector('.nws-alert-scene')?.classList.remove('warning-copy-wide');
   const label=d.getElementById('nwsVideoLabel');if(label)label.textContent='ALABAMA WEATHER NETWORK · MUTED';
   dock.classList.add('show');dock.setAttribute('aria-hidden','false');player.src=publicVideo;
  }
  load.disabled=true;
 });
 apply('normal');
})();
