'use strict';
const get=id=>document.getElementById(id);
const clocks={
  '24h':new Intl.DateTimeFormat(undefined,{hour:'2-digit',minute:'2-digit',hourCycle:'h23'}),
  '12h':new Intl.DateTimeFormat('en-US',{hour:'numeric',minute:'2-digit',hourCycle:'h12'}),
};
function clockText(date){return clocks[state?.timeFormat==='12h'?'12h':'24h'].format(date);}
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
let state=null,active=null,held=false,deadline=0,rehearsalUntil=0,loadId=0,mediaKey=null,stale=false,lastKind=null,workWeek=0,cardPage=0,valVisit=newValVisit();
const household=location.pathname==='/household/';
guest.checked=!household;
const conditions=sampleConditions;
const fixture=new Map(exampleScenes.map(scene=>[scene.id,scene]));
function scene(){
  return state?.scenes.find(row=>row.id===active);
}
function select(id,newVisit=false){
  const changed=active!==id||newVisit;
  if(changed){workWeek=0;cardPage=0;valVisit=newValVisit();
    if(demo&&state?.valPools?.[id]){const pool=state.valPools[id];const i=state.valVisits[id]??0;state.val[id]=pool[i%pool.length];state.valVisits[id]=i+1;}}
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
function card(data){
  const entry=Array.isArray(data)?{label:data[0],value:data[1],source:data[2]}:data;
  const item=document.createElement('article');
  if(entry.layout)item.dataset.layout=entry.layout;
  for(const [tag,text] of [['h2',entry.label],['strong',entry.value],['p',entry.status],['p',entry.source]]){
    if(!text)continue;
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
  const now=new Date(),monday=nextDay(now,-((now.getDay()+6)%7)+workWeek*7);
  const start=localDay(monday),end=localDay(nextDay(monday,6));
  const rows=(sample?sampleWork(now):feed.events).filter(item=>item.date<=end&&item.through>=start);
  const next=document.createElement('button');
  next.type='button';next.textContent=workWeek?'This week':'Next week';
  next.onclick=()=>{workWeek=1-workWeek;render();};
  const header=document.createElement('div');
  header.className='work-week-control';
  header.append(document.createTextNode(dateFormat.format(monday)+' – '+dateFormat.format(nextDay(monday,6))),next);
  const cards=rows.map(item=>{
    const tile=document.createElement('article');tile.className='day';
    const date=iso=>dateFormat.format(new Date(iso+'T12:00:00'));
    const title=document.createElement('h2');title.textContent=item.title;tile.append(title);
    const lines=[date(item.date)+(item.through===item.date?'':' → '+date(item.through))];
    if(item.allDay)lines.push('All day');
    if(item.start)lines.push('Scheduled start '+scheduleTime(item.start));
    if(item.finish)lines.push('Expected finish '+scheduleTime(item.finish)+(item.through===item.date?'':' · '+date(item.through)));
    if(item.home)lines.push('Expected home '+scheduleTime(item.home));
    if(item.location)lines.push(item.location);
    if(state.workLayout==='travel'){
      for(const [i,stop] of (item.stops??[]).entries())
        lines.push((i+1)+'. '+stop.label+(stop.minutes==null?'':' · '+stop.minutes+' min travel'));
      lines.push(...(item.details??[]));
    }
    for(const line of lines){
      const detail=document.createElement('p');detail.textContent=line;tile.append(detail);
    }
    return tile;
  });
  if(!cards.length){
    const empty=document.createElement('p');empty.textContent='No shifts listed on your Work Calendar';cards.push(empty);
  }
  grid.className='calendar work-week';grid.hidden=false;grid.replaceChildren(header,...cards);
  return sample?'Sample Work calendar':'Connected Work calendar';
}
function renderWeek(row){
  const grid=get('calendar');
  const feed=state?.calendars?.[row?.id];
  if(row?.id==='work')return renderWork(grid,feed);
  grid.className='calendar';
  if(!row||!['calendar','work'].includes(row.id)){grid.hidden=true;grid.replaceChildren();return null;}
  const sample=row.id==='calendar'&&!feed&&state.sampleReadings;
  if(!feed&&!sample){grid.hidden=true;grid.replaceChildren();return 'Calendar unavailable';}
  if(feed?.status==='unavailable'){grid.hidden=true;grid.replaceChildren();return 'Calendar unavailable';}
  const now=new Date(),monday=nextDay(now,-((now.getDay()+6)%7));
  const month=state.familyLayout==='month';
  const monthFits=RadioValleyFamilyMonth.fits();
  const source=sample?'Sample calendar':'Connected calendar';
  if(month&&monthFits&&RadioValleyFamilyMonth.render(grid,sample?RadioValleyFamilyMonth.sampleMonth(now):feed.month,
      sample?localDay(now):state.familyToday,{sample,formatTime:scheduleTime}))return source+' · Month';
  const events=sample?exampleWeek(now):feed.events;
  const days=Array.from({length:7},(_,offset)=>{
    const date=nextDay(monday,offset),day=document.createElement('article');
    day.className='day';
    const label=document.createElement('h2');
    label.textContent=weekHeading.format(date);day.append(label);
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
  grid.hidden=false;grid.replaceChildren(...days);
  return month?source+(monthFits?' · Month data incomplete, showing Week':' · Showing Week on this display'):source;
}
function renderMedia(row,kind){
  const host=get('media');
  const cameras=row?.id==='cameras'&&state.cameras.length?state.cameras:null;
  const weatherVideo=row?.id==='weather'?state.video:'';
  const key=kind==='normal'&&(cameras?JSON.stringify(cameras):weatherVideo);
  if(key===mediaKey)return;
  mediaKey=key;
  host.replaceChildren();host.hidden=!key;
  if(!key)return;
  if(cameras){
    for(const camera of cameras){
      const tile=document.createElement('figure'),caption=document.createElement('figcaption');
      caption.textContent=camera.label;
      const status=document.createElement('p');
      status.textContent=demo?'Sample camera slot':camera.configured?'Connecting…':'Unavailable';
      tile.append(status);
      if(camera.configured){
        const video=document.createElement('video');
        video.autoplay=true;video.playsInline=true;video.defaultMuted=true;video.muted=true;
        video.src='/household/camera/'+encodeURIComponent(camera.id);
        video.onplaying=()=>{status.hidden=true;};
        video.onerror=()=>{video.hidden=true;status.hidden=false;status.textContent='Unavailable';};
        video.onended=video.onerror;
        tile.append(video);
        video.play().catch(()=>{
          if(video.hidden||!video.isConnected)return;
          video.controls=true;status.hidden=false;status.textContent='Press Play';
        });
      }
      tile.append(caption);host.append(tile);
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
  const full=Boolean((primary?.tier==='warning')||(!primary&&['warning','civil','test'].includes(kind)));
  const banner=Boolean(!full&&(primary||test||feedStatus==='unknown'||feedStatus==='stale'));
  strip.hidden=!banner;screen.hidden=!full;
  get('notice').hidden=true;
  const header=document.querySelector('body > header'),headerAlert=get('installed-header-alert');
  const headerTier=banner&&(primary?.tier==='advisory'||primary?.tier==='watch'||(!primary&&test&&['advisory','watch'].includes(kind)))?(primary?.tier??kind):'';
  header.dataset.alertTier=headerTier;
  headerAlert.hidden=!headerTier;
  if(headerTier){
    get('installed-header-label').textContent=primary?(feedStatus==='live'?'OFFICIAL NWS POINT ALERT':'LAST RECEIVED · LIVE STATUS UNAVAILABLE'):'TEST ONLY · NO ACTION REQUIRED';
    get('installed-header-title').textContent=primary?.event??test.title;
  }
  const tier=primary?.presentation??(kind==='civil'?'civil':kind==='test'?'test':'warning');
  const weatherWarnings=new Set(['Severe Thunderstorm Warning','Tornado Warning','Flash Flood Warning','Flood Warning','Winter Storm Warning','Blizzard Warning','Ice Storm Warning','Snow Squall Warning','High Wind Warning','Extreme Wind Warning','Hurricane Warning','Tropical Storm Warning','Typhoon Warning','Dust Storm Warning','Tsunami Warning']);
  const eligible=full&&['warning','life'].includes(tier)&&(primary?feedStatus==='live'&&weatherWarnings.has(primary.event):kind==='warning');
  const playerKey=eligible?(primary?[primary.event,primary.sent,primary.area,tier].join('|'):'rehearsal|'+(state?.rehearsal?.id??kind)):'';
  if(typeof installedWarningPlayer!=='undefined')installedWarningPlayer.sync(eligible?state?.warningVideo:'',playerKey);
  for(const node of document.querySelectorAll('body > header, body > main, body > footer, #installed-alert-strip'))node.inert=full;
  const status=feedStatus==='live'?'Official NWS point alert':'Last received · live status unavailable';
  const timeText=value=>value?new Date(value).toLocaleString():'';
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

function renderCustom(row, hidden){
  const section=get('custom-reading');
  const cards=!hidden&&row?state?.customCards?.[row.id]??[]:[];
  section.hidden=!cards.length;
  const pages=[];
  let used=0;
  for(const reading of cards){
    const width=reading.layout==='wide'?2:1;
    if(!pages.length||used+width>3){pages.push([]);used=0;}
    pages.at(-1).push(reading);used+=width;
  }
  cardPage=Math.min(cardPage,Math.max(0,pages.length-1));
  get('custom-grid').replaceChildren(...(pages[cardPage]??[]).map(card));
  get('card-navigation').hidden=pages.length<2;
  get('card-page').textContent=pages.length>1?(cardPage+1)+' / '+pages.length:'';
  get('card-previous').disabled=cardPage===0;
  get('card-next').disabled=cardPage>=pages.length-1;
}
get('card-previous').onclick=()=>{cardPage--;render();};
get('card-next').onclick=()=>{cardPage++;render();};
function render(){
  const row=scene();
  const weather=state?.weather;
  const official=(weather?.alerts?.value??[]).filter(alert=>!stale||Date.parse(alert.expires)>Date.now());
  const feedStatus=stale?'stale':weather?.enabled?weather?.alerts?.status??'unknown':'disabled';
  const primary=official[0];
  const kind=demo?(typeof window.rvlDemoTier === 'function'?window.rvlDemoTier(scenario.value):scenario.value):primary?.tier??(stale?'disconnected':
    (performance.now()<rehearsalUntil?state?.rehearsal?.kind??'normal':'normal'));
  lastKind=kind;
  const test=primary?null:conditions[kind];
  const restored=demo&&kind==='restored';
  const outage=kind==='offline'||kind==='disconnected'||restored;
  const blocked=outage||['warning','civil','test'].includes(kind);
  const samples=state?.sampleReadings&&row?(demo?row:fixture.get(row.id)):null;
  const cards=row&&state.cards[row.id]?.length?state.cards[row.id]:null;
  const weatherView=row?.id==='weather';
  const pointForecast=weatherView&&weather?.enabled&&weather.forecast.status==='live'?weather.forecast.value??[]:[];
  const outsideRelevant=['now','weather'].includes(row?.id);
  const outside=outsideRelevant?state?.outside:null;
  const outsideExpected=outsideRelevant&&(weather?.enabled||state?.linkedHA);
  const sourceTime=outside?clockText(new Date(outside.at)):'';
  const outsideCard=outside?{label:'Outside',value:String(outside.value),unit:outside.unit,
    source:outside.source,status:'Observed '+sourceTime,layout:'lead'}:
    outsideExpected?{label:'Outside',value:'Unavailable',source:'Selected temperature source'}:null;
  let readings=pointForecast.length?[...pointForecast]:cards?.length?[...cards]:
    weatherView&&weather?.enabled?[]:[...(samples?.cards??[])];
  if(outsideCard){
    readings=readings.filter(item=>item.label!=='Outside');
    readings.unshift(outsideCard);
  }
  document.body.dataset.scenario=restored?'restored':outage?'offline':kind;
  document.body.dataset.scene=row?.id??'now';
  document.body.dataset.theme=state?.theme??'slate';
  const definition=row?(demo?row:fixture.get(row.id)):null;
  get('eyebrow').textContent=restored?'Test only':outage?'Transmission interrupted':primary?.tier==='warning'?'Official weather warning':test?.scene?'Weather rehearsal':definition?.eyebrow??'Radio Valley';
  get('scene-title').textContent=restored?'Signal restored':outage?'Technical difficulties':
    (primary?.tier==='warning'?primary.event:null)??test?.scene?.title??(row?.headline||definition?.title)??row?.title??'Connecting';
  get('scene-summary').textContent=restored?'TEST ONLY · Choose Normal to resume the demo.':kind==='offline'?'TEST ONLY · Simulated outage.':kind==='disconnected'?
    'The connected viewer is trying to reconnect.':test?.scene?.summary??
    (cards?'Connected readings':samples?samples.summary:row?.id==='cameras'?'':'Awaiting source');
  if(!outage&&primary?.tier==='warning')get('scene-summary').textContent=primary.headline||'National Weather Service';
  else if(!outage&&row?.id==='now'&&state?.welcomeText)get('scene-summary').textContent=state.welcomeText;
  else if(!outage&&weatherView&&weather?.enabled)get('scene-summary').textContent=(weather.daily?.length||pointForecast.length)?
    'Official NWS point forecast':'NWS forecast '+(weather.forecast.status==='stale'?'stale':'unavailable');
  const val=get('val-caption'),line=kind==='normal'&&!stale&&!official.length&&!test&&row?state?.val?.[row.id]:null;
  const pin=row?visitCaption(valVisit,line,Boolean(line)):null;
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
  renderInstalledAlert(official,primary,test,kind,feedStatus);
  get('standby').hidden=!outage;
  const daylight=get('daylight'),sun=demo?{riseClock:'06:18',setClock:'17:42'}:weather?.daylight;
  const sunriseVisible=!blocked&&['now','weather'].includes(row?.id)&&sun&&
    (demo||Date.now()>=sun.startsAtMs&&Date.now()<sun.expiresAtMs);
  daylight.hidden=!sunriseVisible;
  daylight.textContent=sunriseVisible?'Sunrise '+scheduleTime(sun.riseClock)+' · Sunset '+scheduleTime(sun.setClock)+(demo?' · Sample data':''):'';
  const week=renderWeek(blocked?null:row);
  const shown=blocked&&primary?[]:outage?[]:test?.scene?.cards??readings;
  if(week)get('scene-summary').textContent=week==='Sample calendar'?'Fictional events this week.':week;
  if(row?.id==='calendar'&&get('calendar').classList.contains('rvl-family-month'))get('eyebrow').textContent='The month ahead';
  const cardsHost=get('cards');
  cardsHost.hidden=outage||!shown.length;
  cardsHost.replaceChildren(...shown.map(card));
  if(typeof identityReadingGrid==="function")identityReadingGrid(row,shown,cardsHost,blocked);
  document.body.dataset.identityLayout=!blocked&&row&&["weather","power"].includes(row.id)?row.id:"";
  const alertStatus=weatherView&&weather?.enabled&&!primary&&kind!=='watch'?
    (weather.alerts.status==='live'?'No active NWS alerts at the saved point':'NWS alert status unavailable'):null;
  const customReadings=row?state?.customCards?.[row.id]??[]:[];
  const connected=Boolean(cards||outside||customReadings.some(item=>item.status==='Live reading'));
  const containsSamples=Boolean(samples&&!cards&&!pointForecast.length||customReadings.some(item=>item.source==='Sample data'));
  const status=connected&&containsSamples?'Mixed sample and connected data':connected?'Connected readings':
    containsSamples||shown.length?'Sample data':state?'Connected viewer':'Connecting';
  get('connection').textContent=demo?'Sample data':outage?'Offline':week??alertStatus??(primary?'Official NWS':status);
  for(const control of [selector,get('previous'),get('next'),get('pause')])control.disabled=blocked||!row;
  get('pause').textContent=held?'Resume':'Hold';
  get('pause').setAttribute('aria-pressed',String(held));
  renderCustom(row,blocked);
  renderMedia(row,kind);
  if(demo&&typeof renderPossible==="function")renderPossible(row,blocked);
}
async function refresh(){
  const id=++loadId;
  try{
    const sample=new URL(location.href).searchParams.get('sample')==='1';
    const endpoint=ingress?('api/viewer'+(sample?'?sample=1':'')):household?'/household/api/viewer':'/api/viewer';
    const response=await fetch(endpoint,{signal:AbortSignal.timeout(3000)});
    if(response.status===403&&household){location.replace('/');return;}
    if(!response.ok)throw new Error('Viewer connection failed');
    const data=await response.json();
    if(id!==loadId)return;
    stale=false;
    guest.checked=!household;
    guest.disabled=!data.signInAvailable&&!household;
    const previous=scene();
    state=data;
    rehearsalUntil=data.rehearsal?performance.now()+Math.max(0,data.rehearsal.expires-data.serverNow):0;
    get('station').textContent=data.brand;
    document.title=data.brand;
    const art=get('artwork');
    if(data.artwork&&art.getAttribute('src')!==data.artwork)art.setAttribute('src',data.artwork);
    if(!data.artwork)art.removeAttribute('src');
    art.hidden=!data.artwork;
    const order=state.scenes.map(row=>row.id).join(',');
    if(selector.dataset.order!==order){
      selector.replaceChildren(...state.scenes.map(row=>new Option(row.title,row.id)));
      selector.dataset.order=order;
    }
    if(!scene())select(state.scenes[0]?.id);
    else if(previous?.seconds!==scene().seconds)select(active);
    else{selector.value=active;render();}
  }catch(error){
    if(id!==loadId)return;
    stale=true;
    render();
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
  clock.textContent=clockText(now);
  clock.dateTime=now.toISOString();
  if(!demo&&state?.weather?.daylight&&Date.now()>=state.weather.daylight.expiresAtMs)get('daylight').hidden=true;
  get('date').textContent=dateFormat.format(now);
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
  refresh();
  setInterval(refresh,2500);
}
window.addEventListener('resize',()=>{if(scene()?.id==='calendar')render();});
tick();
setInterval(tick,250);
