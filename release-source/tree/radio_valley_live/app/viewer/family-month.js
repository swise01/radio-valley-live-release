'use strict';

globalThis.RadioValleyFamilyMonth=(()=>{
  const utc={timeZone:'UTC'};
  const fullDate=new Intl.DateTimeFormat(undefined,{...utc,weekday:'short',month:'short',day:'numeric'});
  const monthName=new Intl.DateTimeFormat(undefined,{...utc,month:'long',year:'numeric'});
  const weekday=new Intl.DateTimeFormat(undefined,{...utc,weekday:'short'});
  const localTime=new Intl.DateTimeFormat(undefined,{hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  const ISO=/^\d{4}-\d{2}-\d{2}$/;
  const dateOf=day=>new Date(day+'T12:00:00Z');
  const key=date=>date.toISOString().slice(0,10);
  const dayAt=(year,month,day)=>new Date(Date.UTC(year,month,day,12));
  function element(tag,content,className){
    const node=document.createElement(tag);
    if(content)node.textContent=content;
    if(className)node.className=className;
    return node;
  }
  function fits(){
    return window.innerWidth>=960&&window.innerHeight>=620;
  }
  function render(host,data,today,{sample=false,formatTime=value=>value}={}){
    if(!data||data.today!==today||!ISO.test(today)||data.month!==today.slice(0,7)+'-01')return false;
    const first=dateOf(data.month),year=first.getUTCFullYear(),month=first.getUTCMonth();
    if(!Number.isFinite(first.getTime()))return false;
    const start=1-(first.getUTCDay()+6)%7;
    host.className='rvl-family-month';
    const body=element('div','','rvl-month-calendar');
    const heading=element('h2',monthName.format(first),'rvl-month-title');
    const grid=element('div','','rvl-month-grid');
    for(let offset=0;offset<7;offset++){
      grid.append(element('span',weekday.format(dayAt(year,month,start+offset)),'rvl-month-weekday'));
    }
    for(let offset=0;offset<42;offset++){
      const date=dayAt(year,month,start+offset),day=key(date);
      const card=element('div','','rvl-month-day');
      const number=element('time',String(date.getUTCDate()));
      number.dateTime=day;
      card.setAttribute('aria-label',fullDate.format(date));
      if(day<today)card.dataset.past='';
      if(date.getUTCMonth()!==month)card.dataset.adjacent='';
      card.append(number);
      if(day===today){
        card.setAttribute('aria-current','date');
        card.append(element('span','Today','rvl-month-today'));
      }
      const entry=data.days?.[day];
      if(entry?.count){
        const title=entry.title||'';
        const label=entry.count===1&&title.length<=14?title:entry.count+' '+(entry.count===1?'item':'items');
        const summary=element('p',label,'rvl-month-summary');
        if(title)summary.title=title;
        card.append(summary);
      }
      grid.append(card);
    }
    body.append(heading,grid);
    const aside=element('aside','','rvl-month-agenda');
    aside.append(element('h2','Next Up'));
    const upcoming=Array.isArray(data.next)?data.next.slice(0,3):[];
    if(!upcoming.length)aside.append(element('p','No upcoming entries this month.'));
    for(const next of upcoming){
      if(!ISO.test(next.day))continue;
      const row=element('article','','rvl-month-next');
      row.append(element('p',next.day===today?'Today':fullDate.format(dateOf(next.day))),
        element('strong',formatTime(next.time)),element('h3',next.title));
      aside.append(row);
    }
    if(sample)aside.append(element('small','Fictional sample calendar'));
    host.replaceChildren(body,aside);
    host.hidden=false;
    return true;
  }
  function sampleMonth(now){
    const day=localDay(now),year=now.getFullYear(),month=now.getMonth();
    const examples=[[2,'Library day'],[5,'Practice'],[7,'Market'],[12,'Recycling'],[15,'Dinner'],
      [19,'Garden'],[22,'Game night'],[26,'Trip'],[27,'Trip'],[28,'Trip']];
    const days=Object.fromEntries(examples.filter(([n])=>dayAt(year,month,n).getUTCMonth()===month)
      .map(([n,title])=>[key(dayAt(year,month,n)),{title,count:1}]));
    const extra=exampleWeek(now).filter(([date])=>date.slice(0,7)===day.slice(0,7));
    const entries=new Map();
    for(const [date,,title] of extra){
      const names=entries.get(date)||[];
      names.push(title);entries.set(date,names);
    }
    for(const [date,names] of entries)days[date]={title:names[0],count:names.length};
    const next=extra.filter(([date,clock])=>date>day||(date===day&&clock!=='All day'&&clock>=localTime.format(now)))
      .sort(([a,t],[b,u])=>a.localeCompare(b)||t.localeCompare(u)).slice(0,3)
      .map(([date,time,title])=>({day:date,time,title}));
    return {month:day.slice(0,7)+'-01',today:day,days,next};
  }
  return {render,fits,sampleMonth};
})();
