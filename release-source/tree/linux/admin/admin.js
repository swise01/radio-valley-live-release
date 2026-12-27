'use strict';
const get=id=>document.getElementById(id);
const flagLabels={
  weatherVideo:'Show muted Weather video',
  weatherChime:'Chime for new official weather alerts',
  showWeatherNotices:'Show watches and advisories',
  interruptWeatherWarnings:'Interrupt the board for official warnings',
  showWatchVideo:'Play the configured watch video on the Weather page during a live watch (muted)',
  showWarningVideo:'Play the configured warning video on live warnings (starts muted)',
  rehearsals:'Allow shared screen rehearsals',
  allowPrivate:'Show private pages on this Wallboard when Guest Mode is off',
  guestMode:'Guest Mode (hide calendar details, work, cameras and other private content on every display)',
};
const valScenes={now:'Now',power:'Power & Energy',comfort:'Comfort',weather:'Weather',backup:'Backup Power'};
let model, confirmedPoint=null, haMethod=null, firstPointAutoEnable=true, cityHeadline='', autoHeadline='';
const adminBase=document.body.dataset.adminBase||'/';
const requirements={
  now:'Clock and date, plus readings from configured sources.',
  weather:'Confirm a forecast location in Weather settings.',
  comfort:'Optional Home Assistant indoor sensor.',
  power:'Optional Home Assistant demand and energy sensors.',
  backup:'Optional Home Assistant runtime and charge sensors.',
  calendar:'Requires a private Family iCal feed.',
  work:'Private Work iCal feed. Optional.',
  cameras:'Private go2rtc alias or HTTPS MP4 source. Home Assistant is optional.',
  domestic:'Private custom cards for appliances, utilities and starter telemetry.',
  printer:'Private printer status and readings. Configure activity under Optional features.',
  infrastructure:'Private custom cards for network, storage and host health.',
};
const metricsByScene={outside:['now','weather'],indoor:['now','comfort'],demand:['now','power'],energy:['power'],current:['power'],runtime:['backup'],charge:['backup']};
function updateVisibility(){
  const enabled=new Set(model.settings.scenes.filter(row=>row.enabled).map(row=>row.id));
  get('ha').hidden=!['connected','origin-changed'].includes(model.haSignIn)&&get('integration').value!=='ha';
  for(const [id,pages] of Object.entries(metricsByScene))get(id).closest('label').hidden=!pages.some(page=>enabled.has(page));
  for(const [id,scene] of [['family-settings','calendar'],['work-secret','work'],['camera-settings','cameras']])get(id).hidden=!enabled.has(scene);
  get('no-private-sources').hidden=['calendar','work','cameras'].some(id=>enabled.has(id));
}
function preview(){
  get('preview-station').textContent=get('brand').value+' · '+get('welcomeText').value;
  get('preview-pages').replaceChildren(...model.settings.scenes.filter(row=>row.enabled).map(row=>{
    const copy=model.settings.pageCopy[row.id];
    return node('li',(copy.headline||copy.name)+' · '+row.seconds+' sec');
  }));
}
function pointValues(){
  if(!get('latitude').value||!get('longitude').value)return null;
  const latitude=get('latitude').valueAsNumber,longitude=get('longitude').valueAsNumber;
  return Number.isFinite(latitude)&&Math.abs(latitude)<=90&&Number.isFinite(longitude)&&Math.abs(longitude)<=180?
    {latitude,longitude}:null;
}
function pointMarker(){
  const point=pointValues(),marker=get('marker');
  marker.hidden=!point;
  if(!point)return;
  marker.style.left=((point.longitude+180)/360*100)+'%';
  marker.style.top=((90-point.latitude)/180*100)+'%';
}
function confirmPoint(){
  confirmedPoint=pointValues();
  if(confirmedPoint&&firstPointAutoEnable&&model?.settings.weather.latitude===null&&model.settings.weather.longitude===null)get('nwsEnabled').checked=true;
  if(confirmedPoint&&get('wizard-weather')&&!wizardWeatherChosen&&get('nwsEnabled').checked){get('wizard-weather').checked=true;enablePage('weather',true);}
  pointMarker();
  get('point-status').textContent=confirmedPoint?
    'Point confirmed. Save settings to apply it.':'Enter a valid latitude and longitude first.';
}
function showRacingDestination(){
  const port=Number(get('racing-port').value),valid=Number.isInteger(port)&&port>=1024&&port<=65535&&!(port>=5200&&port<=5300);
  let host='';
  try{
    const url=new URL(model.tvViewer||model.viewer);
    const octets=url.hostname.split('.').map(Number);
    if(octets.length===4&&octets.every(n=>Number.isInteger(n)&&n>=0&&n<=255)&&
       (octets[0]===10||(octets[0]===172&&octets[1]>=16&&octets[1]<=31)||(octets[0]===192&&octets[1]===168)))host=url.hostname;
  }catch(_){}
  const ingress=model.ingressTokenAvailable;
  const destination=ingress?'Your Home Assistant host LAN IPv4 (see Settings → System → Network)':host?host+' (approved viewer LAN address; confirm it is the RVL host)':'RVL host active private IPv4 (see instructions below)';
  get('racing-destination').textContent='Forza Data Out destination: '+destination+' · UDP '+(valid?String(port):'choose a valid port')+(ingress?' (map add-on UDP 5311 to the host port)':'');
}
get('racing-port').addEventListener('input',()=>{if(model)showRacingDestination();});
function drawWeather(weather){
  for(const key of ['latitude','longitude'])get(key).value=weather[key]??'';
  get('nwsEnabled').checked=weather.enabled;
  firstPointAutoEnable=weather.firstPointAutoEnable;
  get('nwsContact').value=weather.identification;
  const tempestOption=get('tempSource').querySelector('option[value="tempest"]');
  tempestOption.hidden=weather.temperatureSource!=='tempest';
  get('tempSource').value=weather.temperatureSource;
  get('tempFallback').checked=weather.fallback;
  confirmedPoint=pointValues();
  get('point-status').textContent=confirmedPoint?'A saved point is set.':'No point selected.';
  pointMarker();
}
const mapWindow=get('map-window');
let mapZoom=1;
function changeMapZoom(next,center){
  const map=get('map');
  const viewX=(mapWindow.scrollLeft+mapWindow.clientWidth/2)/Math.max(1,map.offsetWidth);
  const viewY=(mapWindow.scrollTop+mapWindow.clientHeight/2)/Math.max(1,map.offsetHeight);
  mapZoom=Math.max(1,Math.min(32,next));
  map.style.width=(mapZoom*100)+'%';
  const x=center?.x??viewX,y=center?.y??viewY;
  mapWindow.scrollLeft=map.offsetWidth*x-mapWindow.clientWidth/2;
  mapWindow.scrollTop=map.offsetHeight*y-mapWindow.clientHeight/2;
  get('map-level').textContent=Math.round(mapZoom*100)+'%';
  get('map-out').disabled=mapZoom<=1;
  get('map-in').disabled=mapZoom>=32;
}
function currentPinCenter(){
  const p=pointValues();
  return p?{x:(p.longitude+180)/360,y:(90-p.latitude)/180}:undefined;
}
get('map-in').onclick=()=>changeMapZoom(mapZoom*2,currentPinCenter());
get('map-out').onclick=()=>changeMapZoom(mapZoom/2,currentPinCenter());
get('map-us').onclick=()=>changeMapZoom(4,{x:(180-97)/360,y:(90-39)/180});
get('map-reset').onclick=()=>changeMapZoom(1,{x:.5,y:.5});
get('map-out').disabled=true;
get('map').onclick=event=>{
  if(event.detail===0){get('latitude').focus();return;}
  const rect=get('map').querySelector('img').getBoundingClientRect();
  const x=Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width));
  const y=Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height));
  get('latitude').value=(90-180*y).toFixed(4);
  get('longitude').value=(360*x-180).toFixed(4);
  pointMarker();
  get('point-status').textContent='Confirm this point before saving.';
};
get('confirm-point').onclick=confirmPoint;
get('nwsEnabled').onchange=()=>{firstPointAutoEnable=false;};
for(const id of ['latitude','longitude'])get(id).oninput=()=>{
  pointMarker();get('point-status').textContent='Confirm this point before saving.';
};
get('integration').onchange=updateVisibility;
get('video').oninput=()=>{const flag=get('weatherVideo');if(flag)flag.checked=!!get('video').value.trim();};
get('refresh-preview').onclick=preview;
function node(tag,text){
  const el=document.createElement(tag);
  if(text)el.textContent=text;
  return el;
}
function label(title,input){
  const el=node('label',title);
  el.append(input);
  return el;
}
function input(id,type,value=''){
  const el=node('input');
  el.id=id;el.type=type;el.value=value;
  return el;
}
function checked(id,on){
  const el=input(id,'checkbox');
  el.checked=on;
  return el;
}
function button(title,handler){
  const el=node('button',title);
  el.type='button';el.onclick=handler;
  return el;
}
function drawScenes(){
  get('scenes').replaceChildren(...model.settings.scenes.map((row,index,rows)=>{
    const item=node('li');
    const title=model.labels[row.id];
    const enabled=checked(row.id+'-enabled',row.enabled);
    enabled.onchange=()=>{row.enabled=enabled.checked;updateVisibility();};
    const seconds=input(row.id+'-seconds','number',row.seconds);
    seconds.min=5;seconds.max=180;seconds.required=true;
    seconds.oninput=()=>row.seconds=seconds.valueAsNumber;
    const move=delta=>{
      const nearby=index+delta;
      [rows[index],rows[nearby]]=[rows[nearby],rows[index]];
      drawScenes();get(row.id+(delta<0?'-up':'-down')).focus();
    };
    const up=button('Up',()=>move(-1)),down=button('Down',()=>move(1));
    up.id=row.id+'-up';down.id=row.id+'-down';
    up.setAttribute('aria-label','Move '+title+' up');down.setAttribute('aria-label','Move '+title+' down');
    up.disabled=index===0;down.disabled=index===rows.length-1;
    const copy=model.settings.pageCopy[row.id];
    const pageName=input(row.id+'-name','text',copy.name);
    pageName.maxLength=40;pageName.oninput=()=>copy.name=pageName.value;
    const headline=row.id==='weather'?null:input(row.id+'-headline','text',copy.headline);
    if(headline){headline.maxLength=75;headline.oninput=()=>copy.headline=headline.value;}
    const note=node('small',requirements[row.id]);note.className='page-note';
    item.append(node('strong',title),label('Enabled',enabled),label('Seconds',seconds),up,down,
      label('Display name',pageName));
    if(headline)item.append(label('Headline',headline));else item.append(node('small','Set the forecast headline under Weather.'));
    item.append(note);
    return item;
  }));
}
function secret(key,title){
  const calendar=['family_ical','work_ical'].includes(key);
  const field=input('secret-'+key,calendar?'text':'password');
  field.placeholder=model.configured[key]?'Configured':'Not configured';
  field.autocomplete=calendar?'off':'new-password';field.maxLength=2048;
  if(calendar){field.spellcheck=false;field.autocapitalize='off';field.inputMode='url';}
  return [label(title,field),label('Clear saved '+title.toLowerCase(),checked('clear-'+key,false))];
}
function cameraRtspAddress(value){
  if(!/^rtsps?:\/\//i.test(value)||/[\x00-\x20\x7f\\<>#]/.test(value)||value.length>2048)return null;
  try{const u=new URL(value);return u.hostname&&['rtsp:','rtsps:'].includes(u.protocol)?value:null;}catch(_){return null;}
}
function drawCameraSettings(settings){
  const host=get('cameras');
  const relay=model.cameraRelay??{};
  const managed=node('select');managed.id='managed-camera-relay';
  managed.add(new Option('No, keep the managed relay stopped','no'));
  managed.add(new Option('Yes, run the managed relay when settings are saved','yes'));
  managed.value=relay.enabled?'yes':'no';managed.disabled=relay.available!==true&&relay.enabled!==true;
  managed.options[1].disabled=relay.available!==true;
  const relayStatus=node('p',relay.available!==true?
    'A managed go2rtc relay is not available on this installer. You can still use a private external relay or an HTTPS MP4 feed.':
    relay.ready?'The managed relay is ready.':relay.enabled?'The managed relay is enabled but not ready.':'The managed relay is stopped.');
  const previewInfo=model.cameraPreview??{};
  const previewNote=node('div');
  if(previewInfo.status==='ready'&&previewInfo.url==='http://127.0.0.1:8782/household/'){
    const local=node('a','Open local camera preview');local.href=previewInfo.url;local.target='_blank';local.rel='noopener noreferrer';
    previewNote.append(local,node('p','This preview uses Admin sign-in and works only on this PC. A ready preview does not mean cameras are streaming.'));
  }else if(previewInfo.status==='port_conflict'||previewInfo.status==='unavailable'){
    previewNote.append(node('p','The local camera preview could not open on port 8782. Admin and TV still work.'));
  }
  const count=input('camera-count','number',settings.cameraCount), per=input('cameras-per-page','number',settings.camerasPerPage);
  for(const [field,max] of [[count,Math.max(6,settings.cameraCount)],[per,Math.max(6,settings.camerasPerPage)]]){field.min=1;field.max=max;field.step=1;field.required=true;}
  const fields=Object.entries(settings.cameraLabels).map(([key,title],i)=>{
    const section=node('fieldset');section.dataset.camera=key;
    const alias=input(key+'-alias','text',settings.cameraAliases[key]);
    alias.pattern='[a-z][a-z0-9_-]{0,39}';alias.maxLength=40;
    const rtsp=input(key+'-local-rtsp','text');rtsp.dataset.rtsp='';rtsp.maxLength=2048;rtsp.autocomplete='off';
    rtsp.spellcheck=false;rtsp.autocapitalize='off';rtsp.inputMode='url';
    if((relay.slots??[]).includes(i+1))rtsp.placeholder='Saved privately; paste to replace';
    const clear=checked(key+'-clear-managed',false);clear.dataset.managedClear='';
    section.append(node('legend','Camera '+(i+1)),label('Name',input(key,'text',title)),
      label('RTSP address for go2rtc',rtsp),
      node('small','New RTSP addresses are visible while you enter them. Keep embedded passwords out of screenshots. Saved addresses are not shown.'),
      label('Clear saved managed RTSP address',clear),label('External go2rtc alias',alias),
      ...secret(key,'Camera '+(i+1)+' HTTPS MP4 link'));
    return section;
  });
  function resize(){const n=Math.max(0,Math.min(Number(count.max),Number(count.value)));fields.forEach((field,i)=>{field.hidden=i>=n;});}
  count.onchange=resize;count.oninput=resize;
  const make=node('button','Prepare private go2rtc settings');make.type='button';
  const notes=node('p');notes.setAttribute('role','status');
  const output=node('textarea');output.id='camera-local-relay-output';output.hidden=true;output.readOnly=true;
  output.setAttribute('aria-label','Private go2rtc configuration with camera credentials');output.rows=7;
  const forget=node('button','Hide private go2rtc settings');forget.type='button';forget.hidden=true;
  forget.onclick=()=>{output.value='';output.hidden=true;forget.hidden=true;};
  make.onclick=()=>{
    forget.onclick();const picked=[];
    for(const field of fields.filter(f=>!f.hidden)){
      const key=field.dataset.camera, rtsp=get(key+'-local-rtsp'), raw=rtsp.value.trim();
      if(!raw)continue;
      const url=cameraRtspAddress(raw),alias=get(key+'-alias'), name=alias.value.trim()||key;
      if(!url||!/^[a-z][a-z0-9_-]{0,39}$/.test(name)){notes.textContent='Check the RTSP address and the lowercase relay alias.';rtsp.focus();return;}
      if(picked.some(([existing])=>existing===name)){notes.textContent='Use a different go2rtc alias for each pasted address.';alias.focus();return;}
      picked.push([name,url,alias,rtsp]);
    }
    if(!picked.length){notes.textContent='Paste an RTSP camera address first.';return;}
    output.value='streams:\n'+picked.map(([alias,url])=>'  '+alias+':\n    - '+JSON.stringify(url)).join('\n');
    for(const [name,,alias,rtsp] of picked){alias.value=name;rtsp.value='';}
    output.hidden=false;forget.hidden=false;
    notes.textContent='Copy these settings to the go2rtc relay you control. This text may include camera passwords. It has not been sent or saved.';
  };
  host.replaceChildren(label('Number of camera slots',count),label('Cameras on each page',per),
    label('Run the private managed RTSP relay?',managed),relayStatus,previewNote,
    node('p','Select Yes to save RTSP privately and start the managed relay on this device. Select No to stop only the relay owned by this app; any external relay is unaffected. Prefer H.264 substreams. H.265-only cameras may need external H.264 re-encoding.'),
    ...(settings.cameraCount>6||settings.camerasPerPage>6?[node('p','Your existing slots stay saved. The viewer shows at most six at a time and uses its existing camera-page controls for the rest. Reduce saved slot count only if you no longer want those higher-numbered slots on the viewer.')]:[]),
    ...fields,make,notes,output,forget);
  function mode(){
    const on=managed.value==='yes';
    make.hidden=on; if(on)forget.onclick();
    for(const field of fields){const clear=field.querySelector('[data-managed-clear]');clear.closest('label').hidden=!on;}
  }
  managed.onchange=mode;mode();resize();
}
function requestedCameraRelay(){
  const managed=get('managed-camera-relay');
  if(!managed)return null;
  const old=model.cameraRelay?.enabled===true;
  const enabled=sceneRow('cameras')?.enabled===true&&managed.value==='yes';
  if(managed.disabled&&enabled)return null;
  if(!enabled)return old?{enabled:false,streams:[]}:null;
  const streams=[];
  for(const [i,field] of [...get('cameras').querySelectorAll('[data-camera]')].entries()){
    if(field.hidden)continue;
    const raw=field.querySelector('[data-rtsp]').value.trim(),clear=field.querySelector('[data-managed-clear]').checked;
    if(raw&&!cameraRtspAddress(raw))throw Error('Check the RTSP address for camera '+(i+1)+'.');
    if(clear&&raw)throw Error('Choose either replace or clear for camera '+(i+1)+'.');
    if(raw||clear)streams.push({slot:i+1,url:clear?'':raw});
  }
  return old&&!streams.length?null:{enabled,streams};
}
function canonicalHaOrigin(value){
  try{
    const url=new URL(value.trim());
    return ['https:','http:'].includes(url.protocol)&&!url.username&&!url.password&&url.pathname==='/'&&!url.search&&!url.hash
      ?url.origin:null;
  }catch(_){return null;}
}
function mayEnterHaToken(){
  return model.deviceDraftAvailable===true ||
    (model.ingressTokenAvailable===true&&adminBase!=='/'&&location.protocol==='https:');
}
function drawHaConnection(){
  const previewAvailable=!!model.haSignIn;
  const signedIn=previewAvailable&&model.haSignIn!=='disconnected';
  const usePreview=previewAvailable&&(signedIn||haMethod!=='token');
  get('ha-methods').hidden=!previewAvailable;
  get('ha-method-token').checked=!usePreview;
  get('ha-method-token').disabled=signedIn;
  get('ha-method-sign-in').checked=usePreview;
  const mayEnterToken=mayEnterHaToken();
  get('ha-add-token-manually').hidden=!mayEnterToken;
  get('ha-use-browser').hidden=!previewAvailable||signedIn||usePreview;
  get('ha-token-panel').hidden=usePreview||!mayEnterToken;
  if(!mayEnterToken){
    get('secret-ha_token').value='';
    get('clear-ha_token').checked=false;
  }
  get('ha-sign-in').hidden=!usePreview||signedIn;
  get('ha-sign-in-account').hidden=!signedIn;
  get('ha-sign-in-state').textContent={
    connected:'Authorization saved. Check API access before choosing devices.',
    'origin-changed':'Home Assistant origin changed. Disconnect the earlier sign-in before connecting again.',
  }[model.haSignIn]||(!mayEnterToken&&!usePreview
    ?(model.ingressTokenAvailable?'Open HTTPS Home Assistant, then open the Radio Valley Live add-on again to enter a token. Existing saved connections still work.':'To enter a new access token, open Admin on this computer or use a trusted HTTPS Admin link. This screen can use an existing saved connection.')
    :'');
}
function draw(){
  const {settings}=model;
  for(const key of ['brand','welcomeText','theme','artwork','ha_url'])get(key).value=settings[key];
  get('video').value=settings.video?'https://www.youtube.com/watch?v='+settings.video:'';
  get('watchVideo').value=settings.watchVideo?'https://www.youtube.com/watch?v='+settings.watchVideo:'';
  get('warningVideo').value=settings.warningVideo?'https://www.youtube.com/watch?v='+settings.warningVideo:'';
  get('weather-address-find').disabled=false;
  get('flags').replaceChildren(...Object.entries(flagLabels).map(([key,title])=>label(title,checked(key,settings.flags[key]))));
  for(const key of ['showWeatherNotices','interruptWeatherWarnings'])get(key).onchange=()=>{
    const field=get(key);
    if(field.checked)return;
    const detail=key==='interruptWeatherWarnings'
      ?'Stop full-screen interruptions for official weather warnings? Warnings will still display in a banner, which is easier to miss. Civil emergency interruptions remain on.'
      :'Hide featured watches and advisories on the board? This does not change official notifications.';
    if(!window.confirm(detail))field.checked=true;
  };
  get('val-switches').replaceChildren(label('Enable Val captions',checked('val-enabled',settings.val.enabled)),
    ...Object.entries(valScenes).map(([key,title])=>label(title,checked('val-'+key,settings.val.scenes[key]))));
  get('mapping').replaceChildren(...Object.entries(model.metrics).map(([key,title])=>label(title,input(key,'text',settings.mapping[key]))));
  get('ha-secret').replaceChildren(...secret('ha_token','Access token'));
  drawHaConnection();
  get('family-layout').value=settings.familyLayout;
  get('family-secret').replaceChildren(...secret('family_ical','Family iCal or webcal URL'));
  const workLayout=node('select');
  workLayout.id='work-layout';
  workLayout.add(new Option('Standard shifts','standard'));workLayout.add(new Option('Travel / field shifts','travel'));
  workLayout.value=settings.workLayout;
  get('work-secret').replaceChildren(label('Work layout',workLayout),...secret('work_ical','Work iCal or webcal URL'));
  drawCameraSettings(settings);
  get('integration').value=settings.useHomeAssistant?'ha':'standalone';
  get('display-time-format').value=settings.timeFormat;
  get('weather-graphics').value=settings.weatherGraphics;
  get('temperature-unit').value=settings.temperatureUnit==='C'?'C':'F';
  get('display-motion').value=settings.displayMotion;
  get('seasonal-theme').value=settings.seasonalTheme;
  get('printer-visibility').value=settings.printerVisibility;
  get('racing-enabled').checked=settings.racing.enabled;
  for(const key of ['source','port','game','view','grace','audience','tvAddress'])get('racing-'+key).value=settings.racing[key];
  const rs=model.racingStatus;
  get('racing-status').textContent=rs?.error?'Receiver failed to bind. Check the configured port and retry.':rs?.listening?'Listening · '+rs.validPackets+' valid packets / '+rs.rejectedPackets+' rejected (reload to refresh)':settings.racing.enabled?'Paused or not listening':'Disabled';
  showRacingDestination();
  drawPrinterActivity();
  get('printer-activity-card').onchange=()=>model.settings.printerActivityCard=get('printer-activity-card').value;

  const viewer=model.tvViewer||model.viewer;
  get('open-viewer').href=viewer;
  get('open-viewer-top').href=viewer;
  get('open-viewer-top').hidden=!viewer;
  get('household-access').hidden=!model.householdAvailable;
  get('open-private-viewer').hidden=!model.householdViewer;
  if(model.householdViewer)get('open-private-viewer').href=model.householdViewer;
  get('household-status').textContent=model.householdConfigured?'Private viewer password configured.':'Private viewer is off.';

  drawWeather(settings.weather);
  get('forecast-headline').value=settings.pageCopy.weather.headline;
  cityHeadline='';autoHeadline='';get('forecast-use-city').hidden=true;
  for(const id of ['open-wizard','guided-add-ha','manual-map-ha'])get(id).disabled=false;
  const selected=get('card-scene').value||'now';
  get('card-scene').replaceChildren(...settings.scenes.map(row=>new Option(settings.pageCopy[row.id].name,row.id)));
  get('card-scene').value=selected;
  drawScenes();drawCards();updateVisibility();preview();get('save').disabled=false;
}
async function request(path,data){
  const response=await fetch(adminBase+path.replace(/^\//,''),data===undefined?{}:{
    method:'POST',headers:{'Content-Type':'application/json','X-RVL-CSRF':model.csrf},body:JSON.stringify(data),
  });
  const result=await response.json();
  if(!response.ok)throw new Error(result.error||'Request failed.');
  return result;
}
let tempestCandidates=[], tempestAdapters=[], discoveryPending=false, discoveryTimer, tempestRequest=0;
function showTempest(data){
  const selected=data.station;
  clearTimeout(discoveryTimer);
  discoveryPending=data.status==='listening';
  if(discoveryPending)discoveryTimer=setTimeout(()=>tempestAction(),105000);
  tempestAdapters=Array.isArray(data.networkChoices)?data.networkChoices:[];
  get('tempest-home-route').hidden=tempestAdapters.length<2;
  get('tempest-adapter-options').replaceChildren(new Option('Choose the Hub network',''),
    ...tempestAdapters.map((row,i)=>new Option(row.interface+' · '+row.address+' · '+row.cidr,String(i))));
  tempestCandidates=data.candidates||[];
  get('tempest-station').replaceChildren(new Option('Choose a heard station',''),
    ...tempestCandidates.map((station,i)=>new Option(station.sensor+' · '+station.hub+' · '+station.source,String(i))));
  get('tempest-status').textContent=data.networkMessage||({
    off:'Direct Tempest is off.',
    listening:'Listening passively for up to 100 seconds. Wait for the hub to broadcast, then refresh this list.',
    selected:'Using '+(selected?.sensor||'the selected station')+'. If unavailable, fresh NWS readings are used.',
    unavailable:'Can’t listen on this interface or port. Existing forecast and alert settings are unchanged.',
  })[data.status]||'Tempest status unavailable.';
  get('tempest-choose').disabled=true;
  get('tempest-listen').disabled=tempestAdapters.length>1||data.status==='selected'||discoveryPending;
  get('tempest-disable').textContent=discoveryPending?'Cancel listening':'Disconnect Tempest';
  get('tempest-disable').disabled=!discoveryPending&&data.source!=='tempest';
}
async function tempestAction(data){
  const requestId=++tempestRequest;
  if(data?.action==='listen'){
    discoveryPending=true;
    get('tempest-listen').disabled=true;
    get('tempest-disable').disabled=false;
    get('tempest-disable').textContent='Cancel listening';
  }
  get('tempest-status').textContent='Checking the Tempest connection…';
  try{
    const result=await request('/api/tempest',data);
    if(requestId!==tempestRequest)return;
    if(data?.action==='choose'||data?.action==='disconnect'){
      model.revision=result.revision;
      model.settings.weather.temperatureSource=result.source;
      savedSettings.weather.temperatureSource=result.source;
      get('tempSource').querySelector('option[value="tempest"]').hidden=result.source!=='tempest';
      get('tempSource').value=result.source;
      if(data.action==='choose'&&!wizard.hidden&&wizardPlan[wizardStep]==='tempest')enablePage('weather',true);
    }
    showTempest(result);
  }
  catch(error){
    if(requestId!==tempestRequest)return;
    get('tempest-status').textContent=error.message;
    get('tempest-listen').disabled=false;
  }
}
function cancelDiscovery(){
  if(discoveryPending){discoveryPending=false;tempestAction({action:'cancel'});}
}
window.addEventListener('pagehide',()=>{
  if(discoveryPending)fetch(adminBase+'api/tempest',{method:'POST',keepalive:true,
    headers:{'Content-Type':'application/json','X-RVL-CSRF':model.csrf},body:JSON.stringify({action:'cancel'})}).catch(()=>{});
});
get('tempSource').addEventListener('change',cancelDiscovery);
get('tempest-adapter-options').onchange=()=>{get('tempest-listen').disabled=get('tempest-adapter-options').value==='';};
get('tempest-listen').onclick=()=>{
  const option=get('tempest-adapter-options').value;
  const selected=option!==''&&tempestAdapters[option];
  tempestAction(selected?{action:'listen',adapter:selected}:{action:'listen'});
};
get('tempest-refresh').onclick=()=>tempestAction();
get('tempest-disable').onclick=()=>discoveryPending?cancelDiscovery():tempestAction({action:'disconnect',revision:model.revision});
get('tempest-station').onchange=()=>{get('tempest-choose').disabled=get('tempest-station').value==='';};
get('tempest-choose').onclick=()=>{
  const value=get('tempest-station').value;
  if(value!==''&&tempestCandidates[value])tempestAction({action:'choose',station:tempestCandidates[value],revision:model.revision});
};
async function findWeatherAddress(){
  if(!model)return;
  const field=get('weather-address'),list=get('weather-address-results'),status=get('weather-address-status');
  const address=field.value.trim(),button=get('weather-address-find');
  list.replaceChildren();
  if(address.length<5){status.textContent='Enter a street address and city, state or ZIP.';field.focus();return;}
  button.disabled=true;status.textContent='Looking up address…';
  try{
    const {matches}=await request('/api/geocode-address',{address});
    status.textContent=matches.length?'Choose an address to use for your forecast.':'No match. Check the address or use the map or coordinates.';
    for(const match of matches){
      const item=node('button','Use '+match.label);
      item.type='button';
      item.onclick=()=>{
        get('latitude').value=match.latitude;
        get('longitude').value=match.longitude;
        if(!wizard.hidden&&wizardPlan[wizardStep]==='weather')get('nwsEnabled').checked=true;
        pointMarker();confirmPoint();
        suggestForecastHeadline(match.city);
        field.value='';list.replaceChildren();
        status.textContent='Forecast location selected. Save changes to start using it.';
        button.focus();
      };
      list.append(item);
    }
  }catch(error){status.textContent=error.message;}
  finally{button.disabled=false;}
}
get('weather-address-find').onclick=findWeatherAddress;
get('weather-address').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();if(!get('weather-address-find').disabled)findWeatherAddress();}};
let savedSettings;
async function load(){
  model=await request('/api/settings');
  savedSettings=structuredClone(model.settings);
  draw();
  get('tempest-controls').hidden=!model.tempestAvailable;
  if(model.tempestAvailable)tempestAction();
  try{
    const artwork=await request('/api/artwork');
    get('artwork-files').replaceChildren(...artwork.files.map(name=>new Option(name)));
  }catch(_){get('artwork-files').replaceChildren();}
}
async function saveSettings({guided=false}={}){
  if(!model||!get('settings').reportValidity())return false;
  get('save').disabled=true;
  get('ha-save').disabled=true;
  get('status').textContent='Saving settings…';
  const settings=structuredClone(model.settings),secrets={};
  settings.flags.sampleReadings=false;
  settings.pageCopy.weather.headline=get('forecast-headline').value.trim();
  for(const key of ['brand','welcomeText','theme','artwork','video','watchVideo','warningVideo','ha_url'])settings[key]=get(key).value;
  for(const key of Object.keys(flagLabels))settings.flags[key]=get(key).checked;
  
  settings.cameraCount=Number(get('camera-count').value);
  settings.camerasPerPage=Number(get('cameras-per-page').value);
  settings.val.enabled=get('val-enabled').checked;
  for(const key of Object.keys(valScenes))settings.val.scenes[key]=get('val-'+key).checked;
  for(const key of Object.keys(settings.mapping))settings.mapping[key]=get(key).value;
  for(const key of Object.keys(settings.cameraLabels)){
    settings.cameraLabels[key]=get(key).value;settings.cameraAliases[key]=get(key+'-alias').value;
  }
  for(const key of Object.keys(model.configured)){
    if(key==='ha_token'&&get('ha-token-panel').hidden)continue;
    if(guided&&key.startsWith('camera_')&&!sceneRow('cameras')?.enabled)continue;
    if(guided&&((key==='family_ical'&&!sceneRow('calendar')?.enabled)||(key==='work_ical'&&!sceneRow('work')?.enabled)))continue;
    const newValue=get('secret-'+key).value;
    if(get('clear-'+key).checked)secrets[key]='';
    else if(newValue)secrets[key]=newValue;
  }
  const point=pointValues();
  if(get('nwsEnabled').checked&&(!point||!confirmedPoint||
     point.latitude!==confirmedPoint.latitude||point.longitude!==confirmedPoint.longitude)){
    get('status').textContent='Select a forecast location or confirm your coordinates before saving.';
    get('weather-address').focus();
    get('save').disabled=false;get('ha-save').disabled=false;return false;
  }
  settings.useHomeAssistant=get('integration').value==='ha';
  settings.workLayout=get('work-layout').value;
  settings.familyLayout=get('family-layout').value;
  settings.timeFormat=get('display-time-format').value;
  settings.weatherGraphics=get('weather-graphics').value;
  settings.temperatureUnit=get('temperature-unit').value;
  settings.displayMotion=get('display-motion').value;
  settings.seasonalTheme=get('seasonal-theme').value;
  settings.printerVisibility=get('printer-visibility').value;
  settings.racing={enabled:get('racing-enabled').checked,source:get('racing-source').value.trim(),port:Number(get('racing-port').value),
    game:get('racing-game').value,view:get('racing-view').value,grace:Number(get('racing-grace').value),audience:get('racing-audience').value,tvAddress:get('racing-tvAddress').value.trim()};
  settings.printerActivityCard=get('printer-activity-card').value;
  settings.weather={
    enabled:get('nwsEnabled').checked, firstPointAutoEnable:firstPointAutoEnable&&!confirmedPoint, latitude:confirmedPoint?.latitude??null, longitude:confirmedPoint?.longitude??null,
    identification:get('nwsContact').value, temperatureSource:get('tempSource').value,
    fallback:get('tempFallback').checked,
  };
  try{
    const managed=get('managed-camera-relay');
    if((managed.disabled||managed.value!=='yes')&&[...get('cameras').querySelectorAll('[data-rtsp]')].some(field=>field.value.trim()))throw Error('Copy the local go2rtc setup first, or clear pasted RTSP links. They are not saved here.');
    const relay=requestedCameraRelay();
    await request('/api/settings',{revision:model.revision,settings,secrets,...(relay?{cameraRelay:relay}:{})});
    await load();
    get('status').textContent='Settings saved.';
    return true;
  }catch(error){
    get('status').textContent=error.message;
    return false;
  }finally{get('save').disabled=false;get('ha-save').disabled=false;}
}
get('settings').onsubmit=event=>{
  event.preventDefault();
  if(!get('quick-setup').hidden){
    if(!wizardBusy&&!wizardSaved)get('wizard-next').click();
    return;
  }
  saveSettings();
};
get('reload').onclick=()=>{
  if(!window.confirm('Discard unsaved changes and reload the last saved settings?'))return;
  load().then(()=>get('status').textContent='Saved settings reloaded.').catch(error=>get('status').textContent=error.message);
};
get('tests').onclick=async event=>{
  const kind=event.target.dataset.kind;
  if(!kind)return;
  try{
    await request('/api/rehearsal',{kind});
    get('test-status').textContent=kind==='normal'?'Rehearsal stopped.':'TEST ONLY · Rehearsal sent to the viewer.';
  }catch(error){get('test-status').textContent=error.message;}
};

function makeSelect(options,value){
  const field=node('select');
  for(const [key,title] of options)field.add(new Option(title,key));
  field.value=value;return field;
}
function drawPrinterActivity(){
  const picker=get('printer-activity-card');
  if(!picker||!model)return;
  const chosen=model.settings.printerActivityCard;
  picker.replaceChildren(new Option('Choose a mapped status card',''),
    ...model.settings.customCards.filter(card=>card.scene==='printer'&&card.mode==='status'&&card.enabled).map(card=>new Option(card.title,card.id)));
  picker.value=chosen||'';
  if(!picker.value)model.settings.printerActivityCard='';
}
function drawCards(){
  drawPrinterActivity();
  if(!model)return;
  const addons=model.localAddons;
  if(addons){
    get('local-addon-folder').textContent=(addons.state==='ready'?'Folder: ':'Folder unavailable: ')+addons.directory;
    get('local-addon-list').replaceChildren(
      ...(addons.loaded||[]).map(row=>node('li',row.id+': '+row.count+' loaded'+(row.skipped?' ('+row.skipped+' skipped due to limits or duplicate IDs)':''))),
      ...(addons.issues||[]).map(row=>node('li',row.id+': '+row.reason)));
  }
  const rows=model.settings.customCards,scene=get('card-scene').value;
  const selected=rows.filter(row=>row.scene===scene);
  get('card-count').textContent=selected.length+' of 8 cards on this scene · '+rows.length+' of 24 total';
  get('add-card').disabled=selected.length>=8||rows.length>=24;
  get('custom-cards').replaceChildren(...selected.map((row,index)=>{
    const entry=node('fieldset');
    entry.className='custom-card-form';entry.dataset.cardId=row.id;
    entry.append(node('legend','Card '+(index+1)));
    const title=input(row.id+'-title','text',row.title);
    title.maxLength=55;title.required=row.enabled;
    title.oninput=()=>row.title=title.value;
    const entity=input(row.id+'-entity','text',row.entity);
    entity.maxLength=141;entity.required=true;entity.autocomplete='off';entity.spellcheck=false;
    entity.pattern='[a-z][a-z0-9_]{0,39}[.][a-z0-9_]{1,100}';
    entity.oninput=()=>row.entity=entity.value;
    const matches=node('datalist');matches.id=row.id+'-entities';entity.setAttribute('list',matches.id);
    const status=node('p');status.className='card-preview';status.setAttribute('role','status');
    const search=button('Find HA entities',async ()=>{
      if(entity.value.length<2){status.textContent='Type at least two characters first.';return;}
      try{
        const found=await request('/api/entities?q='+encodeURIComponent(entity.value.toLowerCase()));
        matches.replaceChildren(...found.entities.map(name=>new Option(name)));
        status.textContent=found.entities.length?found.entities.length+' matches. Open the Entity ID suggestions.':'No matching entities from the saved connection.';
        entity.focus();if(found.entities.length&&entity.showPicker)try{entity.showPicker();}catch(_){}
      }catch(error){status.textContent=error.message;}
    });
    search.disabled=(!model.configured.ha_token&&model.haSignIn!=='connected')||!model.settings.useHomeAssistant;
    const format=makeSelect([['number','Number'],['status','Status']],row.mode);
    const width=makeSelect([['normal','Normal'],['wide','Wide']],row.width);
    format.setAttribute('aria-label','Render as');width.setAttribute('aria-label','Width');
    format.onchange=()=>{row.mode=format.value;if(row.mode!=='number')delete row.powerCircuit;drawCards();};width.onchange=()=>row.width=width.value;
    const enabled=checked(row.id+'-enabled',row.enabled),guest=checked(row.id+'-guest',row.guest);
    const circuit=checked(row.id+'-power-circuit',row.powerCircuit===true);
    circuit.onchange=()=>row.powerCircuit=circuit.checked;
    const hideUnavailable=checked(row.id+'-hide-unavailable',row.hideUnavailable===true);
    hideUnavailable.onchange=()=>row.hideUnavailable=hideUnavailable.checked;
    enabled.onchange=()=>{row.enabled=enabled.checked;title.required=row.enabled;drawPrinterActivity();};
    if(['domestic','printer','infrastructure'].includes(scene)){row.guest=false;guest.checked=false;guest.disabled=true;}
    guest.onchange=()=>row.guest=guest.checked;
    const move=(delta)=>{
      const a=rows.indexOf(row),b=rows.indexOf(selected[index+delta]);
      [rows[a],rows[b]]=[rows[b],rows[a]];
      drawCards();
    };
    const up=button('Move up',()=>move(-1)),down=button('Move down',()=>move(1));
    up.disabled=index===0;down.disabled=index===selected.length-1;
    const remove=button('Remove card',()=>{rows.splice(rows.indexOf(row),1);drawCards();});
    const test=async sample=>{
      try{
        const result=await request('/api/card-preview',{card:row,sample});
        status.replaceChildren(node('strong',result.label+' · '+result.value+(result.unit?' '+result.unit:'')),
          node('span',result.source+' · '+result.status));
      }catch(error){status.textContent=error.message;}
    };
    entry.append(label('Card title',title),label('Entity ID',entity),matches,
      label('Render as',format),label('Width',width),label('Enabled',enabled),
      label('Show on Guest / LAN TV',guest),label('Hide without a fresh reading',hideUnavailable));
    if(scene==='power'&&row.mode==='number')entry.append(label('Show as circuit icon (W or kW)',circuit));
    const actions=node('div');actions.className='actions';
    const live=button('Live preview',()=>test(false));
    live.disabled=(!model.configured.ha_token&&model.haSignIn!=='connected')||!model.settings.useHomeAssistant;
    actions.append(up,down,remove,search,button('Sample preview',()=>test(true)),live);
    entry.append(actions,status);
    return entry;
  }));
}
let robotTemplates=[];
const robotSelect=get('roborock-device'),robotApply=get('apply-roborock'),robotStatus=get('roborock-status');
get('find-roborock').onclick=async ()=>{
  if(!model)return;
  robotTemplates=[];robotSelect.replaceChildren();robotSelect.disabled=robotApply.disabled=true;
  robotStatus.textContent='Checking the saved Home Assistant connection…';
  try{
    const result=await request('/api/device-templates');
    robotTemplates=result.robots||[];
    robotSelect.replaceChildren(new Option('Choose a robot',''),...robotTemplates.map((row,i)=>new Option(row.name+' · '+row.cards[0].entity,String(i))));
    robotSelect.disabled=!robotTemplates.length;
    robotStatus.textContent=robotTemplates.length?'Choose a robot, then add its cards.':result.status==='not_connected'?'Connect and save Home Assistant first.':result.status==='not_permitted'?'Robot discovery isn’t available with this Home Assistant account. Nothing was suggested. Use Find HA entities to choose confirmed readings manually.':result.status==='unavailable'?'Device discovery is unavailable. You can still add cards manually.':'No available vacuums from the built-in Roborock integration were found.';
  }catch(error){robotStatus.textContent=error.message;}
};
robotSelect.onchange=()=>robotApply.disabled=robotSelect.value==='';
robotApply.onclick=()=>{
  if(!model||!robotSelect.value)return;
  const robot=robotTemplates[Number(robotSelect.value)];if(!robot)return;
  const scene=get('card-scene').value,rows=model.settings.customCards;
  const candidates=robot.cards.filter(card=>!rows.some(row=>row.scene===scene&&row.entity===card.entity));
  if(!candidates.length){robotStatus.textContent='Those cards are already on this scene.';return;}
  if(rows.length+candidates.length>24||rows.filter(row=>row.scene===scene).length+candidates.length>8){
    robotStatus.textContent='This scene or wallboard needs more room before adding these cards.';return;
  }
  for(const card of candidates){
    const id=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
    rows.push({...card,id,scene,width:'normal',enabled:true,guest:false,hideUnavailable:true});
  }
  drawCards();
  robotTemplates=[];robotSelect.replaceChildren();robotSelect.disabled=robotApply.disabled=true;
  robotStatus.textContent='Private cards added. Enable the scene if needed, then save settings.';
};
get('card-scene').onchange=drawCards;
get('add-card').onclick=()=>{
  const id=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
  model.settings.customCards.push({id,scene:get('card-scene').value,title:'New card',
    entity:'sensor.example_reading',mode:'number',width:'normal',enabled:true,guest:false});
  drawCards();get(id+'-title').focus();get(id+'-title').select();
};
get('export-layout').onclick=async ()=>{
  try{
    const settings=await request('/api/layout');
    const url=URL.createObjectURL(new Blob([JSON.stringify(settings,null,2)],{type:'application/json'}));
    const link=node('a');link.href=url;link.download='radio-valley-layout.json';link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
    get('layout-status').textContent='Saved layout exported. Review the labels and entity IDs before sharing.';
  }catch(error){get('layout-status').textContent=error.message;}
};
get('import-layout').onchange=async event=>{
  const file=event.target.files[0];if(!file)return;
  try{
    if(file.size>65536)throw new Error('Layout file exceeds 64 KB.');
    const data=await request('/api/import-layout',JSON.parse(await file.text()));
    model.settings=data.settings;draw();
    get('layout-status').textContent='Imported into the draft. Save settings to apply it.';
  }catch(error){get('layout-status').textContent=error.message;}
  finally{event.target.value='';}
};

get('ha_url').addEventListener('input',()=>{
  const draft=get('secret-ha_token');if(draft?.value)draft.value='';
});
for(const id of ['ha-method-token','ha-method-sign-in']){
  get(id).onchange=()=>{
    haMethod=get(id).value;
    drawHaConnection();
  };
}
get('ha-use-browser').onclick=()=>{
  if(model.haSignIn!=='disconnected'||wizardBusy)return;
  haMethod='sign-in';
  drawHaConnection();
  get('ha-methods').hidden=!wizard.hidden;
  get('ha-sign-in-start').focus();
};
function chooseManualHaToken(message){
  if(!mayEnterHaToken()||model.haSignIn!=='disconnected')return false;
  haMethod='token';
  drawHaConnection();
  if(!wizard.hidden)get('ha-methods').hidden=true;
  get('ha-sign-in-state').textContent=message;
  const token=get('secret-ha_token');
  if(!token.value)token.focus({preventScroll:true});
  return true;
}
get('ha-add-token-manually').onclick=()=>chooseManualHaToken('Create a long-lived access token in Home Assistant, paste it under Access token, then continue.');

function showHaManualFallback(progress, revision, origin){
  const failures=['approval','cookie','expired','rejected','service','response'];
  if(!failures.includes(progress.stage)||!mayEnterHaToken()||
     model.haSignIn!=='disconnected'||model.revision!==revision||
     canonicalHaOrigin(get('ha_url').value)!==origin||get('integration').value!=='ha')return false;
  return chooseManualHaToken('Unable to retrieve a Home Assistant token automatically. Create a long-lived access token in Home Assistant and paste it into Access token here, then continue. '+(progress.message||''));
}
get('ha-sign-in-start').onclick=async ()=>{
  const button=get('ha-sign-in-start');
  const status=get('ha-sign-in-state');
  let origin;
  try{
    origin=new URL(get('ha_url').value);
    if(origin.protocol==='http:'&&canonicalHaOrigin(get('ha_url').value)){
      status.textContent='Browser sign-in requires HTTPS. For your private LAN HTTP address, choose Add token manually.';
      return;
    }
    if(origin.protocol!=='https:'||origin.username||origin.password||origin.pathname!=='/'||origin.search||origin.hash)throw new Error();
  }catch(_){
    status.textContent='Browser sign-in needs a Home Assistant HTTPS address without a path, query, or password. For private LAN HTTP, choose Add token manually.';
    return;
  }
  if(!window.confirm('Open sign-in on '+origin.origin+'? A successful sign-in saves this Home Assistant connection, not your other setup changes.'))return;
  const tab=window.open('about:blank','_blank');
  if(!tab){status.textContent='Allow a sign-in tab for local Admin or choose Enter a Home Assistant token.';return;}
  tab.opener=null;
  const startRevision=model.revision;
  const guided=!wizard.hidden&&wizardPlan[wizardStep]==='ha';
  const startToken=get('secret-ha_token').value,startClear=get('clear-ha_token').checked;
  if(guided)get('wizard-message').textContent='';
  button.disabled=true;
  status.textContent='Complete Home Assistant sign-in in the new tab, then return here.';
  try{
    const result=await request('/api/home-assistant/sign-in',{origin:origin.origin,revision:startRevision});
    const target=new URL(result.authorize);
    const loopback='http://127.0.0.1:8781/';
    if(target.origin!==origin.origin||target.pathname!=='/auth/authorize'||target.username||target.password||
        target.searchParams.get('client_id')!==loopback||
        target.searchParams.get('redirect_uri')!==loopback+'auth/home-assistant/callback'||
        target.searchParams.get('code_challenge_method')!=='S256')throw new Error('Unexpected sign-in destination.');
    if(!/^[a-f0-9]{32}$/.test(result.attempt))throw new Error('Local sign-in could not start. Check that Admin and the app are the same version.');
    tab.location.replace(target.href);
    const until=Date.now()+305000;
    while(Date.now()<until){
      await new Promise(resolve=>setTimeout(resolve,1200));
      let progress;
      try{
        progress=await request('/api/home-assistant/sign-in-status',{attempt:result.attempt});
      }catch(_){
        status.textContent='Local Admin is unavailable. Checking the sign-in result again…';
        continue;
      }
      if(progress.stage==='pending')continue;
      if(progress.stage!=='connected'){
        if(!showHaManualFallback(progress,startRevision,origin.origin)){
          status.textContent=progress.message||'Check the result in the sign-in tab. Your setup draft is still here.';
        }
        return;
      }
      let latest;
      try{latest=await request('/api/settings');}
      catch(_){status.textContent='Approval finished. Local Admin could not read back the connection. Check your saved settings before retrying.';return;}
      if(latest.haSignIn!=='connected'||latest.settings.ha_url!==origin.origin||!latest.settings.useHomeAssistant){
        status.textContent='The saved connection could not be confirmed. Check Home Assistant settings before continuing.';
        return;
      }
      if(model.revision!==startRevision||latest.revision!==startRevision+1||
         canonicalHaOrigin(get('ha_url').value)!==origin.origin||get('integration').value!=='ha'||
         get('secret-ha_token').value!==startToken||get('clear-ha_token').checked!==startClear){
        status.textContent='Home Assistant connected, but settings changed while you were away. Your draft was kept. Review it before reloading Admin.';
        return;
      }
      model.revision=latest.revision;model.haSignIn=latest.haSignIn;
      model.configured=latest.configured;
      model.settings.ha_url=latest.settings.ha_url;
      model.settings.useHomeAssistant=true;
      get('ha_url').value=latest.settings.ha_url;
      get('secret-ha_token').value='';
      get('clear-ha_token').checked=false;
      haMethod='sign-in';
      drawHaConnection();
      if(guided&&!wizard.hidden&&wizardPlan[wizardStep]==='ha'&&Boolean(wizardPlan[wizardStep+1])&&await checkGuidedAccess())moveWizard(1);
      return;
    }
    status.textContent='No sign-in result arrived within five minutes. Check the approval tab and local Admin connection. Your draft was kept.';
  }catch(error){
    tab.close();
    status.textContent=error.message;
  }finally{button.disabled=false;}
};
get('ha-sign-in-end').onclick=async ()=>{
  try{
    const result=await request('/api/home-assistant/disconnect',{});
    model.haSignIn='disconnected';haMethod='token';drawHaConnection();
    get('ha-sign-in-state').textContent=result.revoked?'Signed out of Home Assistant.':'Disconnected here. Remove the authorization from your Home Assistant profile to finish revocation.';
  }catch(error){get('ha-sign-in-state').textContent=error.message;}
};
load().then(()=>{
  if(model.revision===0&&!sessionStorage.getItem('rvl-wizard-dismissed'))openWizard();
}).catch(error=>get('status').textContent=error.message);

const DEFAULT_FORECAST_HEADLINE='Local Futurecast';
const forecastField=get('forecast-headline');
function suggestForecastHeadline(city){
  const clean=typeof city==='string'?city.trim():'';
  cityHeadline=(clean&&clean.length<=48)?clean+' Futurecast':DEFAULT_FORECAST_HEADLINE;
  if(!forecastField.value.trim()||forecastField.value.trim()===autoHeadline){
    autoHeadline=cityHeadline;
    forecastField.value=cityHeadline;
    model.settings.pageCopy.weather.headline=cityHeadline;
    preview();
  }
  get('forecast-use-city').hidden=forecastField.value.trim()===cityHeadline;
  get('forecast-headline-hint').textContent='Suggested: '+cityHeadline+'. Edit this field to use a different headline.';
}
get('forecast-use-city').onclick=()=>{forecastField.value='';suggestForecastHeadline(cityHeadline===DEFAULT_FORECAST_HEADLINE?'':cityHeadline.replace(/ Futurecast$/,''));};
forecastField.oninput=()=>{
  autoHeadline='';
  if(model){model.settings.pageCopy.weather.headline=forecastField.value;preview();}
  get('forecast-use-city').hidden=!cityHeadline||forecastField.value.trim()===cityHeadline;
};

const wizard=get('quick-setup'), wizardSlot=get('wizard-slot'), wizardContent=get('wizard-content');
const wizardForm=get('settings');
let wizardStep=0, wizardPlan=[], wizardMoves=[], temporarilyHidden=[], wizardBusy=false, initiallyEnabled={}, wizardWeatherChosen=false, initialNws=false;
let wizardAutofill=new Map(),wizardManualFields=new Set();
const wizardDevices=new Map();
document.addEventListener('input',event=>{if(['ha_url','secret-ha_token','clear-ha_token'].includes(event.target.id))wizardDevices.clear();});
let wizardSelectedPages=new Set(),wizardAddHA=false,wizardFromSaved=false,wizardIngressFirst=false,wizardIngressReady=false,wizardBuiltIn=false,wizardOpening=false,initialHADraft=null;
let wizardSaved=false, initialCalendarSettings={}, initialCameraSettings={};
let guidedFeatureHA=false;
const laundryGuideFields=['washer_status','washer_progress','washer_power','dryer_status','dryer_progress','dryer_power'];
const homeWatchContactSlots=Array.from({length:6},(_,i)=>'alarm_contact_'+(i+1));
const homeWatchFields=['alarm_state','alarm_fault',...homeWatchContactSlots];
const roborockGuideFields=['robot_vacuum','robot_battery','robot_activity','robot_room','robot_dock_fault','robot_dock_clean','robot_dock_dirty','robot_detergent','robot_dock_drying','robot_main_brush','robot_filter','robot_map'];
const guidedPageFields={weather:['outside','weather_humidity','weather_wind','weather_rain'],power:['demand','energy','current'],comfort:['indoor','comfort_action'],backup:['runtime','charge'],laundry:laundryGuideFields,homewatch:homeWatchFields,roborock:roborockGuideFields};
// Discovery stays conservative; advanced compatible readings remain available for manual mapping.
const guidedManualFields=id=>id==='weather'?['outside',...Object.keys(model.settings.mapping).filter(k=>k.startsWith('weather_'))]:id==='comfort'?['indoor',...Object.keys(model.settings.mapping).filter(k=>k.startsWith('comfort_'))]:guidedPageFields[id]||[];
const sceneRow=id=>model.settings.scenes.find(x=>x.id===id);
function anyMappedForPage(id,keys){
  if(id==='roborock')return !!get('robot_vacuum').value.trim()&&!!get('robot_map').value.trim();
  if(id==='homewatch')return !!get('alarm_state').value.trim();
  return keys.some(key=>(id!=='laundry'||!key.endsWith('_progress'))&&!!get(key)?.value.trim());
}
function enablePage(id,value){const row=sceneRow(id);if(row)row.enabled=!!value;}
function mappingSteps(){
  return [...wizardSelectedPages].flatMap(id=>id==='laundry'?['map:washer','map:dryer']:['map:'+id]);
}
const mappingPage=kind=>['washer','dryer'].includes(kind)?'laundry':kind;
const mappingFields=kind=>['washer','dryer'].includes(kind)?laundryGuideFields.filter(k=>k.startsWith(kind+'_')):guidedManualFields(kind);
function computedWizardPlan(){
  if(wizardAddHA)return ['ha','house',...mappingSteps(),'review'];
  const weather=Boolean(sceneRow('weather')?.enabled||(guidedFeatureHA&&wizardSelectedPages.has('weather')));
  return ['features',...(guidedFeatureHA?[...(wizardIngressReady?[]:['ha']),...mappingSteps()]:[]),
    ...(weather?['weather','alerts',...(model.tempestAvailable?['tempest']:[])]:[]),
    ...(sceneRow('calendar')?.enabled?['calendar']:[]),...(sceneRow('work')?.enabled?['work']:[]),
    ...(sceneRow('cameras')?.enabled?['cameras']:[]),
    'presentation','review'];
}
async function openWizard(addHA=false){
  if(!model||!wizard.hidden||wizardOpening)return;
  const ingress=addHA!==true&&model.ingressTokenAvailable===true&&adminBase!=='/';
  let ready=false,builtIn=false;
  if(ingress&&((model.configured.ha_token&&model.settings.ha_url)||model.ingressBuiltInAvailable)){
    wizardOpening=true;
    const revision=model.revision;
    try{
      const status=await request('/api/ingress-ha-ready');
      ready=status.ready===true&&revision===model.revision&&get('ha_url').value===model.settings.ha_url&&
        !get('secret-ha_token').value.trim()&&!get('clear-ha_token').checked;
      builtIn=ready&&status.builtIn===true;
    }catch(_){/* A failed readiness check cannot skip connection setup. */}
    finally{wizardOpening=false;}
  }
  if(!wizard.hidden)return;
  wizardAddHA=addHA===true;wizardFromSaved=model.revision>0;initialHADraft=null;
  if(wizardAddHA){
    initialHADraft={integration:get('integration').value,url:get('ha_url').value,token:get('secret-ha_token').value,
      clear:get('clear-ha_token').checked,scenes:model.settings.scenes.map(r=>({id:r.id,enabled:r.enabled})),
      mapping:Object.fromEntries(Object.keys(model.settings.mapping).map(key=>[key,get(key).value]))};
    get('integration').value='ha';
  }
  wizardIngressFirst=ingress;wizardIngressReady=ready;wizardBuiltIn=builtIn;
  if(wizardIngressFirst)get('integration').value='ha';
  guidedFeatureHA=get('integration').value==='ha';
  wizardStep=0;wizardSaved=false;checkedAccess='';
  if(model.haSignIn==='disconnected'&&!get('secret-ha_token').value.trim())haMethod='sign-in';
  wizardAutofill=new Map();wizardManualFields=new Set();wizardDevices.clear();
  wizardSelectedPages=new Set(['power','comfort','backup','laundry','homewatch','roborock'].filter(id=>sceneRow(id)?.enabled));
  if(!wizardAddHA&&guidedPageFields.weather.some(k=>get(k)?.value.trim()))wizardSelectedPages.add('weather');
  initialCalendarSettings={
    private:get('allowPrivate').checked,workLayout:get('work-layout').value,
    calendar:{value:get('secret-family_ical').value,clear:get('clear-family_ical').checked},
    work:{value:get('secret-work_ical').value,clear:get('clear-work_ical').checked},
  };
  initiallyEnabled=Object.fromEntries(model.settings.scenes.map(x=>[x.id,x.enabled]));
  initialCameraSettings={relay:get('managed-camera-relay').value,count:get('camera-count').value,perPage:get('cameras-per-page').value, fields:[...get('cameras').querySelectorAll('input:not([data-rtsp])')].map(el=>[el.id,el.value,el.checked])};
  initialNws=get('nwsEnabled').checked;wizardWeatherChosen=false;
  wizardPlan=computedWizardPlan();
  temporarilyHidden=[];
  for(const el of [...wizardForm.children,...document.querySelectorAll('main>nav,main>section')]){
    if(el===wizard)continue;
    temporarilyHidden.push([el,el.hidden]);el.hidden=true;
  }
  wizard.hidden=false;
  drawWizard();
}
function restoreWizardFields(){
  document.querySelector('.guided-camera-navigation')?.cleanup?.();
  const relayText=get('camera-local-relay-output');if(relayText){relayText.value='';relayText.hidden=true;}
  for(const [element,marker,hidden] of wizardMoves){marker.replaceWith(element);element.hidden=hidden;}
  wizardMoves=[];
}
function putWizardField(element){
  const marker=document.createComment('guided setup placement');
  element.before(marker);wizardMoves.push([element,marker,element.hidden]);
  wizardSlot.append(element);element.hidden=false;
}
function closeWizard(){
  if(wizardBusy)return;
  cancelDiscovery();
  restoreWizardFields();wizard.hidden=true;get('open-wizard').textContent='Guided setup';get('ha-mapping-title').hidden=false;
  if(wizardAddHA&&!wizardSaved&&initialHADraft){
    get('integration').value=initialHADraft.integration;
    get('ha_url').value=initialHADraft.url;
    get('secret-ha_token').value=initialHADraft.token;
    get('clear-ha_token').checked=initialHADraft.clear;
    for(const row of initialHADraft.scenes)enablePage(row.id,row.enabled);
    for(const [key,value] of Object.entries(initialHADraft.mapping))get(key).value=value;
    if(model.haSignIn==='connected'){
      get('integration').value='ha';get('ha_url').value=model.settings.ha_url;
      get('secret-ha_token').value='';get('clear-ha_token').checked=false;
    }
  }
  wizardAddHA=false;initialHADraft=null;
  for(const field of get('mapping').querySelectorAll('label'))field.hidden=false;
  get('ha-save').hidden=false;drawHaConnection();
  for(const [el,hidden] of temporarilyHidden)el.hidden=hidden;
  sessionStorage.setItem('rvl-wizard-dismissed','1');
  initialCalendarSettings={};
  drawScenes();updateVisibility();preview();
}
function wizardCheckbox(title,id,value,change){
  const field=checked(id,value);field.onchange=()=>change(field.checked);
  wizardContent.append(label(title,field));return field;
}
function wizardButton(id,title,action){
  const button=node('button',title);button.type='button';button.id=id;button.onclick=action;
  wizardContent.append(button);return button;
}
get('mapping').addEventListener('input',event=>{
  if(wizard.hidden||!wizardPlan[wizardStep]?.startsWith('map:'))return;
  wizardManualFields.add(event.target.id);
  wizardAutofill.delete(event.target.id);
  for(const group of wizardContent.querySelectorAll('[data-device-kind]'))group.refreshReadings?.();
});
function showLinkedAlarmSensors(container,device){
  container.replaceChildren();
  if(!device||device.matches?.alarm_state?.entity!==get('alarm_state').value.trim())return;
  const options=Array.isArray(device.related)?device.related.filter(item=>
    ['contact','fault'].includes(item?.role)&&typeof item.entity==='string'&&/^binary_sensor[.][a-z0-9_]{1,100}$/.test(item.entity)):[];
  container.append(node('legend','Optional linked alarm sensors'));
  if(!options.length){
    container.append(node('p','No unique attached contacts or trouble sensor were confirmed. Enter only known sensors below if you want to add them.'));
    return;
  }
  container.append(node('p','Choose the linked sensors you want to show. These settings are private and not saved until you finish.'));
  for(const [i,item] of options.slice(0,13).entries()){
    const keys=item.role==='fault'?['alarm_fault']:homeWatchContactSlots;
    if(keys.some(key=>get(key).value===item.entity))continue;
    const check=node('input');check.type='checkbox';check.id='wizard-linked-alarm-'+i;
    let slot;
    check.onchange=()=>{
      if(check.checked){
        slot=keys.find(key=>!get(key).value.trim()&&!wizardManualFields.has(key));
        if(!slot){check.checked=false;message.textContent='No free slots. Remove an existing mapping before adding another sensor.';return;}
        get(slot).value=item.entity;
        get(slot).closest('label').hidden=false;
        wizardAutofill.set(slot,item.entity);message.textContent='Sensor selected.';
      }else if(slot&&wizardAutofill.get(slot)===item.entity&&get(slot).value===item.entity&&!wizardManualFields.has(slot)){
        get(slot).value='';wizardAutofill.delete(slot);message.textContent='Sensor removed from this setup.';
      }
    };
    const message=node('p');message.setAttribute('role','status');
    container.append(label((item.role==='fault'?'Panel trouble':'Contact')+' · '+item.entity,check),message);
  }
}


function haIssue(reason){
  if(reason?.startsWith('refresh-'))return 'Saved authorization could not be refreshed. '+haIssue(reason.slice(8));
  return ({
    'unauthorized':'Home Assistant rejected the credential (401). Reconnect or check the token.',
    'forbidden':'The server denied this request (403). Check access to this API with the owner.',
    'not_permitted':'This account cannot read devices. Check Home Assistant access.',
    'not_connected':'No active Home Assistant connection. Go back to Connect Home Assistant.',
    'not-connected':'No saved credential for this address. Go back and reconnect.',
    'connection-dns':'The app could not resolve the Home Assistant hostname. Check the address.',
    'connection-timeout':'Home Assistant did not answer in time. Check the connection and retry.',
    'connection-unreachable':'This app has no route to Home Assistant. Check your network connection and retry.',
    'connection-refused':'The server declined the connection. Check its address and port.',
    'connection-denied':'The operating system denied network access. Check Local Network permission for the app.',
    'tls':'The app could not verify HTTPS. Check the server certificate and hostname.',
    'redirect':'The server redirected this request. Use the final Home Assistant address.',
    'response':'The server did not return the expected Home Assistant response. Check the address and proxy.',
    'invalid-row':'Device data was incomplete or ambiguous. Enter known sensor IDs or retry.',
    'bad-request':'Home Assistant rejected the device query (400). Check template support.',
    'endpoint':'The API endpoint was not found (404). Check the Home Assistant address and proxy.',
    'limited':'The server requested a pause. Wait before retrying.',
    'proxy':'The proxy could not reach Home Assistant. Check its upstream connection.',
    'too-large':'The device list exceeded the safe limit. Enter known sensor IDs manually.',
    'rejected':'Home Assistant rejected the saved authorization. Reconnect to continue.'
  })[reason]||'The request did not complete. Check access to Home Assistant and retry.';
}
let checkedAccess='';
async function checkGuidedAccess(){
  if(!model.deviceDraftAvailable||wizardIngressFirst)return true;
  const origin=canonicalHaOrigin(get('ha_url').value);
  const revision=model.revision;
  const draft=()=>get('ha-token-panel').hidden?'':get('secret-ha_token').value.trim();
  const token=draft();
  const status=get('wizard-message');
  if(!origin||model.settings.ha_url&&model.settings.ha_url!==origin){
    status.textContent='This address differs from the saved connection. Use the saved address or update the connection in full settings first.';
    return false;
  }
  if(!token&&!model.settings.useHomeAssistant){
    status.textContent='The saved connection is disabled. Enable it in full settings or enter a new token here.';
    return false;
  }
  if(token&&!window.confirm('Check API access at '+origin+' with your entered token? It stays unsaved until Save settings.'))return false;
  if(wizardBusy)return false;
  wizardBusy=true;
  const controls=['ha-use-browser','wizard-next','wizard-back','wizard-skip','open-wizard','ha-sign-in-start','ha-add-token-manually','ha-sign-in-end','ha_url','secret-ha_token','clear-ha_token'].map(get);
  const previous=controls.map(el=>el.disabled);
  controls.forEach(el=>el.disabled=true);
  checkedAccess='';
  status.textContent='Checking Home Assistant API access…';
  try{
    const r=await request('/api/device-templates',{kind:'connection',origin,token,revision});
    if(wizard.hidden||wizardPlan[wizardStep]!=='ha'||revision!==model.revision||origin!==canonicalHaOrigin(get('ha_url').value)||draft()!==token)return false;
    if(r.stage!=='ready'){
      status.textContent=(r.mode==='authorization'?'Authorization saved. ':r.mode==='saved'?'Using saved token. ':'Token not saved. ')+haIssue(r.stage);
      return false;
    }
    checkedAccess=(r.mode==='draft'?'Token accepted for this preview. Save at the end to keep it. ':r.mode==='authorization'?'Saved authorization accepted. ':'Saved token accepted. ')+'API access verified. Device access is checked separately.';
    return true;
  }catch(error){status.textContent=error.message||'Could not reach local Admin. Retry.';return false;}
  finally{controls.forEach((el,i)=>el.disabled=previous[i]);wizardBusy=false;}
}
function drawGuidedDevicePicker(kind,mapping){
  const group=node('fieldset');
  group.dataset.deviceKind=kind;
  const metered=kind==='weather'||kind==='power';
  const hasFields=metered||['comfort','washer','dryer'].includes(kind);
  const choices=node('div');
  const labelName=model.labels[kind]||(kind==='washer'?'Washer':'Dryer');
  const fields=guidedPageFields[kind]||laundryGuideFields.filter(key=>key.startsWith(kind+'_'));
  const heading=node('legend',labelName+' device');group.append(heading);
  const select=node('select');select.setAttribute('aria-label','Choose '+labelName+' device');
  select.disabled=true;
  const status=node('p');status.setAttribute('role','status');status.setAttribute('aria-live','polite');
  const dockChoice=kind==='roborock'?checked('wizard-roborock-dock',false):null;
  if(dockChoice){
    dockChoice.disabled=true;
    group.append(label('Also map supported readings from its matched dock',dockChoice));
  }
  const robotMapChoice=kind==='roborock'?node('select'):null;
  if(robotMapChoice){
    robotMapChoice.disabled=true;
    robotMapChoice.replaceChildren(new Option('No map',''));
    group.append(label('Optional verified Roborock map',robotMapChoice));
    robotMapChoice.onchange=()=>{
      const chosen=robotMapChoice.value,input=get('robot_map');
      if(input){input.value=chosen;input.closest('label').hidden=false;wizardAutofill.set('robot_map',chosen);}
    };
  }
  const related=node('fieldset');related.id='wizard-linked-alarm-options';
  const origin=canonicalHaOrigin(get('ha_url').value);
  const hasDraft=()=>!get('ha-token-panel').hidden&&model.deviceDraftAvailable===true&&origin&&
      (!model.settings.ha_url||origin===model.settings.ha_url)&&!!get('secret-ha_token').value.trim();
  const useSaved=()=>wizardBuiltIn||!!(model.haSignIn==='connected'||model.configured.ha_token)&&
      origin&&origin===model.settings.ha_url&&(get('ha-token-panel').hidden||(!get('secret-ha_token').value.trim()&&!get('clear-ha_token').checked));
  const canDiscover=!!(hasDraft()||useSaved());
  const find=node('button',canDiscover?'Find devices':'Review connection');find.type='button';
  select.hidden=true;
  if(!canDiscover)status.textContent=model.ingressTokenAvailable&&mayEnterHaToken()
      ?'Save your Home Assistant connection to enable device discovery, or enter known sensors below.'
      :'Set missing sensors manually, or open trusted HTTPS Admin to connect a new Home Assistant token.';
  else status.textContent='Choose Find devices to read compatible sensors.'+(hasDraft()?' Your token stays unsaved until Save settings.':'');
  if(!canDiscover&&model.deviceDraftAvailable)status.textContent='No matching connection for this address. Review the connection and retry.';
  function populate(devices){
    const previous=wizardDevices.get(kind);
    const duplicates=new Set(devices.filter((d,i)=>devices.some((other,j)=>i!==j&&d.name===other.name)).map(d=>d.name));
    const describe=d=>duplicates.has(d.name)?d.name+' · '+(Object.values(d.matches||{}).find(m=>m.entity)?.entity||d.id.slice(-8)):d.name;
    select.replaceChildren(new Option('Choose a device',''),...devices.map(d=>new Option(describe(d),d.id)));
    select.hidden=select.disabled=!devices.length;
    status.textContent=devices.length?'Choose the exact device. Saved and manual choices stay in place.':'No supported devices found. Enter confirmed entity IDs below or leave optional fields blank.';
    select.onchange=()=>{
        const device=devices.find(d=>d.id===select.value);
        choices.replaceChildren();
        group.refreshReadings=null;
        if(hasFields)wizardDevices.set(kind,{id:device?.id||'',devices,origin});
        if(robotMapChoice){
          const candidates=Array.isArray(device?.maps)?device.maps.filter(row=>typeof row?.entity==='string'&&/^image[.][a-z0-9_]{1,100}$/.test(row.entity)):[];
          robotMapChoice.replaceChildren(new Option('No map',''),
            ...candidates.map(row=>new Option(row.entity,row.entity)));
          robotMapChoice.disabled=!candidates.length;
          const previousMap=get('robot_map').value;
          if(candidates.some(row=>row.entity===previousMap))robotMapChoice.value=previousMap;
          else if(wizardAutofill.has('robot_map')){
            get('robot_map').value='';wizardAutofill.delete('robot_map');
          }
        }
        if(dockChoice){
          dockChoice.disabled=!device?.dockAvailable;if(dockChoice.disabled)dockChoice.checked=false;
          const selected=device?.matches?.robot_vacuum?.entity;
          const savedRobot=get('robot_vacuum').value.trim();
          if(selected&&savedRobot&&savedRobot!==selected&&!wizardAutofill.has('robot_vacuum')){
            status.textContent='Clear the old robot and dock readings in full settings before switching robots.';
            return;
          }
        }
        let added=0;
        for(const key of fields){
          if(key==='robot_map')continue;
          const input=get(key);if(!input)continue;
          const saved=wizardAutofill.get(key);
          if(wizardManualFields.has(key)||(saved!==undefined&&input.value!==saved)){
            wizardAutofill.delete(key);continue;
          }
          if(saved!==undefined){
            input.value='';input.closest('label').hidden=false;
            wizardAutofill.delete(key);
          }
          if(dockChoice&&device?.dockFields?.includes(key)&&!dockChoice.checked)continue;
          const item=device?.matches?.[key];
          if(item?.status!=='matched'||typeof item.entity!=='string'||!/^[a-z_][a-z0-9_]*\.[a-z0-9_]+$/.test(item.entity)||input.value.trim())continue;
          input.value=item.entity;input.closest('label').hidden=false;
          wizardAutofill.set(key,item.entity);added++;
        }
        if(kind==='homewatch')showLinkedAlarmSensors(related,device);

        if(!device){status.textContent='Choose a device or enter confirmed entity IDs below.';return;}
        if(!hasFields){
          status.textContent=added?'Mapped '+added+' reading'+(added===1?'':'s')+'.':'No new confirmed readings. Check the selected device or fill in missing readings below.';
          return;
        }
        const rows=node('div');
        const others=metered?devices.filter(d=>d.id!==device.id&&fields.some(k=>d.options?.[k]?.length)):[];
        const include=checked('wizard-other-'+kind,false);
        if(others.length)choices.append(label('Show readings from other devices for manual selection',include));
        choices.append(rows);
        function renderReadings(){
          rows.replaceChildren();
          const missing=[],kept=[];
          const sources=include.checked?[device,...others]:[device];
          for(const key of fields){
            const input=get(key);
            if(!input)continue;
            const current=input.value.trim();
            const picked=wizardAutofill.get(key)===current&&!wizardManualFields.has(key);
            if(current&&!picked)kept.push(model.metrics[key]);
            const picker=node('select');
            picker.id='wizard-choose-'+key;
            const valid=kind==='comfort'?/^climate[.][a-z0-9_]{1,100}$/:/^sensor[.][a-z0-9_]{1,100}$/;
            const seen=new Set();
            picker.append(new Option('Leave blank or enter an entity ID below',''));
            for(const source of sources){
              const candidates=source.options?.[key];
              if(!Array.isArray(candidates))continue;
              const section=node('optgroup');
              section.label=describe(source)+(source.id===device.id?' (selected)':'');
              for(const row of candidates){
                if(typeof row?.entity!=='string'||!valid.test(row.entity)||seen.has(row.entity))continue;
                seen.add(row.entity);
                section.append(new Option(row.entity+(row.unit?' · '+row.unit:''),row.entity));
              }
              if(section.children.length)picker.append(section);
            }
            if(!current&&!seen.size){missing.push(model.metrics[key]);continue;}
            if(current&&!seen.has(current))picker.append(new Option('Keep current · '+current,current));
            picker.value=current;
            picker.onchange=()=>{
              if(!picker.isConnected||select.value!==device.id||input.value.trim()!==current)return;
              if(picker.value&&!seen.has(picker.value)){picker.value=current;return;}
              if(current&&!picked&&picker.value!==current&&!window.confirm('Replace your saved or manual choice for '+model.metrics[key]+'? Changes apply only when you save settings.')){
                picker.value=current;return;
              }
              input.value=picker.value;
              input.closest('label').hidden=false;
              wizardManualFields.add(key);wizardAutofill.delete(key);
              renderReadings();
            };
            rows.append(label(model.metrics[key],picker));
          }
          const count=fields.filter(k=>get(k)?.value.trim()&&wizardAutofill.get(k)===get(k).value&&!wizardManualFields.has(k)).length;
          const notes=[(count+kept.length)+' of '+fields.length+' fields filled. '+count+' automatic.'];
          if(kept.length)notes.push('Saved or manual choices kept for '+kept.join(', ')+'.');
          if(missing.length)notes.push('No compatible suggestion for '+missing.join(', ')+'. Enter a known entity ID below or leave it blank.');
          if(kind==='power')notes.push('Choose whole-panel readings only. Energy today must start at local midnight.');
          if(kind==='weather')notes.push('Use current observations and rain since local midnight.');
          if(include.checked)notes.push('Check the device name before selecting a reading. Other devices are never mapped automatically.');
          status.textContent=notes.join(' ');
        }
        include.onchange=renderReadings;
        group.refreshReadings=renderReadings;
        renderReadings();
    };
    if(dockChoice)dockChoice.onchange=()=>{if(select.value)select.onchange();};
    if(hasFields&&previous?.id&&previous.origin===origin){
      select.value=previous.id;
      select.onchange();
      if(!select.value)status.textContent='The selected device was not found. Choose another device or enter confirmed IDs below.';
    }
  }
  find.onclick=async()=>{
    if(!group.isConnected)return;
    if(!hasDraft()&&!useSaved()){
      const step=wizardPlan.indexOf('ha');
      if(step>=0){wizardStep=step;drawWizard();}
      else status.textContent='Reopen setup to check the connection.';
      return;
    }
    const draft=hasDraft();
    if(draft&&!window.confirm('Use the access token once to find '+labelName+' devices at '+origin+'? Nothing will be saved.'))return;
    find.disabled=select.disabled=true;related.replaceChildren();
    group.refreshReadings=null;choices.replaceChildren();select.replaceChildren();select.hidden=true;
    const previousSelection=wizardDevices.get(kind);
    if(previousSelection)wizardDevices.set(kind,{...previousSelection,devices:[]});
    status.textContent=wizardBuiltIn?'Looking for Home Assistant devices…':'Looking for devices at '+origin+'…';
    try{
      const result=draft
        ?await request('/api/device-templates',{kind,origin,token:get('secret-ha_token').value.trim(),revision:model.revision})
        :await request('/api/device-templates?kind='+encodeURIComponent(kind));
      if(!group.isConnected||canonicalHaOrigin(get('ha_url').value)!==origin)return;
      if(result.status!=='ready'){
        status.textContent='Device query failed. '+haIssue(result.reason||result.status)+' Existing choices were kept.';
        return;
      }
      const devices=Array.isArray(result.devices)?result.devices.filter(d=>d&&typeof d.name==='string'&&/^[a-f0-9]{32}$/.test(d.id)):[];
      populate(devices);
    }catch(error){if(group.isConnected)status.textContent='Device query failed. '+error.message;}
    finally{if(group.isConnected){find.disabled=false;select.disabled=select.options.length<2;}}
  };
  const cached=wizardDevices.get(kind);
  if(hasFields&&canDiscover&&cached?.devices.length&&cached.origin===origin)populate(cached.devices);
  group.append(find,select,status,choices);if(kind==='homewatch')group.append(related);wizardContent.append(group);
}
function drawWizard(){
  get('open-wizard').textContent='Use full settings';
  restoreWizardFields();
  wizardContent.onchange=null;get('mapping').oninput=null;
  const step=wizardPlan[wizardStep];
  const mappingKind=step?.startsWith('map:')?step.slice(4):'';
  const titles={features:'Choose what your wallboard will show',source:'Do you use Home Assistant?',ha:'Connect Home Assistant',weather:'Choose your forecast location',tempest:'Do you have your own Tempest weather station?',alerts:'Choose weather alert preferences',
                calendar:'Connect Family Calendar',work:'Connect Shift Calendar',cameras:'Home Security Cameras',presentation:'Meet Val',house:'Choose Home Assistant pages',houseMapping:'Configure selected pages',review:'Ready to go on air'};
  const copy={features:'Choose the pages and sources you want first. Only your selections will need setup; you can edit them anytime in Admin.',source:'Weather, calendars, RTSP cameras and Val work independently. Connect Home Assistant for device readings.',
    ha:wizardIngressFirst?'Add your Home Assistant connection to use its devices on this wallboard. You can connect later in Admin.':'Connect to your Home Assistant instance, or choose Skip to finish without it.',
    weather:'For U.S. forecasts, choose your address or confirm a location. The suggested headline is yours to edit.',
    calendar:'Paste your private family calendar subscription link. Guest Mode hides these events.',work:'Paste your private work/shift calendar subscription link. Guest Mode hides these events.',tempest:'Optional upgrade. Your NWS forecast and alert settings stay in place. Use a local Tempest for current conditions if you have one.',alerts:'Watches and advisories are notices; urgent warnings interrupt by default. Choose optional sound and coverage preferences.',
    cameras:'Optional. Use private feeds without Home Assistant. Set up to six slots. Guest Mode hides all camera feeds.',
    presentation:'Val adds optional short, offline captions on ordinary pages. Val never speaks for the National Weather Service.',
    house:'Pick the pages you want. You can come back to Admin to add more.',
    houseMapping:'Use Find devices where available. Check each reading before saving. Pages without mapped readings stay off.',
    review:wizardSaved?'Your settings are saved. Open the TV when you’re ready.':'Review your pages, then save. Opening the TV is a separate step.'};
  get('wizard-progress').textContent='Step '+(wizardStep+1)+' of '+wizardPlan.length;
  wizard.dataset.stage=step==='features'?'features':'focused';
  if(step!=='features'){
    const progress=node('progress');progress.max=wizardPlan.length;progress.value=wizardStep+1;
    progress.setAttribute('aria-label','Setup progress');get('wizard-progress').append(progress);
  }

  get('wizard-title').textContent=mappingKind?'Configure '+(model.labels[mappingKind]||({washer:'washer',dryer:'dryer'}[mappingKind])):titles[step];
  get('wizard-copy').textContent=mappingKind?'Choose the device for this module, then check individual readings. Leave unavailable readings blank; you can finish in full settings later.':copy[step];
  if(mappingKind||['source','ha','house'].includes(step)){
    get('wizard-copy').prepend(node('strong','Guided Home Assistant setup (Experimental). '));
    get('wizard-copy').append(' Discovery may miss readings. Select them manually or enter their entity IDs.');
  }
  wizardContent.replaceChildren();
  get('wizard-message').textContent='';
  get('wizard-back').hidden=wizardSaved||wizardStep===0;
  get('wizard-back').disabled=wizardStep===0;
  get('wizard-skip').hidden=(wizardAddHA&&!mappingKind)||['features','source','house','review'].includes(step);
  get('wizard-skip').textContent=mappingKind?'Set up later':step==='ha'?'Continue without connecting':step==='tempest'?(get('tempSource').value==='tempest'?'Keep connected Tempest':'Skip Tempest'):'Skip for now';
  get('wizard-next').hidden=wizardSaved||step==='source'||(step==='cameras'&&!sceneRow('cameras')?.enabled);
  get('wizard-next').textContent=step==='review'?'Save settings':'Continue';
  if(step==='features'){
    const sourceCards=[['weather','Weather','☀','Local observations, NWS forecasts and alerts'],['calendar','Family calendar','▦','Personal events from a private calendar subscription'],['work','Shift calendar','◷','Upcoming shifts and work times'],['cameras','Camera views','▣','Private RTSP or supported video feeds']];
    const descriptions={weather:['☁','Outdoor readings from mapped sensors'],power:['ϟ','Demand, energy and current'],comfort:['◉','Climate, humidity and setpoints'],backup:['▰','Battery charge and estimated runtime'],laundry:['◎','Washer and dryer readings'],homewatch:['◇','Alarm status and selected contacts'],roborock:['◈','Robot status and a compatible floor map']};
    const shell=node('div');shell.className='guided-module-shell';
    const stack=node('div');stack.className='guided-module-stack';
    const preview=node('aside');preview.className='guided-module-preview';
    const bank=[];
    const refresh=()=>{
      wizardPlan=computedWizardPlan();get('wizard-progress').textContent='Step 1 of '+wizardPlan.length;
      const chosen=sourceCards.filter(([id])=>sceneRow(id)?.enabled).map(([id,title])=>title);
      if(guidedFeatureHA)for(const id of wizardSelectedPages){if(id!=='weather')chosen.push(model.labels[id]);else if(!chosen.includes('Weather'))chosen.push('Weather');}
      preview.replaceChildren(node('strong','YOUR WALLBOARD'),node('p','Module preview · not live readings'));
      const screen=node('div');screen.className='guided-screen';
      const brand=node('div','◈  RADIO VALLEY LIVE');brand.className='guided-screen-brand';screen.append(brand);
      const grid=node('div');grid.className='guided-screen-grid';
      for(const title of ['Welcome',...chosen])grid.append(node('span',title));
      screen.append(grid);preview.append(screen,node('p',(chosen.length+1)+' selected page'+(chosen.length?'s':'')+' · '+wizardPlan.length+' setup steps'));
      for(const item of bank){
        item.card.classList.toggle('selected',item.check.checked);
        item.badge.textContent=item.check.checked?(item.configured()?'Configured · review':'Needs setup'):'Not selected';
      }
    };
    const card=(title,icon,description,check,configured,change)=>{
      const item=node('label');item.className='guided-module';
      const mark=node('span',icon);mark.className='guided-module-icon';mark.setAttribute('aria-hidden','true');
      const copy=node('span');copy.className='guided-module-copy';
      const badge=node('small');badge.className='guided-module-state';
      copy.append(node('strong',title),node('span',description),badge);
      item.append(check,mark,copy);bank.push({card:item,check,badge,configured});
      check.onchange=()=>{change(check.checked);refresh();};return item;
    };
    const base=node('fieldset');base.className='guided-module-group';base.append(node('legend','Independent modules'));
    const baseGrid=node('div');baseGrid.className='guided-module-grid';base.append(baseGrid);
    for(const [id,title,icon,description] of sourceCards){
      const cb=input('guided-feature-'+id,'checkbox');cb.checked=Boolean(sceneRow(id)?.enabled);
      baseGrid.append(card(title,icon,description,cb,()=>initiallyEnabled[id],on=>enablePage(id,on)));
    }
    stack.append(base);
    const home=node('fieldset');home.className='guided-module-group';home.append(node('legend','Integrations'));
    const connect=input('guided-feature-ha','checkbox');connect.checked=guidedFeatureHA;
    const pages=node('div');pages.className='guided-module-grid';pages.hidden=!guidedFeatureHA;
    home.append(card('Home Assistant','⌂','Connect once, then choose the devices and readings to display',connect,
      ()=>wizardIngressReady||model.haSignIn==='connected'||model.configured.ha_token,on=>{guidedFeatureHA=on;get('integration').value=on?'ha':'standalone';pages.hidden=!on;}));
    for(const id of Object.keys(guidedPageFields)){
      const cb=input('guided-feature-ha-'+id,'checkbox');cb.checked=wizardSelectedPages.has(id);
      const [icon,description]=descriptions[id];
      pages.append(card(id==='weather'?'Home Assistant weather':model.labels[id],icon,description,cb,
        ()=>anyMappedForPage(id,guidedManualFields(id)),on=>{if(on)wizardSelectedPages.add(id);else wizardSelectedPages.delete(id);}));
    }
    home.append(pages,node('p','Only chosen modules are mapped. Discovery is experimental; you can always enter a known entity ID.'));
    stack.append(home);shell.append(stack,preview);wizardContent.append(shell);
    wizardCheckbox('Allow private pages when Guest Mode is off','guided-feature-private',get('allowPrivate').checked,on=>{get('allowPrivate').checked=on;});
    wizardContent.append(node('p','Private pages stay hidden until authorized. Guest Mode and existing safety controls remain in effect.'));
    refresh();
  }else if(step==='source'){
    for(const [id,title,value] of [['wizard-source-no','No, start without it','standalone'],['wizard-source-yes','Yes, connect it','ha']]){
      wizardButton(id,title,()=>{get('integration').value=value;wizardPlan=computedWizardPlan();moveWizard(1);});
    }
  }else if(step==='ha'){
    putWizardField(get('ha'));
    get('ha-mapping-title').hidden=true;
    for(const field of get('mapping').querySelectorAll('label'))field.hidden=false;
    get('ha-save').hidden=true;
    if(model.haSignIn){
      if(model.haSignIn==='connected')haMethod='sign-in';
      else if(!haMethod)haMethod='sign-in';
    }
    drawHaConnection();
    get('ha-methods').hidden=true;
    const mapping=get('mapping');
    for(const field of mapping.querySelectorAll('label'))field.hidden=true;
    if(mayEnterHaToken()&&model.ingressTokenAvailable)wizardContent.append(node('p','Use your Home Assistant address and access token in this HTTPS add-on screen. Save the connection before discovering devices.'));
    else if(!model.haSignIn&&model.deviceDraftAvailable)wizardContent.append(node('p','Browser sign-in is available on the Radio Valley machine. On this secure Admin screen, use a Home Assistant access token, or continue without Home Assistant.'));
  }else if(step==='tempest'){
    const selected=get('tempSource').value==='tempest';
    wizardContent.append(node('p',selected?'Your Tempest is already configured. Keep it, or manage the existing connection.':'No hardware required: NWS supplies nearby observations, forecasts and alerts. Mapped Home Assistant readings can also be retained.'));
    let opened=false;
    get('wizard-next').hidden=true;
    const yes=wizardButton('wizard-tempest-yes',selected?'Manage my Tempest':'Yes, connect my Tempest',()=>{
      if(opened)return;
      opened=true;yes.hidden=true;no.hidden=true;
      putWizardField(get('tempest-controls'));
      get('wizard-next').hidden=false;get('wizard-skip').hidden=false;
      wizardContent.append(node('p','Choosing or disconnecting a station applies that change immediately; your forecast settings stay in place. Save other settings at the end.'));
    });
    const no=wizardButton('wizard-tempest-no',selected?'Keep connected Tempest':'No, continue with current source',()=>moveWizard(1));
    get('wizard-skip').hidden=true;
  }else if(step==='weather'){
    wizardCheckbox('Show the Weather page','wizard-weather',sceneRow('weather')?.enabled,x=>{wizardWeatherChosen=true;enablePage('weather',x);});
    putWizardField(get('weather-unit-basics'));
    putWizardField(get('weather-address-basics'));
    putWizardField(get('weather-title-basics'));
    wizardContent.append(node('p','Select a location for National Weather Service forecasts and alerts. A directly connected station or mapped Home Assistant readings can supply current conditions.'));
  }else if(step==='alerts'){
    const setupVideo=get('warning-video-basics');
    const video=node('select');video.id='wizard-warning-video';
    video.add(new Option('No','no'));video.add(new Option('Yes','yes'));
    const syncVideo=()=>{get('showWarningVideo').checked=video.value==='yes';setupVideo.hidden=video.value!=='yes';};
    video.value=get('showWarningVideo').checked?'yes':'no';
    video.onchange=syncVideo;
    wizardContent.append(label('Use a local YouTube broadcast during severe weather?',video));
    putWizardField(setupVideo);syncVideo();
    wizardContent.append(node('p','Watches and advisories show on the board, and urgent weather warnings interrupt it by default. Change these choices intentionally in Admin.'));
    wizardCheckbox(flagLabels.weatherChime,'wizard-weather-chime',get('weatherChime').checked,on=>{get('weatherChime').checked=on;});
    wizardContent.append(node('p','If enabled here, select Enable weather chime on each TV after loading the page. Only newly received official weather alerts chime. Keep official warning delivery enabled separately.'));
    const preview=node('section');preview.setAttribute('role','status');preview.setAttribute('aria-live','polite');
    function showPreview(kind){
      const figure=node('figure');figure.className='guided-alert-preview';
      const img=node('img');img.src=adminBase+'alert-preview-'+kind+'.png';
      img.alt=kind==='warning'?'Fictional full-screen warning takeover':'Fictional '+kind+' masthead above a normal weather page';
      const caption=node('figcaption', 'SIMULATION ONLY · No action required. Example captured from the installed viewer with fictional readings. No live weather event, video or sound is triggered.');
      figure.append(img,caption);preview.replaceChildren(figure);
    }
    for(const [name,kind] of [['Preview watch','watch'],['Preview advisory','advisory'],['Preview warning','warning']]){
      const button=node('button',name);button.type='button';button.onclick=()=>showPreview(kind);wizardContent.append(button);
    }
    wizardContent.append(preview);
  }else if(step==='presentation'){
    const val=node('select');val.add(new Option('Yes, add captions','yes'));val.add(new Option('No captions','no'));
    val.value=get('val-enabled').checked?'yes':'no';val.onchange=()=>{get('val-enabled').checked=val.value==='yes';};
    wizardContent.append(label('Use Val captions?',val));
    wizardContent.append(node('p','Val’s captions are optional and never speak for the National Weather Service. You can change this any time.'));
  }else if(step==='calendar'||step==='work'){
    const family=step==='calendar',key=family?'family_ical':'work_ical';
    wizardCheckbox(family?'Show Family Calendar':'Show Shift Calendar','wizard-'+step,sceneRow(step)?.enabled,on=>{enablePage(step,on);get(family?'family-settings':'work-secret').hidden=!on;});
    wizardContent.append(node('p',family?'Use your calendar app’s private subscription address.':'Use a dedicated work or shift-calendar subscription. Private links can reveal events; keep them private.'));
    if(!family){const help=node('a','How to set up a Work Calendar');help.href=adminBase+'work-calendar-help.html';help.target='_blank';help.rel='noopener noreferrer';wizardContent.append(help);}
    putWizardField(get(family?'family-settings':'work-secret'));
    get(family?'family-settings':'work-secret').hidden=!sceneRow(step)?.enabled;
    wizardCheckbox('Allow private Wallboard viewing when Guest Mode is off','wizard-private-choice',get('allowPrivate').checked,on=>{get('allowPrivate').checked=on;});
    wizardContent.append(node('p',model.configured[key]?'A subscription is already saved. Leave the address blank to keep it.':'No subscription is saved yet.'));
  }else if(step==='cameras'){
    wizardContent.append(node('p','Do you want to set up RTSP feeds for home security cameras?'));
    wizardButton('wizard-cameras-no','No, continue',()=>{enablePage('cameras',false);get('cameras').querySelectorAll('[data-rtsp]').forEach(field=>field.value='');moveWizard(1);});
    wizardButton('wizard-cameras-yes','Yes, set up cameras',()=>{enablePage('cameras',true);drawWizard();get('wizard-camera-private').focus();});
    const enabled=sceneRow('cameras')?.enabled;
    const privacy=wizardCheckbox('Show private pages on this Wallboard when Guest Mode is off','wizard-camera-private',get('allowPrivate').checked,on=>{get('allowPrivate').checked=on;});
    privacy.closest('label').hidden=!enabled;

    putWizardField(get('camera-settings'));
    get('camera-settings').hidden=!enabled;
    if(enabled){
      const host=get('cameras'),slots=[...host.querySelectorAll('[data-camera]')],count=get('camera-count');
      const nav=node('div');nav.className='guided-camera-navigation';
      const select=node('select');select.setAttribute('aria-label','Choose camera slot to configure');
      const prev=node('button','Previous camera'),next=node('button','Next camera');prev.type=next.type='button';
      const render=()=>{
        const n=Math.max(1,Math.min(slots.length,Number(count.value)||1)),i=Math.min(n-1,Number(select.value)||0);
        select.replaceChildren(...slots.slice(0,n).map((slot,k)=>new Option('Camera '+(k+1),String(k))));
        select.value=String(i);prev.disabled=i===0;next.disabled=i===n-1;
        slots.forEach((slot,k)=>slot.classList.toggle('guided-camera-fold',k!==i));
      };
      select.onchange=render;prev.onclick=()=>{select.value=String(Number(select.value)-1);render();};next.onclick=()=>{select.value=String(Number(select.value)+1);render();};
      nav.append(prev,select,next);host.insertBefore(nav,slots[0]);count.addEventListener('change',render);count.addEventListener('input',render);
      nav.cleanup=()=>{count.removeEventListener('change',render);count.removeEventListener('input',render);slots.forEach(slot=>slot.classList.remove('guided-camera-fold'));nav.remove();};
      render();wizardContent.append(node('p','Set the number of slots, then configure one camera at a time. All entered addresses remain in the draft until Save.'));
    }

  }else if(step==='house'){
    if(checkedAccess&&!wizardBuiltIn)wizardContent.append(node('p',checkedAccess));
    if(wizardBuiltIn)wizardContent.append(node('p','Connected through the Home Assistant app. The built-in grant has administrator access; Radio Valley uses it only to find devices and read readings for your selected cards.'));
    if(wizardAddHA){
      const weatherChoice=node('fieldset');weatherChoice.append(node('legend','Weather readings'));
      const current=({ha:'Home Assistant',tempest:'direct Tempest',nws:'nearby National Weather Service station'})[savedSettings.weather.temperatureSource];
      const source=savedSettings.weather.enabled||savedSettings.mapping.outside?'Current readings: '+current+'.':'Weather readings are not configured yet.';
      weatherChoice.append(node('p',source+' Your National Weather Service forecasts, alerts and saved location stay as they are.'));
      for(const [id,title,useHA] of [['wizard-weather-keep','Keep current weather readings',false],
                                    ['wizard-weather-switch','Use my Home Assistant weather station',true]]){
        const field=input(id,'radio');field.name='guided-ha-weather-source';
        field.checked=wizardSelectedPages.has('weather')===useHA;
        field.onchange=()=>{if(field.checked){if(useHA)wizardSelectedPages.add('weather');else wizardSelectedPages.delete('weather');}};
        weatherChoice.append(label(title,field));
      }
      wizardContent.append(weatherChoice);
    }
    for(const id of Object.keys(guidedPageFields)){
      if(wizardAddHA&&id==='weather')continue;
      wizardCheckbox(id==='weather'?'Use Home Assistant readings on the Weather page':id==='laundry'?'Do you have a connected washer or dryer?':id==='homewatch'?'Do you have a connected security system?':id==='roborock'?'Robot Vacuum (requires a compatible map)':model.labels[id], 'wizard-'+id,wizardSelectedPages.has(id),x=>{if(x)wizardSelectedPages.add(id);else wizardSelectedPages.delete(id);});
    }
    wizardCheckbox('Show private pages on this Wallboard when Guest Mode is off','wizard-house-private',get('allowPrivate').checked,on=>{get('allowPrivate').checked=on;});
    wizardContent.append(node('p','Private pages require the separate protected viewer; Guest Mode hides them there too.'));
  }else if(mappingKind){
    const mapping=get('mapping'),keys=mappingFields(mappingKind);
    const count=()=>keys.filter(k=>get(k)?.value.trim()).length;
    const summary=node('p');summary.id='guided-mapping-progress';summary.setAttribute('role','status');
    const update=()=>{summary.textContent=count()+' of '+keys.length+' readings mapped. Mapped does not mean live verified.';get('wizard-skip').hidden=count()>0;};
    update();wizardContent.append(summary);
    if(mappingKind==='backup')wizardContent.append(node('p','Choose the known Home Assistant runtime and charge entities. Automatic UPS discovery is not available; leave unsupported readings blank.'));
    else drawGuidedDevicePicker(mappingKind,mapping);
    if(mappingKind==='roborock')wizardContent.append(node('p','The private vacuum page requires a compatible map; the dock is optional.'));
    if(mappingKind==='homewatch')wizardContent.append(node('p','Choose only linked alarm contact and trouble sensors. Home Watch is read-only.'));
    if(['washer','dryer'].includes(mappingKind))wizardContent.append(node('p','Leave this appliance blank if you do not own or connect it. Laundry stays private.'));
    if(mappingKind==='comfort')wizardContent.append(node('p','Humidity, setpoint and additional readings are optional.'));
    putWizardField(mapping);
    const manual=node('details');manual.id='wizard-manual-fields';manual.open=mappingKind==='backup';
    manual.append(node('summary','Enter or edit entity IDs manually'),mapping);wizardContent.append(manual);
    for(const field of mapping.querySelectorAll('label')){
      const input=field.querySelector('input');field.hidden=!input||!keys.includes(input.id);
    }
    wizardContent.onchange=update;mapping.oninput=update;
  }else{
    if(!wizardAddHA&&!wizardFromSaved)enablePage('now',true);
    const list=node('ul');
    for(const row of model.settings.scenes.filter(row=>row.enabled))list.append(node('li',model.settings.pageCopy[row.id].headline||model.labels[row.id]));
    wizardContent.append(list);
    if(!wizardSaved&&get('integration').value==='ha'){
      const checks=node('fieldset');checks.append(node('legend','Home Assistant readiness'));
      checks.append(node('p',checkedAccess|| (wizardBuiltIn&&wizardIngressReady?'Built-in connection verified by Home Assistant.':'Connection not independently confirmed in this session. Check your connection if readings are missing.')));
      for(const id of wizardSelectedPages){
        const keys=guidedManualFields(id),mapped=keys.filter(k=>get(k)?.value.trim()).length;
        checks.append(node('p',model.labels[id]+': '+mapped+' of '+keys.length+' fields mapped'+(anyMappedForPage(id,keys)?'.':' · Not enough readings for this page.')+' Mappings are not proof of live readings.'));
      }
      wizardContent.append(checks);
    }
    if(wizardAddHA)wizardContent.append(node('p','Save applies Home Assistant changes only. Your existing forecasts, alerts, calendars, cameras and other saved settings stay in place.'));
    if(!wizardAddHA&&['calendar','work'].some(key=>sceneRow(key)?.enabled)){
      wizardContent.append(node('p',get('allowPrivate').checked?
        'Guest Mode hides both calendars on the same Wallboard URL.' :
        'Private TV access is off. The configured calendars stay hidden until you allow private viewing.'));
    }
    if(wizardSaved){
      const viewer=get('open-viewer');
      const link=node('a','Open Wallboard TV');
      link.id='wizard-open-viewer';link.href=viewer.href;link.target='_blank';link.rel='noopener noreferrer';
      link.hidden=!(model.tvViewer||model.viewer);

      wizardContent.append(link);
      if(adminBase!=='/')wizardContent.append(node('p','The Ingress preview is available here. LAN viewing requires separate verified network setup.'));

    }
  }
  get('wizard-title').focus();
}
function wizardCalendarInput(){
  if(get('wizard-calendar')&&get('secret-family_ical').value.trim()){
    get('wizard-calendar').checked=true;enablePage('calendar',true);
    get('wizard-private-choice').closest('label').hidden=false;
  }
}
function wizardCalendarValid(key){
  const field=get('secret-'+key),value=field.value.trim();
  if(get('clear-'+key).checked)return false;
  if(!value)return !!model.configured[key];
  if(!/^(?:https|webcal):\/\//i.test(value)||/\s|[\\<>]/.test(value))return false;
  try{
    const link=new URL(value.replace(/^webcal:/i,'https:'));
    return link.protocol==='https:'&&!!link.hostname&&!link.username&&!link.password&&!link.hash;
  }catch(_){return false;}
}
function moveWizard(delta){cancelDiscovery();wizardStep=Math.max(0,Math.min(wizardPlan.length-1,wizardStep+delta));drawWizard();}
get('open-wizard').onclick=()=>wizard.hidden?openWizard():closeWizard();
get('guided-add-ha').onclick=()=>openWizard(true);
get('manual-map-ha').onclick=()=>{
  get('integration').value='ha';updateVisibility();drawHaConnection();
  get('ha-mapping-title').focus();
};
get('wizard-back').onclick=()=>moveWizard(-1);
get('wizard-skip').onclick=()=>{
  const step=wizardPlan[wizardStep];
  if(step?.startsWith('map:')){
    const page=mappingPage(step.slice(4));if(page!=='weather')enablePage(page,anyMappedForPage(page,guidedManualFields(page)));
    moveWizard(1);return;
  }
  if(step==='tempest'||step==='alerts'||step==='presentation'){moveWizard(1);return;}
  if(step==='calendar'||step==='work'){
    const key=step==='calendar'?'family_ical':'work_ical';
    enablePage(step,Boolean(initiallyEnabled[step]));
    get('secret-'+key).value=initialCalendarSettings[step].value;
    get('clear-'+key).checked=initialCalendarSettings[step].clear;
    moveWizard(1);return;
  }
  if(step==='ha'&&!wizardAddHA){
    guidedFeatureHA=false;get('integration').value='standalone';wizardIngressReady=false;wizardBuiltIn=false;
    for(const id of Object.keys(guidedPageFields))if(id!=='weather')enablePage(id,false);
    wizardPlan=computedWizardPlan();wizardStep=0;moveWizard(1);return;
  }
  if(step==='ha'&&wizardIngressFirst){
    get('integration').value='standalone';
    get('secret-ha_token').value='';
    wizardIngressReady=false;wizardBuiltIn=false;wizardPlan=computedWizardPlan();
    wizardStep=0;drawWizard();return;
  }
  if(step==='source'||step==='ha'){
    get('integration').value=model.settings.useHomeAssistant?'ha':'standalone';
    if(step==='ha'&&get('integration').value==='standalone')wizardStep=0;
    wizardPlan=computedWizardPlan();
  }else if(step==='weather'){
    enablePage('weather',initiallyEnabled.weather||get('tempSource').value==='tempest'||(guidedFeatureHA&&wizardSelectedPages.has('weather')&&!!get('outside').value.trim()));
    get('nwsEnabled').checked=initialNws;
  }else if(step==='calendar'){
    for(const [scene,key] of [['calendar','family_ical'],['work','work_ical']]){
      enablePage(scene,initiallyEnabled[scene]);
      get('secret-'+key).value=initialCalendarSettings[scene].value;
      get('clear-'+key).checked=initialCalendarSettings[scene].clear;
    }
    get('work-layout').value=initialCalendarSettings.workLayout;
    get('allowPrivate').checked=initialCalendarSettings.private;
  }
  if(step==='cameras'){
    enablePage('cameras',initiallyEnabled.cameras);
    for(const [id,value,checked] of initialCameraSettings.fields){get(id).value=value;get(id).checked=checked;}
    get('managed-camera-relay').value=initialCameraSettings.relay;get('managed-camera-relay').dispatchEvent(new Event('change'));
    get('camera-count').value=initialCameraSettings.count;get('cameras-per-page').value=initialCameraSettings.perPage;
    get('camera-count').dispatchEvent(new Event('change'));
    get('cameras').querySelectorAll('[data-rtsp]').forEach(field=>field.value='');
  }
  moveWizard(1);
};
get('wizard-next').onclick=async()=>{
  const step=wizardPlan[wizardStep];
  const fail=message=>{get('wizard-message').textContent=message;};
  if(step==='features'){
    get('integration').value=guidedFeatureHA?'ha':'standalone';
    if(!guidedFeatureHA){
      wizardBuiltIn=false;wizardIngressReady=false;
      for(const id of Object.keys(guidedPageFields))if(id!=='weather')enablePage(id,false);
    }
    if(guidedFeatureHA)for(const id of Object.keys(guidedPageFields))if(id!=='weather'&&!wizardSelectedPages.has(id))enablePage(id,false);
    if(guidedFeatureHA&&wizardSelectedPages.has('weather'))enablePage('weather',true);
    wizardPlan=computedWizardPlan();moveWizard(1);return;
  }
  if(step==='ha'){
    const defer=wizardIngressFirst?'Continue without connecting':'Skip';
    if(!get('ha_url').value.trim()||!get('ha_url').checkValidity())return fail('Enter your Home Assistant address, or choose '+defer+'.');
    let hasSignIn=false;
    try{hasSignIn=model.haSignIn==='connected'&&new URL(get('ha_url').value).origin===model.settings.ha_url;}catch(_){}
    if(get('ha-method-sign-in').checked&&!hasSignIn){
      get('ha-sign-in-start').click();
      return;
    }
    if(!get('ha-method-sign-in').checked&&!hasSignIn){
      const origin=canonicalHaOrigin(get('ha_url').value);
      if(!origin)return fail('Enter a Home Assistant HTTPS or private LAN HTTP address without a path.');
      const saved=model.configured.ha_token&&model.settings.ha_url===origin&&!get('clear-ha_token').checked;
      if(!saved&&(!mayEnterHaToken()||!get('secret-ha_token').value.trim())){
        return fail(mayEnterHaToken()?'Enter an access token for '+origin+', or choose '+defer+'.':
          (model.ingressTokenAvailable?'Reopen this add-on through HTTPS Home Assistant to add a new access token.':'Open a trusted HTTPS Admin link or Admin on the Radio Valley machine to add a new access token. You can also choose Skip.'));
      }
      get('ha_url').value=origin;
    }
    if(!await checkGuidedAccess())return;
  }
  if(step?.startsWith('map:')){
    const page=mappingPage(step.slice(4));
    if(page!=='weather')enablePage(page,anyMappedForPage(page,guidedManualFields(page)));
    else if(!wizardAddHA&&get('outside').value.trim()&&get('tempSource').value!=='tempest')get('tempSource').value='ha';
  }
  if(step==='alerts'&&get('showWarningVideo').checked&&!get('warningVideo').value.trim())return fail('Enter a public YouTube link or choose No.');
  if(step==='weather'){
    if(get('nwsEnabled').checked&&!confirmedPoint)return fail('Select an address or confirm your coordinates to turn on forecasts.');
    if(sceneRow('weather')?.enabled&&!get('nwsEnabled').checked&&!get('outside')?.value.trim()&&get('tempSource').value!=='tempest')return fail('Set a forecast location or choose Skip.');
  }
  if(step==='calendar'||step==='work'||(step==='review'&&!wizardAddHA)){
    for(const [scene,key,label] of [['calendar','family_ical','Family'],['work','work_ical','Work']]){
      if((step==='review'||step===scene)&&sceneRow(scene)?.enabled&&!wizardCalendarValid(key))
        return fail('Enter a valid HTTPS or webcal '+label+' iCalendar link, or turn that calendar off.');
    }
  }
  if((step==='cameras'||(step==='review'&&!wizardAddHA))&&sceneRow('cameras')?.enabled){
    const managed=get('managed-camera-relay');
    const usingManaged=!managed.disabled&&managed.value==='yes';
    try{requestedCameraRelay();}catch(error){return fail(error.message);}
    const fields=[...get('cameras').querySelectorAll('[data-camera]')].slice(0,Number(get('camera-count').value));
    if(!get('allowPrivate').checked)return fail('Allow private Wallboard viewing, or turn off the camera page.');
    if(!fields.some(section=>{const k=section.dataset.camera;return get(k+'-alias').value.trim()||(!get('clear-'+k).checked&&(get('secret-'+k).value.trim()||model.configured[k]))||(usingManaged&&(section.querySelector('[data-rtsp]').value.trim()||(!section.querySelector('[data-managed-clear]').checked&&(model.cameraRelay?.slots??[]).includes(Number(k.split('_')[1])))));}))return fail('Set at least one private RTSP address, go2rtc alias or HTTPS MP4 link, or turn off the camera page.');
    if(!usingManaged&&fields.some(section=>section.querySelector('[data-rtsp]').value.trim()))return fail('Copy the local go2rtc setup first, or clear pasted RTSP links. They are not saved here.');
  }
  if(step!=='review'){
    if(step==='house'){wizardPlan=computedWizardPlan();wizardStep=wizardPlan.indexOf('house');}
    moveWizard(1);return;
  }
  wizardBusy=true;get('wizard-next').disabled=true;get('wizard-back').disabled=true;get('open-wizard').disabled=true;
  restoreWizardFields();
  get('ha-save').hidden=false;
  try{
    const ok=wizardAddHA?await saveHomeAssistantOnly():await saveSettings({guided:true});
    if(!ok){fail(get('status').textContent||'One or more settings need your attention. Go back to check them.');return;}
    initialCalendarSettings={};
    wizardSaved=true;drawWizard();
    get('wizard-message').textContent='Settings saved.';
    if(!get('wizard-open-viewer').hidden)get('wizard-open-viewer').focus();
  }finally{wizardBusy=false;get('wizard-next').disabled=false;get('wizard-back').disabled=false;get('open-wizard').disabled=false;}
};
async function saveHomeAssistantOnly(){
  const settings=structuredClone(savedSettings),secrets={};
  const origin=canonicalHaOrigin(get('ha_url').value);
  if(!origin){get('status').textContent='Enter a valid Home Assistant HTTPS or private LAN HTTP address.';return false;}
  settings.useHomeAssistant=true;settings.ha_url=origin;
  if(mayEnterHaToken()&&!get('ha-token-panel').hidden){
    const token=get('secret-ha_token').value.trim();
    if(token)secrets.ha_token=token;
  }
  for(const id of wizardSelectedPages){
    const keys=guidedManualFields(id);
    if(!keys.length)continue;
    for(const key of keys){const value=get(key).value.trim();if(value)settings.mapping[key]=value;}
    if(id==='weather'){
      if(settings.mapping.outside)settings.weather.temperatureSource='ha';
      continue;
    }
    const row=settings.scenes.find(row=>row.id===id);
    if(row&&(id==='roborock'?settings.mapping.robot_vacuum&&settings.mapping.robot_map:id==='homewatch'?settings.mapping.alarm_state:keys.some(key=>(id!=='laundry'||!key.endsWith('_progress'))&&settings.mapping[key])))row.enabled=true;
  }
  try{
    await request('/api/settings',{revision:model.revision,settings,secrets});
    await load();
    return true;
  }catch(error){get('status').textContent=error.message;return false;}
}
async function displayLink(action){
  const status=get('display-link-status'),field=get('display-link'),row=get('display-link-row');
  if(action==='revoke'&&!window.confirm('Remove access for previously created private TV links?'))return;
  const buttons=['create-display-link','revoke-display-link'].map(get);
  buttons.forEach(x=>x.disabled=true);status.textContent='Working…';
  try{
    const r=await request('/api/display-link',{action});
    if(action==='create'){
      const url=new URL(r.url,location.href);
      if(!['http:','https:'].includes(url.protocol)||url.username||url.password||url.pathname!=='/display/')throw new Error('The server returned an invalid display link.');
      field.value=url.href;row.hidden=false;field.focus();field.select();
      status.textContent='Copy this private link to the TV. It does not provide Admin access.';
    }else{field.value='';row.hidden=true;status.textContent='Private TV links revoked.';}
  }catch(error){status.textContent=error.message;}
  finally{buttons.forEach(x=>x.disabled=false);}
}
get('create-display-link').onclick=()=>displayLink('create');
get('revoke-display-link').onclick=()=>displayLink('revoke');

for(const [id,action] of [['household-set','set'],['household-clear','clear']]){
  get(id).onclick=async ()=>{
    const input=get('household-password');
    try{
      await request('/api/household-password',{action,password:action==='set'?input.value:''});
      input.value='';
      await load();
    }catch(error){input.value='';get('household-status').textContent=error.message;}
  };
}
