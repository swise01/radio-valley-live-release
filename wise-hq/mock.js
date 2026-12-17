window.RVL_PREVIEW_VAL=true;
const approved={"outdoor": [34.25, null], "tempest_humidity": [87.7, null], "gust": [null, null], "wind": [0.0, null], "dew_point": [31.11, null], "pressure": [1006.1, null], "rain": [0.0, null], "power": [3117.75, null], "feels_like": [34.25, null], "Home Assistant": 48.3, "TrueNAS": 116.0, "OptiProx": null, "EliteProx": null, "days": [], "demandTrend": [4.084, 4.426, 6.387, 5.769, 3.427, 3.269, 3.126, 3.152, 3.175, 3.137, 4.096, 3.89, 3.824, 3.801, 3.794, 3.722, 4.205, 3.988, 3.698, 3.112, 3.233, 3.668, 4.065, 3.47, 3.21, 3.164, 3.94, 4.084, 3.972, 2.571, 2.681, 2.689, 2.723, 2.762, 3.515, 3.403, 2.637, 2.764, 3.213, 3.184, 3.357, 2.835, 2.593, 2.465, 2.297, 2.168, 2.685, 2.869, 2.755, 2.783, 3.402, 3.301, 3.287, 3.229, 3.233, 4.478, 7.044, 3.191, 3.15, 3.105, 3.169, 3.179, 2.813, 2.754, 2.807, 2.777, 2.804, 2.832, 3.478, 3.518, 3.665, 3.688, 3.564, 3.56, 2.526, 2.241, 2.138, 2.339, 2.233, 2.384, 2.723, 2.495, 3.328, 3.258, 2.875, 2.855, 2.393, 2.107, 2.214, 2.213, 2.161, 2.374, 2.751, 2.252, 2.227, 2.232, 2.196, 2.705, 2.491, 2.272, 2.821, 2.812, 3.361, 4.07, 3.413, 2.636, 2.28, 2.214, 2.166, 2.45, 3.059, 2.479, 2.348, 2.152, 2.262, 2.46, 6.327, 7.42, 3.932, 2.498, 2.412, 2.642, 2.884, 2.838, 3.283, 3.032, 2.545, 5.072, 4.869, 3.181, 3.664, 3.135, 2.853, 2.64, 2.23, 2.168, 2.795, 3.362, 3.54, 4.69, 3.855, 3.723, 3.656, 3.362]};
window.fetch=async resource=>{
 if(typeof resource==='string'&&resource==='api/camera/winston/state?mode=household')
  return new Response(JSON.stringify(demoWinston(Date.now())),{headers:{"Content-Type":"application/json"}});
 if(typeof resource!=="string"||!resource.startsWith("api/current?"))throw new Error("Offline preview");
 const stamp=new Date().toISOString();const fields={};
 for(const [key,tuple] of Object.entries(approved))if(Array.isArray(tuple)&&tuple.length===2&&typeof tuple[0]==="number")fields[key]={value:tuple[0],unit:tuple[1],status:"live",ageSeconds:0,at:stamp};
 fields.condition={value:"partly-cloudy",status:"live",ageSeconds:0};
 fields.power??={value:null,status:"unavailable"};
 const baseDays=(approved.days?.length?approved.days:[[49,30],[51,31],[48,33],[55,40],[58,45],[54,41],[55,39]].map(([highF,lowF],i)=>({highF,lowF,precipChance:i===4?65:10,shortForecast:i===4?'Rain showers':'Partly cloudy'})));
 const days=baseDays.map((day,i)=>({...day,highF:day.highF??day.high,lowF:day.lowF??day.low,date:new Date(Date.now()+i*86400000).toISOString().slice(0,10),dayText:i%2?"Partly cloudy":"Mostly clear",condition:i%2?"Partly cloudy":"Mostly clear"}));
 const temp=(fields.outdoor.value||35),rh=(fields.tempest_humidity?.value||80),dew=(fields.dew_point?.value||28);
 const series=(base,amplitude)=>Array.from({length:145},(_,i)=>[new Date(Date.now()-(144-i)*600000-500).toISOString(),+(base+amplitude*Math.sin(i/20)*(144-i)/144).toFixed(1)]);
 const at=(days,hour)=>{const d=new Date();d.setDate(d.getDate()+days);d.setHours(hour,0,0,0);return d.toISOString()};
 const events=[['Library visit',0,19],['Pancake breakfast',2,9],['Family game night',3,18],['Pick up supplies',5,16],['Movie night',6,19]].map(([summary,day,h])=>({summary,title:summary,start:at(day,h),end:at(day,h+1),allDay:false}));
 const shifts=[{start:at(1,5),end:at(1,13),loads:4,routeStops:[{name:'Cedar Grove Farm',loads:2,scheduledLoadStart:'06:15'},{name:'Bluebird Ridge Farm',loads:2,scheduledLoadStart:'09:30'}]},{start:at(2,6),end:at(2,14),loads:3,routeStops:[{name:'Hickory Run Farm',loads:3,scheduledLoadStart:'07:15'}]}];
 const order=['now','weather','climate','safety','cameras','family','work','power','water','ups','systems','laundry','winston'];
 const enabled=Object.fromEntries(order.map(x=>[x,true]));
 const weatherStep=[0,.35,-.25,.7,-.4,.15][Math.floor(Date.now()/9000)%6];
 if(fields.outdoor?.value!=null)fields.outdoor.value=+(fields.outdoor.value+weatherStep).toFixed(1);
 if(fields.power?.value!=null)fields.power.value=+(fields.power.value+weatherStep*155).toFixed(1);
 if(fields.tempest_humidity?.value!=null)fields.tempest_humidity.value=Math.min(100,Math.max(0,Math.round(fields.tempest_humidity.value+weatherStep*5)));
 if(fields.wind?.value!=null)fields.wind.value=Math.max(0,+(fields.wind.value+(Math.floor(Date.now()/9000)%4)*.65).toFixed(1));
 return new Response(JSON.stringify(demoExpand({now:stamp,generatedAt:stamp,status:"live",serverNowMs:Date.now(),buildId:"00000000000000000000",bootId:"private-preview",ups:[],controls:{guestRequired:false,enabled,order},fields,weather:{observationAgeSeconds:0,stationHeartbeatSeconds:0},forecast:{days,status:"live"},tempestHistory:{status:"live",points:series(temp,9),dewPoints:series(dew,4),humidityPoints:series(rh,8)},family:{calendar:{status:"live",events,total:events.length}},work:{status:"live",sample:true,shifts},guest:false},Date.now(),series)),{headers:{"Content-Type":"application/json"}});
};