'use strict';
// Only the scene transition may reset a visit. A suppression seals it until then.
function newValVisit(){return {pin:null,sealed:false};}
function visitCaption(visit,line,allowed){
  if(visit.sealed)return null;
  if(!allowed||!line){visit.sealed=true;return null;}
  if(!visit.pin)visit.pin={...line};
  return visit.pin;
}
if(typeof module!=='undefined')module.exports={newValVisit,visitCaption};
