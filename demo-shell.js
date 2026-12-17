'use strict';
const profiles=Object.freeze({
 standalone:['shipping/index.html?profile=standalone','Without Home Assistant · Fictional demo readings.'],
 connected:['shipping/index.html?profile=ha','With Home Assistant · Fictional device readings.'],
 wise:['wise-hq/index.html','My personal Radio Valley Live build. Recorded readings and fictional private scenes.']
});
const demoFrame=document.getElementById('wallboard');
const buttons=[...document.querySelectorAll('button[data-profile]')];
let active='standalone';
function switchMode(next,write=true){
 if(!Object.hasOwn(profiles,next))next='standalone';
 const [src,description]=profiles[next];
 if(active!==next){active=next;demoFrame.src=src}
 for(const button of buttons)button.setAttribute('aria-pressed',String(button.dataset.profile===next));
 document.getElementById('demo-description').textContent=description;
 if(write){const url=new URL(location.href);url.searchParams.set('mode',next);history.replaceState(null,'',url)}
}
for(const button of buttons)button.addEventListener('click',()=>switchMode(button.dataset.profile));
switchMode(new URLSearchParams(location.search).get('mode')||'standalone',false);
