'use strict';
// A short wait for data is not a suppression. Once sealed, only a new visit resets it.
function newValVisit(){return {pin:null,sealed:false};}
function visitCaption(visit,line,allowed,elapsedMs,remainingMs){
  if(visit.sealed)return null;
  if(!allowed||(visit.pin&&!line)){visit.sealed=true;return null;}
  // New reviewed rows require fresh evidence every poll. A fallback must not keep an expired proof pinned.
  if(visit.pin?.id?.startsWith('val54.')&&line?.id!==visit.pin.id){visit.sealed=true;return null;}
  if(visit.pin)return visit.pin;
  if(elapsedMs<0||elapsedMs>8000||remainingMs<4500){visit.sealed=true;return null;}
  if(!line)return null;
  const readMs=Math.max(4500,Math.min(8000,line.text.length*70));
  if(remainingMs<readMs){visit.sealed=true;return null;}
  visit.pin={...line};
  return visit.pin;
}
if(typeof module!=='undefined')module.exports={newValVisit,visitCaption};
