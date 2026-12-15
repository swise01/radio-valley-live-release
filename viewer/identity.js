'use strict';
// Presentation only: consume already-filtered public readings; never generate live observations.
const fictionalWeather={
 temperature:{value:63,unit:'°F',source:'Fictional sample station'},
 condition:'Partly cloudy',conditionSource:'Fictional sample station',
 metrics:[['Humidity',58,'%'],['Wind',6,'mph'],['Direction',315,'°'],['Gust',12,'mph'],['Pressure',30.12,'inHg'],['Dew point',48,'°F'],['Feels like',62,'°F']].map(([label,value,unit])=>({label,value,unit,source:'Fictional sample'})),
};
const fictionalDays=[['Today',68,47,'Mostly sunny',5],['Day 2',66,49,'Partly cloudy',10],['Day 3',64,51,'Cloudy',25],['Day 4',60,50,'Showers',80],['Day 5',62,46,'Rain likely',55],['Day 6',65,45,'Partly cloudy',15],['Day 7',69,48,'Sunny',5]].map(([label,high,low,dayText,rain])=>({label,high,low,dayText,rain}));
function renderWeatherIdentity(host,current,days,status,sample,daylight){
 const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e};
 const reading=(v,u)=>v!=null?String(v)+(u==='°F'||u==='°C'||u==='%'||u==='°'?u:u?' '+u:''):'Unavailable';
 const source=(item)=>[item?.source,item?.at?'Observed '+clockText(new Date(item.at)):null].filter(Boolean).join(' · ');
 const wrap=el('div','identity-weather-content');
 const top=el('div','rvl-weather-current');
 const hero=el('div','rvl-weather-hero');
 hero.append(el('div','weather-reading',reading(current?.temperature?.value,current?.temperature?.unit)),
   el('div','weather-condition',current?.condition||'Current conditions'),
   el('p','weather-note',source(current?.temperature)||'Temperature unavailable'));
 if(current?.conditionSource&&current.conditionSource!==current.temperature?.source)
   hero.append(el('p','weather-note',source({source:current.conditionSource,at:current.conditionAt})));
 if(!sample&&current?.nwsEnabled&&current.observationStatus!=='live')hero.append(el('p','weather-note',current.observationStatus==='stale'?'NWS station observation stale':'NWS station observation unavailable'));
 if(daylight?.riseClock&&daylight?.setClock)hero.append(el('p','weather-note','Sunrise '+scheduleTime(daylight.riseClock)+' · Sunset '+scheduleTime(daylight.setClock)));
 const metrics=el('div','rvl-weather-metrics');
 for(const item of current?.metrics??[]){
   const tile=el('article','glass rvl-weather-metric');
   tile.append(el('b','',item.label),el('strong','',reading(item.value,item.unit)),el('small','',source(item)));metrics.append(tile);
 }
 if(!metrics.childElementCount)metrics.append(el('p','weather-note','Additional observations unavailable.'));
 top.append(hero,metrics);wrap.append(top);
 const heading=el('div','rvl-forecast-heading');
 heading.append(el('h3','','Seven-day forecast'),el('small','',sample?'Fictional outlook · not a weather report':'National Weather Service point forecast · '+days.length+' available day'+(days.length===1?'':'s')));
 wrap.append(heading);
 if(days.length){
   const grid=el('div','rvl-forecast-grid');
   for(const day of days){
     const tile=el('article','glass rvl-forecast-card');
     tile.append(el('b','',day.label),el('strong','','H '+(day.high==null?'—':day.high+'°')+' · L '+(day.low==null?'—':day.low+'°')));
     if(day.dayText)tile.append(el('p','',day.dayText));
     if(day.nightText&&day.nightText!==day.dayText)tile.append(el('p','','Night: '+day.nightText));
     if(day.rain!=null)tile.append(el('small','','Peak rain chance '+day.rain+'%'));
     grid.append(tile);
   }
   wrap.append(grid);
 }else wrap.append(el('p','weather-note',status==='stale'?'Forecast stale · awaiting a fresh NWS forecast':'Forecast unavailable · confirm a supported U.S. location in Setup.'));
 host.replaceChildren(wrap);host.hidden=false;
}
function identityReadingGrid(row, readings, host, blocked){
 if(blocked||!row||!['weather','power'].includes(row.id))return;
 if(row.id==='weather'){
  const weather=state?.weather;
  const sample=demo||(!weather?.enabled&&!state?.linkedHA&&state?.sampleReadings);
  if(sample||weather?.enabled||weather?.current?.metrics?.length){
   renderWeatherIdentity(host,sample?fictionalWeather:weather.current??{},sample?fictionalDays:weather.daily??[],weather?.forecast?.status,sample,sample?{riseClock:'06:18',setClock:'17:42'}:weather.daylight);
   return;
  }
  if(!readings.length)return;
  const lead=readings.find(x=>x.label==='Outside'||x.layout==='lead'||x.label==='Today');
  if(!lead)return;
  const wrap=document.createElement('div');wrap.className='identity-weather-layout rvl-weather-current';
  const hero=card(lead);hero.classList.add('rvl-weather-hero');hero.querySelector('strong')?.classList.add('weather-reading');
  const rest=document.createElement('div');rest.className='rvl-weather-metrics';
  for(const item of readings.filter(x=>x!==lead)){const tile=card(item);tile.classList.add('glass','rvl-weather-metric');rest.append(tile);}
  if(!rest.childElementCount)wrap.classList.add('identity-single');
  wrap.append(hero,rest);host.replaceChildren(wrap);
 }else if(readings.length){
  const details=document.createElement('div');details.className='identity-power-details power-grid';
  for(const item of readings){
   const tile=card(item);tile.classList.add('glass','panel');tile.querySelector('h2')?.classList.add('panel-title');
   if(item.layout==='lead'||item.label==='Demand'||item.label==='Whole-home draw')tile.querySelector('strong')?.classList.add('big-number');
   details.append(tile);
  }
  host.replaceChildren(details);
 }
}
