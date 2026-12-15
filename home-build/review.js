const quotes={"now": "Some stations have a helicopter. We have a very good screen.", "weather": "I went into weather reporting for the atmosphere.", "power": "And now for current affairs. Couldn’t resist.", "climate": "An entire page devoted to why we invented indoors.", "systems": "I have a joke about UDP, but you might not get it.", "family": "The calendar is fully booked. It declined to comment.", "water": "The utility desk is going with the flow.", "safety": "A door contact is a surprisingly literal form of journalism.", "ups": "Welcome to the department of just-in-case.", "laundry": "The newsroom is investigating a suspicious disappearance of socks.", "cameras": "The picture desk has six angles and absolutely no breaking news.", "work": "Coming up next: a shift. The suspense is mostly about the alarm clock."};
const params=new URLSearchParams(location.search);
const selector=document.getElementById('reviewScene');
const sceneIds=Object.keys(quotes);
const alertTitles={advisory:'Dense Fog Advisory',heat:'Heat Advisory',watch:'Severe Thunderstorm Watch',tornado_watch:'Tornado Watch',flood_watch:'Flood Watch'};
function show(key,scenario='normal'){
 const headerKey=alertTitles[scenario]?scenario:null,standaloneAlert=['advisory','watch','warning'].includes(key);
 const scene=standaloneAlert&&key!=='warning'?'weather':key;
 if(!sceneIds.includes(scene)&&scene!=='warning')return;
 document.querySelectorAll('.scene').forEach(s=>s.classList.toggle('active',s.classList.contains(scene)||(scene==='warning'&&s.classList.contains('nws-alert-scene'))));
 const tier=headerKey?(headerKey==='advisory'||headerKey==='heat'?'advisory':'watch'):standaloneAlert?key:null;
 const bar=document.querySelector('.topbar');bar.className='topbar'+(tier?' storm-live storm-'+tier:'')+(key==='warning'?' hazard-thunderstorm':'');
 document.body.classList.toggle('has-storm-masthead',Boolean(tier));document.body.classList.toggle('has-nws-warning',key==='warning');
 const alert=document.getElementById('previewAlert');alert.hidden=!tier;
 document.getElementById('previewAlertKicker').textContent=key==='warning'?'TEST ONLY — NO ACTIVE WARNING':'TEST ONLY · FICTIONAL EXAMPLE';
 document.getElementById('previewAlertTitle').textContent=headerKey?alertTitles[headerKey]:key==='advisory'?'Dense Fog Advisory':key==='warning'?'Severe Thunderstorm Warning':'Severe Thunderstorm Watch';
 document.getElementById('previewWarningStrip').hidden=key!=='warning';
 const dock=document.getElementById('reviewWarningVideo');dock.hidden=key!=='warning';dock.classList.toggle('show',key==='warning');
 document.getElementById('valCaptionRail').hidden=Boolean(tier);document.getElementById('valCaptionText').textContent=quotes[scene]||'';
 const bulletin=document.querySelector('.rvl-nws-alerts');if(bulletin)bulletin.textContent=tier?document.getElementById('previewAlertTitle').textContent+' · fictional example':'No active alerts · fictional scenario';
 selector.value=key;document.body.dataset.reviewScene=key;
}
selector.addEventListener('change',()=>show(selector.value));
if(params.get('capture')==='1'||window.parent!==window)document.body.classList.add('review-capture');
if(window.parent!==window)document.body.classList.add('embedded-preview');
show(params.get('scene')||'now');
window.addEventListener('message',event=>{
 if(event.source!==window.parent||event.data?.type!=='rvl-expanded-scene'||!sceneIds.includes(event.data.scene))return;
 document.body.dataset.motion=event.data.motion&&event.data.scenario==='normal'?'on':'off';
 show(event.data.scene,event.data.scenario);
});
