"use strict";
const frame=document.querySelector("iframe"), status=document.getElementById("status"), origin=location.origin;
let mode="auto", ready=false, last=null, lastFresh=false;
const send=data=>{if(ready)frame.contentWindow.postMessage(data,origin)};
const motion=matchMedia("(prefers-reduced-motion: reduce)");
function select(m){
 mode=m;
 for(const id of ["auto","engineering"])document.getElementById(id).setAttribute("aria-pressed",String(m===id));
 send({type:"rvl-racing-mode",view:mode,reduced:motion.matches});
}
function present(s){
 if(!s?.latest)return;
 const v=s.latest;
 if(v.fresh){
  lastFresh=true;status.textContent="Live · "+(v.packet_hz||0).toFixed(0)+" Hz";
  send({type:"rvl-racing-frame",snapshot:s});
 }else if(lastFresh&&v.hold_remaining_seconds>0){
  status.textContent="Paused · last live";
  send({type:"rvl-racing-hold",hold:true,remaining_ms:v.hold_remaining_seconds*1000});
 }else{
  lastFresh=false;status.textContent=v.mode==="waiting"?"Waiting for game":v.mode==="inactive"?"Game inactive":"Data stale";
  send({type:"rvl-racing-frame",snapshot:s});
 }
}
window.addEventListener("message",e=>{
 if(e.source===frame.contentWindow&&e.origin===origin&&e.data?.type==="rvl-racing-ready"){
  ready=true;select(mode);if(last)present(last);
 }
});
for(const id of ["auto","engineering"])document.getElementById(id).onclick=()=>select(id);
motion.addEventListener("change",()=>select(mode));
document.getElementById("full").onclick=()=>document.querySelector("main").requestFullscreen().catch(()=>{});
const stream=new EventSource("/events");
stream.onmessage=e=>{try{last=JSON.parse(e.data);present(last)}catch{status.textContent="Invalid telemetry"}};
stream.onerror=()=>{status.textContent="Connection lost";last=null;lastFresh=false;send({type:"rvl-racing-frame",snapshot:{latest:{mode:"stale",fresh:false,available_fields:[]}}})};
