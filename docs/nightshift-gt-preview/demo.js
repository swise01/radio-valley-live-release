"use strict";
const frame=document.querySelector("iframe"),origin=location.origin,buttons=["touring","race","engineering"].map(x=>document.getElementById(x));
let mode="touring",paused=false,i=0,ready=false,sequence=0;
const send=x=>frame.contentWindow.postMessage(x,origin);
function choose(m){mode=m;i=0;buttons.forEach(b=>b.setAttribute("aria-pressed",String(b.id===m)));send({type:"rvl-racing-mode",view:m==="engineering"?"engineering":"auto",reduced:matchMedia("(prefers-reduced-motion: reduce)").matches});}
buttons.forEach(b=>b.addEventListener("click",()=>choose(b.id)));
document.getElementById("pause").addEventListener("click",e=>{paused=!paused;e.target.setAttribute("aria-pressed",String(paused));e.target.textContent=paused?"Resume simulation":"Pause simulation";if(paused)send({type:"rvl-racing-hold",hold:true,remaining_ms:8000});});
window.addEventListener("message",e=>{if(e.source===frame.contentWindow&&e.origin===origin&&e.data?.type==="rvl-racing-ready"){ready=true;choose(mode);}});
setInterval(()=>{if(paused)return;const arr=window.RVL_DEMO_FRAMES[mode==="touring"?"touring":"race"],x={...arr[i++%arr.length],timestamp_ms:sequence++*100};send({type:"rvl-racing-frame",snapshot:{latest:x}});},100);
