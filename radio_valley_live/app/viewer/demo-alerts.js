/* Hosted, fictional alert showcase. Never reads a real alert or changes devices. */
(() => {
  if (document.body.dataset.mode !== 'demo') return;
  const by = id => document.getElementById(id);
  const select = by('scenario'), strip = by('demo-alert-strip'), screen = by('demo-alert-screen');
  if (!select || !strip || !screen) return;
  const events = {
    advisory: ['advisory', 'Dense Fog Advisory', 'Low visibility in the fictional Valley District. The show keeps running.'],
    heat: ['advisory', 'Heat Advisory', 'An example advisory for the fictional Valley District. The show keeps running.'],
    watch: ['watch', 'Severe Thunderstorm Watch', 'The fictional Valley District is in the sample watch area. The show keeps running.'],
    tornado_watch: ['watch', 'Tornado Watch', 'An example watch for the fictional Valley District. The show keeps running.'],
    flood_watch: ['watch', 'Flood Watch', 'An example watch for the fictional Valley District. The show keeps running.'],
    warning: ['warning', 'Severe Thunderstorm Warning', 'Sample warning for the fictional Valley District.', true],
    tornado: ['life', 'Tornado Warning', 'Sample life-safety warning for the fictional Valley District.', true],
    flash_flood: ['life', 'Flash Flood Warning', 'Sample life-safety warning for the fictional Valley District.', true],
    other_warning: ['warning', 'Winter Storm Warning', 'Example of the reusable warning screen for another warning type.', true],
    public_safety: ['civil', 'Public Safety Alert', 'This fictional civil alert shows where official instructions would appear. No video plays.'],
    nws_test: ['test', 'National Weather Service Test', 'This is only a demonstration of the NWS alert system. No video will play. No action is required.']
  };
  window.rvlDemoTier = key => {
    const tier = events[key]?.[0];
    return tier ? (tier === 'advisory' || tier === 'watch' ? tier : 'warning') : key;
  };
  const areas = [...document.querySelectorAll('body > header, body > main, body > footer, #demo-alert-strip')];
  const media = by('demo-feed'), mute = by('demo-mute'), status = by('demo-player-status'), audio = by('demo-audio'), audioNote=by('demo-audio-note');
  const feedURL = 'https://www.youtube-nocookie.com/embed/ejbYGCblQWY';
  let api, player, active = '', change = 0, ready = false, wantsSound = false;
  let currentFrame;
  function getAPI(){
    if (window.YT?.Player) return Promise.resolve(window.YT);
    if (!api) api = new Promise((resolve,reject) => {
      const script = document.createElement('script');
      const timer = setTimeout(() => reject(new Error('Player timed out')), 12000);
      window.onYouTubeIframeAPIReady = () => { clearTimeout(timer); resolve(window.YT); };
      script.onerror = () => { clearTimeout(timer); reject(new Error('Player unavailable')); };
      script.src = 'https://www.youtube.com/iframe_api';
      document.head.append(script);
    });
    return api;
  }
  function updateAudio(){
    audio.setAttribute('aria-pressed',String(wantsSound));
    audio.textContent=wantsSound?'Audio on · requested':'Audio off · muted';
    audioNote.textContent=wantsSound?'Warning feed only · resets when ended':'Optional · warning feed only';
    mute.textContent=wantsSound?'Mute weather feed':'Unmute weather feed';
    mute.setAttribute('aria-pressed',String(wantsSound));
  }
  function stopPlayer(preserveRequest=false){
    ready = false; if(!preserveRequest)wantsSound = false;
    mute.disabled = true; updateAudio();
    if (player) { try { player.destroy(); } catch {} }
    player = undefined; currentFrame = undefined;
    by('demo-player').replaceChildren();
  }
  const playable = id => active === id && !screen.hidden;
  async function startPlayer(id){
    const token = change;
    if (location.protocol === 'file:') {
      status.textContent = 'The live feed needs the online demo. The warning screen still works offline.';
      return;
    }
    status.textContent = 'Loading the live feed, muted…';
    let timer;
    try {
      const YT = await getAPI();
      if (token !== change || !playable(id)) return;
      const iframe = document.createElement('iframe');
      const url = new URL(feedURL);
      url.search = new URLSearchParams({enablejsapi:'1', playsinline:'1', autoplay:'0', mute:'1', origin:location.origin});
      iframe.src = url.href; iframe.title = 'Alabama Weather Network live channel';
      iframe.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      iframe.allowFullscreen = true; iframe.referrerPolicy = 'strict-origin-when-cross-origin';
      currentFrame = iframe; by('demo-player').append(iframe);
      timer = setTimeout(() => {
        if (token === change && !ready) status.textContent = 'If the player does not load, open the feed on YouTube.';
      }, 12000);
      player = new YT.Player(iframe, {events:{
        onReady: e => {
          clearTimeout(timer);
          if (token !== change || currentFrame !== iframe) return;
          e.target.mute();
          e.target.playVideo();
          ready = true; mute.disabled = false;
          if(wantsSound){ e.target.unMute(); e.target.playVideo(); }
          updateAudio();
          status.textContent = wantsSound?'Audio requested. If blocked, click Play or Unmute in the player.':'Muted by default. Use the sound switch to hear the feed.';
        },
        onAutoplayBlocked: () => {
          if (token === change) status.textContent = 'Autoplay was blocked. Press Play in the video.';
        },
        onError: () => {
          clearTimeout(timer);
          if (token === change) {
            ready = false; wantsSound=false; mute.disabled = true; updateAudio();
            status.textContent = 'The feed is unavailable in this player. Open it on YouTube instead.';
          }
        }
      }});
    } catch {
      clearTimeout(timer);
      if (token === change) status.textContent = 'The video player could not load. Open the feed on YouTube instead.';
    }
  }
  audio.addEventListener('click',()=>{
    wantsSound=!wantsSound;updateAudio();
  });
  mute.addEventListener('click', () => {
    if (!ready || !player) return;
    wantsSound = typeof player.isMuted === 'function' ? player.isMuted() : !wantsSound;
    if (wantsSound) { player.unMute(); player.playVideo(); }
    else player.mute();
    updateAudio();
    status.textContent = wantsSound ? 'Sound requested. If you do not hear it, press Play or Unmute in the player.' : 'Weather feed muted.';
  });
  function sync(){
    const id = select.value;
    if (active === id) return;
    const wasFull = !screen.hidden;
    const item = events[id];
    const preserveRequest=Boolean(item?.[3]&&screen.hidden&&wantsSound);
    active = id; ++change; stopPlayer(preserveRequest);
    const tier = item?.[0];
    const banner = tier === 'advisory' || tier === 'watch';
    const full = Boolean(item && !banner);
    strip.hidden = !banner; screen.hidden = !full;
    document.body.dataset.demoAlert = item ? tier : '';
    for (const area of areas) area.inert = full;
    if (banner) {
      strip.dataset.tier = tier;
      by('demo-strip-tier').textContent = 'TEST ONLY · ' + tier;
      by('demo-strip-title').textContent = item[1];
      by('demo-strip-text').textContent = item[2];
    }
    if (full) {
      screen.dataset.tier = tier;
      by('demo-screen-tier').textContent = {life:'Life safety',warning:'Weather warning',civil:'Civil / public safety',test:'System test'}[tier];
      by('demo-screen-title').textContent = item[1];
      by('demo-screen-copy').textContent = item[2];
      media.hidden = !item[3];
      if (item[3]) void startPlayer(id);
      by('demo-exit').focus({preventScroll:true});
    } else if (wasFull) select.focus({preventScroll:true});
  }
  function exit(){
    select.value = 'normal'; select.dispatchEvent(new Event('change', {bubbles:true}));
  }
  by('demo-exit').addEventListener('click',exit);
  document.addEventListener('keydown',e => { if (e.key === 'Escape' && !screen.hidden) exit(); });
  select.addEventListener('change', sync);
  if (document.readyState !== 'complete') document.addEventListener('DOMContentLoaded',sync,{once:true});
  else sync();
})();

new MutationObserver(()=>{const title=document.getElementById("demo-screen-title")?.textContent||"Weather warning";document.getElementById("reviewStarterWarningTitle").textContent=title;document.getElementById("reviewStarterWarningStrip").textContent=title.toUpperCase()+" · FICTIONAL EXAMPLE · NO ACTION REQUIRED";}).observe(document.getElementById("demo-screen-title"),{childList:true,subtree:true,characterData:true});
