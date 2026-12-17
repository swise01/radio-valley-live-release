'use strict';
const demoOrigin=Date.now();
const demoAge=(now)=>Math.floor(Math.max(0,now-demoOrigin)/9000);
const demoStamp=(now)=>new Date(now).toISOString();
function demoWinston(now){
 const frame=demoAge(now)%8,docked=true;
 return {data:{enabled:true,status:'live',phase:docked?'docked':'cleaning',headline:docked?'Docked at home base · sample metrics':'Cleaning the sample floor',room:docked?'Home base':['Living Room','Hallway','Dining Room'][frame%3],roomReportedAt:demoStamp(now),battery:docked?73:94-3*frame,batteryReportedAt:demoStamp(now),lastSeen:demoStamp(now),job:{progress:34+8*frame,elapsed:12+2*frame,area:18+3*frame},dock:{activity:docked?'Mop pads drying':'Dock ready',dryMinutes:docked?38:null,charging:docked},maintenance:{mainBrush:74,filter:38,sensors:9},lastBegin:demoStamp(now-27*3600000),lastEnd:demoStamp(now-26*3600000),lastRun:{elapsed:43,area:51},map:docked?null:{native:true,reportedAt:Math.floor(now/60000)*60}},options:{job:true,dock:true,history:true,maintenance:true,map:true}};
}
function demoExpand(d,now,series){
 const step=demoAge(now),frame=step%8;
 const val=(value,unit)=>({value,unit,status:'live',ageSeconds:0,reportedAt:demoStamp(now)});
 const set=(key,v,u)=>{if(d.fields[key]?.value==null)d.fields[key]=val(v,u)};
 const boot=(offset)=>demoStamp(now-offset*3600000);
 for(const [k,v,u] of [
  ['gust',5+frame*.7,'mph'],['direction',70+10*frame,'°'],['uv',0,''],['service_amps',13.2+frame*.6,'A'],['leg1_amps',8.1+frame*.33,'A'],['leg2_amps',5.1+frame*.27,'A'],['leg1_v',120.3,'V'],['leg2_v',120.7,'V'],['service_v',241,'V'],
  ['today',18.1+frame*.1,'kWh'],['cycle',243+frame*.4,'kWh'],['cost_today',3.44,'$'],
  ['ecobee_temp',71+frame*.15,'°F'],['ecobee_humidity',42+frame%4,'%'],['ecobee_heat_target',68,'°F'],['ecobee_cool_target',74,'°F'],['attic_temp',52+frame*.3,'°F'],['attic_humidity',53+frame%5,'%'],['hvac_action',frame<4?'heating':'idle',''],['hvac_mode','heat',''],['attic_relay','off',''],['dehumidifier_running','off',''],
  ['storage_free',1250,'GB'],['ha_disk_free',42,'GB'],['ha_disk_total',64,'GB'],['ha_last_boot',boot(76),''],['storage_uptime',boot(261),''],['elite_status','online',''],['opti_status','online',''],['r730_status','offline',''],['elite_disk_used',36,'GiB'],['elite_disk_total',116,'GiB'],['opti_disk_used',88,'GiB'],['opti_disk_total',236,'GiB'],['elite_boot',boot(131),''],['opti_boot',boot(42),''],['ha_reachability','online',''],['truenas_reachability','online',''],
  ['water_today',126+frame*3,'gal'],['water_month',3281+frame*3,'gal'],['water_total',18930+frame*3,'gal'],['water_register',18930+frame*3,'gal'],['flow',frame%2===0?0:1.4,'gpm'],['gas_today',19+frame*.6,'ft³'],['gas_month',880+frame*.6,'ft³'],['gas_total',679660+frame*.6,'ft³'],['gas_flow',0,'ft³/min'],['alarm','armed_home',''],['lock','locked',''],['door','off','']
 ])set(k,v,u);
 const vessel=(status,watts,minutes,extra={})=>({status,watts,statusAgeSeconds:0,...(status==='running'?{startedAt:demoStamp(now-minutes*60000)}:{lastFinishedAt:demoStamp(now-42*60000)}),...extra});
 d.laundry={status:'live',washer:frame<6?vessel('running',frame>3?410:198,14+frame,{finalSpin:frame>3}):vessel('idle',0,0),dryer:vessel('idle',0,0,{putAway:{status:frame<5?'awaiting':'confirmed'}})};
 d.cost={estimateRatePerKwh:.19};d.sourceAges={homeAssistantSeconds:0};
 d.ups=[['Home Assistant',99,38],['TrueNAS',98,31],['Network',100,74]].map(([name,charge,min],i)=>({name,mode:val('OL'),charge:val(charge),runtime:val(min*60),load:val(18+i*8),inputVoltage:val(120.5+i*.2),batteryVoltage:val(27.2),estimatedWatts:58+i*21}));
 d.network={status:'live',wan:[{name:'Fiber',status:'up',role:'Primary'},{name:'Starlink',status:'up',role:'Standby'},{name:'WAN 3 Hotspot',status:'not_present'}],clients:{total:22,wired:8,wireless:14},throughput:{downloadMbps:16+frame*3,uploadMbps:2.6+frame*.33},routerSpeedTest:{status:'valid',testedAt:demoStamp(now-2400000),downloadMbps:802,uploadMbps:926}};
 d.security={alertStatus:'live',alertActive:false};d.securityDetails={contacts:[{name:'Sample door',kind:'door',value:'off'},{name:'Sample window',kind:'window',value:'off'},{name:'Sample lock',kind:'lock',value:'locked'}],flood:val('off'),freeze:val('off')};
 d.stormAlerts={status:'live',nwsStatus:'live',items:[]};d.r730Chassis={status:'live',power:'off',sampledAt:demoStamp(now)};
 d.climateHistory={status:'live',ageSeconds:0,series:[{name:'Indoor',points:series(71,1.5)},{name:'Attic',points:series(53,6)}]};
 d.powerHistory={status:'live',points:series(d.fields.power.value||2500,855)};
 d.utilityBilling={water:{label:'Sample water bill',headline:'$58.45',periodLabel:'Fictional cycle',basis:'Demo estimate'},gas:{label:'Sample gas bill',headline:'$34.20',periodLabel:'Fictional cycle',basis:'Demo estimate'}};
 const row=approvedReplay[step%approvedReplay.length];
 const stamp=demoStamp(now);
 const replay=x=>({...x,ageSeconds:0,reportedAt:stamp,source:'Recorded demo snapshot'});
 if(row){
  for(const [name,value] of Object.entries(row.extras||{})){
   if(name==='network')d.network={...d.network,...value};
   else if(name==='weather')d.weather={...d.weather,...value};
   else if(name==='tempestHistory'&&value.points?.length)d.tempestHistory={...d.tempestHistory,...value};
   else if(name==='climateHistory'&&value.series?.length)d.climateHistory=value;
   else if(name==='powerHistory'&&(value.demand?.length||value.points?.length||value.series?.length))d.powerHistory={...d.powerHistory,...value};
   else if(['r730Chassis','daylight','tingPower','airComfort'].includes(name))d[name]={...d[name],...value};
   else if(name==='utilityBilling')for(const key of ['water','gas'])if(value[key])d.utilityBilling[key]={...d.utilityBilling[key],...value[key]};
  }
  for(const [key,r] of Object.entries(row.fields))d.fields[key]=replay(r);
  if(row.laundry){
   for(const k of ['washer','dryer'])if(row.laundry[k])d.laundry[k]={...row.laundry[k],statusAgeSeconds:0};
  }
  if(row.ups)d.ups=row.ups.map((u,i)=>({name:'UPS '+(i+1),...Object.fromEntries(Object.entries(u).map(([k,x])=>[k,replay(x)]))}));
  if(row.forecastDays)d.forecast={status:'live',days:row.forecastDays.map((day,i)=>({...day,date:new Date(now+i*86400000).toISOString().slice(0,10),condition:day.shortForecast||'Not available'}))};
 }
 const holdValue=(key,value,unit)=>{if(d.fields[key]?.value==null)d.fields[key]=val(value,unit)};
 for(const [key,value,unit] of [
  ['rain',0,'in'],['esp_daily_kwh',.9,'kWh'],['cooling',2.1,'kWh'],['laundry',.8,'kWh'],['range',1.4,'kWh'],
  ['nick_month',27.2,'kWh'],['continuous','off',''],['truenas_reachability',100,'%'],['opti_reachability',99.9,'%'],['r730_reachability',96.8,'%']
 ])holdValue(key,value,unit);
 if(d.fields.rain?.value!=null&&!d.fields.rain.reportedAt)d.fields.rain.reportedAt=stamp;
 for(const [name,days] of [['elite',2],['opti',1],['r730',3]])holdValue(name+'_last_backup',demoStamp(now-days*86400e3),'');
 d.cost.lastBillAmountDue??=132.74;
 d.airComfort={...(d.airComfort||{})};for(const [k,v] of Object.entries({co2:514,pm:4,roomRh:43,voc:85}))d.airComfort[k]??=v;
 d.tingPower={online:true,fresh:true,status:'live',voltage:120.2,rangeLow:118.9,rangeHigh:121.6,rangeSampleCount:18,...(d.tingPower||{})};
 d.tingPower.online??=true;d.tingPower.voltage??=120.2;
 const n=d.network||(d.network={});
 const withRows=(rows,names)=>names.map((name,i)=>({name,status:'up',bootAt:demoStamp(now-(i+2)*86400e3),...(rows||[]).find(x=>x&&x.name===name)}));
 n.devices=withRows(n.devices,['Gateway','U7 Pro XG','U7 Pro Outdoor','Central PoE']);
 n.resolvers=withRows(n.resolvers,['Control','Sentinel','Elite']);
 n.apRates={...(n.apRates||{})};
 for(const [name,downMbps,upMbps] of [['U7 Pro XG',15.4,2.1],['U7 Pro Outdoor',5.2,.8]])n.apRates[name]={status:'live',downMbps,upMbps,...(n.apRates[name]||{})};
 d.healthChecks={immich:{status:'up',ageSeconds:7},...(d.healthChecks||{})};
 for(const [i,service] of ['plex','dns1','dns2','dns3'].entries()){
  holdValue('health_'+service+'_status','up','');holdValue('health_'+service+'_ms',3+i,'ms');holdValue('health_'+service+'_heartbeat',demoStamp(now),'');
 }
 if(Array.isArray(demoDemandReplay)&&demoDemandReplay.length>1){
  d.powerHistory={...d.powerHistory,status:'live',ageSeconds:0,demand:demoDemandReplay.map(([seconds,kw])=>[demoStamp(now-seconds*1000),kw]),daily:demoDailyReplay};
 }
 return d;
}
