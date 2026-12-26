'use strict';
const board=document.getElementById('board'), toggle=document.getElementById('toggle'), params=new URLSearchParams('embedded=1&demo=1');
let manual=params.get('view')==='engineering', mounted='', last=null, arrived=0, error=null, previousVehicle='', speedScale=160, dialCache={}, motion={}, nodes=new Map(), rendered=null, renderStatus='', adaptiveDrawMs=18,holdUntil=0,continuity=null,eventUntil=0,eventText='',eventColor='#ffb65d';
const urlParam=params.get('endpoint')||'/api/snapshot';
const endpoint=/^\/(?!\/)[A-Za-z0-9_./-]+$/.test(urlParam)&&!urlParam.includes('..')?urlParam:'/api/snapshot';
const DEMO=params.get('demo')==='1';
if(DEMO)document.body.dataset.demo='true';
const Q='http://www.w3.org/2000/svg', color={blue:'#68dce7',ice:'#c5faff',white:'#eff5f7',pale:'#b3c9d0',dim:'#829ba8',amber:'#ffb65d',rail:'#29424d'};
const dash='—', wheelNames=['fl','fr','rl','rr'];
// Official specifies ordinal range D=0 through X=7; titles vary in their class names. Use PI tiers only when confirmed by lookup; show ordinal in ambiguity.
let fields=new Set();
const id=k=>nodes.get(k), val=(s,k)=>s&&s.fresh===true&&fields.has(k)&&s[k]!==null&&s[k]!==undefined&&(typeof s[k]!=='number'||Number.isFinite(s[k]))?s[k]:null;
const n=(s,k)=>{const x=val(s,k);return typeof x==='number'?x:null};
const finite=x=>typeof x==='number'&&Number.isFinite(x);
const numberFormats=new Map();
const f=(x,d=0)=>{if(!finite(x))return dash;if(!numberFormats.has(d))numberFormats.set(d,new Intl.NumberFormat('en-US',{minimumFractionDigits:d,maximumFractionDigits:d}));return numberFormats.get(d).format(x);};
const fmt=(x,d=0)=>finite(x)?x.toFixed(d):dash;
const signed=(x,d=2)=>finite(x)?(x>0?'+':'')+x.toFixed(d):dash;
const pct=x=>finite(x)?fmt(x,0)+'%':dash;
const clamp=(v,l,h)=>Math.max(l,Math.min(h,v));
const g=x=>finite(x)?x/9.80665:null;
const classText=(s)=>{const c=n(s,'car_class'), pi=n(s,'car_performance_index'); if(c===null)return dash;
 // Use exact FH class mapping if reliable. Parser supplies ordinal only; do not infer named class from PI where title differs.
 return ['D','C','B','A','S1','S2'][c] || (c===6&&String(s.game).includes('Horizon 6')?'R/X':c===7?'X':String(c));
};
const gearText=s=>{const x=val(s,'gear_display');return typeof x==='string'&&/^(R|N|[0-9]{1,2})$/.test(x)?x:dash;};
const driveText=s=>({0:'FWD',1:'RWD',2:'AWD'})[n(s,'drivetrain_type')]||dash;
const lap=x=>{if(!finite(x)||x<=0)return dash; const ms=Math.round(x*1000);let m=Math.floor(ms/60000),sec=Math.floor(ms/1000)%60,frac=ms%1000;return m+':'+String(sec).padStart(2,'0')+'.'+String(frac).padStart(3,'0');};
function set(k,value,fill){const el=id(k);if(el){if(el.textContent!==String(value))el.textContent=String(value);if(fill&&el.getAttribute('fill')!==fill)el.setAttribute('fill',fill);}}
function fit(k,text,base,maxWidth){
 const e=id(k);if(!e)return;
 const value=String(text), units=[...value].reduce((n,c)=>n+(/[.,]/.test(c)?.34:/[0-9]/.test(c)?.65:c==='—'?1:.64),0);
 const size=Math.min(base,Math.floor(maxWidth/Math.max(.5,units)));
 if(e.getAttribute('font-size')!==String(size))e.setAttribute('font-size',size);
 if(e.textContent!==value)e.textContent=value;
}
function attr(k,a,v){const e=id(k);if(e&&e.getAttribute(a)!==String(v))e.setAttribute(a,v);}
function bar(k,v,w){attr(k,'width',finite(v)?clamp(v,0,100)*w/100:0);}
function el(tag,attributes){const e=document.createElementNS(Q,tag);Object.keys(attributes).forEach(k=>e.setAttribute(k,attributes[k]));return e;}
function pos(cx,cy,r,a){let rad=a*Math.PI/180;return[cx+r*Math.cos(rad),cy+r*Math.sin(rad)];}
function arc(cx,cy,r,a,b){const p=pos(cx,cy,r,a),q=pos(cx,cy,r,b);return'M'+p.join(' ')+'A'+r+' '+r+' 0 '+(b-a>180?1:0)+' 1 '+q.join(' ');}
function needle(cx,cy,r,a){const p=pos(cx,cy,r-74,a-1.8),q=pos(cx,cy,r-18,a),w=pos(cx,cy,r-74,a+1.8);return'M'+p.join(' ')+'L'+q.join(' ')+'L'+w.join(' ')+'Z';}
function buildDial(k,limit,red){
 const cx=k==='rpm'?1322:598,cy=449,r=292, group=id(k+'Dial');
 if(!group)return;
 const key=[mounted,k,limit,red].join('|');
 if(dialCache[k]?.key===key)return;
 group.replaceChildren();
 const track=el('path',{d:arc(cx,cy,r-23,135,405),stroke:'#243b47','stroke-width':10,fill:'none'});group.append(track);
 const live=el('path',{stroke:color.blue,'stroke-width':7,fill:'none',id:k+'Arc'});group.append(live);nodes.set(k+'Arc',live);live.setAttribute('d',arc(cx,cy,r-23,135,405));live.setAttribute('pathLength','100');live.setAttribute('stroke-dasharray','0 100');
 if(k==='rpm'&&finite(limit)&&finite(red)){
  const d=arc(cx,cy,r-23,135+270*red,405);
  group.append(el('path',{d,stroke:'#b16c58','stroke-width':9,fill:'none'}));
  const hot=el('path',{id:'rpmHot',stroke:color.amber,'stroke-width':9,fill:'none',d,pathLength:'100','stroke-dasharray':'0 100'});group.append(hot);nodes.set('rpmHot',hot);
 }
 if(finite(limit)&&limit>0){
  const step=k==='speed'?Math.max(20,Math.ceil(limit/240)*20):Math.max(1000,Math.ceil(limit/12000)*1000);
  const minor=step/4;
  for(let i=0;i<=limit+.001;i+=minor){
   const a=135+270*i/limit,p=pos(cx,cy,r-43,a),q=pos(cx,cy,r-(i%step===0?67:52),a),major=i%step===0;
   group.append(el('path',{d:'M'+p.join(' ')+'L'+q.join(' '),stroke:major?color.pale:'#779aa7','stroke-width':major?3.3:1.4,fill:'none'}));
   if(major){const pt=pos(cx,cy,r-92,a),t=el('text',{x:pt[0],y:pt[1]+12,'text-anchor':'middle',fill:color.white,'font-size':34,'font-family':'DIN Alternate,Arial Narrow,Arial,DejaVu Sans,sans-serif','font-weight':700});t.textContent=k==='rpm'?i/1000:i;group.append(t);}
  }
 }
 const hand=el('path',{id:k+'Needle',fill:color.ice,d:needle(cx,cy,r,135),visibility:'hidden'});group.append(hand);nodes.set(k+'Needle',hand);
 dialCache[k]={key,limit,red,cx,cy,r};
}
function drawDialFrame(k,value,d){
 if(!d)return;
 if(!finite(value)||!finite(d.limit)||d.limit<=0){attr(k+'Arc','stroke-dasharray','0 100');attr(k+'Needle','visibility','hidden');if(k==='rpm')attr('rpmHot','stroke-dasharray','0 100');return;}
 const fraction=clamp(value/d.limit,0,1);
 attr(k+'Arc','stroke-dasharray',(fraction*100).toFixed(2)+' 100');
 attr(k+'Needle','visibility','visible');attr(k+'Needle','transform','rotate('+(270*fraction).toFixed(2)+' '+d.cx+' '+d.cy+')');
 if(k==='rpm'&&finite(d.red)){const rest=clamp((fraction-d.red)/(1-d.red),0,1);attr('rpmHot','stroke-dasharray',(rest*100).toFixed(2)+' 100');}
}
function drawDial(k,value,limit,red){
 buildDial(k,limit,red);
 const d=dialCache[k];if(!d)return;
 let m=motion[k];
 if(document.body.dataset.reduced==='1'||!finite(value)||!finite(limit)||!m||m.key!==d.key||(DEMO&&params.get('embedded')!=='1')){
  if(m?.raf)cancelAnimationFrame(m.raf);
  motion[k]={key:d.key,value,target:value,raf:null,at:performance.now()};
  drawDialFrame(k,value,d);return;
 }
 if(m.target===value)return;
 m.target=value;
 if(!m.raf){
  m.at=performance.now();
  const animate=t=>{
   if(motion[k]!==m)return;
   const dt=clamp(t-m.at,1,50);m.at=t;
   const tau=clamp(adaptiveDrawMs*.56,18,62);
   const remain=m.target-m.value;
   const epsilon=k==='rpm'?3:.07;
   m.value=Math.abs(remain)<=epsilon?m.target:m.value+remain*(1-Math.exp(-dt/tau));
   drawDialFrame(k,m.value,d);
   m.raf=m.value===m.target?null:requestAnimationFrame(animate);
  };
  m.raf=requestAnimationFrame(animate);
 }
}
function getSpeedScale(v,s){
 const vehicle=[s?.game,s?.vehicle_key||val(s,'car_ordinal')].join('|');
 if(vehicle!==previousVehicle){previousVehicle=vehicle;speedScale=160;}
 if(finite(v)&&v>speedScale*0.92){speedScale=[80,120,160,200,240,300,360,440,520,600].find(x=>x>v*1.1)||Math.max(600,Math.ceil(v/100)*100);}
 return speedScale;
}
function steerText(v){return finite(v)?v===0?'0%':fmt(Math.abs(v),0)+'% '+(v<0?'L':'R'):dash}
function heatColor(x,all){if(!finite(x))return '#31454d';const good=all.filter(finite);if(good.length<2)return color.pale;const min=Math.min(...good),max=Math.max(...good);const a=max-min<1?0.5:(x-min)/(max-min);return a>.85?'#ff9d78':a>.6?'#e8ba80':'#89d9cb';}
function mount(k){
 if(mounted===k)return;
 for(const m of Object.values(motion)){if(m.raf)cancelAnimationFrame(m.raf);}motion={};board.replaceChildren(document.getElementById(k).content.cloneNode(true));nodes=new Map([...board.querySelectorAll('[id]')].map(e=>[e.id,e]));mounted=k;dialCache={};
}
function updateShift(s,rpm,lim){
 const good=finite(rpm)&&finite(lim)&&lim>0&&rpm>=0;
 const ratio=good?clamp(rpm/lim,0,1.2):null;
 const cyl=n(s,'num_cylinders');
 // Actual maximum RPM ratio only; no assumed optimal shift point. Motor/unknown cylinder
 // identity never implies a gear-change command.
 const canSuggestShift=cyl!==null&&cyl>0;
 const count=finite(ratio)&&ratio>=.70?Math.min(12,1+Math.floor((ratio-.70)/.30*11)):0;
 for(let i=0;i<12;i++){
  const on=i<count,active=i<5?'#37d35b':i<9?'#ffb45c':'#ff5d55';
  attr('shift_'+i,'fill',on?active:'#22343e');
  attr('shift_'+i,'stroke',on?active:'#334b56');
 }
 const group=id('shiftDisplay'),near=good&&ratio>=.985;
 if(group)group.classList.toggle('rvl-rev-pulse',near);
 let label=!good?'RPM LIMIT UNAVAILABLE':near?'REV LIMIT':ratio>=.92?(canSuggestShift?'SHIFT / LIMIT NEAR':'RPM LIMIT NEAR'):(canSuggestShift?'SHIFT LIGHTS':'RPM LIMIT');
 set('shiftLabel',label,near?'#ff8476':good&&ratio>=.92?'#ffd39c':'#a6bdc6');
}
const exactGameKeys={'Forza Horizon 4':'fh4','Forza Horizon 5':'fh5','Forza Horizon 6':'fh6','Forza Motorsport':'fm8'};
function updateHeader(s){
 const ord=n(s,'car_ordinal'), name=val(s,'car_name')??val(s,'current_car'), lookup=val(s,'car_lookup_game'), known=val(s,'car_known');
 const exact=known===true&&typeof name==='string'&&name.length>0&&name.length<=100&&lookup===exactGameKeys[s?.game]&&!!lookup;
 const fallback=finite(ord)&&ord>0?'VEHICLE #'+ord+' · NAME UNVERIFIED':'VEHICLE IDENTITY UNAVAILABLE';
 const named=exact?name.match(/^(.*?)\s*\(([^()]+)\)$/):null;const mainName=named?named[1]:name;const suffix=named?named[2]:null;fit('carIdentity',exact?mainName:fallback,34,555);
 const track=n(s,'track_ordinal'),group=n(s,'car_group');
 set('carMeta',s?.fresh?[suffix,String(s.game||'FORZA DATA OUT'),finite(ord)?'ID '+ord:null,finite(track)?'TRACK '+track:finite(group)?'GROUP '+group:null].filter(Boolean).join(' / '):'GAME VEHICLE ID');
 const xyz=['position_x','position_y','position_z'].map(k=>n(s,k));
 fit('worldXYZ',xyz.every(finite)?'X '+f(xyz[0],0)+'   Y '+f(xyz[1],0)+'   Z '+f(xyz[2],0):'—',25,570);
 const d=n(s,'distance_traveled_m'),trip=n(s,'trip_distance_m'),race=s?.race_fields_valid===true&&n(s,'race_position')>0;set('worldDistance',race&&finite(d)?'GAME DISTANCE '+fmt(d/1609.344,2)+' MI':finite(trip)?'TRIP EST. '+fmt(trip/1609.344,2)+' MI':'GAME DISTANCE —');
 set('track',f(track));set('carGroup',f(group));
}
function degrees(r){return finite(r)?((r*180/Math.PI+180)%360+360)%360-180:null;}
function updateOrientation(s,racing){
 const pre=manual?'eng_':'',oX=manual?1140:1172,oY=manual?485:724;
 for(const [kind,xx,yy] of [['roll',oX+80,oY+100],['pitch',oX+238,oY+100],['yaw',oX+264,oY+261]]){
  const rawAngle=n(s,kind),d=finite(rawAngle)?degrees(-rawAngle):null,key=pre+(kind==='yaw'?'yawPointer':kind+'Car');
  set(pre+kind+'Deg',finite(d)?signed(d,1)+'°':dash);
  attr(key,'visibility',finite(d)?'visible':'hidden');
  if(finite(d))attr(key,'transform','translate('+xx+' '+yy+') rotate('+d.toFixed(2)+')');
 }
 const raw=n(s,'normalized_driving_line'),valid=finite(raw)&&(racing||raw!==0),line=valid?clamp(-raw/127,-1,1):null;
 const direction=finite(line)?line===0?'CENTER':(line<0?'LEFT ':'RIGHT ')+fmt(Math.abs(line)*100)+'%':dash;
 set(pre+'lineValue',direction);
 attr('lineMarker','visibility',finite(line)?'visible':'hidden');
 if(finite(line))attr('lineMarker','transform','translate('+(1694+line*102).toFixed(2)+' '+(724+145+22)+')');
 const ai=n(s,'normalized_ai_brake_difference');
 set('aiBrake',finite(ai)&&(racing||ai!==0)?signed(clamp(ai/127,-1,1)*100,0)+'%':dash);
}
function eventUpdate(s,racing){
 const now=performance.now(),ts=Number.isInteger(s?.timestamp_ms)?s.timestamp_ms:null;
 const identity=s?.vehicle_key??n(s,'car_ordinal');const key=identity&&s?.game&&s?.layout?[s.game,s.layout,identity].join('|'):null;
 const lapN=n(s,'lap_number'), pos=n(s,'race_position'),delta=n(s,'smashable_velocity_loss_ms'),mass=n(s,'smashable_mass_kg');
 const prev=continuity,dt=prev&&ts!==null&&prev.ts!==null?(ts-prev.ts+4294967296)%4294967296:Infinity;
 if(prev&&(!key||key!==prev.key||dt>=750||prev.racing!==racing)){eventUntil=0;eventText='';}
 if(s?.fresh&&prev&&key&&key===prev.key&&dt>0&&dt<750){
  if(racing&&prev.racing&&finite(lapN)&&finite(prev.lapN)&&lapN===prev.lapN+1&&finite(n(s,'last_lap_time_s'))&&n(s,'last_lap_time_s')>0){
   eventText='LAP COMPLETE · '+lap(n(s,'last_lap_time_s'));eventUntil=now+1800;eventColor='#81e6df';
  }else if(racing&&prev.racing&&pos===1&&finite(prev.pos)&&prev.pos>1){
   eventText='RACE LEADER · P1';eventUntil=now+1600;eventColor='#81e6df';
  }else if(s.game==='Forza Horizon 6'&&finite(delta)&&delta>0&&finite(mass)&&mass>0&&(delta!==prev.delta||mass!==prev.mass)&&now>=eventUntil){
   eventText='OBJECT CONTACT · ΔV '+fmt(delta,1)+' m/s · '+fmt(mass,0)+' kg';eventUntil=now+1200;eventColor='#ffb65d';
  }
 }
 continuity=s?.fresh&&ts!==null&&key?{ts,key,lapN,pos,racing,delta,mass}:null;
 if(!s?.fresh){eventUntil=0;eventText='';}
 set('eventBanner',eventText||dash,eventColor);attr('eventBanner','visibility',eventText&&now<eventUntil?'visible':'hidden');
}
let sessionPeak=null,peakVehicle=null;
function observePeak(s,speed){
 const identity=s?.vehicle_key??n(s,'car_ordinal');
 const key=s?.fresh===true&&s?.game&&s?.layout&&identity?[s.game,s.layout,identity].join('|'):null;
 if(!key||key!==peakVehicle){sessionPeak=null;peakVehicle=key;}
 if(key&&finite(speed)&&speed>=0)sessionPeak=sessionPeak===null?speed:Math.max(sessionPeak,speed);
 return key&&finite(speed)?sessionPeak:null;
}
function present(s,status){
 fields=new Set(s?.available_fields||[]);const live=s&&s.fresh===true;
 const racing=live&&s.race_fields_valid===true&&n(s,'race_position')>0;
 mount(manual?'engineering':racing?'race':'roam');updateHeader(s);updateOrientation(s,racing);eventUpdate(s,racing);
 set('status',DEMO?(live?'SIMULATED TELEMETRY':'SIMULATION · '+status):status,live?color.blue:color.amber);
 set('footStatus',live?(DEMO?'CONCEPT / SIMULATION':'LOCAL TELEMETRY'):status,live?color.dim:color.amber);
 const speed=n(s,'speed_mph'), rpm=n(s,'rpm'), lim=n(s,'engine_max_rpm'), red=n(s,'redline_threshold_pct'), st=n(s,'steer');
 const fuel=racing?n(s,'fuel'):null,hp=n(s,'power_hp'),tq=n(s,'torque_lbft'),boost=n(s,'boost_psi'),th=n(s,'throttle'),br=n(s,'brake'),cl=n(s,'clutch'),hb=n(s,'handbrake');
 if(manual){set('speed',f(speed));set('rpm',f(rpm));set('gear',gearText(s));}
 else{fit('speed',f(speed),169,270);fit('rpm',f(rpm),109,295);fit('gear',gearText(s),156,98);fit('power',f(hp),55,128);fit('torque',f(tq),55,128);}
 set('drive',driveText(s));updateShift(s,rpm,lim);set('boost',fmt(boost,1));set('fuel',pct(fuel));const peak=observePeak(s,speed);fit('sessionPeak',f(peak),75,192);set('rpmLimit',finite(lim)?f(lim)+' LIMIT':dash);
 set('throttle',pct(th));set('brake',pct(br));set('steer',steerText(st));set('clutch',pct(cl));set('handbrake',pct(hb));
 bar('fuelBar',fuel,182);bar('throttleBar',th,manual?350:342);bar('brakeBar',br,manual?350:342);bar('clutchBar',cl,350);bar('handbrakeBar',hb,350);
 attr('steerBar','x',finite(st)?236+Math.min(0,st)*1.71:236);attr('steerBar','width',finite(st)?Math.abs(st)*1.71:0);
 const lat=g(n(s,'acceleration_x')),lon=g(n(s,'acceleration_z')),vert=g(n(s,'acceleration_y'));
 set('latG',signed(lat));set('longG',signed(lon));set('vertG',signed(vert));
 const temps=wheelNames.map(w=>n(s,'tire_temp_'+w));
 for(let i=0;i<4;i++){
  const w=wheelNames[i],t=temps[i],slip=n(s,'tire_combined_slip_'+w),tc=heatColor(t,temps);
  set('temp_'+w,f(t),tc);set('slip_'+w,'SLIP '+fmt(slip,2),finite(slip)&&slip>1?color.amber:color.pale);attr('wheel_'+w,'fill',tc);attr('wheel_'+w,'stroke',finite(slip)&&slip>1?color.amber:'#5b737c');
  const tr=n(s,'suspension_travel_meters_'+w),sn=n(s,'normalized_suspension_travel_'+w),h=finite(sn)?54*clamp(sn,0,1):0,yy=i<2?-64:64;set('susp_'+w,'TRV '+(finite(tr)?fmt(tr*1000,0)+' mm':dash));attr('suspBar_'+w,'height',h);attr('suspBar_'+w,'y',yy+27-h);
  if(manual){
   set('tire_temp_'+w,f(t),tc);set('tire_combined_slip_'+w,fmt(slip,2),finite(slip)&&slip>1?color.amber:color.white);
   for(const key of ['tire_slip_ratio_signed','tire_slip_angle_signed','normalized_suspension_travel','wheel_rotation_speed','surface_rumble']){let v=n(s,key+'_'+w);set(key+'_'+w,fmt(v,key==='wheel_rotation_speed'?0:2));}
   const travel=n(s,'suspension_travel_meters_'+w);set('suspension_travel_meters_'+w,finite(travel)?fmt(travel*1000):dash);
   for(const key of ['wheel_on_rumble_strip','wheel_in_puddle']){const v=n(s,key+'_'+w);set(key+'_'+w,v===null?dash:v===1?'YES':'NO',v===1?color.blue:color.white);}
   // wear semantics are raw normalized values, not a guessed % remaining
   const wear=n(s,'tire_wear_'+w);set('tire_wear_'+w,fmt(wear,3),finite(wear)?color.white:color.dim);
  }
 }
 if(!manual){
  set('driving',live?(racing?'Race':s.mode==='freeroam'?'Touring':'Driving'):status==='WAITING FOR GAME'?'Waiting':status==='GAME INACTIVE'?'Inactive':'Offline');
  set('position',racing?'P'+f(n(s,'race_position')):dash);set('laps',racing?f(n(s,'lap_number')):dash);
  set('best',racing?lap(n(s,'best_lap_time_s')):dash);set('current',racing?lap(n(s,'current_lap_time_s')):dash);set('last','LAST / '+(racing?lap(n(s,'last_lap_time_s')):dash));
  const distance=n(s,'distance_traveled_m');set('distance',finite(distance)?fmt(distance/1609.344,1):dash);set('class',classText(s));set('pi','PI '+f(n(s,'car_performance_index')));
  const ss=live?getSpeedScale(speed,s):null;
  drawDial('speed',speed,ss,null);drawDial('rpm',rpm,lim,finite(red)?clamp(red/100,0,1):null);
 }else{
  set('position',racing?f(n(s,'lap_number'))+' / P'+f(n(s,'race_position')):dash);set('raceTime',racing?lap(n(s,'current_race_time_s')):dash);
  const cyl=n(s,'num_cylinders'),pi=n(s,'car_performance_index');
  set('identity',live?[driveText(s),f(cyl)+' CYL','CLASS '+classText(s)+' / PI '+f(pi),'ENGINE LIMIT '+f(lim)+' RPM'].join(' · '):dash);
  set('engine',live?[f(hp)+' HP',f(tq)+' LB-FT',fmt(boost,1)+' PSI'].join(' / '):dash);
  const eligible=wheelNames.some(w=>n(s,'tire_wear_'+w)!==null);
  set('wearLabel','TIRE WEAR · '+(eligible?'RAW':'UNAVAILABLE'));
  if(finite(lat)&&finite(lon)){let x=lat*88,y=-lon*88;const scale=Math.max(1,Math.hypot(x,y)/132);x=1328+x/scale;y=518+y/scale;attr('accelDot','cx',x);attr('accelDot','cy',y);attr('accelDot','visibility','visible');attr('accelLine','d','M1328 518L'+x+' '+y);attr('accelLine','visibility','visible');}
  else{attr('accelDot','visibility','hidden');attr('accelLine','visibility','hidden');}
 }
}
// Strict stale policy: no last-good values survive beyond receiver freshness / locally observed response window.
function refresh(){
 if(holdUntil){if(performance.now()<holdUntil)return;holdUntil=0;last=null;rendered=null;renderStatus='';}
 if(eventUntil&&performance.now()>=eventUntil){eventUntil=0;eventText='';attr('eventBanner','visibility','hidden');}
 const s=last?.latest;
 const age=typeof s?.sample_age_seconds==='number'?s.sample_age_seconds+(performance.now()-arrived)/1000:Infinity;
 const fresh=!error&&s?.fresh===true&&s.schema_version===2&&age<=2.5;
 const v=fresh?s:null, status=fresh?'LIVE TELEMETRY':error?'CONNECTION LOST':s&&s.mode==='inactive'?'GAME INACTIVE':s&&s.mode==='stale'?'DATA STALE':s&&s.mode==='waiting'?'WAITING FOR GAME':s?'DATA STALE':'WAITING FOR GAME';
 const key=status+'|'+manual;
 if(rendered===v&&renderStatus===key)return;
 rendered=v;renderStatus=key;present(v,status);
}
function accept(response){
 if(!response||typeof response!=='object'||!response.latest||typeof response.latest!=='object')throw Error('invalid snapshot');
 if(holdUntil){holdUntil=0;continuity=null;rendered=null;renderStatus='';}
 const now=performance.now(),dt=now-arrived;if(arrived&&dt>=5&&dt<200)adaptiveDrawMs=clamp(.8*adaptiveDrawMs+.2*dt,16,80);last=response;arrived=now;error=null;refresh();
}
function holdFrame(remaining){
 if(!rendered?.fresh)return;
 const now=performance.now(),left=finite(remaining)?remaining:8000-(now-arrived)-1000*(last?.latest?.sample_age_seconds||0);if(left<=0)return;const deadline=now+clamp(left,0,8000);
 holdUntil=holdUntil?Math.min(holdUntil,deadline):deadline;
 for(const m of Object.values(motion))if(m.raf)cancelAnimationFrame(m.raf);
 motion={};continuity=null;eventUntil=0;eventText='';
 attr('eventBanner','visibility','hidden');id('shiftDisplay')?.classList.remove('rvl-rev-pulse');
 set('status','PAUSED / LAST LIVE TELEMETRY','#ffb65d');set('footStatus','LAST LIVE · PAUSED','#ffb65d');
}
function flip(){manual=!manual;toggle.textContent=manual?'Driving display':'Engineering';refresh();}
toggle.hidden=true;
toggle.textContent=manual?'Driving display':'Engineering';
refresh();
if(params.get('embedded')==='1'){
 const parentOrigin=new URL(document.baseURI).origin;
 window.addEventListener('message',e=>{if(e.source===parent&&e.origin===parentOrigin){if(e.data?.type==='rvl-racing-mode'){manual=e.data.view==='engineering';document.body.dataset.reduced=e.data.reduced?'1':'0';rendered=null;renderStatus='';refresh();}else if(e.data?.type==='rvl-racing-frame')accept(e.data.snapshot);else if(e.data?.type==='rvl-racing-hold'&&e.data.hold===true)holdFrame(e.data.remaining_ms)}});
 parent.postMessage({type:'rvl-racing-ready'},parentOrigin);
 setInterval(refresh,200);
}
