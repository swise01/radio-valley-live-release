'use strict';

const host = document.getElementById('showcase');
const scene = new URLSearchParams(location.search).get('scene') || 'family';
const family = [
  ['Mon',9,[['18:30','Dinner together']]],
  ['Tue',10,[['All day','Library books due'],['16:15','Trail walk'],['19:00','Movie night']]],
  ['Wed',11,[['17:00','Community garden']]],
  ['Thu',12,[['All day','Recycling day']]],
  ['Fri',13,[['18:00','Pizza night']]],
  ['Sat',14,[['10:00','Community market'],['15:30','Bike ride']]],
  ['Sun',15,[['16:00','Sunday dinner']]],
];
const shifts = [
  ['Wed',11,'Morning desk shift','07:30','15:30','Example Office'],
  ['Thu',12,'Field inventory','08:00','16:00','Supply pickup → Site survey'],
  ['Fri',13,'Holiday','','','All day'],
  ['Sat',14,'Overnight support','22:00','06:00 next day','Example Operations Center'],
];

function part(tag, text, className) {
  const element=document.createElement(tag);
  if(text)element.textContent=text;
  if(className)element.className=className;
  return element;
}
function headline(title, subtitle) {
  const header=part('header','','heading');
  header.append(part('h1',title),part('p',subtitle));
  return header;
}
function dayCard(label, number, entries) {
  const card=part('article','','panel day');
  if(number===10)card.dataset.today='';
  if(number<10)card.dataset.past='';
  const header=part('header');
  header.append(part('h2',label+' '+number),part('span',number===10?'Today':''));
  card.append(header);
  const list=part('ul');
  for(const [time,title] of entries){
    const item=part('li');
    item.append(part('span',time,'event-time'),part('strong',title));
    list.append(item);
  }
  card.append(list);
  return card;
}
function stat(label,value,description) {
  const item=part('article','','panel stat');
  item.append(part('h2',label),part('strong',value),part('p',description));
  return item;
}
function familyScene() {
  const next=part('aside','','panel next');
  next.append(stat('Next up','16:15 · Trail walk','Today · Meet at the trailhead'));
  const grid=part('div','','week-grid');
  grid.setAttribute('aria-label','Week of March 9');
  for(const [day,number,entries] of family)grid.append(dayCard(day,number,entries));
  host.append(headline('Family Calendar','March 9–15, 2026'),next,grid);
}
function workScene() {
  const next=part('div','','work-lead');
  next.append(stat('Next shift','07:30 → 15:30','Wed, Mar 11 · Morning desk shift'),stat('Location','Example Office','Expected home 16:05'));
  const list=part('div','','shift-grid');
  for(const [day,number,title,start,end,location] of shifts){
    const card=part('article','','panel shift');
    card.append(part('p',day+' '+number+' Mar'),part('h2',title),part('strong',start?start+' → '+end:'All day'));
    if(start)card.append(part('p',location));
    list.append(card);
  }
  host.append(headline('Work Calendar','Scheduled shifts · March 11–14, 2026'),next,list);
}
function energyScene() {
  const top=part('div','','energy-top');
  top.append(stat('Current demand','1.82 kW','Whole-home meter'),stat('Energy today','8.4 kWh','Running total'),stat('Indoor','71 °F','Outdoor 63 °F'));
  const chart=part('section','','panel energy-chart');
  chart.append(part('h2','Energy today by time block'));
  const bars=part('div','','bars');
  const ranges=[['00–03',0.6],['03–06',0.5],['06–09',2.1],['09–12',2.8],['12–14',2.4]];
  ranges.forEach(([period,value],index)=>{
    const bar=part('div','','bar');
    bar.dataset.level=String(index);
    bar.append(part('strong',value.toFixed(1)+' kWh'),part('span',period));
    bars.append(bar);
  });
  chart.append(bars);
  host.append(headline('Power & Comfort','Tuesday, March 10 · 14:00'),top,chart);
}
const pages={family:familyScene,work:workScene,energy:energyScene};
const chosen=Object.hasOwn(pages,scene)?scene:'family';
document.body.dataset.scene=chosen;
document.querySelector('nav [data-scene="'+chosen+'"]').setAttribute('aria-current','page');
pages[chosen]();
