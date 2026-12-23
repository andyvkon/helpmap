"use strict";
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const src=fs.readFileSync("web/helpmap/public-roadmap.js","utf8");
function node(dataset){return {dataset,hidden:false,attrs:{},events:{},textContent:"",setAttribute(k,v){this.attrs[k]=v;},addEventListener(k,f){this.events[k]=f;}}}
const phases=["all","completed","progress","planned"],buttons=phases.map(phaseFilter=>node({phaseFilter})),items=["completed","progress","completed","planned","progress"].map(phase=>node({phase})),live=node({});
const events={};
vm.runInNewContext(src,{window:{HelpMapI18n:{number:n=>String(n),t:(k,p)=>p.count+"/"+p.total}},document:{querySelectorAll:s=>s==="[data-phase-filter]"?buttons:items,getElementById:()=>live,addEventListener:(k,f)=>events[k]=f}});
assert.equal(live.textContent,"5/5");assert.equal(buttons[0].attrs["aria-pressed"],"true");
for(const [i,n] of [[1,2],[2,2],[3,1],[0,5]]){buttons[i].events.click();assert.equal(items.filter(x=>!x.hidden).length,n);assert.equal(live.textContent,n+"/5");assert.equal(buttons.filter(x=>x.attrs["aria-pressed"]==="true").length,1);assert.deepEqual(items.filter(x=>!x.hidden).map(x=>x.dataset.side),Array.from({length:n},(_,j)=>j%2?"right":"left"));}
events["helpmap:languagechange"]();assert.equal(live.textContent,"5/5");console.log("PASS accessible roadmap filters, visible alternate timeline sides, status counts, language-change refresh.");
