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

// Additional keyboard-opening animation regression; real module, mocked viewport geometry.
{
"use strict";
// Tested module's real install/update path with deterministic mock geometry.
// Not a claim of real Safari keyboard testing.
const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs");
const script=fs.readFileSync(require("node:path").join(__dirname,"../web/helpmap/map-keyboard-dock.js"),"utf8");
let frames=[],nextId=1,scroll=0,record=[],styles=new Map(),classes=new Set(),vListeners={},docListeners={},rootListeners={};
const style={setProperty:(k,v)=>styles.set(k,v),removeProperty:k=>styles.delete(k)};
const classList={add:k=>classes.add(k),remove:k=>classes.delete(k),contains:k=>classes.has(k),toggle:(k,on)=>on?classes.add(k):classes.delete(k)};
const input={disabled:false,readOnly:false,isContentEditable:false,matches:()=>true,
 getBoundingClientRect:()=>({top:420-scroll,bottom:464-scroll})};
const visualViewport={height:844,offsetTop:0,offsetLeft:0,scale:1,addEventListener:(n,f)=>vListeners[n]=f};
const document={activeElement:null,addEventListener:(n,f)=>docListeners[n]=f};
const drawer={dataset:{drawerPosition:"full"},classList,style,contains:e=>e===input};
const content={contains:e=>e===input,getBoundingClientRect:()=>({top:100,bottom:100+Math.max(0,parseFloat(styles.get("--hm-keyboard-height")||"844")-180)}),
 get scrollTop(){return scroll;},set scrollTop(v){scroll=Math.max(0,v);record.push(scroll);}};
const w={document,visualViewport,innerHeight:844,innerWidth:390,performance:{now:()=>0},requestAnimationFrame:f=>(frames.push(f),nextId++),
 addEventListener:(n,f)=>rootListeners[n]=f,setTimeout:()=>0,clearTimeout:()=>{},MutationObserver:class{observe(){}}};
const context={window:w,module:{exports:{}},globalThis:w};
vm.runInNewContext(script,context);
context.module.exports.install({drawer,content,compact:()=>true});
function flush(){while(frames.length){frames.shift()();}}
document.activeElement=input;docListeners.focusin();flush();
// iOS keyboard opening animation can shrink visualViewport in several steps.
visualViewport.height=620;vListeners.resize();flush();
const first={height:visualViewport.height,inputBottom:input.getBoundingClientRect().bottom,contentBottom:content.getBoundingClientRect().bottom,scroll};
assert(classes.has("hm-keyboard-docked"));
assert(first.inputBottom<=first.contentBottom-8,"first dock should reveal input");
visualViewport.height=352;vListeners.resize();flush();
const second={height:visualViewport.height,inputBottom:input.getBoundingClientRect().bottom,contentBottom:content.getBoundingClientRect().bottom,scroll};
console.log(JSON.stringify({first,second,scrollWrites:record}));
assert(second.inputBottom<=second.contentBottom-8,"same focused input must remain visible after second keyboard resize");
// No redundant scroll on a duplicate geometry event; scroll remains under user's control.
const n=record.length;vListeners.scroll();flush();assert.equal(record.length,n);
// Scale >1 is pinch/visual recovery, never keep keyboard-specific dock.
visualViewport.scale=1.3;vListeners.resize();flush();assert(!classes.has("hm-keyboard-docked"));
console.log("PASS staged keyboard shrink, duplicate-geometry no-scroll, pinch undock");

}
