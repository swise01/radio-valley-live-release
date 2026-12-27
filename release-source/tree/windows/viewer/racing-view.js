'use strict';
window.RVLRacing=(()=>{
 const host=document.getElementById('rvl-racing-overlay'),watch=document.getElementById('rvl-racing-watch');
 if(!host||!watch)return {update(){}};
 let permit=false,stream=null,frame=null,ready=false,view='auto',reduced=false,last=null,lastFresh=0,lastSent=0,holdDeadline=0,timer=null;
 const origin=location.origin;
 function destroyFrame(){host.hidden=true;watch.hidden=true;if(frame)frame.remove();frame=null;ready=false;last=null;lastFresh=0;lastSent=0;holdDeadline=0;}
 function close(){if(stream)stream.close();stream=null;if(timer)clearInterval(timer);timer=null;destroyFrame();}
 function mode(){if(ready&&frame)frame.contentWindow.postMessage({type:'rvl-racing-mode',view,reduced},origin);}
 function send(){
  if(!permit||!frame||!ready||!last)return;
  if(last.latest?.fresh){frame.contentWindow.postMessage({type:'rvl-racing-frame',snapshot:last},origin);host.hidden=false;watch.hidden=!watch.textContent;}
 }
 window.addEventListener('message',e=>{
  if(frame&&e.source===frame.contentWindow&&e.origin===origin&&e.data?.type==='rvl-racing-ready'){ready=true;mode();send();}
 });
 function create(){
  if(frame)return;
  frame=document.createElement('iframe');frame.title='Nightshift GT live racing telemetry';frame.src='/racing-frame.html';
  host.append(frame);
 }
 function receive(e){
  if(!permit)return;
  let data;try{data=JSON.parse(e.data);}catch(_){destroyFrame();return;}
  const latest=data?.latest,now=performance.now();
  if(data?.enabled!==true||!latest){destroyFrame();return;}
  if(latest.fresh===true&&latest.schema_version===2&&Number.isFinite(latest.sample_age_seconds)&&latest.sample_age_seconds>=0&&latest.sample_age_seconds<=2){
    last=data;lastFresh=now;holdDeadline=0;create();
    if(now-lastSent>=(reduced?50:12)){lastSent=now;send();}
  }else if(ready&&frame&&lastFresh&&Number.isFinite(latest.hold_remaining_seconds)&&latest.hold_remaining_seconds>0){
    const deadline=now+Math.min(8,latest.hold_remaining_seconds)*1000;
    holdDeadline=holdDeadline?Math.min(holdDeadline,deadline):deadline;
    frame.contentWindow.postMessage({type:'rvl-racing-hold',hold:true,remaining_ms:Math.max(0,holdDeadline-now)},origin);
  }else destroyFrame();
 }
 function update(options){
  if(!options?.permitted||document.hidden){permit=false;close();return;}
  const next=options.view==='engineering'?'engineering':'auto',nextReduced=options.reduced===true;
  if(next!==view||nextReduced!==reduced){view=next;reduced=nextReduced;mode();}
  permit=true;
  watch.textContent=typeof options.watch==='string'?options.watch:'';
  watch.dataset.noticeTier=options.noticeTier==='advisory'?'advisory':'watch';
  watch.hidden=!watch.textContent;
  if(!stream){
    stream=new EventSource('/household/api/racing');
    timer=setInterval(checkFresh,150);
    stream.onmessage=receive;stream.onerror=()=>{close();};
  }
 }
 function checkFresh(){
  if(!permit||!frame)return;
  const now=performance.now();
  if(holdDeadline?now>=holdDeadline:now-lastFresh>2500)destroyFrame();
 }
 document.addEventListener('visibilitychange',()=>{if(document.hidden){permit=false;close();}});
 return {update};
})();
