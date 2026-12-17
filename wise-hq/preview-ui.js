'use strict';
(() => {
  const ids=['now','weather','power','climate','systems','family','water','safety','ups','laundry','alert','cameras','work','winston'];
  const order=['now','weather','climate','safety','cameras','family','work','power','water','ups','systems','laundry','winston'];
  const labels=['Home','Weather','Comfort & Context','House Watch','Household Cameras','Family Calendar','Work Dispatch','Power & Cost','Water & Gas','Backup Power','Storage & Uptime','Laundry','Robot Vacuum'];
  const notes=['I asked the calendar for space. It gave me next Tuesday.','The wind has declined to comment.','The thermostat has agreed to disagree.','Nothing to report from the sample watch desk.','The camera crew sent stills and took the day off.','Pencil in a break. The calendar used a pen.','The time clock insists that time walks.','The meter asked watts up.','The water report is making a splash.','Backup power is practicing standing still.','The servers are up. The coffee is next.','The socks are declining to comment.','The vacuum is making a clean getaway.'];
  const q=id=>document.getElementById(id);
  for(const el of document.querySelectorAll('a[href]'))el.removeAttribute('href');
  q('headend')?.removeAttribute('aria-label');
  for(const e of document.querySelectorAll('.footer button')){if(!['prevBtn','playBtn','nextBtn'].includes(e.id))e.hidden=true}
  const bar=document.createElement('div');bar.className='demo-wise-toolbar';
  const badge=document.createElement('strong');badge.textContent='WISE HQ · RECORDED READINGS + DEMO FILL-INS';
  const select=document.createElement('select');select.id='preview-scene';select.setAttribute('aria-label','Choose Wise HQ page');
  order.forEach((key,i)=>select.add(new Option(labels[i],key)));
  select.addEventListener('change',()=>window.RVL_TEST?.setScene(ids.indexOf(select.value)));
  bar.append(badge,select);
  const footer=document.querySelector('.footer');(footer||document.body).append(bar);
  const grid=q('cameraSceneGrid');
  if(grid){for(let i=1;i<=4;i++){const tile=document.createElement('article');tile.className='camera-scene-tile';const frame=document.createElement('div');frame.className='camera-scene-frame';const img=document.createElement('img');img.src='../still'+((i-1)%3+1)+'.svg';img.alt='Fictional camera still '+i;const name=document.createElement('div');name.className='camera-scene-label';name.textContent='Sample camera '+i;frame.append(img);tile.append(frame,name);grid.append(tile)}}
  const classFor={alert:'nws-alert-scene'};
  const tvViewport=window.matchMedia('(min-width:1101px) and (min-height:651px)');
  function sizeWise(){document.body.classList.toggle('tv-mode',tvViewport.matches);}
  tvViewport.addEventListener('change',sizeWise);sizeWise();
  let captionScene=null;
  const visits=new Map();
  function paint(){
    const active=ids.find(x=>document.querySelector('.scene.'+(classFor[x]||x)+'.active'));
    const i=order.indexOf(active);

    if(i<0)return;
    if(select.value!==active)select.value=active;
    const rail=q('valCaptionRail');const caption=q('valCaptionText');
    if(captionScene!==active){captionScene=active;visits.set(active,(visits.get(active)||0)+1)}
    if(rail&&caption){
      const blocked=['advisory','watch','warning'].includes(document.documentElement.dataset.demoAlert)||document.hidden;
      const text=visits.get(active)%2===1?notes[i]:notes[(i+5)%notes.length];
      if(!blocked&&caption.textContent!==text)caption.textContent=text;
      if(rail.hidden!==blocked)rail.hidden=blocked;
    }
    if(active==='weather'){q('forecastSource').textContent='Recorded forecast snapshot · not current';q('tempestHistoryScale').textContent='Snapshot history'}
    document.body.dataset.previewScene=active;
  }
  document.addEventListener("rvl-scene-change",paint);setInterval(paint,350);paint();
})();
