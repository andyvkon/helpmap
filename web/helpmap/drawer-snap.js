/* Original HelpMap bottom sheet: continuous drag, three stops, binary toggle. */
(function(root){
  "use strict";
  const positions=Object.freeze(["peek","half","full"]);
  function step(position,deltaX,deltaY) {
    const i=positions.indexOf(position);
    if(i<0||!Number.isFinite(deltaX)||!Number.isFinite(deltaY))return "half";
    if(Math.abs(deltaY)<40||Math.abs(deltaY)<=Math.abs(deltaX))return position;
    return positions[Math.max(0,Math.min(2,i+(deltaY<0?1:-1)))];
  }
  function cycle(position){return positions[(positions.indexOf(position)+1)%positions.length]}
  function bounds(viewport,bottom=22){
    const peek=Math.max(96,Math.min(viewport*.12,112));
    const half=Math.max(peek,Math.min(viewport*.70,viewport-bottom-16));
    const full=Math.max(half,Math.min(viewport*.94,viewport-bottom-16));
    return {peek,half,full};
  }
  function dragHeight(start,deltaY,b){return Math.max(b.peek,Math.min(b.full,start-deltaY))}
  function destination(position,start,deltaX,deltaY,b){
    if(Math.abs(deltaY)<40||Math.abs(deltaY)<=Math.abs(deltaX))return position;
    const current=dragHeight(start,deltaY,b);
    const nearest=positions.reduce((a,k)=>Math.abs(b[k]-current)<Math.abs(b[a]-current)?k:a,position);
    // A deliberate short swipe still progresses one stop. A longer drag may
    // traverse multiple stops in a single continuous gesture.
    return nearest===position?step(position,deltaX,deltaY):nearest;
  }
  function toggle(position){return position==="peek"?"full":"peek"}
  const api=Object.freeze({step,cycle,positions,bounds,dragHeight,destination,toggle});
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.HelpMapDrawerSnap=api;
})(typeof globalThis!=="undefined"?globalThis:this);
