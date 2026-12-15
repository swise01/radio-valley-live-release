'use strict';
const get=id=>document.getElementById(id);
const flagLabels={
  sampleReadings:'Show clearly labeled sample readings when no source is available',
  weatherVideo:'Show muted Weather video',
  rehearsals:'Allow shared screen rehearsals',
  allowPrivate:'Show private scenes on trusted household viewers',
};
const valScenes={now:'Now',power:'Power & Energy',comfort:'Comfort',weather:'Weather',backup:'Backup Power (sample only)'};
let model, confirmedPoint=null, haMethod=null, firstPointAutoEnable=true;
const signInResult=new URL(location.href).searchParams.get('ha_sign_in');
if(signInResult)history.replaceState(null,'',location.pathname);
if(signInResult)haMethod='sign-in';
const adminBase=document.body.dataset.adminBase||'/';
const requirements={
  now:'Sample or selected outside and household readings.',
  weather:'Sample forecast, or confirm a private NWS point below.',
  comfort:'Optional Home Assistant indoor sensor.',
  power:'Optional Home Assistant demand and energy sensors.',
  backup:'Optional Home Assistant runtime and charge sensors.',
  calendar:'Fictional sample week, or a private Family iCal feed.',
  work:'Private Work iCal feed. Optional.',
  cameras:'Private go2rtc alias or HTTPS MP4 source. Home Assistant is optional.',
};
const metricsByScene={outside:['now','weather'],indoor:['now','comfort'],demand:['now','power'],energy:['power'],runtime:['backup'],charge:['backup']};
function updateVisibility(){
  const enabled=new Set(model.settings.scenes.filter(row=>row.enabled).map(row=>row.id));
  get('ha').hidden=!['connected','origin-changed'].includes(model.haSignIn)&&get('integration').value!=='ha';
  for(const [id,pages] of Object.entries(metricsByScene))get(id).closest('label').hidden=!pages.some(page=>enabled.has(page));
  for(const [id,scene] of [['family-settings','calendar'],['work-secret','work'],['cameras','cameras']])get(id).hidden=!enabled.has(scene);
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
  pointMarker();
  get('point-status').textContent=confirmedPoint?
    'Point confirmed. Save settings to apply it.':'Enter a valid latitude and longitude first.';
}
function drawWeather(weather){
  for(const key of ['latitude','longitude'])get(key).value=weather[key]??'';
  get('nwsEnabled').checked=weather.enabled;
  firstPointAutoEnable=weather.firstPointAutoEnable;
  get('nwsContact').value=weather.identification;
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
    const headline=input(row.id+'-headline','text',copy.headline);
    headline.maxLength=75;headline.oninput=()=>copy.headline=headline.value;
    const note=node('small',requirements[row.id]);note.className='page-note';
    item.append(node('strong',title),label('Enabled',enabled),label('Seconds',seconds),up,down,
      label('Display name',pageName),label('Headline',headline),note);
    return item;
  }));
}
function secret(key,title){
  const field=input('secret-'+key,'password');
  field.placeholder=model.configured[key]?'Configured':'Not configured';
  field.autocomplete='new-password';field.maxLength=2048;
  return [label(title,field),label('Clear saved '+title.toLowerCase(),checked('clear-'+key,false))];
}
function drawHaConnection(){
  const previewAvailable=!!model.haSignIn;
  const signedIn=previewAvailable&&model.haSignIn!=='disconnected';
  const usePreview=previewAvailable&&(haMethod?haMethod==='sign-in':signedIn);
  get('ha-methods').hidden=!previewAvailable;
  get('ha-method-token').checked=!usePreview;
  get('ha-method-sign-in').checked=usePreview;
  get('ha-token-panel').hidden=usePreview;
  get('ha-sign-in').hidden=!usePreview||signedIn;
  get('ha-sign-in-account').hidden=!signedIn;
  get('ha-sign-in-state').textContent={
    connected:'Signed in to Home Assistant.',
    'origin-changed':'Home Assistant origin changed. Disconnect the earlier sign-in before connecting again.',
  }[model.haSignIn]||'';
}
function draw(){
  const {settings}=model;
  get('device-preview').hidden=!model.devicePreview;
  for(const key of ['brand','welcomeText','theme','artwork','ha_url'])get(key).value=settings[key];
  get('video').value=settings.video?'https://www.youtube.com/watch?v='+settings.video:'';
  get('warningVideo').value=settings.warningVideo?'https://www.youtube.com/watch?v='+settings.warningVideo:'';
  get('weather-address-find').disabled=false;
  get('flags').replaceChildren(...Object.entries(flagLabels).map(([key,title])=>label(title,checked(key,settings.flags[key]))));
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
  get('cameras').replaceChildren(...Object.entries(settings.cameraLabels).map(([key,title],i)=>{
    const section=node('div');
    const alias=input(key+'-alias','text',settings.cameraAliases[key]);
    alias.pattern='[a-z][a-z0-9_-]{0,39}';alias.maxLength=40;
    section.append(label('Camera '+(i+1)+' label',input(key,'text',title)),label('go2rtc alias',alias),
      ...secret(key,'Camera '+(i+1)+' HTTPS MP4 link'));
    return section;
  }));
  get('integration').value=settings.useHomeAssistant?'ha':'standalone';
  get('display-time-format').value=settings.timeFormat;
  get('open-viewer').href=model.viewer;
  get('open-viewer-top').href=model.viewer;
  get('open-viewer-top').hidden=!model.viewer;
  drawWeather(settings.weather);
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
        pointMarker();confirmPoint();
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
async function load(){
  model=await request('/api/settings');
  draw();
  try{
    const artwork=await request('/api/artwork');
    get('artwork-files').replaceChildren(...artwork.files.map(name=>new Option(name)));
  }catch(_){get('artwork-files').replaceChildren();}
}
async function saveSettings(){
  if(!model||!get('settings').reportValidity())return false;
  get('save').disabled=true;
  get('ha-save').disabled=true;
  get('status').textContent='Saving settings…';
  const settings=structuredClone(model.settings),secrets={};
  for(const key of ['brand','welcomeText','theme','artwork','video','warningVideo','ha_url'])settings[key]=get(key).value;
  for(const key of Object.keys(flagLabels))settings.flags[key]=get(key).checked;
  settings.val.enabled=get('val-enabled').checked;
  for(const key of Object.keys(valScenes))settings.val.scenes[key]=get('val-'+key).checked;
  for(const key of Object.keys(settings.mapping))settings.mapping[key]=get(key).value;
  for(const key of Object.keys(settings.cameraLabels)){
    settings.cameraLabels[key]=get(key).value;settings.cameraAliases[key]=get(key+'-alias').value;
  }
  for(const key of Object.keys(model.configured)){
    if(key==='ha_token'&&get('ha-token-panel').hidden)continue;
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
  settings.weather={
    enabled:get('nwsEnabled').checked, firstPointAutoEnable:firstPointAutoEnable&&!confirmedPoint, latitude:confirmedPoint?.latitude??null, longitude:confirmedPoint?.longitude??null,
    identification:get('nwsContact').value, temperatureSource:get('tempSource').value,
    fallback:get('tempFallback').checked,
  };
  try{
    await request('/api/settings',{revision:model.revision,settings,secrets});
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
function drawCards(){
  if(!model)return;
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
    format.onchange=()=>row.mode=format.value;width.onchange=()=>row.width=width.value;
    const enabled=checked(row.id+'-enabled',row.enabled),guest=checked(row.id+'-guest',row.guest);
    enabled.onchange=()=>{row.enabled=enabled.checked;title.required=row.enabled;};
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
      label('Show on Guest / LAN TV',guest));
    const actions=node('div');actions.className='actions';
    const live=button('Live preview',()=>test(false));
    live.disabled=(!model.configured.ha_token&&model.haSignIn!=='connected')||!model.settings.useHomeAssistant;
    actions.append(up,down,remove,search,button('Sample preview',()=>test(true)),live);
    entry.append(actions,status);
    return entry;
  }));
}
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

for(const id of ['ha-method-token','ha-method-sign-in']){
  get(id).onchange=()=>{
    haMethod=get(id).value;
    drawHaConnection();
  };
}
get('ha-sign-in-start').onclick=async ()=>{
  const button=get('ha-sign-in-start');
  const status=get('ha-sign-in-state');
  let origin;
  try{
    origin=new URL(get('ha_url').value);
    if(origin.protocol!=='https:'||origin.username||origin.password||origin.pathname!=='/'||origin.search||origin.hash)throw new Error();
  }catch(_){
    status.textContent='Enter your Home Assistant HTTPS address without a path, query, or password.';
    return;
  }
  if(!window.confirm('Save settings and open Home Assistant sign-in at '+origin.origin+'?'))return;
  button.disabled=true;
  try{
    if(!await saveSettings()){
      status.textContent=get('status').textContent||'Check your settings before continuing.';
      return;
    }
    const result=await request('/api/home-assistant/sign-in',{origin:model.settings.ha_url});
    const target=new URL(result.authorize);
    if(target.origin!==origin.origin||target.pathname!=='/auth/authorize')throw new Error('Unexpected sign-in destination.');
    location.assign(target);
  }catch(error){
    status.textContent=error.message;
  }finally{
    button.disabled=false;
  }
};
get('ha-sign-in-end').onclick=async ()=>{
  try{
    const result=await request('/api/home-assistant/disconnect',{});
    await load();
    get('ha-sign-in-state').textContent=result.revoked?'Signed out of Home Assistant.':'Disconnected here. Remove the authorization from your Home Assistant profile to finish revocation.';
  }catch(error){get('ha-sign-in-state').textContent=error.message;}
};
load().then(()=>{
  if(signInResult==='failed'){
    get('ha-sign-in-state').textContent='Home Assistant sign-in wasn’t completed. Try again or choose Enter a Home Assistant token.';
  }
}).catch(error=>get('status').textContent=error.message);

// Fictional, explicitly enabled wizard. It can never write the existing settings form.
let deviceChoices=[], deviceOverrides={}, devicePlan=null, deviceNew=false, deviceDock=null;
const deviceStatus=()=>get('device-status');
function previewPayload(action){
  const selection=deviceChoices[Number(get('device-choice').value)];
  return {action,profile:get('device-type').value,scenario:get('device-scenario').value,
          selection,dock:deviceDock,overrides:deviceOverrides,new:deviceNew};
}
function clearDevicePlan(){
  deviceChoices=[];deviceOverrides={};devicePlan=null;deviceNew=false;deviceDock=null;
  get('device-selection').hidden=true;get('device-plan').hidden=true;get('device-new').hidden=true;
  get('device-fields').replaceChildren();
}
async function discoverDevices(){
  clearDevicePlan();deviceStatus().textContent='Reading fictional registries…';
  try{
    const result=await request('/api/device-preview',previewPayload('discover'));
    deviceChoices=result.devices;
    if(!deviceChoices.length){deviceStatus().textContent='No eligible device found.';return;}
    const select=get('device-choice');
    select.replaceChildren(...deviceChoices.map((d,i)=>new Option(d.label,String(i))));
    const matched=deviceChoices.findIndex(d=>result.saved&&['device','platform','config'].every(k=>d[k]===result.saved[k]));
    if(matched>=0&&result.savedAccountMatches)select.value=String(matched);
    else if(result.savedPresent){get('device-new').hidden=false;}
    get('device-selection').hidden=false;
    get('device-source-note').textContent=get('device-type').value==='tempest'?
      'Local and Cloud sources are separate. Choose one source for one station; they are not merged by their name. NWS forecast and alerts remain unchanged.':
      'Pick a robot. A dock is matched automatically only by a unique registry relationship.';
    deviceStatus().textContent=result.devices.length+' eligible fictional device'+(result.devices.length===1?'':'s')+'.';
    if(result.devices.length===1&&!result.savedPresent)await reviewDevice();
  }catch(error){clearDevicePlan();deviceStatus().textContent=error.message;}
}
async function reviewDevice(action='plan'){
  get('device-plan').hidden=true;
  get('device-fields').replaceChildren();
  deviceStatus().textContent='Reviewing fictional readings…';
  try{
    devicePlan=await request('/api/device-preview',previewPayload(action));
    renderDevicePlan(devicePlan);
    deviceStatus().textContent=action==='save'?'Fictional plan saved separately. Your real settings and wallboard are unchanged.':'Review the proposals, then save the fictional plan if you choose.';
    if(action==='save'){deviceNew=false;deviceOverrides={};}
  }catch(error){
    devicePlan=null;get('device-plan').hidden=true;
    get('device-new').hidden=false;
    deviceStatus().textContent=error.message;
  }
}
function renderDevicePlan(plan){
  get('device-plan-title').textContent=plan.profile==='roborock'?'Robot Care · Review':'Tempest · Review';
  get('device-dock-panel').hidden=plan.profile!=='roborock';
  const dock=get('device-dock');
  dock.replaceChildren(new Option('Automatic (exact registry link only)',''),new Option('No dock','none'),
    ...plan.docks.map(d=>new Option(d.label+(d.linked?' · exact link':''),d.id)));
  dock.value=plan.dock_choice||'';
  get('device-dock-status').textContent=plan.dockStatus+(plan.dock?' · '+plan.docks.find(d=>d.id===plan.dock).label:'');
  get('device-fields').replaceChildren(...plan.fields.map(f=>{
    const card=node('article');card.className='device-field';
    const title=node('strong',f.label),status=node('span',f.status);status.className='device-field-status';
    const reading=node('p',f.manualKept?'Existing manual mapping kept.':
      f.mapDeferred?'Image delivery is not part of this preview.':
      f.reading?String(f.reading.value)+(f.reading.unit?' '+f.reading.unit:''):'No verified current value.');
    const picker=node('select');picker.setAttribute('aria-label',f.label+' mapping');
    picker.replaceChildren(new Option('Choose automatically / keep saved',''),new Option('Skip this field','skip'),
      ...f.options.map(o=>new Option(o.entity,o.key)));
    picker.value=f.selected;
    picker.disabled=f.manualKept;
    picker.onchange=()=>{if(picker.value)deviceOverrides[f.key]=picker.value;else delete deviceOverrides[f.key];};
    card.append(title,status,reading,picker);
    return card;
  }));
  get('device-plan').hidden=false;
}
get('device-discover').onclick=discoverDevices;
get('device-review').onclick=()=>reviewDevice();
get('device-save').onclick=()=>reviewDevice('save');
get('device-new').onclick=()=>{deviceNew=true;deviceOverrides={};deviceDock=null;reviewDevice();};
get('device-choice').onchange=()=>{deviceOverrides={};deviceDock=null;deviceNew=false;get('device-plan').hidden=true;get('device-new').hidden=false;};
get('device-dock').onchange=e=>{deviceDock=e.target.value||null;deviceOverrides={};reviewDevice();};
for(const id of ['device-type','device-scenario'])get(id).onchange=()=>{clearDevicePlan();deviceStatus().textContent='Select Add device / discover to load the fictional registry.';};
