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
let state=null,active=null,held=false,deadline=0,rehearsalUntil=0,loadId=0,mediaKey=null,stale=false,lastKind=null,workWeek=0,cardPage=0,valPin=null;
const household=location.pathname==='/household/';
guest.checked=!household;
const conditions=sampleConditions;
const fixture=new Map(exampleScenes.map(scene=>[scene.id,scene]));
function scene(){
  return state?.scenes.find(row=>row.id===active);
}
function select(id){
  if(active!==id){workWeek=0;cardPage=0;valPin=null;}
  active=id;
  deadline=performance.now()+(scene()?.seconds??15)*1000;
  selector.value=id??'';
  render();
}
function step(offset){
  const list=state?.scenes;
  if(!list?.length)return;
  const index=list.findIndex(row=>row.id===active);
  select(list[(index+offset+list.length)%list.length].id);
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
// Forecast decoration does not select a scene or change alert handling.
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
function weatherMotionAllowed(graphics, scenario, officialTier, stale, backgrounded, weather){
  const ordinary=scenario==='normal'&&!officialTier;
  const noninterrupting=['watch','advisory'].includes(scenario)&&officialTier===scenario&&weather?.alerts?.status==='live';
  return graphics==='animated'&&(ordinary||noninterrupting)&&!stale&&!backgrounded&&
    (!weather?.enabled||weather.alerts?.status==='live');
}
function forecastMotionData(entry, now){
  if(entry?.source==='NWS point forecast'){
    if(!Number.isFinite(Date.parse(entry.validUntil))||Date.parse(entry.validUntil)<=now)return null;
    const f=typeof entry.value==='number'?(entry.unit==='°F'?entry.value:entry.unit==='°C'?entry.value*1.8+32:null):null;
    const kind=weatherMotionKind(entry.status,f,entry.daytime);
    return {kind,frost:kind==='ice'||(entry.daytime===false&&Number.isFinite(f)&&f<32)};
  }
  if(entry?.source==='Sample forecast'&&entry.forecastCondition)
    return {kind:weatherMotionKind(entry.forecastCondition,Number(entry.value),true),frost:false};
  return null;
}
function setWeatherBackdrop(allowed,row,weather,sampling){
  const host=get('weather-motion-backdrop'), caption=get('weather-motion-source');
  if(!host||!caption)return;
  const observed=weather?.currentConditions, elapsed=Date.now()-Date.parse(observed?.observedAt);
  const condition=allowed&&['now','weather'].includes(row?.id)?
    weather?.enabled?(elapsed>=-30000&&elapsed<=5400000?observed?.description:null):sampling?'Partly cloudy':null:null;
  const kind=weatherMotionKind(condition,observed?.temperatureF,null);
  if(!kind){host.hidden=true;delete host.dataset.rvlMotion;caption.hidden=true;caption.textContent='';return;}
  host.dataset.rvlMotion=kind;
  host.hidden=false;
  caption.textContent=(weather?.enabled?'Nearby NWS observation':'Sample conditions')+' · '+condition;
  caption.hidden=false;
}
function decorateWeatherForecast(item,entry){
  const fx=forecastMotionData(entry,Date.now());
  if(!fx||(!fx.kind&&!fx.frost))return;
  item.dataset.rvlMotion=fx.kind||'frost';
  const layer=document.createElement('span');layer.className='rvl-forecast-motion';layer.setAttribute('aria-hidden','true');
  // Continue the same animation phase when the viewer refreshes its cards.
  layer.style.setProperty('--rvl-motion-offset',-Math.round(performance.now())+'ms');
  if(fx.kind==='rain'||fx.kind==='heat'){
    const accent=document.createElement('span');accent.className='rvl-fc-detail';layer.append(accent);
  }
  if(fx.frost){
    const frost=document.createElementNS('http://www.w3.org/2000/svg','svg');
    frost.setAttribute('viewBox','0 0 120 11');frost.setAttribute('preserveAspectRatio','none');frost.setAttribute('class','rvl-forecast-frost');
    const path=document.createElementNS(frost.namespaceURI,'path');
    path.setAttribute('d','M0 0H120V3L113 2l-2 3-2-1-1 6-2-7-5 1-4-2-8 2-1 3-2-4-7 1-7-2-2 2-2-1-1 4-2-5-8 2-3-1-2 3-1-4-5 1-1 7-2-6-4-2-8 2-4-5-8 1-3 2-4-3-4 1Z');
    frost.append(path);layer.append(frost);
  }
  item.prepend(layer);
}

function render(){
  const row=scene();
  const weather=state?.weather;
  const official=stale?[]:weather?.alerts?.value??[];
  const primary=official[0];
  const kind=demo?scenario.value:stale?'disconnected':primary?.tier??
    (performance.now()<rehearsalUntil?state?.rehearsal?.kind??'normal':'normal');
  lastKind=kind;
  const test=primary?null:conditions[kind];
  const restored=demo&&kind==='restored';
  const outage=kind==='offline'||kind==='disconnected'||restored;
  const blocked=outage||kind==='warning';
  const samples=state?.sampleReadings&&row?fixture.get(row.id):null;
  const cards=row&&state.cards[row.id]?.length?state.cards[row.id]:null;
  const weatherView=row?.id==='weather';
  const animateWeather=weatherMotionAllowed(state?.weatherGraphics,kind,primary?.tier,stale,document.hidden,weather);
  const pointForecast=weatherView&&weather?.enabled&&weather.forecast.status==='live'?weather.forecast.value??[]:[];
  const outsideRelevant=['now','weather'].includes(row?.id);
  const outside=outsideRelevant?state?.outside:null;
  const outsideExpected=outsideRelevant&&(weather?.enabled||state?.linkedHA);
  const sourceTime=outside?clockText(new Date(outside.at)):'';
  const outsideCard=outside?{label:'Outside',value:String(outside.value),unit:outside.unit,
    source:outside.source,status:'Observed '+sourceTime,layout:'lead'}:
    outsideExpected?{label:'Outside',value:'Unavailable',source:'Selected temperature source'}:null;
  let readings=pointForecast.length?[...pointForecast]:cards?.length&&!weatherView?[...cards]:
    weatherView&&weather?.enabled?[]:[...(samples?.cards??[])];
  if(outsideCard){
    readings=readings.filter(item=>item.label!=='Outside');
    readings.unshift(outsideCard);
  }
  document.body.dataset.scenario=restored?'restored':outage?'offline':kind;
  document.body.dataset.scene=row?.id??'now';
  document.body.dataset.theme=state?.theme??'slate';
  const definition=row?fixture.get(row.id):null;
  get('eyebrow').textContent=restored?'Test only':outage?'Transmission interrupted':primary?.tier==='warning'?'Official weather warning':test?.scene?'Weather rehearsal':definition?.eyebrow??'Radio Valley';
  get('scene-title').textContent=restored?'Signal restored':outage?'Technical difficulties':
    (primary?.tier==='warning'?primary.event:null)??test?.scene?.title??(row?.headline||definition?.title)??row?.title??'Connecting';
  get('scene-summary').textContent=restored?'TEST ONLY · Choose Normal to resume the demo.':kind==='offline'?'TEST ONLY · Simulated outage.':kind==='disconnected'?
    'The connected viewer is trying to reconnect.':test?.scene?.summary??
    (cards?'Connected readings':samples?samples.summary:row?.id==='cameras'?'':'Awaiting source');
  if(!outage&&primary?.tier==='warning')get('scene-summary').textContent=primary.headline||'National Weather Service';
  else if(!outage&&row?.id==='now'&&state?.welcomeText)get('scene-summary').textContent=state.welcomeText;
  else if(!outage&&weatherView&&weather?.enabled)get('scene-summary').textContent=pointForecast.length?
    'Official NWS point forecast':'NWS forecast '+(weather.forecast.status==='stale'?'stale':'unavailable');
  const homeName=get('home-name');
  if(homeName){
    const name=kind==='normal'&&!stale&&!official.length&&!test&&row?.id==='now'?state?.homeName:'';
    homeName.textContent=name||'';
    homeName.hidden=!name;
  }
  const val=get('val-caption'),line=kind==='normal'&&!stale&&!official.length&&!test&&row?state?.val?.[row.id]:null;
  if(!line)valPin=null;
  else if(!valPin)valPin={scene:row.id,...line};
  val.hidden=!line;
  val.textContent=line?'Val · '+valPin.text+(demo?' · Fictional demo':valPin.sample?' · Sample data':''):'';
  get('notice').hidden=!test&&!primary;
  get('notice-title').textContent=primary?.event??test?.title??'';
  get('notice-text').textContent=primary?
    (weather.alerts.status==='live'?'Official NWS':'Last received · feed status unavailable')+' · Expires '+clockText(new Date(primary.expires)):
    test?.detail??'';
  officialPanel(official,primary,weather?.alerts?.status);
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
  document.body.toggleAttribute('data-weather-motion',animateWeather);
  setWeatherBackdrop(animateWeather,row,weather,state?.sampleReadings&&!state?.linkedHA);
  const stationHost=get('ha-station-readings');
  if(stationHost){
    const stationRows=weatherView&&!outage&&!blocked&&!test?.scene&&state?.linkedHA?cards??[]:[];
    stationHost.hidden=!stationRows.length;
    stationHost.replaceChildren(...stationRows.map(([label,value])=>{
      const tile=document.createElement('article'),title=document.createElement('span'),reading=document.createElement('strong');
      title.textContent=label;reading.textContent=value;tile.append(title,reading);return tile;
    }));
  }
  const cardsHost=get('cards');
  cardsHost.hidden=outage||!shown.length;
  cardsHost.replaceChildren(...shown.map(entry=>{
    const drawMotion=animateWeather&&weatherView;
    const info=drawMotion&&entry?.source==='Sample forecast'&&entry.forecastCondition?
      {...entry,status:entry.forecastCondition+' · '+entry.status}:entry;
    const item=card(info);
    if(drawMotion)decorateWeatherForecast(item,entry);
    return item;
  }));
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
    const stationID=get('station-id');
    if(stationID)stationID.textContent=data.stationID||'Valley station';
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
  if(!stale&&!held&&!document.hidden&&!['warning','offline','restored'].includes(lastKind)&&
    state&&performance.now()>=deadline)step(1);
}
if(demo){
  state={brand:'Radio Valley Live',theme:'slate',sampleReadings:true,timeFormat:demoQuery.get('time')==='12'?'12h':'24h',
    val:{now:{text:'Some stations have a helicopter. We have a very good screen.'},power:{text:"And now for current affairs. Sorry, I couldn't resist."},comfort:{text:'And now, the indoor weather report. Yes, we have one of those too.'},weather:{text:'I tried to start a weather fan club. It was mostly people interested in wind.'}},
    welcomeText:exampleScenes[0].summary,scenes:exampleScenes.filter(item=>item.demoEnabled!==false||(['work','cameras'].includes(item.id)&&demoQuery.get(item.id)==='1')),
    cards:{},calendars:{},video:'',workLayout:'travel',familyLayout:demoQuery.get('family')==='month'?'month':'week',
    customCards:demoQuery.get('cards')==='1'?exampleAddedCards:{},
    cameras:demoQuery.get('cameras')==='1'?['North view','East view','South view','West view'].map((label,id)=>({id,label,configured:false})):[]};
  for(const item of state.scenes)selector.add(new Option(item.title,item.id));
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
document.addEventListener('visibilitychange',()=>{if(state?.weatherGraphics==='animated')render();});
window.addEventListener('resize',()=>{if(scene()?.id==='calendar')render();});
tick();
setInterval(tick,250);
