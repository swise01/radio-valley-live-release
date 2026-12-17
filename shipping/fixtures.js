if(window.parent!==window)document.documentElement.classList.add('embedded');
'use strict';
// Static demonstration only. A disconnected adapter never forwards any request.
(() => {
  function exampleWeek(now){
  const monday=nextDay(now,-(now.getDay()+6)%7);
  return [
    [0,'18:30','Dinner together'],[1,'All day','Library books due'],
    [2,'16:15','Trail walk'],[4,'19:00','Movie night'],[5,'10:00','Community market'],
  ].map(([day,clock,title])=>[localDay(nextDay(monday,day)),clock,title]);
}

function sampleWork(now){
  const monday=nextDay(now,-((now.getDay()+6)%7));
  const day=offset=>localDay(nextDay(monday,offset));
  return [
    {date:day(0),through:day(0),title:'Morning desk shift',start:'07:30',finish:'15:30',location:'Example Office',home:'16:05'},
    {date:day(2),through:day(2),title:'Field inventory',start:'08:00',finish:'16:00',
      stops:[{label:'Supply pickup',minutes:20},{label:'Site survey',minutes:35}]},
    {date:day(4),through:day(4),title:'Holiday',allDay:true,timeOff:true},
    {date:day(7),through:day(8),title:'Overnight support',start:'22:00',finish:'06:00',location:'Example Operations Center',home:'06:45 · next day'},
    {date:day(10),through:day(11),title:'Vacation',allDay:true,timeOff:true},
  ];
}

  const startMode=new URLSearchParams(location.search).get('profile')==='standalone'?'standalone':'ha';
  const profiles={mode:startMode,alert:'normal',air:true,revision:1};
  const card=(label,value,unit='',status='Fictional reading')=>({label,value,unit,status,source:'Fictional demo'});
  const titles={now:'Now',weather:'Weather',comfort:'Comfort & Context',power:'Power & Energy',backup:'Backup Power',calendar:'Family Calendar',work:profiles.mode==='standalone'?'Work Shift Calendar':'Shift Calendar',laundry:'Laundry',homewatch:'Home Watch',roborock:'Robot Vacuum',cameras:'Cameras'};
  const notes={
    now:['You’re right on time. The clock will take full credit.','The station runs on coffee and a very long extension cord.'],
    weather:['The air is doing a fine impression of outside.','I gave the forecast a second opinion. It called for more coffee.'],
    comfort:['The thermostat has agreed to disagree with everyone.','The air is comfortable. The thermostat still wants a meeting.'],
    power:['The meter says watts up. Nobody asked it to.','The circuits are taking turns being dramatic.'],
    backup:['The UPS is ready. It’s been practicing standing still.','Backup power: because the grid occasionally takes a personal day.'],
    calendar:['The calendar asked for space. I gave it next Tuesday.','I penciled in a break. The calendar used a pen.'],
    work:['The schedule has a shift. I have a chair.','Time flies. The time clock insists on walking.'],
    laundry:['The socks are still declining to comment.','The dryer asked for another spin at the microphone.'],
    homewatch:['All quiet on the imaginary front.','The door had nothing to add. It’s very closed-minded.'],
    roborock:['The vacuum is out making clean getaway lines.','It’s hard to sweep the competition when you have no broom.'],
    cameras:['These are sample frames. The camera crew took the day off.','Not a live shot. We couldn’t get a fictional camera operator.']
  };
  const seen=new Map();
  function snapshot(){
    const time=Date.now(),at=new Date(time).toISOString(),dayNow=new Date(time);
    const step=Math.floor(time/6000);
    const delta=Math.sin(step/2);
    const temp=+(58+delta*2).toFixed(1);
    const watts=+(2.41+delta*.32).toFixed(2);
    const active=profiles.mode==='guest'?['now','weather']:profiles.mode==='standalone'?['now','weather','calendar','work']:Object.keys(titles);
    const cf=(label,value,unit)=>[label,''+value+unit,'Fictional reading',{value,unit,at}];
    const station='Fictional sample station', temperature={value:temp,unit:'°F',at,source:station};
    const days=[[61,32,'Partly cloudy',5],[64,40,'Sunny',0],[68,45,'Sunny',10],[65,49,'Rain showers',65],[59,37,'Mostly cloudy',25],[62,41,'Sunny',0],[66,43,'Partly cloudy',10]]
      .map(([high,low,dayText,rain],i)=>({label:i?nextDay(dayNow,i).toLocaleDateString('en-US',{weekday:'short'}):'Today',high,low,dayText,rain}));
    const metric=(label,value,unit)=>({label,value,unit,at,source:station});
    const cards={
      now:profiles.mode==='ha'?[card('Demand',watts,'kW')]:[],
      weather:[],
      comfort:[cf('Indoor',72,'°F'),cf('Second indoor temperature',75,'°F'),cf('Outdoor temperature',temp,'°F'),cf('Indoor humidity',44,'%'),cf('Outdoor humidity',54,'%'),
        card('Indoor dew point',49,'°F'),card('Outdoor dew point',43,'°F'),card('Heating setpoint',68,'°F'),card('Cooling setpoint',74,'°F'),card('HVAC action','Idle'),
        ...(profiles.air?[card('Indoor CO₂',486,'ppm')]:[])],
      power:[card('Demand',watts,'kW'),card('Energy',9.8,'kWh'),card('Current',11.3,'A')],
      backup:[card('Battery charge',96,'%'),card('Estimated runtime',42,'min')],
      laundry:[card('Washer','Washing','','55% complete · 220 W'),card('Dryer','Idle','','0 W')],
      homewatch:[card('Security panel','Armed · Home','','2 of 2 sample contacts closed')],
      roborock:[card('Robot status','Cleaning'),card('Battery',82,'%'),card('Dock','Ready')],
      cameras:[card('Camera preview','Sample feeds only','','No live camera is connected to this demo')]
    };
    // Configured-looking placeholder tiles; media-src none prevents a camera connection.
    const cameraCount=3;
    return {
      serverNow:time,revision:profiles.revision,brand:'Radio Valley Live',theme:'slate',sampleReadings:false,timeFormat:'24h',
      familyToday:localDay(dayNow),familyLayout:'week',workLayout:'standard',guestMode:profiles.mode==='guest',
      wallboardGuest:profiles.mode==='guest',singleWallboard:true,privateAllowed:profiles.mode!=='guest',
      linkedHA:profiles.mode==='ha',robotMap:profiles.mode==='ha',comfortAirMapped:profiles.air,welcomeText:'Your weather, your day, your home. Fictional preview.',
      scenes:active.map(id=>({id,title:titles[id],configuration:'configured',seconds:exampleScenes.find(row=>row.id===id)?.seconds||18})),cards:Object.fromEntries(active.map(id=>[id,cards[id]||[]])),
      calendars:profiles.mode==="guest"?{}:{calendar:{status:'live',events:exampleWeek(dayNow)},work:{status:'live',events:sampleWork(dayNow)}},
      outside:{...temperature,condition:'Partly cloudy'},weather:{enabled:true,coverage:'verified',current:{temperature,condition:'Partly cloudy',
        metrics:[metric('Humidity',Math.round(54+delta*4),'%'),metric('Wind',Math.round(7+delta*3),'mph'),metric('Pressure',30.14,'inHg'),metric('Dew point',43,'°F')]},
        forecast:{status:'live',value:[]},daily:days,alerts:{status:'live',value:[]},daylight:{riseClock:'06:28',setClock:'17:02',startsAtMs:time-60000,expiresAtMs:time+3600000}},
      weatherPresentation:{showWeatherNotices:true,interruptWeatherWarnings:true,weatherChime:false},
      val:Object.fromEntries(active.map(id=>[id,{text:notes[id][(seen.get(id)||0)%notes[id].length],sample:true}])),
      customCards:profiles.mode==="ha"?{power:[{...card('Water heater',1.25,'kW'),powerCircuit:true},{...card('Dryer',0,'W'),powerCircuit:true}]}:{},
      camerasPerPage:6,cameras:profiles.mode!=="ha"?[]:Array.from({length:cameraCount},(_,i)=>({id:'fixture'+(i+1),label:'Illustration · Still '+(i+1),configured:true})),
      powerHistory:profiles.mode==='ha'?{end:time,segments:[Array.from({length:145},(_,i)=>[time-(144-i)*300000,i===144?watts:2.15+.58*Math.sin(i*.11)+.28*Math.cos(i*.32)+(i%47<9?1.3:0)])]}:null,
      video:'',watchVideo:'',warningVideo:'',artwork:null,
      rehearsal:profiles.alert==='normal'?null:{id:'public-preview-'+profiles.alert,kind:profiles.alert,expires:time+3600000}
    };
  }
  // The installed viewer asks for its private map route. In a static demo,
  // only that exact image is translated to original fictional sample art.
  const create=document.createElement.bind(document);
  document.createElement=function(tag,...rest){
    const el=create(tag,...rest);
    if(tag==='video'){
      Object.defineProperty(el,'src',{set(value){
        const match=/^\/camera\/fixture([1-3])$/.exec(value);
        if(match)el.poster='../still'+match[1]+'.svg';
      }});
      el.play=async()=>{if(el.poster)el.onplaying?.();};
    }
    return el;
  };
  const RealImage=window.Image;
  window.Image=function(...args){
    const image=new RealImage(...args);
    const src=Object.getOwnPropertyDescriptor(HTMLImageElement.prototype,'src');
    Object.defineProperty(image,'src',{get(){return src.get.call(image);},
      set(value){src.set.call(image,value==='/roborock/map'?'path.svg':value);}});
    return image;
  };
  window.fetch=(resource)=>{
    if(typeof resource!=='string'||!/^\/api\/viewer(?:\?sample=1)?$/.test(resource))return Promise.reject(new Error('Live network access disabled in this preview'));
    const data=snapshot();
    return Promise.resolve(new Response(JSON.stringify(data),{headers:{'Content-Type':'application/json','Date':new Date(data.serverNow).toUTCString()}}));
  };
  function seedTrend(){
    for(let i=143;i>0;i--){
      const at=Date.now()-300000*i, k=Math.floor(at/300000);
      if(!weatherTrend.has(k))weatherTrend.set(k,[at,58-6*Math.sin(i/31),43-3*Math.sin(i/22),54+10*Math.sin(i/20)]);
    }
    if(typeof comfortHistory==='undefined'||profiles.mode!=='ha')return;
    const time=Date.now();
    for(const [name,base] of [['Indoor',72],['Second indoor temperature',75],['Outdoor temperature',58],['Indoor humidity',44],['Outdoor humidity',54]]){
      let rows=comfortHistory.get(name);
      if(!rows){rows=new Map();comfortHistory.set(name,rows);}
      for(let i=1;i<=23;i++){
        const at=time-i*30*60000+1000;
        if(!rows.has(Math.floor(at/60000)))rows.set(Math.floor(at/60000),{at,value:base+Math.sin(i/3)*2});
      }
    }
  }
  addEventListener('DOMContentLoaded',()=>{
    const mode=document.getElementById('preview-mode'),alert=document.getElementById('preview-alert'),air=document.getElementById('preview-air');
    const sceneChange=new MutationObserver(()=>{
      const id=document.body.dataset.scene;
      if(!notes[id]||id===previous)return;
      previous=id;
      seen.set(id,(seen.get(id)||0)+1);
      if(state?.val?.[id])state.val[id]={text:notes[id][seen.get(id)%notes[id].length],sample:true};
      window.scrollTo(0,0);
    });
    let previous;
    sceneChange.observe(document.body,{attributes:true,attributeFilter:['data-scene']});
    if(document.body.dataset.scene){
      previous=document.body.dataset.scene;
      seen.set(previous,1);
      if(state?.val?.[previous])state.val[previous]={text:notes[previous][1],sample:true};
    }
    mode.value=profiles.mode;
    function sync(){
      document.getElementById('profile-name').textContent={ha:'With HA',standalone:'Standalone',guest:'Guest'}[profiles.mode];
      document.getElementById('air-choice').hidden=profiles.mode!=='ha';
    }
    sync();
    seedTrend();if(scene())render();
    async function change(){
      profiles.mode=mode.value;profiles.alert=alert.value;profiles.air=air.checked;profiles.revision++;
      sync();await refresh();seedTrend();if(scene())render();
    }
    for(const element of [mode,alert,air])element.addEventListener('change',change);
    document.getElementById('guest').addEventListener('change',event=>{event.stopImmediatePropagation();mode.value=event.target.checked?'guest':'ha';change()},true);
    document.addEventListener('change',event=>{if(event.target.id==='scene'){seedTrend();if(scene())render();}});
  });
})();
