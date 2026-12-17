'use strict';
// Only a configured opted-in warning can load a player. Audio consent is per alert visit.
const installedWarningPlayer=(()=>{
 const host=document.getElementById('installed-warning-video'),frameHost=document.getElementById('installed-warning-player'),
    button=document.getElementById('installed-warning-mute'),status=document.getElementById('installed-warning-status'),
    link=document.getElementById('installed-warning-link');
 let api,player,active='',change=0,ready=false,frame;
 function setMuted(muted){button.setAttribute('aria-pressed',String(!muted));button.textContent=muted?'Unmute video':'Mute video';}
 function stop(){
   change++;ready=false;active='';button.disabled=true;setMuted(true);
   if(player){try{player.mute();player.destroy();}catch{}}
   player=undefined;frame=undefined;frameHost.replaceChildren();host.hidden=true;link.removeAttribute('href');status.textContent='';
 }
 function getAPI(){
   if(window.YT?.Player)return Promise.resolve(window.YT);
   if(!api)api=new Promise((resolve,reject)=>{
     const script=document.createElement('script'),timer=setTimeout(()=>reject(Error('Player timed out')),12000);
     window.onYouTubeIframeAPIReady=()=>{clearTimeout(timer);resolve(window.YT);};
     script.onerror=()=>{clearTimeout(timer);reject(Error('Player unavailable'));};
     script.src='https://www.youtube.com/iframe_api';document.head.append(script);
   }).catch(error=>{api=undefined;throw error;});
   return api;
 }
 async function sync(video,key){
   if(!/^[A-Za-z0-9_-]{11}$/.test(video||'')||!key){if(active)stop();return;}
   const next=video+'|'+key;if(active===next)return;
   stop();active=next;const token=change;
   host.hidden=false;link.href='https://www.youtube.com/watch?v='+video;status.textContent='Loading video muted…';
   const url=new URL('https://www.youtube-nocookie.com/embed/'+video);
   url.search=new URLSearchParams({enablejsapi:'1',playsinline:'1',autoplay:'0',mute:'1',origin:location.origin});
   frame=document.createElement('iframe');frame.src=url.href;frame.title='Optional muted warning video';frame.allow='autoplay; encrypted-media; picture-in-picture; fullscreen';frame.referrerPolicy='strict-origin-when-cross-origin';frameHost.append(frame);
   try{
      const YT=await getAPI();if(token!==change||!frame)return;
      player=new YT.Player(frame,{events:{
       onReady:e=>{if(token!==change)return;e.target.mute();e.target.playVideo();ready=true;button.disabled=false;setMuted(true);status.textContent='Starts muted. Use the sound button or press Play in the video.';},
       onAutoplayBlocked:()=>{if(token===change)status.textContent='Press Play in the video if the browser blocks autoplay. Audio requires your choice.';},
       onError:()=>{if(token===change){ready=false;button.disabled=true;setMuted(true);status.textContent='Video unavailable. Official alert text remains visible.';}}
      }});
   }catch{if(token===change)status.textContent='Player controls unavailable. Use Play or native controls in the muted video, or open separately.';}
 }
 button.addEventListener('click',()=>{
   if(!ready||!player)return;
   try{if(player.isMuted()){player.unMute();player.playVideo();setMuted(false);status.textContent='Audio requested. Use Play if the browser blocks playback.';}
       else{player.mute();setMuted(true);status.textContent='Muted.';}}catch{status.textContent='Use the controls in the video.';}
 });
 return {sync,stop};
})();
