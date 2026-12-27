const {spawn}=require('child_process'),fs=require('fs'),os=require('os'),path=require('path'),assert=require('assert');
const delay=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn,ms=12000){let v;for(let start=Date.now();Date.now()-start<ms;){try{v=await fn();if(v)return v}catch(_){}await delay(200)}throw Error('Timeout for condition')}
(async()=>{
 const py=spawn('python3',['-u',path.join(__dirname,'rc7-alert-browser-fixture.py')],{stdio:['pipe','pipe','inherit']});
 const port=await new Promise((res,rej)=>{py.stdout.once('data',d=>res(Number(d.toString().trim())));py.once('error',rej);py.once('exit',()=>rej(Error('fixture died')))});assert(port>0);
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'rvl13-cdp-'));
 const chrome=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',['--headless=new','--remote-debugging-port=0','--user-data-dir='+profile,'--disable-gpu','--no-first-run','--no-default-browser-check','--window-size=1920,1080','about:blank'],{stdio:'ignore'});
 try{
  const debug=await until(()=>{let file=path.join(profile,'DevToolsActivePort');return fs.existsSync(file)&&Number(fs.readFileSync(file,'utf8').split('\n')[0])});
  const tabs=await (await fetch('http://127.0.0.1:'+debug+'/json/list')).json();
  const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
  let next=0,waiting=new Map(),errors=[];
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&waiting.has(m.id)){let [r,j]=waiting.get(m.id);waiting.delete(m.id);m.error?j(m.error):r(m.result)}else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text+': '+(m.params.exceptionDetails.exception?.description||''));};
  const cmd=(method,params={})=>new Promise((r,j)=>{let id=++next;waiting.set(id,[r,j]);ws.send(JSON.stringify({id,method,params}))});
  const ev=async expression=>{const r=await cmd('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.text);return r.result.value};
  await cmd('Runtime.enable');await cmd('Page.enable');await cmd('Page.navigate',{url:'http://127.0.0.1:'+port+'/'});
  const overlay=()=>ev("(()=>{const h=document.getElementById('rvl-racing-overlay');return !!(h&&!h.hidden&&h.querySelector('iframe')?.contentDocument?.getElementById('speed')?.textContent==='90')})()");
  py.stdin.write('racing-off\n');await until(()=>ev("document.getElementById('rvl-racing-overlay').hidden"));
  await until(()=>ev("typeof select==='function'&&!!state&&state.scenes.some(x=>x.id==='weather')"));
  await ev("select('weather');held=true");
  await until(()=>ev("document.body.dataset.scene==='weather'&&document.body.hasAttribute('data-weather-motion')&&document.querySelector('.rvl-forecast-motion')!==null"));
  await until(()=>ev("document.querySelector('.weather-reading')?.textContent.includes('51°F')"));
  await until(()=>ev("document.querySelector('.rvl-forecast-card strong')?.textContent.includes('61°F')"));
  py.stdin.write('unit-c\n');
  try{await until(()=>ev("document.querySelector('.weather-reading')?.textContent.includes('10.6°C')&&document.querySelector('.rvl-forecast-card strong')?.textContent.includes('16°C')&&document.getElementById('weatherMasthead').textContent.includes('10.6°C')"));}catch(e){console.log(await ev("({unit:state?.temperatureUnit,hero:document.querySelector('.weather-reading')?.textContent,daily:document.querySelector('.rvl-forecast-card strong')?.textContent,mast:document.getElementById('weatherMasthead').textContent})"));throw e;}
  py.stdin.write('unit-f\n');
  await until(()=>ev("document.querySelector('.weather-reading')?.textContent.includes('51°F')"));
  py.stdin.write('watch\n');
  await until(()=>ev("document.body.hasAttribute('data-header-notice')&&document.body.hasAttribute('data-weather-motion')&&!document.getElementById('installed-header-alert').hidden&&document.getElementById('installed-alert-strip').hidden&&document.querySelector('.rvl-forecast-motion')!==null"));
  const capture=async kind=>{
    assert(await ev("document.body.dataset.scene==='weather'"));
    await ev(`(()=>{let w=document.getElementById('fixture-preview-watermark');if(!w){w=document.createElement('div');w.id='fixture-preview-watermark';w.style='position:fixed;z-index:2147483647;left:50%;bottom:7px;transform:translateX(-50%);padding:10px 18px;background:#07101d;color:#fff;border:2px solid #ffcf71;font:bold 18px system-ui;border-radius:6px';document.body.append(w);}w.textContent='SIMULATION ONLY · FICTIONAL DATA · NO ACTION REQUIRED';for(const n of document.querySelectorAll('body *')){if(n.childElementCount===0&&n.textContent.includes('Official NWS'))n.textContent=n.textContent.replace(/Official NWS/gi,'Simulated NWS');else if(n.childElementCount===0&&n.textContent.includes('OFFICIAL NWS'))n.textContent=n.textContent.replace(/OFFICIAL NWS/g,'SIMULATED NWS')}})()`);
    const shot=await cmd('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(process.env.RVL_BROWSER_OUTPUT,'alert-preview-'+kind+'.png'),Buffer.from(shot.data,'base64'));
    await ev("document.getElementById('fixture-preview-watermark').remove()");
  };
  await capture('watch');
  await ev("document.getElementById('installed-header-details').click()");
  assert(await ev("!document.getElementById('installed-alert-strip').hidden"));
  await ev("document.getElementById('installed-header-details').click()");
  assert(await ev("document.getElementById('installed-alert-strip').hidden"));
  py.stdin.write('advisory\n');
  await until(()=>ev("document.querySelector('.masthead').dataset.alertTier==='advisory'&&document.body.hasAttribute('data-weather-motion')&&document.getElementById('installed-alert-strip').hidden"));
  await capture('advisory');
  py.stdin.write('warning\n');
  await until(()=>ev("!document.getElementById('installed-alert-screen').hidden&&!document.body.hasAttribute('data-weather-motion')"));
  await capture('warning');
  py.stdin.write('normal\n');
  await until(()=>ev("document.getElementById('installed-alert-screen').hidden&&document.body.hasAttribute('data-weather-motion')"));
  py.stdin.write('unknown\n');
  await until(()=>ev("!document.getElementById('installed-alert-strip').hidden&&!document.body.hasAttribute('data-weather-motion')"));
  py.stdin.write('guest\n');await until(()=>ev("document.getElementById('rvl-racing-overlay').hidden"),12000);
  const status=await (await fetch('http://127.0.0.1:'+port+'/household/api/racing')).status;assert.equal(status,404);
  assert.equal(errors.length,0,errors.join(' | ')); console.log('PASS real browser: racing advisory/watch continuity, warning takeover/recovery, weather motion and on-demand details, stale-feed gate, guest denial');
  ws.close();
 }finally{py.stdin.write('quit\n');py.stdin.end();chrome.kill();await delay(500);fs.rmSync(profile,{recursive:true,force:true});}
})().catch(e=>{console.error(e);process.exitCode=1});
