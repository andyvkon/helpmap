const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const source=fs.readFileSync(path.join(__dirname,"../web/helpmap/i18n.js"),"utf8");
function fixture(page,early=true){
 const docListeners={},winListeners={},writes=[],selectorEvents={},nodes={};
 const key="helpmap-basemap-v1",values=new Map([[key,"light"],["helpmap.language","uk"],["helpmap.favorites.jobcorps.v1","KEEP"]]);
 let queries=0;
 const doc={readyState:early?"loading":"complete",documentElement:{dataset:{hmPage:page},lang:"en"},
  getElementById:id=>nodes[id]||null,querySelectorAll:()=>{queries++;return [];},
  addEventListener(type,cb,options){if(type==="DOMContentLoaded")assert.equal(options.once,true);docListeners[type]=cb;},
  dispatchEvent(){}};
 const localStorage={getItem:key=>values.get(key)||null,setItem:(key,value)=>{values.set(key,value);writes.push([key,value]);}};
 const ctx={document:doc,window:{location:{search:""},localStorage,addEventListener:(k,v)=>(winListeners[k]||=[]).push(v),setTimeout:()=>{}},URLSearchParams,Intl,CustomEvent:class{constructor(n,d){this.name=n;this.detail=d}}};
 const addSelector=()=>{nodes.helpmapLanguage={value:"en",addEventListener:(k,v)=>selectorEvents[k]=v}};
 if(!early)addSelector();
 vm.runInNewContext(source,ctx);
 assert.equal(doc.documentElement.dataset.hmTheme,"light");
 assert.equal(doc.documentElement.lang,"uk");
 assert.equal(typeof ctx.window.HelpMapI18n.t,"function");
 assert.equal(ctx.window.HelpMapI18n.language,"uk");
 assert.equal(ctx.window.HelpMapI18n.t("mapBasemapLight"),"Світла");
 if(early){
  assert(docListeners.DOMContentLoaded);assert.equal(queries,0);
  addSelector();doc.readyState="interactive";
  docListeners.DOMContentLoaded();
  if(page==="map")assert.equal(queries,0,"No late map-wide overwrite");
  else assert(queries>0,"Public localization applied after parse");
 }
 assert.equal(nodes.helpmapLanguage.value,"uk");assert.equal(typeof selectorEvents.change,"function");
 nodes.helpmapLanguage.value="es";selectorEvents.change();assert.equal(doc.documentElement.lang,"es");
 assert.equal(writes.length,1);assert.deepEqual(writes[0],["helpmap.language","es"]);assert.equal(values.get(key),"light");assert.equal(values.get("helpmap.favorites.jobcorps.v1"),"KEEP");
 if(page!=="map"){
  values.set(key,"dark");winListeners.storage.forEach(fn=>fn({key,newValue:"dark"}));assert.equal(doc.documentElement.dataset.hmTheme,"dark");
  values.set(key,"light");winListeners.pageshow.forEach(fn=>fn({persisted:true}));assert.equal(doc.documentElement.dataset.hmTheme,"light");
 }
}
for(const p of ["map","resource","favorites","services","statistics","reviews","partnership","impact","roadmap"])fixture(p);
fixture("resource",false);
console.log("PASS: nine actual early i18n executions + legacy body mode; early theme, locale API, once DOM control bind, language and Favorites unchanged, cross-tab/BFCache public theme, no late map-wide text rewrite.");
