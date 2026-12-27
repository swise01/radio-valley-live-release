'use strict';
const get=id=>document.getElementById(id);
const clockFormats=new Map();
function houseZone(){
  const name=state?.houseClock?.zone;
  if(!name)return undefined;
  if(!clockFormats.has(name)){
    try{clockFormats.set(name,new Intl.DateTimeFormat('en-US',{timeZone:name}));}
    catch(_){clockFormats.set(name,null);}
  }
  return clockFormats.get(name)?name:undefined;
}
function houseClockDate(date, allowSampledOffset){
  const zone=houseZone(),offset=state?.houseClock?.offsetMinutes;
  return !zone&&allowSampledOffset&&Number.isFinite(offset)?[new Date(date.getTime()+offset*60000),'UTC']:[date,zone];
}
function clockText(date, allowSampledOffset=false){
  const [shown,zone]=houseClockDate(date,allowSampledOffset);
  const mode=state?.timeFormat==='12h'?'12h':'24h',key=(zone||'browser')+'|'+mode;
  if(!clockFormats.has(key))clockFormats.set(key,new Intl.DateTimeFormat(mode==='12h'?'en-US':undefined,
    {hour:mode==='12h'?'numeric':'2-digit',minute:'2-digit',hourCycle:mode==='12h'?'h12':'h23',timeZone:zone}));
  return clockFormats.get(key).format(shown);
}
function anchoredCalendarDate(sample){
  const day=!sample&&state?.familyToday;
  // Noon on this civil date is a carrier for calendar arithmetic, not an event timestamp.
  return day&&/^\d{4}-\d{2}-\d{2}$/.test(day)?new Date(day+'T12:00:00'):new Date();
}
function scheduleTime(value){
  if(state?.timeFormat!=='12h'||typeof value!=='string')return value;
  return value.replace(/^([01]\d|2[0-3]):([0-5]\d)(?=$|\s)/,(_,h,m)=>{
    const hours=Number(h);
    return (hours%12||12)+':'+m+(hours<12?' AM':' PM');
  });
}
const selector=get('scene'),guest=get('guest');
const demo=document.body.dataset.mode==='demo';
const ingress=document.body.dataset.mode==='ingress';
const demoQuery=new URLSearchParams(location.search);
const dateFormat=new Intl.DateTimeFormat(undefined,{weekday:'short',month:'short',day:'numeric'});
const weekHeading=new Intl.DateTimeFormat(undefined,{weekday:'short',day:'numeric'});
const scenario=get('scenario');
let state=null,active=null,held=false,deadline=0,rehearsalUntil=0,loadId=0,mediaKey=null,stale=false,lastKind=null,workWeek=0,cardPage=0,valVisit=newValVisit(),valEnteredAt=0;
const household=location.pathname==='/household/';
const display=location.pathname==='/display/';
guest.checked=!household&&!display;
const conditions=sampleConditions;
const fixture=new Map(exampleScenes.map(scene=>[scene.id,scene]));
function scene(){
  return state?.scenes.find(row=>row.id===active);
}
function select(id,newVisit=false){
  const changed=active!==id||newVisit;
  if(changed){workWeek=0;cardPage=0;valVisit=newValVisit();valEnteredAt=performance.now();
    if(demo&&state?.valPools?.[id]){const pool=state.valPools[id];const i=state.valVisits[id]??0;state.val[id]=pool[i%pool.length];state.valVisits[id]=i+1;}}
  if(changed&&id==='cameras'){
    const count=(state?.cameras??[]).filter(x=>demo||x.configured).length;
    const pages=Math.ceil(count/(Number(state?.camerasPerPage)||6));
    if(cameraVisitSeen&&pages>1)cameraPage=(cameraPage+1)%pages;
    cameraVisitSeen=true;
  }
  active=id;
  deadline=performance.now()+(scene()?.seconds??15)*1000;
  selector.value=id??'';
  render();
  if(changed&&demo&&get('demo-motion')?.checked&&lastKind==='normal'&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
    get('scene-title').animate?.([{opacity:.85},{opacity:1}],{duration:250,easing:'ease-out'});
  }
}
function step(offset){
  const list=state?.scenes;
  if(!list?.length)return;
  const index=list.findIndex(row=>row.id===active);
  select(list[(index+offset+list.length)%list.length].id,true);
}
function laundryCard(entry){
  const card=document.createElement('article');card.dataset.layout='laundry';
  const make=(tag,klass,text)=>{const el=document.createElement(tag);el.className=klass;el.textContent=text;return el;};
  const working=['Running','Washing','Rinsing','Spinning','Drying','Cooling down'].includes(entry.value);
  card.dataset.cycle=working?'running':entry.value==='Cycle complete'?'complete':'neutral';
  const head=make('header','rvl-laundry-label','');
  head.append(make('span','rvl-laundry-icon',''),make('h2','',entry.label));
  head.querySelector('span').setAttribute('aria-hidden','true');
  if(entry.label==='Dryer')head.classList.add('rvl-laundry-dryer');
  card.append(head,make('strong','rvl-laundry-state',entry.value));
  const rows=typeof entry.status==='string'?entry.status.split(' · '):[];
  const progress=rows.find(text=>/^\d{1,3}(?:\.\d+)?% complete$/.test(text));
  const value=progress?Number.parseFloat(progress):NaN;
  const details=rows.filter(text=>text!==progress);
  if(details.length)card.append(make('p','rvl-laundry-metrics',details.join(' · ')));
  if(working&&Number.isFinite(value)&&value>=0&&value<=100){
    const wrap=make('div','rvl-laundry-progress','');
    wrap.append(make('p','',progress));
    const bar=document.createElement('progress');bar.max=100;bar.value=value;
    bar.setAttribute('aria-label',entry.label+' cycle progress');
    wrap.append(bar);card.append(wrap);
  }
  if(entry.source)card.append(make('p','source',entry.source));
  return card;
}
function card(data){
  const entry=Array.isArray(data)?{label:data[0],value:data[1],source:data[2]}:data;
  if(entry.layout==='laundry'&&['Washer','Dryer'].includes(entry.label)&&entry.value)return laundryCard(entry);
  const item=document.createElement('article');
  if(entry.layout)item.dataset.layout=entry.layout;
  if(entry.powerCircuit){
    item.classList.add('rvl-circuit-card');
    const icon=document.createElement('span');icon.textContent='⚡';icon.setAttribute('aria-hidden','true');
    item.append(icon);
  }
  for(const [tag,text] of [['h2',entry.label],['strong',entry.value],['p',entry.status],['p',entry.source]]){
    if(text==null||text==='')continue;
    const element=document.createElement(tag);
    element.textContent=tag==='strong'&&entry.clock?scheduleTime(text):text;
    if(tag==='strong'&&entry.unit){
      const unit=document.createElement('small');unit.textContent=entry.unit;element.append(unit);
    }
    if(text===entry.source)element.className='source';
    item.append(element);
  }
  return item;
}
function renderWork(grid,feed){
  const sample=!feed&&state.sampleReadings;
  if(!feed&&!sample||feed?.status==='unavailable'){
    grid.hidden=true;grid.replaceChildren();return 'Can’t refresh the Work Calendar';
  }
  const now=anchoredCalendarDate(sample),monday=nextDay(now,-((now.getDay()+6)%7)+workWeek*7);
  const start=localDay(monday),end=localDay(nextDay(monday,6));
  const rows=(sample?sampleWork(now):feed.events).filter(item=>item.date<=end&&item.through>=start);
  const next=document.createElement('button');
  next.type='button';next.textContent=workWeek?'This week':'Next week';
  next.onclick=()=>{workWeek=1-workWeek;render();};
  const header=document.createElement('div');
  header.className='work-week-control';
  header.append(document.createTextNode(dateFormat.format(monday)+' – '+dateFormat.format(nextDay(monday,6))),next);
  const make=(tag,cls,text)=>{
    const el=document.createElement(tag);el.className=cls;if(text!=null)el.textContent=text;return el;
  };
  const [instant,zone]=houseClockDate(new Date(),true);
  const clock=new Intl.DateTimeFormat('en-GB',{hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZone:zone}).format(instant);
  const current=localDay(now)+'T'+clock;
  const date=iso=>dateFormat.format(new Date(iso+'T12:00:00'));
  const when=item=>date(item.date)+(item.through!==item.date?' – '+date(item.through):'');
  const times=item=>item.allDay?'All day':[item.start,item.finish].filter(Boolean).map(scheduleTime).join(' – ');
  const activeShift=item=>!item.timeOff&&!item.allDay&&item.start&&item.finish&&
    item.date+'T'+item.start<=current&&item.through+'T'+item.finish>current;
  const future=item=>!item.timeOff&&(item.allDay?item.through>=localDay(now):item.start&&item.date+'T'+item.start>current);
  const focus=rows.find(activeShift)||rows.find(future);
  const hero=make('section','shift-focus');
  if(focus){
    const assignment=make('div','shift-name');
    assignment.append(make('span','',activeShift(focus)?'On shift now':focus.allDay?'Upcoming event':'Next shift'),make('strong','',focus.title),make('p','',when(focus)));
    hero.append(assignment);
    for(const [label,time] of [['Starts',focus.start],['Ends',focus.finish],['Expected home',focus.home]]){
      if(!time)continue;
      const cell=make('div','shift-time');
      cell.append(make('span','',label),make('strong','',scheduleTime(time)));
      if(label==='Ends'&&focus.through!==focus.date)cell.append(make('p','',date(focus.through)));
      hero.append(cell);
    }
    if(focus.allDay)assignment.append(make('p','','All day'));
  }else hero.append(make('strong','empty-shift',rows.length?'No more shifts scheduled this week':'No shifts scheduled for this week'));
  const schedule=make('div','shift-grid');
  for(const item of rows){
    const tile=make('article','day');
    if(item===focus)tile.dataset.focus='yes';
    tile.append(make('h2','',when(item)),make('strong','',times(item)),make('p','',item.title));
    if(item.location)tile.append(make('p','',item.location));
    if(item.home)tile.append(make('p','','Expected home '+scheduleTime(item.home)));
    if(state.workLayout==='travel'){
      for(const [i,stop] of (item.stops??[]).entries())tile.append(make('p','',(i+1)+'. '+stop.label+(stop.minutes==null?'':' · '+stop.minutes+' min travel')));
      for(const detail of item.details??[])tile.append(make('p','',detail));
    }
    schedule.append(tile);
  }
  grid.className='calendar work-week';grid.hidden=false;grid.replaceChildren(header,hero,schedule);
  return workWeek?'Next week':'This week';
}
function renderWeek(row){
  const grid=get('calendar');
  const feed=state?.calendars?.[row?.id];
  if(row?.id==='work')return renderWork(grid,feed);
  grid.className='calendar';
  if(!row||!['calendar','work'].includes(row.id)){grid.hidden=true;grid.replaceChildren();return null;}
  if(feed?.status==='guest'){
    const notice=document.createElement('p');
    notice.className='calendar-guest-notice';
    notice.textContent='Calendar details not available when Guest Mode is enabled';
    grid.hidden=false;grid.replaceChildren(notice);
    return 'Guest Mode';
  }
  const sample=row.id==='calendar'&&!feed&&state.sampleReadings;
  if(!feed&&!sample){grid.hidden=true;grid.replaceChildren();return 'Calendar unavailable';}
  if(feed?.status==='unavailable'){grid.hidden=true;grid.replaceChildren();return 'Calendar unavailable';}
  const now=anchoredCalendarDate(sample),monday=nextDay(now,-((now.getDay()+6)%7));
  const month=state.familyLayout==='month';
  const monthFits=RadioValleyFamilyMonth.fits();
  const source=sample?'Sample calendar':'Connected calendar';
  if(month&&monthFits&&RadioValleyFamilyMonth.render(grid,sample?RadioValleyFamilyMonth.sampleMonth(now):feed.month,
      sample?localDay(now):state.familyToday,{sample,formatTime:scheduleTime}))return source+' · Month';
  const events=sample?exampleWeek(now):feed.events;
  const days=Array.from({length:7},(_,offset)=>{
    const date=nextDay(monday,offset),day=document.createElement('article');
    day.className='day';
    if(localDay(date)===localDay(now))day.setAttribute('aria-current','date');
    if(localDay(date)<localDay(now))day.dataset.past='yes';
    const label=document.createElement('h2');
    label.textContent=date.toLocaleDateString(undefined,{weekday:'long'});
    const number=document.createElement('span');number.textContent=String(date.getDate());label.append(number);day.append(label);
    if(day.hasAttribute('aria-current')){const note=document.createElement('b');note.textContent='Today';label.prepend(note);}
    const entries=events.filter(event=>event[0]===localDay(date));
    if(!entries.length){
      const empty=document.createElement('p');empty.textContent='No events';day.append(empty);
    }else{
      const list=document.createElement('ul');
      for(const [,clock,name] of entries.slice(0,3)){
        const item=document.createElement('li'),time=document.createElement('span');
        time.textContent=scheduleTime(clock);item.append(time,document.createTextNode(name));list.append(item);
      }
      if(entries.length>3){
        const more=document.createElement('li');more.textContent='+'+(entries.length-3)+' more';list.append(more);
      }
      day.append(list);
    }
    return day;
  });
  grid.className='calendar family-week';grid.hidden=false;grid.replaceChildren(...days);
  return month?source+(monthFits?' · Month data incomplete, showing Week':' · Showing Week on this display'):dateFormat.format(monday)+' – '+dateFormat.format(nextDay(monday,6));
}
let cameraPage=0, cameraVisitSeen=false;
function renderMedia(row,kind,alertMedia={}){
  const host=get('media');
  const rows=row?.id==='cameras'?(state.cameras??[]).filter(x=>demo||x.configured):[];
  const size=Math.max(1,Math.min(6,Number(state?.camerasPerPage)||6));
  const pages=Math.ceil(rows.length/size);
  cameraPage=pages?Math.min(cameraPage,pages-1):cameraPage;
  const cameras=pages?rows.slice(cameraPage*size,(cameraPage+1)*size):null;
  // A header notice must not tear down an already playing weather source.
  // A user-selected watch clip remains available only when no normal clip is configured.
  const weatherVideo=row?.id==='weather'?(kind==='normal'||alertMedia.noninterrupting?
    (state.video||alertMedia.watchVideo||''):''):'';
  const key=cameras&&(kind==='normal'||alertMedia.noninterrupting)?JSON.stringify([cameraPage,pages,cameras]):weatherVideo;
  if(key===mediaKey)return;
  mediaKey=key;
  for(const video of host.querySelectorAll('video')){
    video.onplaying=null;video.onerror=null;video.onended=null;
    video.pause();video.removeAttribute('src');video.load();
  }
  host.replaceChildren();host.hidden=!key;
  host.classList.toggle('paged-cameras',Boolean(cameras&&key));
  if(cameras&&key)host.dataset.cameraCount=String(cameras.length);else delete host.dataset.cameraCount;
  if(!key)return;
  if(cameras){
    for(const camera of cameras){
      const tile=document.createElement('figure'),caption=document.createElement('figcaption');
      caption.textContent=camera.label;
      const frame=document.createElement('div'),status=document.createElement('p');
      frame.className='rvl-camera-frame';status.className='rvl-camera-status';
      status.textContent=demo?'Sample camera slot':camera.configured?'Connecting…':'Feed unavailable';
      frame.append(status);
      if(camera.configured){
        const video=document.createElement('video');
        video.autoplay=true;video.playsInline=true;video.defaultMuted=true;video.muted=true;
        video.src=('/household/camera/')+encodeURIComponent(camera.id);
        video.onplaying=()=>{status.hidden=true;};
        video.onerror=()=>{video.hidden=true;status.hidden=false;status.textContent='Feed unavailable';};
        video.onended=video.onerror;
        frame.append(video);
        video.play().catch(()=>{
          if(video.hidden||!video.isConnected)return;
          video.controls=true;status.hidden=false;status.textContent='Press Play';
        });
      }
      tile.append(frame,caption);host.append(tile);
    }
    if(pages>1){
      const nav=document.createElement('nav');nav.className='camera-pagination';nav.setAttribute('aria-label','Camera pages');
      const title=document.createElement('span');title.textContent='Cameras '+(cameraPage+1)+' / '+pages;
      for(const [delta,label] of [[-1,'Previous camera page'],[1,'Next camera page']]){
        const button=document.createElement('button');button.type='button';button.textContent=label;
        button.onclick=()=>{cameraPage=(cameraPage+delta+pages)%pages;renderMedia(row,kind,alertMedia);get('media').querySelectorAll('nav button')[delta<0?0:1]?.focus();};
        nav.append(button);
      }
      nav.insertBefore(title,nav.lastChild);host.append(nav);
    }
  }else if(weatherVideo){
    const frame=document.createElement('iframe');
    frame.title='Muted weather video';
    frame.allow='autoplay';
    frame.src='https://www.youtube-nocookie.com/embed/'+encodeURIComponent(weatherVideo)+'?autoplay=1&mute=1&playsinline=1';
    host.append(frame);
  }
}
function officialPanel(alerts,primary,status){
  const panel=get('official-alerts');
  panel.hidden=!alerts.length;
  panel.replaceChildren(...alerts.map(alert=>{
    const details=document.createElement('details');
    const label=document.createElement('summary');
    label.textContent=alert.event+' · Expires '+clockText(new Date(alert.expires));
    details.open=alert===primary&&alert.tier==='warning';
    details.append(label);
    for(const content of [alert.area,alert.headline,alert.instruction]){
      if(!content)continue;
      const paragraph=document.createElement('p');paragraph.textContent=content;details.append(paragraph);
    }
    if(status!=='live'){
      const line=document.createElement('p');line.textContent='Last received · live status unavailable';details.append(line);
    }
    return details;
  }));
}

function renderInstalledAlert(official,primary,test,kind,feedStatus){
  if(demo)return;
  const strip=get('installed-alert-strip'),screen=get('installed-alert-screen');
  const full=Boolean((primary?.tier==='warning'&&(['civil','test'].includes(primary.presentation)||state?.weatherPresentation?.interruptWeatherWarnings!==false))||(!primary&&['warning','civil','test'].includes(kind)));
  const banner=Boolean(!full&&(primary||test||feedStatus==='unknown'||feedStatus==='stale'));
  screen.hidden=!full;
  get('notice').hidden=true;
  const header=document.querySelector('body > header'),headerAlert=get('installed-header-alert');
  const headerTier=banner&&(primary?.tier==='advisory'||primary?.tier==='watch'||(!primary&&test&&['advisory','watch'].includes(kind)))?(primary?.tier??kind):'';
  header.dataset.alertTier=headerTier;
  headerAlert.hidden=!headerTier;
  const detailsButton=get('installed-header-details');
  const headerKey=headerTier?JSON.stringify([headerTier,primary?.event??test?.title,primary?.sent,primary?.expires]):'';
  if(headerAlert.dataset.noticeKey!==headerKey){
    headerAlert.dataset.noticeKey=headerKey;
    if(detailsButton)detailsButton.setAttribute('aria-expanded','false');
  }
  // Verified watch/advisory and fictional header rehearsals are compact masthead
  // notices by default. Detailed official instructions stay available on demand.
  if(detailsButton){
    detailsButton.hidden=!headerTier;
    detailsButton.onclick=()=>{
      const expanded=detailsButton.getAttribute('aria-expanded')!=='true';
      detailsButton.setAttribute('aria-expanded',String(expanded));
      strip.hidden=!expanded;
    };
  }
  strip.hidden=!banner||Boolean(headerTier&&detailsButton?.getAttribute('aria-expanded')!=='true');
  if(headerTier){
    get('installed-header-label').textContent=primary?(feedStatus==='live'?'OFFICIAL NWS POINT ALERT':'LAST RECEIVED · LIVE STATUS UNAVAILABLE'):'TEST ONLY · NO ACTION REQUIRED';
    get('installed-header-title').textContent=primary?.event??test.title;
  }
  const tier=primary?.presentation??(kind==='civil'?'civil':kind==='test'?'test':'warning');
  const weatherWarnings=new Set(['Severe Thunderstorm Warning','Tornado Warning','Flash Flood Warning','Flood Warning','Winter Storm Warning','Blizzard Warning','Ice Storm Warning','Snow Squall Warning','High Wind Warning','Extreme Wind Warning','Hurricane Warning','Tropical Storm Warning','Typhoon Warning','Dust Storm Warning','Tsunami Warning']);
  const eligible=Boolean(full&&primary&&feedStatus==='live'&&state?.weather?.coverage==='verified'&&!state?.sampleReadings&&
    performance.now()>=rehearsalUntil&&['warning','life'].includes(tier)&&weatherWarnings.has(primary.event));
  const playerKey=eligible?[primary.event,primary.sent,primary.area,tier].join('|'):'';
  if(typeof installedWarningPlayer!=='undefined')installedWarningPlayer.sync(eligible?state?.warningVideo:'',playerKey);
  for(const node of document.querySelectorAll('body > header, body > main, body > footer, #installed-alert-strip'))node.inert=full||kind==='disconnected'||kind==='offline';
  const status=feedStatus==='live'?'Official NWS point alert':'Last received · live status unavailable';
  const timeText=value=>{
    if(!value)return '';
    const date=new Date(value),timeZone=houseZone();
    return new Intl.DateTimeFormat(undefined,{month:'short',day:'numeric',year:'numeric',timeZone}).format(date)+
      ' '+clockText(date)+(timeZone?'':' (display time)');
  };
  const meta=alert=>[status,alert.sent?'Issued '+timeText(alert.sent):'',alert.expires?'Expires '+timeText(alert.expires):''].filter(Boolean).join(' · ');
  function details(alert,host,open){
    const item=document.createElement('details');item.open=open;
    const title=document.createElement('summary');title.textContent=alert.event+' · '+meta(alert);item.append(title);
    for(const [label,value] of [['Area',alert.area],['Headline',alert.headline],['Instructions',alert.instruction],['Details',alert.description]]){
      if(!value)continue;const p=document.createElement('p');p.textContent=label+': '+value;item.append(p);
    }host.append(item);
  }
  // Keep expanded secondary details and scroll position stable across identical polls.
  const key=JSON.stringify([official,primary,test,kind,feedStatus,state?.rehearsal?.id]);
  if(screen.dataset.alertKey===key)return;
  screen.dataset.alertKey=key;
  if(banner){
    strip.dataset.tier=primary?.tier??(test?kind:'unknown');
    get('installed-strip-title').textContent=primary?.event??(test?'TEST ONLY · '+test.title:'NWS alert status unavailable');
    get('installed-strip-meta').textContent=primary?meta(primary):test?.detail??'Current alert status is unknown. Check official sources.';
    const host=get('installed-strip-details');host.replaceChildren();
    for(const alert of official)details(alert,host,false);
  }
  if(full){
    screen.dataset.tier=tier;
    screen.dataset.hazard=/thunderstorm/i.test(primary?.event??test?.title??'')?'thunderstorm':'generic';
    get('installed-alert-label').textContent=primary?status:kind==='warning'?'TEST ONLY — NO ACTIVE WARNING':'TEST ONLY · No action required';
    const displayTitle=primary?.event??(kind==='warning'?'Severe Thunderstorm Warning':test?.title??'Sample warning');
    get('installed-alert-title').textContent=displayTitle;
    get('installed-alert-meta').textContent=primary?meta(primary):['Fictional screen rehearsal · No action required',state?.rehearsal?.expires?'Ends '+timeText(state.rehearsal.expires):'Ends automatically or from Admin'].join(' · ');
    get('installed-alert-strip-event').textContent=displayTitle;
    get('installed-alert-source').textContent=primary?'NWS · POINT ALERT':'FICTIONAL TEST';
    const host=get('installed-alert-copy');host.replaceChildren();
    if(primary){
      for(const [label,value] of [['Area',primary.area],['Headline',primary.headline],['Instructions',primary.instruction],['Details',primary.description]]){
        if(!value)continue;const p=document.createElement('p');p.className='installed-alert-'+label.toLowerCase();p.textContent=label+': '+value;host.append(p);
      }
      for(const alert of official.slice(1))details(alert,host,false);
    }else{if(kind==='warning'){const area=document.createElement('p');area.className='installed-alert-area';area.textContent='Affected area: Fictional sample region';host.append(area);}const p=document.createElement('p');p.className='installed-alert-instructions';p.textContent=test?.detail??'TEST ONLY · No action required.';host.append(p);}
  }
}

const optionalModuleIds=new Set(['domestic','printer','infrastructure']);
const moduleWideDisplay=matchMedia('(min-width: 900px) and (min-height: 600px)');
moduleWideDisplay.addEventListener?.('change',()=>{if(optionalModuleIds.has(scene()?.id)){cardPage=0;render();}});
function renderCustom(row, hidden){
  const section=get('custom-reading');
  const cards=!hidden&&row?state?.customCards?.[row.id]??[]:[];
  section.hidden=!cards.length;
  const circuits=cards.filter(item=>item.powerCircuit);
  const other=cards.filter(item=>!item.powerCircuit);
  const pages=circuits.length?[circuits.slice(0,3)]:[];
  const expanded=optionalModuleIds.has(row?.id)&&moduleWideDisplay.matches;
  let used=0,gridRow=0;
  for(const reading of [...other,...circuits.slice(3)]){
    const width=reading.layout==='wide'?2:1;
    if(!pages.length||(circuits.length&&pages.length===1)){pages.push([]);used=0;gridRow=0;}
    if(used+width>3){
      if(expanded&&gridRow===0){gridRow=1;used=0;}
      else{pages.push([]);used=0;gridRow=0;}
    }
    pages.at(-1).push(reading);used+=width;
  }
  cardPage=Math.min(cardPage,Math.max(0,pages.length-1));
  const current=pages[cardPage]??[];
  get('custom-grid').replaceChildren(...current.map(reading=>{
    const item=card(reading);
    if(optionalModuleIds.has(row?.id))item.dataset.moduleReading=reading.status==='Live reading'?'live':'unavailable';
    return item;
  }));
  get('card-navigation').hidden=pages.length<2;
  get('card-page').textContent=pages.length>1?(cardPage+1)+' / '+pages.length:'';
  get('card-previous').disabled=cardPage===0;
  get('card-next').disabled=cardPage>=pages.length-1;
}
get('card-previous').onclick=()=>{cardPage--;render();};
get('card-next').onclick=()=>{cardPage++;render();};
const weatherChimeStorage='rvl.weather-chime.seen.v1';
let weatherChimeAudio=null, weatherChimeSeeded=false;
const weatherChimeSeen=new Map();
try{
  const past=JSON.parse(localStorage.getItem(weatherChimeStorage)||'[]');
  if(Array.isArray(past))for(const row of past.slice(-128)){
    if(Array.isArray(row)&&typeof row[0]==='string'&&Number.isFinite(row[1]))weatherChimeSeen.set(row[0],row[1]);
  }
}catch(_){}
const weatherChimeButton=document.createElement('button');
weatherChimeButton.type='button';
weatherChimeButton.hidden=true;
weatherChimeButton.textContent='Enable weather chime';
weatherChimeButton.title='Optional soft chime. Keep official warnings enabled separately.';
document.querySelector('footer').append(weatherChimeButton);
weatherChimeButton.onclick=async event=>{
  if(!event.isTrusted||state?.weatherPresentation?.weatherChime!==true||demo||state?.sampleReadings)return;
  const Context=window.AudioContext||window.webkitAudioContext;
  if(!Context){weatherChimeButton.textContent='Chime unavailable in this browser';return;}
  try{
    weatherChimeAudio??=new Context();
    await weatherChimeAudio.resume();
    weatherChimeButton.textContent=weatherChimeAudio.state==='running'?'Weather chime enabled':'Tap to enable weather chime';
  }catch(_){weatherChimeButton.textContent='Tap to enable weather chime';}
};
function maybeWeatherChime(alerts,feedStatus){
  const enabled=state?.weatherPresentation?.weatherChime===true&&!demo&&!state?.sampleReadings;
  weatherChimeButton.hidden=!enabled;
  if(feedStatus!=='live'||demo||state?.sampleReadings)return;
  const now=Date.now();
  let fresh=false;
  for(const [key,expiry] of weatherChimeSeen)if(expiry<=now)weatherChimeSeen.delete(key);
  for(const alert of alerts){
    const key=alert.notificationIdentity,expiry=Date.parse(alert.expires),sent=Date.parse(alert.sent);
    if(typeof key!=='string'||!key||!Number.isFinite(sent)||sent>now||!(expiry>now)||
       !['advisory','watch','warning','life'].includes(alert.presentation)||weatherChimeSeen.has(key))continue;
    weatherChimeSeen.set(key,expiry);
    fresh=true;
  }
  while(weatherChimeSeen.size>128)weatherChimeSeen.delete(weatherChimeSeen.keys().next().value);
  if(fresh){try{localStorage.setItem(weatherChimeStorage,JSON.stringify([...weatherChimeSeen]));}catch(_){}}
  const play=enabled&&!lossSinceMs&&fresh&&weatherChimeSeeded&&weatherChimeAudio?.state==='running'&&performance.now()>=rehearsalUntil;
  weatherChimeSeeded=true;
  if(!play)return;
  // One quiet, short sine chime; no siren, broadcast signature or external media.
  try{
    const at=weatherChimeAudio.currentTime,osc=weatherChimeAudio.createOscillator(),gain=weatherChimeAudio.createGain();
    osc.type='sine';osc.frequency.value=587.33;
    gain.gain.setValueAtTime(0.0001,at);gain.gain.exponentialRampToValueAtTime(0.055,at+0.03);
    gain.gain.exponentialRampToValueAtTime(0.0001,at+0.31);
    osc.connect(gain);gain.connect(weatherChimeAudio.destination);
    osc.onended=()=>{osc.disconnect();gain.disconnect();};osc.start(at);osc.stop(at+0.33);
  }catch(_){}
}
let robotMapNext=0, robotMapTurn=0, robotMapRevision=null;
function renderRobotMap(row,kind){
  const panel=get('robot-map'),image=get('robot-map-image');
  if(!panel||!image)return; // separate public demo does not have the private image UI
  const allowed=()=>!demo&&!stale&&state?.singleWallboard===true&&state?.wallboardGuest===false
    &&state?.robotMap===true&&scene()?.id==='roborock';
  const hide=()=>{panel.hidden=true;delete document.body.dataset.robotMap;};
  if(!allowed()||kind!=='normal'){
    ++robotMapTurn;robotMapNext=0;robotMapRevision=null;
    image.onload=image.onerror=null;image.removeAttribute('src');hide();
    return;
  }
  if(robotMapRevision!==state?.revision){
    ++robotMapTurn;robotMapNext=0;robotMapRevision=state?.revision;
    image.onload=image.onerror=null;image.removeAttribute('src');hide();
  }
  if(performance.now()<robotMapNext)return;
  robotMapNext=performance.now()+38000;
  const turn=++robotMapTurn;
  const next=new Image();
  next.onload=()=>{
    if(turn!==robotMapTurn||!allowed())return;
    image.replaceWith(next);next.id='robot-map-image';next.alt='Last floor map reported by Home Assistant';
    panel.hidden=false;document.body.dataset.robotMap='yes';
  };
  next.onerror=()=>{
    if(turn!==robotMapTurn)return;
    image.removeAttribute('src');hide();
  };
  next.src='/household/roborock/map';
}
let bad=0,healthy=0,lossSinceMs=0,lossCaption='',warningAtLoss=false;
function standbyStatus(){
  if(!lossSinceMs||get('standby').hidden)return;
  const elapsed=Math.max(0,Math.floor((Date.now()-lossSinceMs)/1000)),m=Math.floor(elapsed/60),s=String(elapsed%60).padStart(2,'0');
  get('offlineElapsed').textContent=String(m<60?m:Math.floor(m/60)).padStart(2,'0')+':'+s;
  get('offlineStatus').textContent=healthy?'VERIFYING':'OFFLINE';
  get('standbyStatus').textContent=healthy?'Feed responding · verifying '+healthy+' of 2':lossCaption;
}
function lost(caption){
  if(!bad)warningAtLoss=Boolean(!rehearsalUntil&&(lastKind==='warning'||lastKind==='civil'));
  bad++;
  healthy=0;
  stale=true;
  rehearsalUntil=0;
  if(bad>=2||lossSinceMs){
    if(!lossSinceMs)lossSinceMs=Date.now();
    lossCaption=caption;
  }
  weatherTrend.clear();
  if(typeof observeComfort==='function')observeComfort(null);
  render();
}
function verified(){
  const resume=bad||lossSinceMs;
  bad=0;
  stale=false;
  if(lossSinceMs&&++healthy<2)return;
  healthy=0;
  lossSinceMs=0;
  warningAtLoss=false;
  if(resume){
    get('offlineElapsed').textContent='00:00';
    get('offlineStatus').textContent='OFFLINE';
    get('standbyStatus').textContent='Checking connection';
    valVisit=newValVisit();
    valEnteredAt=performance.now();
  }
}
function seasonalAccent(pref,day){
  if(!pref||pref==='off')return '';
  if(pref!=='auto')return ['winter','spring','summer','autumn','halloween','christmas','newyear','independence'].includes(pref)?pref:'';
  const parts=typeof day==='string'&&/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(day)?day.split('-').map(Number):null;
  if(!parts)return '';
  const month=parts[1],date=parts[2];
  if(month===12&&date>=1&&date<=25)return 'christmas';
  if((month===12&&date>=31)||(month===1&&date===1))return 'newyear';
  if(month===10&&date>=24)return 'halloween';
  if(month===7&&date===4)return 'independence';
  return month===12||month<=2?'winter':month<=5?'spring':month<=8?'summer':'autumn';
}
function render(){
  if(!stale)observeWeatherTrend(state?.weather?.current);
  renderWeatherMasthead(demo?fictionalWeather:state?.weather?.current, !stale&&!state?.critical?.active?.length);
  const row=scene();
  const weather=state?.weather;
  const official=stale||weather?.alerts?.status!=='live'?[]:
    (weather.alerts.value??[]).filter(alert=>Date.parse(alert.expires)>Date.now());
  const feedStatus=stale?'stale':weather?.enabled?weather?.alerts?.status??'unknown':'disabled';
  const visibleOfficial=official.filter(alert=>state?.weatherPresentation?.showWeatherNotices!==false||!['watch','advisory'].includes(alert.tier));
  maybeWeatherChime(visibleOfficial,feedStatus);
  const primary=visibleOfficial[0];
  const interruptOfficial=primary?.tier==='warning'&&(['civil','test'].includes(primary.presentation)||state?.weatherPresentation?.interruptWeatherWarnings!==false);
  const displayTier=primary?.tier==='warning'&&!interruptOfficial?'normal':primary?.tier;
  const kind=demo?(typeof window.rvlDemoTier === 'function'?window.rvlDemoTier(scenario.value):scenario.value):(interruptOfficial?displayTier:lossSinceMs?'disconnected':displayTier)??(stale?'normal':
    (performance.now()<rehearsalUntil?state?.rehearsal?.kind??'normal':'normal'));
  lastKind=kind;
  const test=primary?null:conditions[kind];
  const restored=demo&&kind==='restored';
  const outage=kind==='offline'||kind==='disconnected'||restored;
  const blocked=outage||['warning','civil','test'].includes(kind);
  // Keep the notice presentation separate from the active scene runtime.
  // Only verified NWS advisory/watch or labelled rehearsal can be header-only;
  // stale/unknown feeds and true warning takeovers retain their own gates.
  const onlyNotices=official.length>0&&official.every(alert=>['watch','advisory'].includes(alert.tier));
  const verifiedHeaderOnly=!blocked&&!stale&&feedStatus==='live'&&weather?.coverage==='verified'&&onlyNotices;
  const headerOnly=verifiedHeaderOnly||(!blocked&&!stale&&Boolean(test)&&['watch','advisory'].includes(kind));
  const samples=state?.sampleReadings&&row?(demo?row:fixture.get(row.id)):null;
  const cards=row&&state.cards[row.id]?.length?state.cards[row.id]:null;
  const weatherView=row?.id==='weather';
  const pointForecast=weatherView&&weather?.enabled&&weather.forecast.status==='live'?weather.forecast.value??[]:[];
  const outsideRelevant=['now','weather'].includes(row?.id);
  const outside=outsideRelevant?state?.outside:null;
  const sourceTime=outside?clockText(new Date(outside.at)):'';
  const outsideCard=outside?{label:'Outside',value:String(outside.value),unit:outside.unit,
    source:outside.source,status:outside.notice||('Observed '+sourceTime),layout:'lead'}:
    null;
  let readings=pointForecast.length?[...pointForecast]:cards?.length?[...cards]:
    weatherView&&weather?.enabled?[]:[...(samples?.cards??[])];
  if(!demo&&!state?.sampleReadings&&row?.id==='now'){
    const powerEnabled=state.scenes.some(page=>page.id==='power'&&page.configuration==='configured');
    readings=readings.filter(item=>{
      const label=Array.isArray(item)?item[0]:item.label;
      if(label==='Demand'&&!powerEnabled)return false;
      const value=Array.isArray(item)?item[1]:item?.value;
      return value!==null&&value!==undefined&&String(value).trim()!==''&&
        !/^(?:—|–|-|unavailable|unknown|unsupported|not configured|no data)$/i.test(String(value).trim());
    });
  }
  if(outsideCard){
    readings=readings.filter(item=>item.label!=='Outside');
    readings.unshift(outsideCard);
  }
  readings=readings.map(displayTemperatureEntry);
  document.body.dataset.scenario=restored?'restored':outage?'offline':kind;
  document.body.dataset.scene=row?.id??'now';
  const reduced=state?.displayMotion==='reduced'||matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.body.toggleAttribute('data-reduced-motion',reduced);
  document.body.toggleAttribute('data-header-notice',headerOnly);
  document.body.dataset.seasonalTheme=((kind==='normal'&&!primary&&!test)||verifiedHeaderOnly)&&!stale&&!state?.critical?.active?.length?
    seasonalAccent(state?.seasonalTheme,state?.houseClock?.today||localDay(new Date())):'';
  document.body.toggleAttribute('data-weather-motion',!reduced&&state?.weatherGraphics==='animated'&&row?.id==='weather'&&
    ((kind==='normal'&&!primary&&!test)||headerOnly)&&!stale&&!document.hidden&&
    (!weather?.enabled||weather.forecast?.status==='live'&&weather.alerts?.status==='live'));
  // Optional racing is subordinate to the normal broadcast and verified public weather status.
  // Verified non-takeover notices stay visible without stopping telemetry.
  const weatherSafe=weather?.enabled===false||(weather?.enabled===true&&feedStatus==='live'&&weather?.coverage==='verified'&&(!official.length||verifiedHeaderOnly));
  window.RVLRacing?.update({permitted:!demo&&!ingress&&!display&&!stale&&!blocked&&!test&&
    !state?.guestMode&&state?.racing?.enabled===true&&weatherSafe&&
    (!primary||verifiedHeaderOnly)&&!state?.critical?.active?.length&&performance.now()>=rehearsalUntil,
    view:state?.racing?.view,reduced,watch:verifiedHeaderOnly?official.map(alert=>alert.event).slice(0,2).join(' · '):'',
    noticeTier:verifiedHeaderOnly?(official.some(a=>a.tier==='watch')?'watch':'advisory'):''});
  document.body.dataset.theme=state?.theme??'slate';
  const definition=row?(demo?row:row.id==='laundry'&&!state?.sampleReadings?null:fixture.get(row.id)):null;
  const configuredTitle=row?.headline||(!demo&&row?.id==='comfort'?'Comfort & Context':'')||(!demo&&row?.id==='weather'?'Local Futurecast':definition?.title);
  get('eyebrow').textContent=restored?'Test only':outage?'Transmission interrupted':interruptOfficial?'Official weather warning':test?.scene?'Weather rehearsal':definition?.eyebrow??'Radio Valley';
  get('scene-title').textContent=restored?'Signal restored':outage?'Technical difficulties':
    (interruptOfficial?primary.event:null)??test?.scene?.title??configuredTitle??row?.title??'Connecting';
  get('scene-summary').textContent=restored?'TEST ONLY · Choose Normal to resume the demo.':kind==='offline'?'TEST ONLY · Simulated outage.':kind==='disconnected'?
    'The connected viewer is trying to reconnect.':test?.scene?.summary??
    (cards?'Connected readings':samples?samples.summary:row?.id==='cameras'?'':row?.id==='laundry'?'No current washer or dryer readings':row?.id==='roborock'?'No current robot readings':'Awaiting source');
  if(!outage&&interruptOfficial)get('scene-summary').textContent=primary.headline||'National Weather Service';
  else if(!outage&&!test?.scene&&!demo&&state&&(!row||row.configuration==='unconfigured')){
    get('scene-title').textContent=row?(row.headline||row.title):'No pages enabled';
    get('scene-summary').textContent=row?'Not configured':'Enable a page and connect its data sources in Admin settings.';
  }
  else if(!outage&&!test?.scene&&!demo&&!interruptOfficial&&optionalModuleIds.has(row?.id)){
    const mapped=state?.customCards?.[row.id]??[];
    const count=mapped.filter(reading=>reading.status==='Live reading').length;
    const label=count===mapped.length&&count?'All readings current':count?'Some readings unavailable':'Waiting for fresh readings';
    get('scene-summary').textContent=mapped.length?label+' · '+count+' / '+mapped.length+' connected':'No readings mapped yet';
    get('eyebrow').textContent=({domestic:'HOUSEHOLD MONITOR',printer:'WORKSHOP MONITOR',infrastructure:'SYSTEMS MONITOR'})[row.id];
  }
  else if(!outage&&row?.id==='now'&&state?.welcomeText)get('scene-summary').textContent=state.welcomeText;
  else if(!outage&&weatherView&&weather?.enabled)get('scene-summary').textContent=(weather.daily?.length||pointForecast.length)?
    'Official NWS point forecast':'NWS forecast '+(weather.forecast.status==='stale'?'stale':'unavailable');
  if(!blocked&&cards&&['comfort','homewatch','laundry','backup','power','roborock'].includes(row?.id))get('scene-summary').textContent='';
  if(!blocked&&row?.id==='now'&&outsideCard&&weather?.current?.condition){
    outsideCard.status=weather.current.condition+' · '+outsideCard.status;
  }
  const val=get('val-caption'),valAllowed=kind==='normal'&&!stale&&!official.length&&!test;
  const line=valAllowed&&row?state?.val?.[row.id]:null;
  const valNow=performance.now();
  const pin=row?visitCaption(valVisit,line,valAllowed,valNow-valEnteredAt,held?Infinity:deadline-valNow):null;
  const copy=pin?'Val · '+pin.text+(demo?' · Fictional demo':pin.sample?' · Sample data':''):'';
  if(val.textContent!==copy)val.textContent=copy;
  const rail=get('possible-rail');if(rail&&val.parentElement!==rail)rail.append(val);
  document.body.dataset.artwork=get('artwork').hidden?'default':'custom';
  val.hidden=!pin;
  get('notice').hidden=!test&&!primary;
  get('notice-title').textContent=primary?.event??test?.title??'';
  get('notice-text').textContent=primary?
    (weather.alerts.status==='live'?'Official NWS':'Last received · feed status unavailable')+' · Expires '+clockText(new Date(primary.expires)):
    test?.detail??'';
  if(demo)officialPanel(official,primary,feedStatus);
  else get('official-alerts').hidden=true;
  renderInstalledAlert(visibleOfficial,primary,test,kind,feedStatus);
  const standby=get('standby');
  standby.hidden=!outage;
  if(!demo){
    standby.classList.toggle('show',outage);
    standby.classList.toggle('has-warning',outage&&warningAtLoss);
    if(outage){
      const last=get('lastKnown');
      last.hidden=!state||warningAtLoss||state.wallboardGuest||weather?.alerts?.status!=='live';
      last.textContent=last.hidden?'':'Last verified: No verified critical alert';
      if(kind==='offline'){
        get('standbyStatus').textContent='TEST ONLY · Simulated outage.';
        get('offlineElapsed').textContent='00:00';
        get('offlineStatus').textContent='OFFLINE';
      }
      standbyStatus();
    }
  }
  const daylight=get('daylight'),sun=demo?{riseClock:'06:18',setClock:'17:42'}:weather?.daylight;
  const sunriseVisible=!blocked&&['now','weather'].includes(row?.id)&&sun&&
    (demo||Date.now()>=sun.startsAtMs&&Date.now()<sun.expiresAtMs);
  daylight.hidden=!sunriseVisible;
  daylight.textContent=sunriseVisible?'Sunrise '+scheduleTime(sun.riseClock)+' · Sunset '+scheduleTime(sun.setClock)+(demo?' · Sample data':''):'';
  const week=renderWeek(blocked||row?.configuration==='unconfigured'?null:row);
  const shown=blocked&&primary?[]:outage?[]:test?.scene?.cards??readings;
  if(week)get('scene-summary').textContent=week==='Sample calendar'?'Fictional events this week.':week;
  if(row?.id==='calendar'&&get('calendar').classList.contains('rvl-family-month')){
    get('eyebrow').textContent='The month ahead';get('scene-summary').textContent='';
  }
  if(row?.id==='work'&&week&&['This week','Next week'].includes(week)){
    get('eyebrow').textContent=week;get('scene-summary').textContent='';
  }
  const cardsHost=get('cards');
  cardsHost.hidden=outage||!shown.length;
  cardsHost.replaceChildren(...shown.map(card));
  if(!blocked&&row?.id==='now'&&!demo&&!state.sampleReadings){
    if(!row.headline&&row.configuration==='configured'){
      get('eyebrow').textContent='Welcome to';
      get('scene-title').textContent=state.brand==='Radio Valley Live'?'Radio Valley':state.brand;
    }
    if(outsideCard&&!daylight.hidden){
      const sunRow=document.createElement('p');sunRow.className='welcome-sun';
      sunRow.textContent=daylight.textContent;
      cardsHost.querySelector('[data-layout="lead"]')?.append(sunRow);daylight.hidden=true;
    }
    for(const title of cardsHost.querySelectorAll('h2')){
      if(title.textContent==='Demand')title.textContent='Power now';
    }
  }
  if(!blocked&&row?.id==='now'&&outsideCard){
    const icon=currentWeatherArt(weather?.current?.condition);
    if(icon)cardsHost.querySelector('[data-layout="lead"] strong')?.append(icon);
  }
  if(typeof identityReadingGrid==="function")identityReadingGrid(row,shown,cardsHost,blocked);
  document.body.classList.toggle('welcome-now',!blocked&&row?.id==='now'&&!demo&&!state?.sampleReadings);
  document.body.dataset.identityLayout=!blocked&&row&&["weather","power","comfort","backup"].includes(row.id)?row.id:"";
  const alertStatus=weatherView&&weather?.enabled&&!primary&&!official.length&&kind!=='watch'?
    (weather.alerts.status==='live'?'No active NWS alerts at the saved point':'NWS alert status unavailable'):null;
  const customReadings=row?state?.customCards?.[row.id]??[]:[];
  const connected=Boolean(cards||outside||customReadings.some(item=>item.status==='Live reading'));
  const containsSamples=Boolean(samples&&!cards&&!pointForecast.length||customReadings.some(item=>item.source==='Sample data'));
  const status=connected&&containsSamples?'Mixed sample and connected data':connected?'Connected readings':
    containsSamples?'Sample data':row?.configuration==='unconfigured'?'Not configured':state?'Connected viewer':'Connecting';
  get('connection').textContent=demo?'Sample data':outage?'Offline':week??alertStatus??(primary?'Official NWS':status);
  for(const control of [selector,get('previous'),get('next'),get('pause')])control.disabled=blocked||!row;
  get('pause').textContent=held?'Resume':'Hold';
  get('pause').setAttribute('aria-pressed',String(held));
  renderCustom(row,blocked||row?.configuration==='unconfigured');
  if(!blocked&&row?.id==='power'&&!demo){
    const grid=get('custom-grid');
    if(grid.querySelector('.rvl-circuit-card')){
      const title=document.createElement('h2');title.className='circuit-heading';title.textContent='Circuit readings';grid.prepend(title);
    }
  }
  const activeWatch=official.some(alert=>alert.tier==='watch'&&Date.parse(alert.expires)>Date.now());
  const allowWatchVideo=!demo&&!state?.sampleReadings&&!blocked&&feedStatus==='live'&&weather?.coverage==='verified'&&
    performance.now()>=rehearsalUntil&&primary?.tier==='watch';
  renderRobotMap(row,headerOnly?'normal':kind);
  renderMedia(stale||row?.configuration==='unconfigured'?null:row,kind,{
    watch:activeWatch,watchVideo:allowWatchVideo?state?.watchVideo:'',
    noninterrupting:headerOnly||Boolean(primary&&!blocked&&!stale)
  });
  if(demo&&typeof renderPossible==="function")renderPossible(row,blocked);
}
async function refresh(){
  const id=++loadId;
  try{
    const sample=new URL(location.href).searchParams.get('sample')==='1';
    if(display&&location.hash){
      const key=location.hash.slice(1);
      history.replaceState(null,'',location.pathname);
      const paired=await fetch('/display/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key}),signal:AbortSignal.timeout(3000)});
      if(!paired.ok){location.replace('/');return;}
    }
    const endpoint=ingress?('api/viewer'+(sample?'?sample=1':'')):display?'/display/api/viewer':household?'/household/api/viewer':'/api/viewer';
    const response=await fetch(endpoint,{cache:'no-store',signal:AbortSignal.timeout(8000)});
    if([401,403,404].includes(response.status)&&(household||display)){
      state=null;weatherTrend.clear();location.replace('/');return;
    }
    if(!response.ok)throw new Error('Viewer connection failed');
    const data=await response.json();
    if(id!==loadId)return;
    const reference=Date.parse(response.headers.get('Date'))||Date.now();
    if(!Array.isArray(data?.scenes)||!data.cards||!Number.isFinite(data.serverNow)||
       reference-data.serverNow>35000||data.serverNow-reference>5000){
      lost('Local bridge has no recent verified snapshot');
      return;
    }
    verified();
    guest.checked=Boolean(data.guestMode)||(data.singleWallboard?Boolean(data.wallboardGuest):(!household&&!display));
    guest.disabled=Boolean(data.singleWallboard)||Boolean(data.guestMode)||display||(!data.signInAvailable&&!household);
    const previous=scene();
    // Discard observations collected under earlier sharing or source settings.
    if(state?.revision!==data.revision||state?.guestMode!==data.guestMode||
       state?.wallboardGuest!==data.wallboardGuest||
       state?.privateAllowed!==data.privateAllowed||state?.sampleReadings!==data.sampleReadings)weatherTrend.clear();
    if(data.singleWallboard){
      data.scenes=data.scenes.filter(r=>r.id==='now'||(r.configuration==='configured'&&
        (!data.wallboardGuest||r.id==='weather')&&(r.id!=='roborock'||data.robotMap)));
    }
    state=data;
    if(typeof observeComfort==='function')observeComfort(data);
    rehearsalUntil=data.rehearsal?performance.now()+Math.max(0,data.rehearsal.expires-data.serverNow):0;
    get('station').textContent=data.brand;
    document.title=data.brand;
    const art=get('artwork');
    if(data.artwork&&art.getAttribute('src')!==data.artwork)art.setAttribute('src',data.artwork);
    if(!data.artwork)art.removeAttribute('src');
    art.hidden=!data.artwork;
    const order=JSON.stringify(state.scenes.map(row=>[row.id,row.title]));
    if(selector.dataset.order!==order){
      selector.replaceChildren(...state.scenes.map(row=>new Option(row.title,row.id)));
      selector.dataset.order=order;
    }
    if(!scene())select(state.scenes[0]?.id);
    else if(previous?.seconds!==scene().seconds)select(active);
    else{selector.value=active;render();}
  }catch(error){
    if(id!==loadId)return;
    lost(navigator.onLine?'Local bridge unavailable':'Browser offline');
  }
}
get('previous').onclick=()=>step(-1);
get('next').onclick=()=>step(1);
get('pause').onclick=()=>{
  held=!held;
  if(!held)deadline=performance.now()+(scene()?.seconds??15)*1000;
  render();
};
selector.onchange=()=>select(selector.value);
guest.onchange=demo?render:()=>location.assign(guest.checked?'/household/guest':'/household/');
function tick(){
  const now=new Date(), clock=get('clock');
  clock.textContent=clockText(now,true);
  clock.dateTime=now.toISOString();
  if(!demo&&state?.weather?.daylight&&Date.now()>=state.weather.daylight.expiresAtMs)get('daylight').hidden=true;
  const [houseDate,zone]=houseClockDate(now,true);
  get('date').textContent=zone?new Intl.DateTimeFormat(undefined,{weekday:'short',month:'short',day:'numeric',timeZone:zone}).format(houseDate):dateFormat.format(now);
  if(lastKind!=='normal'&&rehearsalUntil&&performance.now()>=rehearsalUntil){
    rehearsalUntil=0;render();
  }
  if(!stale&&!held&&!document.hidden&&!['warning','civil','test','offline','restored'].includes(lastKind)&&
    state&&performance.now()>=deadline)step(1);
}
if(demo){
  state={brand:'Radio Valley Live',theme:'slate',sampleReadings:true,timeFormat:demoQuery.get('time')==='12'?'12h':'24h',
    val:{},valPools:exampleValPools,valVisits:{},
    welcomeText:exampleScenes[0].summary,scenes:demoScenes(demoQuery.get('mode')==='possible'?'possible':'starter'),
    cards:{},calendars:{},video:'',workLayout:'travel',familyLayout:demoQuery.get('family')==='month'?'month':'week',
    customCards:demoQuery.get('cards')==='1'?exampleAddedCards:{},
    cameras:['Sample view A','Sample view B','Sample view C','Sample view D'].map((label,id)=>({id,label,configured:false}))};
  const modeControl=get('demo-mode');
  const motionControl=get('demo-motion');
  motionControl.checked=demoQuery.get('motion')==='1';
  const updateMotion=()=>{document.body.dataset.demoMotion=motionControl.checked?'on':'off';if(active&&document.body.dataset.demoMode==='possible')render();};
  motionControl.onchange=updateMotion;updateMotion();
  function applyDemoMode(mode,initial=false){
    modeControl.value=mode;
    document.body.dataset.demoMode=mode;
    if(typeof possiblePools!=="undefined"){state.valPools=mode==="possible"?possiblePools:exampleValPools;const val=get("val-caption");get("possible-rail").append(val);state.val={};}
    get('demo-starter').setAttribute('aria-pressed',String(mode==='starter'));
    get('demo-possible').setAttribute('aria-pressed',String(mode==='possible'));
    get('demo-mode-note').textContent=mode==='possible'?'Fictional expanded layouts · custom integration required':'Included page types · live sources and custom cards need setup';
    state.scenes=demoScenes(mode);
    if(mode==='starter')state.scenes=state.scenes.map(row=>row.id==='work'?{...row,title:'Work Calendar'}:row);
    if(mode==="possible"&&typeof possibleTitles!=="undefined")state.scenes=state.scenes.map(row=>({...row,title:possibleTitles[row.id],eyebrow:"Expanded broadcast · fictional data",summary:"Sample integration · illustrative readings only"}));
    selector.replaceChildren(...state.scenes.map(item=>new Option(item.title,item.id)));
    if(!initial){const next=state.scenes.some(item=>item.id===active)?active:state.scenes[0].id;select(next,true);}
  }
  applyDemoMode(demoQuery.get('mode')==='possible'?'possible':'starter',true);
  modeControl.onchange=()=>applyDemoMode(modeControl.value);
  get('demo-starter').onclick=()=>applyDemoMode('starter');
  get('demo-possible').onclick=()=>applyDemoMode('possible');

  scenario.onchange=()=>{
    if(scenario.value==='normal')deadline=performance.now()+(scene()?.seconds??15)*1000;
    render();
  };
  const requestedScenario=demoQuery.get('scenario');
  if([...scenario.options].some(option=>option.value===requestedScenario))scenario.value=requestedScenario;
  select(state.scenes.some(row=>row.id===demoQuery.get('scene'))?demoQuery.get('scene'):state.scenes[0]?.id);
}else{
  render();
  let pollTimer,inFlight=false;
  async function waitForPowerEvent(){
    const cursor=state?.instantPower;
    if((!household&&!ingress)||display||stale||bad||lossSinceMs||document.hidden||
       !['now','power'].includes(active)||state?.guestMode||!cursor||
       ['warning','civil','test','offline','restored','disconnected'].includes(lastKind)||
       !/^[a-f0-9]{32}$/.test(cursor.boot)||!Number.isSafeInteger(cursor.sequence))return false;
    const endpoint=ingress?'api/viewer-events':'/household/api/viewer-events';
    try{
      const query=new URLSearchParams({boot:cursor.boot,since:String(cursor.sequence)});
      const response=await fetch(endpoint+'?'+query,{cache:'no-store',signal:AbortSignal.timeout(2400)});
      if(!response.ok)return false;
      const next=await response.json();
      return next.boot===cursor.boot&&Number.isSafeInteger(next.sequence)&&next.sequence>cursor.sequence;
    }catch(_){return false;}
  }
  async function poll(){
    if(inFlight)return;
    clearTimeout(pollTimer);
    inFlight=true;
    const started=performance.now();
    let changed=false;
    try{
      await refresh();
      // Wake the same ordinary viewer projection early; never render a raw
      // event or postpone the 2.5 s full alert/guest/rotation polling cadence.
      if(performance.now()-started<300)changed=await waitForPowerEvent();
    }
    finally{
      inFlight=false;
      const interval=bad||lossSinceMs?10000:2500;
      pollTimer=setTimeout(poll,changed?100:Math.max(100,interval-(performance.now()-started)));
    }
  }
  window.addEventListener('online',poll);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)poll();});
  setInterval(standbyStatus,1000);
  poll();
}
window.addEventListener('resize',()=>{if(scene()?.id==='calendar')render();});
tick();
setInterval(tick,250);

document.addEventListener('visibilitychange',()=>{if(state?.weatherGraphics==='animated')render();});
