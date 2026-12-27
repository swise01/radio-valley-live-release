'use strict';
// Resolve bundled art beside this script, not relative to a paired display document.
const conditionArtRoot=new URL('art/weather-current/',document.currentScript?.src||document.baseURI);
// Presentation only: consume already-filtered public readings; never generate live observations.
const fictionalWeather={
 temperature:{value:63,unit:'°F',source:'Fictional sample station'},
 condition:'Partly cloudy',conditionSource:'Fictional sample station',
 metrics:[['Humidity',58,'%'],['Wind',6,'mph'],['Direction',315,'°'],['Gust',12,'mph'],['Pressure',30.12,'inHg'],['Dew point',48,'°F'],['Feels like',62,'°F']].map(([label,value,unit])=>({label,value,unit,source:'Fictional sample'})),
};
const fictionalDays=[['Today',68,47,'Mostly sunny',5],['Day 2',66,49,'Partly cloudy',10],['Day 3',64,51,'Cloudy',25],['Day 4',60,50,'Showers',80],['Day 5',62,46,'Rain likely',55],['Day 6',65,45,'Partly cloudy',15],['Day 7',49,29,'Sunny',5]].map(([label,high,low,dayText,rain])=>({label,high,low,dayText,rain}));
const forecastCloud='M6.5 18a4 4 0 1 1 .8-7.9 5.3 5.3 0 0 1 10.2 1.2A3.4 3.4 0 1 1 18 18Z';
const forecastSmallCloud='M6 14.8a3.7 3.7 0 1 1 .9-7.3 4.8 4.8 0 0 1 9.3 1.4A3 3 0 1 1 18 14.8Z';
const forecastIcons=Object.freeze({
 clear:['M12 1.8v2.5M12 19.7v2.5M1.8 12h2.5M19.7 12h2.5M4.8 4.8l1.7 1.7m11 11 1.7 1.7m0-14.4-1.7 1.7m-11 11-1.7 1.7','M16.2 12a4.2 4.2 0 1 1-8.4 0 4.2 4.2 0 0 1 8.4 0Z'],
 partly:['M5 2.4v2M1.5 6h2m4.1-2.4L9 2.2M3 10l-1.4 1.4M4 9a3.5 3.5 0 0 1 6.6-1.5',forecastCloud],
 cloudy:[forecastCloud,'M3 20.9h13'],
 rain:[forecastSmallCloud,'M8 17.5 6.5 21m6.3-3.5L11.3 21m6.3-3.5L16.1 21'],
 snow:[forecastSmallCloud,'M6.8 17.2v4.2m-1.9-3.2 3.8 2.2m0-2.2-3.8 2.2m7.2-3.2v4.2m-1.9-3.2 3.8 2.2m0-2.2-3.8 2.2m7.2-3.2v4.2m-1.9-3.2 3.8 2.2m0-2.2-3.8 2.2'],
 thunder:[forecastSmallCloud,'M13.4 15l-3.2 4h3l-2.6 3.6'],
 mixed:[forecastSmallCloud,'M8 17.4 6.5 21m8.1-3.8v4.2m-1.9-3.2 3.8 2.2m0-2.2-3.8 2.2']
});
function forecastIconKind(value){
 if(typeof value!=='string')return null;
 const s=value.toLowerCase().trim();
 const snow=/\b(?:snow(?:y|fall)?|flurr(?:y|ies)|blizzard)\b/.test(s);
 const rain=/\b(?:rain(?:y|fall)?|drizzle|sprinkles?)\b/.test(s);
 if(/\b(?:wintry mix|winter(?:y)? mix|mixed precipitation|sleet|ice pellets|freezing (?:rain|drizzle)|rain\/snow|snow\/rain)\b/.test(s)||(snow&&rain))return 'mixed';
 if(/\b(?:thunder(?:storms?)?|t-?storms?)\b/.test(s))return 'thunder';
 if(snow)return 'snow';
 if(rain||/\b(?:showers?)\b/.test(s))return 'rain';
 if(/\b(?:partly (?:sunny|cloudy|clear)|mostly (?:sunny|clear))\b/.test(s))return 'partly';
 if(/\b(?:cloudy|overcast)\b/.test(s))return 'cloudy';
 if(/\b(?:sunny|clear)\b/.test(s)&&!/\bclearing\b/.test(s))return 'clear';
 return null;
}
function forecastSvg(className,box,paths){
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
 svg.setAttribute('class',className);svg.setAttribute('viewBox',box);svg.setAttribute('aria-hidden','true');svg.setAttribute('focusable','false');
 for(const d of paths){const path=document.createElementNS(ns,'path');path.setAttribute('d',d);svg.append(path)}
 return svg;
}
const weatherTrend=new Map();
function currentIcon(condition,large=false){
 const kind=forecastIconKind(condition);
 return kind?forecastSvg('rvl-forecast-icon icon-'+kind+(large?' rvl-current-icon':''),'0 0 24 24',forecastIcons[kind]):null;
}
function currentWeatherArt(condition){
 const n=String(condition||'').toLowerCase();
 const named=/clear[- ]night|(?:clear|fair).*night/.test(n)?'night':/hail/.test(n)?'hail':/fog|mist/.test(n)?'fog':/wind/.test(n)?'wind':/heavy rain|pouring/.test(n)?'heavyRain':null;
 const phase=forecastIconKind(n);
 const key=named||({clear:'sunny',partly:'partly',cloudy:'cloudy',rain:'rain',thunder:'thunder',snow:'snow',mixed:'mix'})[phase];
 if(!key)return currentIcon(condition,true);
 const slot=document.createElement('span');slot.className='rvl-weather-art-slot';
 const img=document.createElement('img');img.className='rvl-weather-current-art';img.dataset.weatherArt=key;img.alt='';img.decoding='async';
 img.addEventListener('error',()=>{const fallback=currentIcon(condition,true);if(fallback)slot.replaceChildren(fallback);else slot.remove();},{once:true});
 img.src=new URL(key+'.webp',conditionArtRoot).href;slot.append(img);return slot;
}
function preferredTemperatureUnit(){return state?.temperatureUnit==='C'?'°C':'°F';}
function convertTemperature(value,from,to=preferredTemperatureUnit()){
 if(!Number.isFinite(value)||!['°F','°C'].includes(from)||!['°F','°C'].includes(to) )return value;
 return Math.round((from===to?value:from==='°C'?value*1.8+32:(value-32)/1.8)*10)/10;
}
function displayTemperatureEntry(entry){
 if(!entry||typeof entry!=='object')return entry;
 if(Array.isArray(entry)){
   const row=[...entry],m=/^(-?\d+(?:\.\d+)?)\s*(°[CF])$/.exec(String(row[1]));
   if(m)row[1]=String(convertTemperature(Number(m[1]),m[2]))+' '+preferredTemperatureUnit();
   return row;
 }
 if(['°F','°C'].includes(entry.unit)&&Number.isFinite(Number(entry.value))&&entry.value!==null&&entry.value!==''){
   return {...entry,value:convertTemperature(Number(entry.value),entry.unit),unit:preferredTemperatureUnit()};
 }
 return entry;
}
function renderWeatherMasthead(current,allowed){
 const el=document.getElementById('weatherMasthead');if(!el)return;
 const t=displayTemperatureEntry(current?.temperature),icon=currentIcon(current?.condition);
 el.hidden=!allowed||!Number.isFinite(t?.value);
 el.replaceChildren();
 if(el.hidden)return;
 el.append(document.createTextNode(String(t.value)+(t.unit||'')));
 if(icon)el.append(icon);
}
function observeWeatherTrend(current){
 const t=current?.temperature, m=current?.metrics||[];
 const dp=m.find(x=>x.label==='Dew point'),rh=m.find(x=>x.label==='Humidity');
 const at=Date.parse(t?.at),now=Date.now();
 if(!Number.isFinite(at)||now-at>3*3600000||at>now+5000||!Number.isFinite(t?.value)||!['°F','°C'].includes(t.unit))return;
 const same=x=>Number.isFinite(Date.parse(x?.at))&&Math.abs(Date.parse(x.at)-at)<=15*60000;
 const fahrenheit=x=>x.unit==='°C'?x.value*1.8+32:x.value;
 weatherTrend.set(Math.floor(at/300000),[at,fahrenheit(t),same(dp)&&Number.isFinite(dp.value)&&['°F','°C'].includes(dp.unit)?fahrenheit(dp):null,same(rh)&&Number.isFinite(rh.value)&&rh.unit==='%'&&rh.value>=0&&rh.value<=100?rh.value:null]);
 for(const [k,v] of weatherTrend)if(v[0]<now-12*3600000)weatherTrend.delete(k);
}
function renderWeatherTrend(el,sample){
 const times=Array.from(weatherTrend.values()).sort((a,b)=>a[0]-b[0]);
 const rows=sample?[[0,39,34,84],[1,42,36,82],[2,47,36,68],[3,56,39,54],[4,61,43,53],[5,58,44,60],[6,50,43,77]]:times;
 const section=el('section','rvl-observed-trend');section.append(el('h3','','Temperature, dew point & humidity'));
 if(rows.length<2){section.append(el('small','','Waiting for enough recent readings in this browser session.'));return section;}
 const svg=forecastSvg('rvl-trend-svg','0 0 800 104',[]);svg.setAttribute('preserveAspectRatio','none');
 const values=rows.flatMap(row=>[row[1],row[2]]).filter(Number.isFinite);
 const low=Math.min(...values)-2,high=Math.max(...values)+2,first=rows[0][0],last=rows.at(-1)[0];
 const xpos=at=>18+(at-first)*764/Math.max(1,last-first);
 const ypos=v=>88-(v-low)*72/(high-low);
 const ns='http://www.w3.org/2000/svg';
 for(const row of rows){if(!Number.isFinite(row[3]))continue;const bar=document.createElementNS(ns,'rect');const width=Math.min(42,420/rows.length);bar.setAttribute('x',xpos(row[0])-width/2);bar.setAttribute('y',97-row[3]*.72);bar.setAttribute('width',width);bar.setAttribute('height',row[3]*.72);bar.setAttribute('class','rvl-rh-bar');svg.append(bar);}
 for(const [key,cls] of [[1,'rvl-temp-line'],[2,'rvl-dew-line']]){
  let path='',open=false,previous=null;
  for(const row of rows){if(!Number.isFinite(row[key])){open=false;continue;}if(!sample&&previous!==null&&row[0]-previous>1800000)open=false;path+=(open?' L':'M')+xpos(row[0])+','+ypos(row[key]);open=true;previous=row[0];}
  const line=document.createElementNS(ns,'path');line.setAttribute('class',cls);line.setAttribute('d',path);svg.append(line);
 }
 section.append(svg,el('small','','Solid: temperature ('+preferredTemperatureUnit()+') · Dashed: dew point ('+preferredTemperatureUnit()+') · Bars: relative humidity (%) · '+(sample?'Fictional sample':'Observed this browser session')));
 return section;
}

function weatherMotionKind(description, fahrenheit, daytime){
  const s=typeof description==='string'?description.trim().toLowerCase():'';
  if(!s)return '';
  if(/\b(?:freezing (?:rain|drizzle)|ice storm|glaze)\b/.test(s))return 'ice';
  if(/\b(?:thunder(?:storms?)?|t-?storms?|lightning)\b/.test(s))return 'thunder';
  const rain=/\b(?:rain|rainy|rainfall|drizzle|sprinkles?)\b/.test(s);
  const snow=/\b(?:snow|snowy|snowfall|flurr(?:y|ies)|blizzard)\b/.test(s);
  if((rain&&snow)||/\b(?:sleet|hail|ice pellets|wint(?:er|ry) mix|mixed precipitation)\b/.test(s))return 'mixed';
  if(snow)return 'snow';
  if(rain||/\bshowers?\b/.test(s))return 'rain';
  if(/\b(?:fog|foggy|mist|misty|haze)\b/.test(s))return 'fog';
  if(/\b(?:windy|breezy|gusty|high winds)\b/.test(s))return 'wind';
  const sun=/\b(?:sunny|clear|fair)\b/.test(s);
  if(/\b(?:hot|excessive heat)\b/.test(s)||(sun&&daytime!==false&&Number.isFinite(fahrenheit)&&fahrenheit>=95&&fahrenheit<=135))return 'heat';
  if(/\bpartly (?:sunny|cloudy|clear)\b|\bmostly sunny\b/.test(s))return 'partly';
  if(/\b(?:cloudy|overcast)\b/.test(s))return 'cloudy';
  if(sun)return daytime===false||(/\bclear\b/.test(s)&&daytime!==true)?'night':'sunny';
  return '';
}
function animateForecastTile(tile,day,status,sample){
 if(!document.body.hasAttribute('data-weather-motion')||(!sample&&status!=='live'))return;
 const daytime=Boolean(day.dayText);
 const text=day.dayText||day.nightText;
 const kind=weatherMotionKind(text,daytime?day.high:day.low,daytime);
 if(!kind)return;
 tile.dataset.rvlMotion=kind;
 const layer=document.createElement('span');layer.className='rvl-forecast-motion';layer.setAttribute('aria-hidden','true');
 layer.style.setProperty('--rvl-motion-offset',-Math.round(performance.now())+'ms');
 if(kind==='rain'||kind==='heat'){const detail=document.createElement('span');detail.className='rvl-fc-detail';layer.append(detail)}
 tile.prepend(layer);
}
function renderWeatherIdentity(host,current,days,status,sample,daylight){
 const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e};
 const reading=(v,u)=>{const x=displayTemperatureEntry({value:v,unit:u});return x.value!=null?String(x.value)+(x.unit==='°F'||x.unit==='°C'||x.unit==='%'||x.unit==='°'?x.unit:x.unit?' '+x.unit:''):'Unavailable';};
 const source=(item)=>[item?.source,item?.at?'Observed '+clockText(new Date(item.at)):null].filter(Boolean).join(' · ');
 const wrap=el('div','identity-weather-content');
 const top=el('div','rvl-weather-current');
 const hero=el('div','rvl-weather-hero');
 const lead=el('div','rvl-current-reading');const conditionsIcon=currentWeatherArt(current?.condition);const hasTemperature=Number.isFinite(current?.temperature?.value);lead.append(el('div',hasTemperature?'weather-reading':'weather-reading-unavailable',hasTemperature?reading(current.temperature.value,current.temperature.unit):'Temperature unavailable'));if(conditionsIcon)lead.append(conditionsIcon);
 hero.append(lead,
   el('div','weather-condition',current?.condition||'Current conditions'),
   el('p','weather-note',source(current?.temperature)||'Temperature unavailable'));
 if(!sample&&current?.temperatureNotice)hero.append(el('p','weather-note',current.temperatureNotice));
 if(!sample&&current?.metricNotice)hero.append(el('p','weather-note',current.metricNotice));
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
 wrap.append(renderWeatherTrend(el,sample));
 const heading=el('div','rvl-forecast-heading');
 heading.append(el('h3','','Seven-day forecast'),el('small','',sample?'Fictional outlook · not a weather report':'National Weather Service point forecast · '+days.length+' available day'+(days.length===1?'':'s')));
 wrap.append(heading);
 if(days.length){
   const grid=el('div','rvl-forecast-grid');
   for(const day of days){
     const tile=el('article','glass rvl-forecast-card');
     tile.append(el('b','',day.label),el('strong','','H '+(day.high==null?'—':Math.round(convertTemperature(day.high,'°F'))+preferredTemperatureUnit())+' · L '+(day.low==null?'—':Math.round(convertTemperature(day.low,'°F'))+preferredTemperatureUnit())));
     const low=day.low,icon=currentIcon(day.dayText||day.nightText);
     if(icon){
       const placement=el('span','rvl-forecast-art');
       placement.append(icon);tile.classList.add('rvl-forecast-with-art');
       tile.append(placement);
     }
     if((sample||status==='live')&&Number.isFinite(low)&&low>=-100&&low<32){
       tile.classList.add('rvl-frost-edge');
       const frost=forecastSvg('rvl-forecast-frost','0 0 120 11',[
         'M0 0H120V3L113 2l-2 3-2-1-1 6-2-7-5 1-4-2-8 2-1 3-2-4-7 1-7-2-2 2-2-1-1 4-2-5-8 2-3-1-2 3-1-4-5 1-1 7-2-6-4-2-8 2-4-1-2 4-2-5-8 1-3 2-4-3-4 1Z','M0 1h120']);
       frost.setAttribute('preserveAspectRatio','none');
       tile.prepend(frost);tile.append(el('small','rvl-frost-marker','Below freezing'));
     }
     if(day.dayText)tile.append(el('p','',day.dayText));
     if(day.nightText&&day.nightText!==day.dayText)tile.append(el('p','','Night: '+day.nightText));
     if(day.rain!=null)tile.append(el('small','','Peak rain chance '+day.rain+'%'));
     animateForecastTile(tile,day,status,sample);
     grid.append(tile);
   }
   wrap.append(grid);
 }else wrap.append(el('p','weather-note',status==='stale'?'Forecast stale · awaiting a fresh NWS forecast':'Forecast unavailable · confirm a supported U.S. location in Setup.'));
 host.replaceChildren(wrap);host.hidden=false;
}
// Browser-session chart: validated observations, never reconstructed history.
const comfortSeries={
 temperature:[['Indoor','Indoor','#8ce4ff',false],['Second indoor temperature','Second indoor','#ffc78c',false],['Outdoor temperature','Outdoor','#a6e8a5',true]],
 humidity:[['Indoor humidity','Indoor','#91e4ff',false],['Outdoor humidity','Outdoor','#a6e8a5',true]],
};
const comfortHistory=new Map();
let comfortRevision;
function observeComfort(data){
 const allowed=(data?.singleWallboard?!data.wallboardGuest:household)&&data?.privateAllowed&&!data?.guestMode&&data?.linkedHA&&!data?.sampleReadings;
 if(!allowed||comfortRevision!==data?.revision){comfortHistory.clear();comfortRevision=data?.revision;}
 const w=data.weather,alerts=w?.alerts?.value??[];
 if(!allowed||data.rehearsal||
    (w?.enabled&&(w?.coverage!=='verified'||w?.alerts?.status!=='live'||alerts.some(a=>!['watch','advisory'].includes(a.tier)))))return;
 const now=Date.now(),cutoff=now-12*3600000;
 for(const rows of comfortHistory.values())for(const [key,row] of rows)if(row.at<cutoff)rows.delete(key);
 for(const entry of data.cards?.comfort??[]){
  const [name,,,reading]=Array.isArray(entry)?entry:[];
  const p=reading,at=Date.parse(p?.at);
  if(!Number.isFinite(at)||at>now+5000||at<now-900000||!Number.isFinite(p?.value))continue;
  const temperature=comfortSeries.temperature.some(([label])=>name===label);
  const humidity=comfortSeries.humidity.some(([label])=>name===label);
  if(!temperature&&!humidity||temperature&&!['°F','°C'].includes(p.unit)||humidity&&(p.unit!=='%'||p.value<0||p.value>100))continue;
  const tempF=p.unit==='°C'?p.value*1.8+32:p.value;
  if(temperature&&(tempF< -100||tempF>160))continue;
  const rows=comfortHistory.get(name)??new Map();
  const bin=Math.floor(at/60000);
  if(!rows.has(bin)||rows.get(bin).at<=at)rows.set(bin,{at,value:temperature?tempF:p.value});
  comfortHistory.set(name,rows);
 }
}
function comfortTrend(kind,enabledLabels){
 const series=comfortSeries[kind].filter(([name])=>enabledLabels.has(name)||comfortHistory.get(name)?.size);
 if(!series.length)return null;
 const make=(tag,text)=>{const e=document.createElement(tag);if(text)e.textContent=text;return e;};
 const chart=make('section');chart.className='rvl-comfort-trend';
 const header=make('header');header.append(make('strong',kind==='temperature'?'Temperature · '+preferredTemperatureUnit():'Humidity · % RH'));
 const legend=make('small');legend.className='rvl-comfort-legend';
 for(const [,name,color,dashed] of series){const mark=make('span',name),swatch=make('i');swatch.style.borderColor=color;if(dashed)swatch.className='dashed';mark.prepend(swatch);legend.append(mark);}
 header.append(legend);chart.append(header);
 const end=Date.now(),start=end-12*3600000;
 const groups=series.map(([name])=>[...(comfortHistory.get(name)?.values()??[])].filter(x=>x.at>=start).sort((a,b)=>a.at-b.at));
 const values=groups.flat().map(x=>x.value);
 const low=kind==='humidity'?0:values.length?Math.floor((Math.min(...values)-1)/5)*5:null;
 const high=kind==='humidity'?100:values.length?Math.ceil((Math.max(...values)+1)/5)*5:null;
 const scale=make('small');if(values.length)for(const mark of [high,Math.round((high+low)/2),low])scale.append(make('span',String(kind==='temperature'?Math.round(convertTemperature(mark,'°F')):mark)));
 scale.className='rvl-comfort-scale';chart.append(scale);
 const svg=forecastSvg('rvl-comfort-chart','0 0 800 82',['M0 8H800 M0 41H800 M0 74H800']);
 svg.setAttribute('preserveAspectRatio','none');
 if(values.length)for(let i=0;i<series.length;i++){
  const [,name,color,dashed]=series[i];
  const group=groups[i];let last=null;
  const coordinates=(row)=>[Math.max(0,Math.min(800,(row.at-start)*800/(end-start))),74-(row.value-low)*66/(high-low)];
  const ns='http://www.w3.org/2000/svg';
  let pathData='';
  for(const row of group){
   const point=coordinates(row);
   pathData+=(last===null||row.at-last>30*60000?' M':' L')+point.map(x=>x.toFixed(2)).join(' ');
   last=row.at;
  }
  if(pathData){const line=document.createElementNS(ns,'path');line.setAttribute('d',pathData);line.setAttribute('stroke',color);if(dashed)line.setAttribute('stroke-dasharray','4 3');svg.append(line);}
  for(let j=0;j<group.length;j++){
   if((j&&group[j].at-group[j-1].at<=30*60000)||(j+1<group.length&&group[j+1].at-group[j].at<=30*60000))continue;
   const dot=document.createElementNS(ns,'circle'),[x,y]=coordinates(group[j]);dot.setAttribute('cx',String(x));dot.setAttribute('cy',String(y));dot.setAttribute('r','2');dot.setAttribute('fill',color);svg.append(dot);
  }
 }
 chart.append(svg);
 const ticks=make('div');ticks.className='rvl-comfort-ticks';
 for(const stamp of [start,start+6*3600000,end])ticks.append(make('span',clockText(new Date(stamp))));
 chart.append(ticks);
 return chart;
}
function identityReadingGrid(row, readings, host, blocked){
 if(blocked||!row||!['weather','power','comfort','backup'].includes(row.id))return;
 if(row.id==='backup'){
  if(demo||state?.sampleReadings||!readings.length)return;
  const panel=document.createElement('section');panel.className='ups-panel';
  const title=document.createElement('h2');title.textContent='Battery backup';panel.append(title);
  for(const item of readings){
   const entry=Array.isArray(item)?{label:item[0],value:item[1]}:item;
   const isBattery=entry.label==='Battery charge';
   const cell=card({...entry,source:''});
   cell.className=isBattery?'ups-charge':'ups-runtime';
   if(isBattery){
    const match=/^([0-9]+(?:[.][0-9]+)?)\s*%$/.exec(String(entry.value)+(entry.unit??''));
    if(match&&Number(match[1])<=100){
     const gauge=document.createElement('progress');
     gauge.max=100;gauge.value=Number(match[1]);gauge.setAttribute('aria-label','Battery charge');
     const outline=document.createElement('div');outline.className='cell-outline';outline.append(gauge);cell.append(outline);
    }
   }
   panel.append(cell);
  }
  host.replaceChildren(panel);return;
 }
 if(row.id==='comfort'){
  const entries=readings.map(item=>Array.isArray(item)?{label:item[0],value:item[1],source:item[2]}:item);
  const air=entries.find(item=>item.label==='Indoor CO₂');
  const hasAir=state?.comfortAirMapped===true&&!state?.guestMode;
  const make=(tag,cls,text)=>{
   const el=document.createElement(tag);el.className=cls;if(text!=null)el.textContent=text;return el;
  };
  const wrap=make('div','rvl-comfort-pair');
  const climate=make('section','rvl-comfort-panel climate');
  const comparison=make('div','comparison');
  const measurements=new Map(entries.map(item=>[item.label,item]));
  const reading=key=>{
    const entry=measurements.get(key);
    return entry?.value==null?'':String(entry.value)+(entry.unit??'');
  };
  for(const [label,fields] of [
   ['Inside',[['Indoor','Current'],['Indoor humidity','Humidity'],['Indoor dew point','Dew point'],['Second indoor temperature','Second room']]],
   ['Outside',[['Outdoor temperature','Current'],['Outdoor humidity','Humidity'],['Outdoor dew point','Dew point']]]]){
   const block=make('section','reading-group');
   block.append(make('h3','',label));
   for(const [key,caption] of fields){
    const value=reading(key);if(!value)continue;
    const main=caption==='Current'&&/[0-9]/.test(value);
    const line=make('div',main?'degree':'pair-line');
    line.append(make('strong','',value));
    if(!main)line.append(make('span','',caption));
    block.append(line);
   }
   if(block.childElementCount>1)comparison.append(block);
  }
  const settings=make('div','setpoints');
  const system=make('div','system-row');
  for(const [key,label,target] of [['Heating setpoint','Heat set to',settings],['Cooling setpoint','Cool set to',settings],
      ['HVAC action','System status',system],['System mode','Thermostat mode',system]]){
    const value=reading(key);if(!value)continue;
    const cell=make('div','setting');
    cell.append(make('small','',label),make('strong','',value));target.append(cell);
  }
  if(settings.childElementCount)comparison.append(settings);
  const airPanel=hasAir&&air&&/\d/.test(String(air.value))?make('section','rvl-comfort-panel air-reading'):null;
  if(airPanel){
    airPanel.append(make('h2','','Air Quality'),make('h3','','Indoor CO₂'));
    airPanel.append(make('strong','air-number',String(air.value).replace(/\s*ppm$/i,'')),make('p','air-unit','parts per million'));
    if(air.source)airPanel.append(make('p','air-source',air.source));
  }
  if(comparison.childElementCount||system.childElementCount){
   climate.append(make('h2','','Climate'));
   if(comparison.childElementCount)climate.append(comparison);
   if(system.childElementCount)climate.append(system);
   if((state?.singleWallboard?!state.wallboardGuest:household)&&state?.privateAllowed&&!state.guestMode&&!state.sampleReadings&&state.linkedHA){
    for(const kind of ['temperature','humidity']){
     const chart=comfortTrend(kind,new Set(measurements.keys()));
     if(!chart)continue;
     const target=kind==='humidity'&&airPanel?airPanel:climate;
     const trends=make('div','climate-trends');
     trends.append(chart);target.append(trends);
    }
    for(const panel of [climate,airPanel]){
     if(panel?.querySelector('.climate-trends'))panel.append(make('p','history-caption',panel.querySelector('path:nth-of-type(2)')?
       '12 hours in this browser · Gaps indicate missing observations':'Collecting history in this browser'));
    }
   }
   wrap.append(climate);
  }
  if(airPanel)wrap.append(airPanel);
  if(wrap.childElementCount){host.replaceChildren(wrap);host.hidden=false;}
  return;
 }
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
  const make=(tag,cls,text)=>{
   const el=document.createElement(tag);el.className=cls;if(text!=null)el.textContent=text;return el;
  };
  const panels=make('div','meter-layout');
  const meter=make('section','meter-panel');
  const numbers=make('div','meter-values');
  const service=make('div','meter-service');
  for(const item of readings){
   const entry=Array.isArray(item)?{label:item[0],value:item[1]}:item;
   const tile=card({...entry,source:'',label:entry.label==='Measured current (A sensor)'?'Measured current':entry.label});
   (entry.label?.startsWith('Measured current')?service:numbers).append(tile);
  }
  if(numbers.childElementCount){
   meter.append(make('h2','','Meter readings'),numbers);
   const history=state.singleWallboard&&state.privateAllowed&&!state.wallboardGuest&&!state.guestMode&&state.powerHistory;
   if(history?.segments?.length){
    const plot=make('section','meter-plot');
    const header=make('div','meter-legend');
    header.append(make('b','','Demand · kW'),make('span','','Last 12 hours'));
    const points=history.segments.flat(),values=points.map(point=>point[1]);
    const high=Math.max(...values),low=Math.min(...values);
    const delta=Math.max((high-low)*.08,.02);
    const top=high+delta,base=low>=0?Math.max(0,low-delta):low-delta;
    const svg=forecastSvg('meter-chart','0 0 900 120',['M0 6H900 M0 60H900 M0 114H900']);
    svg.setAttribute('preserveAspectRatio','none');
    svg.setAttribute('role','img');svg.removeAttribute('aria-hidden');
    svg.setAttribute('aria-label','Demand from '+low.toFixed(2)+' to '+high.toFixed(2)+' kilowatts, last 12 hours');
    for(const segment of history.segments){
     const coords=segment.map(([time,v])=>[900*(1-(history.end-time)/43200000),6+108*(top-v)/(top-base)]);
     if(!coords.length)continue;
     const path=document.createElementNS(svg.namespaceURI,coords.length>1?'path':'circle');
     if(coords.length>1)path.setAttribute('d',coords.map(([x,y],i)=>(i?'L':'M')+x.toFixed(2)+' '+y.toFixed(2)).join(' '));
     else{path.setAttribute('cx',coords[0][0]);path.setAttribute('cy',coords[0][1]);path.setAttribute('r',2);}
     svg.append(path);
    }
    const scale=make('div','meter-scale'),ticks=make('div','meter-ticks');
    for(const v of [top,(base+top)/2,base])scale.append(make('span','',v.toFixed(2)));
    for(const hours of [12,6,0])ticks.append(make('span','',clockText(new Date(history.end-hours*3600000))));
    plot.append(header,scale,svg,ticks);meter.append(plot);
   }
   panels.append(meter);
  }
  if(service.childElementCount)panels.prepend(service);
  host.replaceChildren(panels);
 }
}
