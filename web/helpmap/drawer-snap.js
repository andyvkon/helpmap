/* Three predictable compact-drawer positions; no handling of content scroll. */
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
  const api=Object.freeze({step,cycle,positions});
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.HelpMapDrawerSnap=api;
})(typeof globalThis!=="undefined"?globalThis:this);
