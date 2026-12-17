(()=>{'use strict';
const $=id=>document.getElementById(id),root=$('winstonScene'),img=$('winstonMapImage');
if(!root)return;
let controls={},blocked=true,epoch=0,request=null,lastFetch=0,lastPayload=null,mapKey='',mapToken=0;
const put=(id,x)=>{$(id).textContent=x==null?'—':String(x)};
const time=x=>Number.isFinite(Date.parse(x))?new Date(x).toLocaleString('en-US',{timeZone:'America/Chicago',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'Unavailable';
const number=(x,u)=>typeof x==='number'&&Number.isFinite(x)?x+u:'—';
const display=()=>root.classList.contains('active')&&document.visibilityState==='visible'&&!document.body.classList.contains('guest-mode')&&controls.enabled?.winston===true&&!blocked&&!window.RVL_REAL_HOLD&&!window.RVL_TV_CUT_IN&&!window.RVL_SHARED_REHEARSAL?.navigationHeld?.()&&!document.querySelector('.signal-loss.show,.bumper.show,.shared-rehearsal:not([hidden])');
// Fit the complete native drawing after a clockwise quarter-turn, ignoring only proven alpha padding.
const mapFrame=img.parentElement;
let mapBounds=null;
function nativeMapBounds(){
 const w=img.naturalWidth,h=img.naturalHeight;
 if(!w||!h)return null;
 const full={x:0,y:0,w,h};
 if(w*h>8000000)return full;
 const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
 try{
  const ctx=canvas.getContext('2d',{willReadFrequently:true});if(!ctx)return full;
  ctx.drawImage(img,0,0);
  const data=ctx.getImageData(0,0,w,h).data;
  let x0=w,y0=h,x1=-1,y1=-1;
  for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(data[(y*w+x)*4+3]){
   if(x<x0)x0=x;if(y<y0)y0=y;if(x>x1)x1=x;if(y>y1)y1=y;
  }
  return x1<0?full:{x:x0,y:y0,w:x1-x0+1,h:y1-y0+1};
 }catch{return full}finally{canvas.width=canvas.height=0}
}
function layoutNativeMap(){
 if(!mapBounds||img.hidden)return;
 const availableW=mapFrame.clientWidth,availableH=mapFrame.clientHeight;
 if(availableW<12||availableH<12)return;
 const {x,y,w,h}=mapBounds;
 const inset=Math.min(14,Math.max(5,Math.min(availableW,availableH)*.025));
 const scale=Math.min((availableW-2*inset)/h,(availableH-2*inset)/w);
 const e=availableW/2+(y+h/2)*scale,f=availableH/2-(x+w/2)*scale;
 img.style.transform='matrix(0,'+scale+','+(-scale)+',0,'+e+','+f+')';
}
if(window.ResizeObserver)new ResizeObserver(layoutNativeMap).observe(mapFrame);
else window.addEventListener('resize',layoutNativeMap);
function clearMap(){mapToken++;img.removeAttribute('src');img.hidden=true;img.removeAttribute('style');mapBounds=null;mapKey=''}
function clearPrivate(){epoch++;if(request)request.abort();request=null;lastPayload=null;lastFetch=0;clearMap();put('winstonRoom','');put('winstonHeadline','Winston unavailable');put('winstonBattery','—');put('winstonProgress','—');put('winstonElapsed','—');put('winstonArea','—');put('winstonDock','Unavailable');put('winstonDockDetail','');put('winstonLastDetail','');put('winstonCareDetail','');$('winstonBatteryFill').style.width='0';$('winstonProgressFill').style.width='0';put('winstonLast','Unavailable');put('winstonCare','Unavailable');put('winstonAttentionTag','WINSTON · STATUS UNAVAILABLE');put('winstonFaultTitle','Status unavailable');put('winstonFaultAction','No fresh confirmed robot state.');put('winstonLastSeen','');put('winstonStatus','UNVERIFIED');$('winstonAttention').hidden=false;$('winstonDockBattery').hidden=true;$('winstonDockSummary').hidden=true;$('winstonActiveBattery').hidden=false;$('winstonSideBattery').hidden=true;put('winstonSideBatteryValue','');delete root.dataset.activeSide;put('winstonDockBatteryValue','');put('winstonDockBatteryNote','');setDockCharge(null,false);put('winstonDockRunTitle','');put('winstonDockRunTime','');put('winstonDockRunDetail','');put('winstonDockRunStats','');delete root.dataset.dockSummary;delete root.dataset.activeLayout;setStatusProgress(null);$('winstonBottomFacts').hidden=false;renderDockCards(null,false,null,false);root.dataset.phase='offline'}
function mapSource(kind,version){
 const key=kind+':'+version;
 if(mapKey===key&&img.getAttribute('src'))return;
 clearMap();mapKey=key;const token=++mapToken;
 img.onload=()=>{if(token===mapToken&&display()){mapBounds=nativeMapBounds();
  Object.assign(img.style,{position:'absolute',top:'0',left:'0',width:img.naturalWidth+'px',height:img.naturalHeight+'px',maxWidth:'none',maxHeight:'none',transformOrigin:'0 0'});
  img.hidden=false;layoutNativeMap();$('winstonMapEmpty').hidden=true}};
 img.onerror=()=>{if(token!==mapToken)return;clearMap();{$('winstonMapEmpty').hidden=false;put('winstonMapNote','Roborock map unavailable')}};
 img.src='../shipping/path.svg';
}
// Replace only the Winston status-card paint; leave the shared wallboard layout alone.
const dockCardStyle=document.createElement('style');
dockCardStyle.id='rvl-winston-go-no-go';
dockCardStyle.textContent=`
#winstonScene #winstonDockCards .winston-mini b{font-size:clamp(18px,2.12vw,37px);font-weight:900;line-height:1.06;letter-spacing:.018em}
#winstonScene #winstonDockCards .winston-mini[data-state=go]{border-color:#68dca3;background:radial-gradient(ellipse at 9% 8%,#1e755152,transparent 68%),#0b302b;box-shadow:inset 0 0 15px #65ffa02a,0 0 9px #63ff9f21}
#winstonScene #winstonDockCards .winston-mini[data-state=go] b{color:#a8ffc8;text-shadow:0 0 11px #54ff8b57}
#winstonScene #winstonDockCards .winston-mini[data-state=need]{border-color:#ff899b;background:radial-gradient(ellipse at 9% 8%,#a124425b,transparent 68%),#431c30;box-shadow:inset 0 0 15px #ff5c8031,0 0 9px #ff4d7831}
#winstonScene #winstonDockCards .winston-mini[data-state=need] b{color:#ffc4cd;text-shadow:0 0 11px #ff698e60}
#winstonScene #winstonDockCards .winston-mini[data-state=reported] b{color:#b9d5e4}
#winstonScene #winstonDockCards .winston-mini[data-state=working] b{color:#b4eaff}
#winstonScene #winstonMaintenanceCards .winston-mini[data-state=soon]{border-color:#b9965f;background:#322a26}
#winstonScene #winstonMaintenanceCards .winston-mini[data-state=soon] b{color:#ffdfa2}
@media(max-height:650px) and (min-width:701px){
#winstonScene #winstonDockCards{gap:4px}
#winstonScene #winstonDockCards .winston-mini{padding:2px 5px}
#winstonScene #winstonDockCards .winston-mini small{font-size:8px;line-height:1}
#winstonScene #winstonDockCards .winston-mini b{font-size:clamp(12px,1.65vw,20px);margin:1px 0}
#winstonScene #winstonDockCards .winston-mini span{font-size:8px;line-height:1}
#winstonScene #winstonDockSummary{padding-top:3px}
}
@media(max-width:700px){#winstonScene #winstonDockCards .winston-mini b{font-size:clamp(15px,5vw,25px)}}
`;
document.head.append(dockCardStyle);
const dockRows=[['CleanWater','cleanWater'],['DirtyWater','dirtyWater'],['Fluid','fluid'],['Drying','drying']];
const maintRows=[['MainBrush','mainBrush'],['SideBrush','sideBrush'],['Filter','filter'],['Sensors','sensors'],['Strainer','strainer']];
function cardValue(id,value,detail,tone){
 const card=$(id);card.querySelector('b').textContent=value;card.querySelector('span').textContent=detail;card.dataset.state=tone;
}
function renderDockCards(dock,show,maint,showMaint){
 $('winstonDockCards').hidden=!show;
 $('winstonMaintenanceCards').hidden=!showMaint;
 for(const [id,key] of dockRows){
  const row=show?dock?.details?.[key]:null;
  const ms=Date.parse(row?.reportedAt),age=Date.now()-ms;
  const valid=['on','off'].includes(row?.state)&&['live','reported'].includes(row?.freshness)&&Number.isFinite(ms)&&age>=-5000&&age<=86400000;
  const live=valid&&row.freshness==='live'&&age<=300000,on=row?.state==='on';
  const acts={cleanWater:'CHECK TANK',dirtyWater:'CHECK TANK',fluid:'CHECK SOLUTION'};
  const subject={cleanWater:'Clean-water tank needs attention',dirtyWater:'Dirty-water tank needs attention',fluid:'Cleaning-fluid supply needs attention'};
  let title='NO REPORT',detail='No recent report',tone='quiet';
  if(live&&key==='drying'){
   title=on?'DRYING':'IDLE';detail=on&&Number.isFinite(dock.dryMinutes)&&dock.dryMinutes>=0?dock.dryMinutes+' min estimated remaining':on?'Mop drying reported':'Not drying';tone=on?'working':'quiet';
  }else if(live){
   title=on?acts[key]:'OK';detail=on?subject[key]:'No issue reported';tone=on?'need':'go';
  }else if(valid){
   title=key==='drying'?(on?'DRYING':'IDLE'):(on?acts[key]:'OK');
   detail='As of '+time(row.reportedAt)+' CT';tone='reported';
  }
  cardValue('winstonDock'+id,title,detail,tone);
 }
 for(const [id,key] of maintRows){
  const hours=showMaint?maint?.[key]:null,valid=Number.isFinite(hours)&&hours>=0;
  cardValue('winstonMaint'+id,!valid?'CHECK STATUS':hours===0?'SERVICE DUE':hours<=10?'SERVICE SOON':hours.toLocaleString('en-US',{maximumFractionDigits:1})+' h left',valid?(hours<=10?hours.toLocaleString('en-US',{maximumFractionDigits:1})+' h left · reported':'Reported remaining'):'No recent report',valid&&hours<=10?'soon':'quiet');
 }
}
const dockHero=$('winstonDockHero');
const dockChargeFill=document.createElement('div');
dockChargeFill.className='winston-dock-charge-fill';dockChargeFill.setAttribute('aria-hidden','true');
dockHero.prepend(dockChargeFill);
const dockChargeStyle=document.createElement('style');
dockChargeStyle.textContent=`
#winstonScene #winstonDockHero{position:relative;isolation:isolate;overflow:hidden}
#winstonScene .winston-dock-charge-fill{position:absolute;inset:0 auto 0 0;width:var(--winston-charge,0%);background:linear-gradient(110deg,#125d45,#103d36);z-index:-1;pointer-events:none;overflow:hidden;transition:width .85s ease}
#winstonScene #winstonDockHero:not([data-verified-charge]) .winston-dock-charge-fill{visibility:hidden;transition:none}
#winstonScene #winstonDockHero[data-verified-charge] #winstonDockBatteryValue{color:#defff1;text-shadow:0 2px 12px #072a20}
#winstonScene #winstonDockHero[data-verified-charge=charging] .winston-dock-charge-fill:after{content:'';position:absolute;inset:0;background:#4ce2aa;opacity:0;animation:winston-dock-charge-pulse 6s ease-in-out infinite}
@keyframes winston-dock-charge-pulse{0%,100%{opacity:0}50%{opacity:.12}}
@media(prefers-reduced-motion:reduce){#winstonScene .winston-dock-charge-fill{transition:none}#winstonScene #winstonDockHero[data-verified-charge=charging] .winston-dock-charge-fill:after{animation:none}}
`;
document.head.append(dockChargeStyle);
function setDockCharge(value,charging){
 const verified=Number.isFinite(value)&&value>=0&&value<=100&&(charging||value===100);
 if(verified)dockHero.dataset.verifiedCharge=charging&&value<100?'charging':'full';
 else delete dockHero.dataset.verifiedCharge;
 dockHero.style.setProperty('--winston-charge',verified?value+'%':'0%');
}
const statusStrip=root.querySelector('.winston-hero');
const statusFill=document.createElement('div');
statusFill.className='winston-status-fill';statusFill.setAttribute('aria-hidden','true');
const statusPercent=document.createElement('div');
statusPercent.className='winston-status-percent';statusPercent.hidden=true;
statusPercent.setAttribute('role','progressbar');statusPercent.setAttribute('aria-label','Cleaning progress');
statusPercent.setAttribute('aria-valuemin','0');statusPercent.setAttribute('aria-valuemax','100');
statusStrip.prepend(statusFill);statusStrip.append(statusPercent);
$('winstonWideProgress').hidden=true;
const progressStyle=document.createElement('style');
progressStyle.textContent=`
#winstonScene .winston-hero{position:relative;isolation:isolate}
#winstonScene .winston-status-fill{position:absolute;inset:0 auto 0 0;width:var(--winston-done,0%);background:linear-gradient(115deg,#135741,#104133);pointer-events:none;z-index:-1;transition:width .85s cubic-bezier(.22,.61,.36,1);overflow:hidden}
#winstonScene .winston-status-fill:after{content:'';position:absolute;inset:0;background:#49d695;opacity:0;animation:winston-status-pulse 6s ease-in-out infinite}
#winstonScene .winston-hero:not([data-has-progress]) .winston-status-fill{visibility:hidden;transition:none}
@keyframes winston-status-pulse{0%,100%{opacity:0}50%{opacity:.11}}
#winstonScene .winston-hero[data-has-progress]{padding-right:clamp(101px,12vw,225px)}
#winstonScene .winston-status-percent{position:absolute;right:clamp(9px,1.25vw,23px);top:50%;transform:translateY(-50%);color:#e8fff4;font-weight:900;font-size:clamp(24px,3.4vw,60px);line-height:1;font-variant-numeric:tabular-nums;text-shadow:0 1px 3px #092619;white-space:nowrap}
#winstonScene .winston-status-percent[hidden]{display:none}
@media(max-width:700px){#winstonScene .winston-hero[data-has-progress]{padding-right:8px}#winstonScene .winston-hero[data-has-progress]>div:nth-child(2){padding-right:86px}#winstonScene .winston-status-percent{top:10px;transform:none}}
@media(prefers-reduced-motion:reduce){#winstonScene .winston-status-fill{transition:none}#winstonScene .winston-status-fill:after{animation:none}}
`;
document.head.append(progressStyle);
function progressValid(value){return Number.isFinite(value)&&value>=0&&value<=100}
function setStatusProgress(value){
 const hasProgress=progressValid(value);
 if(hasProgress)value=Math.floor(value);
 statusStrip.toggleAttribute('data-has-progress',hasProgress);
 statusStrip.style.setProperty('--winston-done',hasProgress?value+'%':'0%');
 statusPercent.hidden=!hasProgress;
 statusPercent.textContent=hasProgress?value+'%':'';
 if(hasProgress){statusPercent.setAttribute('aria-valuenow',String(value));statusPercent.setAttribute('aria-valuetext',value+'% complete')}
 else{statusPercent.removeAttribute('aria-valuenow');statusPercent.removeAttribute('aria-valuetext')}
}
function reportedWithFreshBattery(d,now=Date.now()){
 if(d?.status!=='reported'||d.batteryLastReported!==false||!Number.isFinite(d.battery)||d.battery<0||d.battery>100)return false;
 const a=now-Date.parse(d.batteryReportedAt);return Number.isFinite(a)&&a>=-5000&&a<=300000;
}
function render(payload){
 if(!display())return;const d=payload?.data,o=payload?.options;if(!d||!o||!d.enabled){clearPrivate();return}
 lastPayload=payload;root.dataset.phase=d.phase;
 const live=d.status==='live',reported=d.status==='reported',known=live||reported,fault=live&&d.fault;
 const batteryContact=reportedWithFreshBattery(d);
 put('winstonHeadline',d.headline);put('winstonStatus',live?(fault?'ATTENTION':d.phase==='docked'?'Docked at home base':d.phase.toUpperCase()):batteryContact?'BATTERY LIVE':reported?'LAST REPORTED':'UNAVAILABLE');
 put('winstonRoom',d.room&&live?'Last reported: '+d.room:reported&&d.lastSeen?'Last state report: '+time(d.lastSeen)+' CT · not live':'');
 put('winstonBattery',number(d.battery,'%'));put('winstonBatteryLabel',d.batteryLastReported?'BATTERY · LAST REPORTED':'BATTERY');$('winstonBatteryFill').style.width=(d.battery??0)+'%';$('winstonProgressFill').style.width=(d.job?.progress??0)+'%';
 put('winstonProgress',number(d.job?.progress,'%'));put('winstonElapsed',number(d.job?.elapsed,' min'));put('winstonArea',number(d.job?.area,' m²'));
 const dock=d.dock||{},quietReported=reported&&d.phase==='docked'&&!dock.activity;
 put('winstonDock',dock.activity||(quietReported?'No recent dock activity report':'Unavailable'));
 put('winstonDockDetail',dock.dryMinutes!=null?dock.dryMinutes+' min reported remaining':quietReported?'':'Reported dock activity');
 put('winstonLastLabel',d.phase==='recharge'?'PRIOR RUN · REPORTED':'LAST CLEAN');put('winstonLast',time(d.lastEnd));put('winstonLastDetail',d.lastBegin?'Reported start: '+time(d.lastBegin)+' CT':d.lastEnd?'Latest reported run end':'No verified run end');
 const care=Object.entries(d.maintenance||{}).filter(([k,v])=>Number.isFinite(v)).sort((a,b)=>a[1]-b[1]);
 const labels={mainBrush:'Main brush',sideBrush:'Side brush',filter:'Filter',sensors:'Sensors',strainer:'Dock strainer'};
 put('winstonCare',care.length?labels[care[0][0]]+' · '+care[0][1]+' h left':'Unavailable');
 put('winstonCareDetail',care.slice(1,3).map(([k,v])=>labels[k]+' '+v+' h').join(' · ')||'Remaining service time');
 const docked=known&&!fault&&d.phase==='docked';
 const activeSide=!fault&&live&&o.job===true&&['cleaning','returning','paused','active'].includes(d.phase);
 $('winstonActiveBattery').hidden=docked||activeSide;
 $('winstonSideBattery').hidden=!activeSide;
 root.dataset.activeSide=activeSide?'true':'false';
 const activeLayout=activeSide&&o.map===true&&d.map?.native===true;
 root.dataset.activeLayout=activeLayout?'true':'false';
 $('winstonBottomFacts').hidden=docked||activeLayout;
 renderDockCards(dock,docked&&o.dock===true,d.maintenance,docked&&o.maintenance===true);
 setStatusProgress(activeSide?d.job?.progress:null);
 $('winstonInlineProgress').hidden=true;
 $('winstonProgressMetric').hidden=true;
 $('winstonElapsedMetric').hidden=activeSide&&!Number.isFinite(d.job?.elapsed);
 $('winstonAreaMetric').hidden=activeSide&&!Number.isFinite(d.job?.area);
 const activeBattery=Number.isFinite(d.battery)&&d.battery>=0&&d.battery<=100;
 put('winstonSideBatteryValue',activeBattery?d.battery+'%':'Unavailable');
 put('winstonSideBatteryLabel',d.batteryLastReported?'LAST REPORTED BATTERY':'BATTERY');
 $('winstonDockBattery').hidden=!docked;
 $('winstonDockSummary').hidden=!docked;
 root.dataset.dockSummary=docked?'true':'false';
 const batteryKnown=Number.isFinite(d.battery)&&d.battery>=0&&d.battery<=100;
 const lastBattery=d.batteryLastReported===true, batteryDate=Date.parse(d.batteryReportedAt);
 const batteryAge=Date.now()-batteryDate, freshDockBattery=live&&docked&&batteryKnown&&!lastBattery&&Number.isFinite(batteryAge)&&batteryAge>=-5000&&batteryAge<=300000;
 setDockCharge(freshDockBattery?d.battery:null,dock.charging===true);
 $('winstonDockBatteryValue').hidden=!batteryKnown;
 put('winstonDockBatteryValue',batteryKnown?d.battery+'%':'');
 put('winstonDockBatteryNote',!batteryKnown?'Battery reading unavailable':lastBattery?'Battery · last reported'+(Number.isFinite(batteryDate)?' '+time(d.batteryReportedAt)+' CT':''):'Battery');
 $('winstonDockBattery').dataset.measured=batteryKnown?'true':'false';
 const finished=o.history===true&&Number.isFinite(Date.parse(d.lastEnd));
 const started=finished&&Number.isFinite(Date.parse(d.lastBegin));
 const reportStats=finished?[[d.lastRun?.elapsed,'min'],[d.lastRun?.area,'m²']].filter(([v])=>Number.isFinite(v)&&v>=0).map(([v,u])=>v.toLocaleString('en-US',{maximumFractionDigits:1})+' '+u).join(' · '):'';
 put('winstonDockRunStats',reportStats);$('winstonDockRunStats').hidden=!reportStats;
 const seen=Number.isFinite(Date.parse(d.lastSeen));
 put('winstonDockRunTitle',finished?'LAST CLEAN FINISHED':reported?'LAST ROBOT REPORT':'ROBOT REPORT');
 put('winstonDockRunTime',finished?time(d.lastEnd)+' CT':seen?time(d.lastSeen)+' CT':'');
 $('winstonDockRunTime').hidden=!finished&&!seen;
 put('winstonDockRunDetail',started?'Reported start: '+time(d.lastBegin)+' CT':finished?'Most recent reported run':reported?(batteryContact?'Battery is updating · dock status last reported':'Dock status last reported'):o.history?'No verified clean finish available':'');
 $('winstonRoom').hidden=docked&&reported;
 for(const key of ['job','dock','history','maintenance'])$('winston'+key[0].toUpperCase()+key.slice(1)+'Section').hidden=!o[key]||(docked&&(key==='job'||key==='history'));
 $('winstonAttention').hidden=!(fault||!known);
 if(fault||!known){put('winstonAttentionTag',fault?'WINSTON · ATTENTION':'WINSTON · STATUS UNAVAILABLE');put('winstonFaultTitle',fault?.title||'Winston unavailable');put('winstonFaultAction',fault?.action||'Waiting for a verified robot report.');put('winstonLastSeen',d.lastSeen?'Last state report: '+time(d.lastSeen)+' CT':'Last state report unavailable');if(!d.robotLocationFault||!o.map){clearMap();return}}
 const showMap=live&&o.map&&!['docked','recharge'].includes(d.phase);put('winstonDockHeroTitle',reported?'Last reported status':live&&['docked','recharge'].includes(d.phase)?'Home base':'Map disabled');put('winstonDockHeroDetail',reported?(batteryContact?'Battery is updating · position not tracked':'Position not tracked'):d.phase==='recharge'?'Winston will pick up where he left off.':d.phase==='docked'?(dock.charging===true?'Charging at the dock':'Dock · charge · mop care'):'Current verified readings remain visible');$('winstonDockHero').hidden=showMap;$('winstonMapWrap').hidden=!showMap;
 if(showMap){
  if(d.map?.native){
   $('winstonMapEmpty').hidden=!img.hidden;
   put('winstonMapNote','Roborock snapshot · '+time(new Date(d.map.reportedAt*1000).toISOString())+' CT');
   mapSource('native',d.map.reportedAt);
  }else{
   clearMap();$('winstonMapEmpty').hidden=false;
   put('winstonMapNote',d.room?'No fresh Roborock map · last reported: '+d.room:'No fresh Roborock map');
  }
  if(fault&&d.roomReportedAt)put('winstonLastSeen','Last reported: '+d.room+' · '+time(d.roomReportedAt)+' CT · exact spot unknown');
 }else clearMap();
}
async function tick(force=false){
 if(!display()){if(lastPayload||request||img.hasAttribute('src'))clearPrivate();return}
 if(request||(!force&&Date.now()-lastFetch<10000))return;
 lastFetch=Date.now();const tag=++epoch,controller=new AbortController();request=controller;
 const timer=setTimeout(()=>controller.abort(),5000);
 try{const r=await fetch('api/camera/winston/state?mode=household',{cache:'no-store',credentials:'same-origin',redirect:'error',signal:controller.signal});if(!r.ok||!r.headers.get('content-type')?.includes('application/json'))throw Error('state');const d=await r.json();if(epoch===tag&&display())render(d)}
 catch{if(epoch===tag&&display())clearPrivate()}
 finally{clearTimeout(timer);if(request===controller)request=null}
}
// These lines describe fictional station banter, never the robot or any sensor state.
const neutralValLines=Object.freeze([
 'I asked the newsroom for a vacuum joke. They told me to clean up my act.',
 'The vacuum desk has a lot of pull around here.',
 'I checked with Standards. Apparently floor humor is beneath us.',
 'The newsroom wanted a sweeping statement. I said that sounded like a lot of work.',
 'A broom and a vacuum walk into a bar. The broom gets swept up in the moment.',
 'Floor puns are my favorite. They keep me grounded.',
 'They said this desk had a lot of suction. I thought they meant the ratings.',
 'Tonight’s editorial policy: no sweeping generalizations.',
 'I put this joke through the spin cycle. Wrong department, apparently.',
 'We put the floor desk downstairs. Editorial insisted on ground-level coverage.',
 'I wanted to run a story on dust. The headline needed a little polish.',
 'A thousand apologies to everyone who thought this was going to be a clean joke.'
]);
const neutralValPhases=new Set(['docked','idle','cleaning','returning','recharge','active','paused']);
function captionOffer(preference,now,visit){
 const p=lastPayload,d=p?.data,strict=p?.valCaption;
 if(!display()||!visit?.enabled||controls.winston?.val!==true||p?.options?.val!==true||d?.status!=='live'||d?.fault||d?.robotLocationFault)return null;
 const hasStrict=visit.occurrence&&strict?.occurrences?.winston===visit.occurrence&&strict.expiresAtMs>now&&
  (strict.cue!=='winston.cleaning.active_no_map'||(controls.winston?.map===true&&p.options.map===true&&!$('winstonMapWrap').hidden&&d.map?.native===false));
 if(preference!=='neutral'&&hasStrict)return strict;
 if(preference==='strict'||!neutralValPhases.has(d.phase)||!$('winstonAttention').hidden)return null;
 const sampledAt=Date.parse(d.sampledAt),seenAt=Date.parse(d.lastSeen);
 if(!Number.isFinite(sampledAt)||now-sampledAt< -5000||now-sampledAt>25000||
    !Number.isFinite(seenAt)||now-seenAt< -5000||now-seenAt>300000)return null;
 const cycle=Number(visit.occurrence?.split(':').at(-1)??visit.token);
 if(!Number.isSafeInteger(cycle)||cycle<0)return null;
 const n=cycle%neutralValLines.length,key='winston.neutral.'+n;
 return {expiresAtMs:sampledAt+25000,slots:{winston:neutralValLines[n]},ids:{winston:key},occurrences:{winston:visit.occurrence||'winston-local:'+visit.token}};
}
window.RVL_WINSTON={captionOffer,update(d){controls=d.controls||{};blocked=d.status!=='live'||controls.guestRequired!==false||Boolean(d.critical?.active?.length||d.critical?.advisories?.length||d.stormAlerts?.items?.length||controls.demoCommand||d.fields?.alarm?.value==='triggered');if(blocked)clearPrivate();else tick()},lose(){blocked=true;clearPrivate()}};
for(const event of ['rvl-scene-change','rvl-mode-change','visibilitychange'])document.addEventListener(event,()=>{if(!display())clearPrivate();else tick(true)});
setInterval(()=>tick(),1000);
})();
