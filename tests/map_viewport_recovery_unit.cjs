const assert = require("node:assert/strict");
const {geometry} = require("../web/helpmap/map-viewport-recovery.js");
const normal = {width:390,height:844,scale:1,offsetLeft:0,offsetTop:0};
assert.equal(geometry(normal,390), null);
assert.equal(geometry({...normal,height:300,offsetTop:400},390), null,"keyboard only");
assert.equal(geometry(null,390), null);
assert.equal(geometry({...normal,width:0},390),null);
const magnified={width:195,height:422,scale:2,offsetLeft:180,offsetTop:260};
const full=geometry(magnified,390,"full"),half=geometry(magnified,390,"half"),peek=geometry(magnified,390,"peek");
for(const g of [full,half,peek]){
  assert(g.buttonX>=magnified.offsetLeft && g.buttonY>=magnified.offsetTop);
  assert(g.buttonX+g.buttonWidth*g.buttonScale<=magnified.offsetLeft+magnified.width);
  assert(g.paneX>=magnified.offsetLeft && g.paneY>=magnified.offsetTop);
  assert(g.paneX+g.paneWidth<=magnified.offsetLeft+magnified.width);
  assert(g.paneY+g.paneHeight<=magnified.offsetTop+magnified.height);
  assert(g.paneY>=g.buttonY+88*g.buttonScale);
}
assert.equal(full.buttonScale,.5);
assert(full.paneHeight>half.paneHeight&&half.paneHeight>peek.paneHeight);
const drag=geometry(magnified,390,"half",180);
assert.equal(drag.paneHeight,180);
assert.equal(geometry(magnified,390,"full",9999).paneHeight,full.paneHeight);
assert(geometry(magnified,390,"full",null,130).paneHeight<full.paneHeight,"wrapped note reserve");
assert(geometry({...normal,width:230,offsetLeft:80},390),"offset horizontally clipped");
console.log("PASS viewport recovery geometry: page zoom/pan, keyboard without zoom, pane/controls within visual viewport, snap/drag, bounded panel, no zoom lockout.");
