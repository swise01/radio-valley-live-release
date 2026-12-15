'use strict';
// Presentation only: accept already-filtered public readings; never generate observations.
function identityReadingGrid(row, readings, host, blocked){
 if(blocked||!row||!['weather','power'].includes(row.id)||!readings.length)return;
 const section=(cls)=>{const e=document.createElement('div');e.className=cls;return e};
 const make=(item)=>card(item);
 if(row.id==='weather'){
  const lead=readings.find(x=>x.label==='Outside'||x.layout==='lead'||x.label==='Today');
  if(!lead)return;
  const wrap=section('identity-weather-layout rvl-weather-current');
  const hero=make(lead);hero.classList.add('rvl-weather-hero');hero.querySelector('strong')?.classList.add('weather-reading');
  const rest=section('rvl-weather-metrics');for(const item of readings.filter(x=>x!==lead)){const tile=make(item);tile.classList.add('glass','rvl-weather-metric');rest.append(tile);}
  if(rest.childElementCount===0)wrap.classList.add('identity-single');
  wrap.append(hero,rest);host.replaceChildren(wrap);
 }else{
  const details=section('identity-power-details power-grid');
  for(const item of readings){
   const tile=make(item);tile.classList.add('glass','panel');
   tile.querySelector('h2')?.classList.add('panel-title');
   if(item.layout==='lead'||item.label==='Demand'||item.label==='Whole-home draw')tile.querySelector('strong')?.classList.add('big-number');
   details.append(tile);
  }
  host.replaceChildren(details);
 }
}
