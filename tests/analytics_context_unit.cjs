"use strict";
// Isolated fake DOM tests: verify fresh consent/no telemetry before opt-in,
// exact coarse buckets, batching and recognized browser automation suppression.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const src=fs.readFileSync("web/helpmap/aggregate-analytics.js","utf8");
const ticks=()=>new Promise(resolve=>setImmediate(resolve));
function setup({webdriver=false,referrer="https://www.google.com/search?q=sensitive-pii",width=390,prior="yes"}={}){
 const listeners=new Map(),winListeners=new Map(),requests=[],store=new Map(),nodes=new Map();
 if(prior!==null)store.set("helpmap-analytics-consent-v2",prior);
 for(const id of ["analytics-consent-yes","analytics-consent-no","analytics-consent-status"]){
   const events=new Map();
   nodes.set(id,{disabled:false,textContent:"",addEventListener:(k,f)=>events.set(k,f),fire:k=>events.get(k)?.()});
 }
 let timer=null;
 const window={addEventListener:(k,f)=>winListeners.set(k,f),HelpMapI18n:{t:k=>k}};
 const document={referrer,getElementById:id=>nodes.get(id),addEventListener:(k,f)=>listeners.set(k,f)};
 const context={window,document,location:{origin:"https://helpmap.example"},navigator:{webdriver},URL,AbortController,Element:class{},
  localStorage:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)},
  matchMedia:s=>({matches:width<=Number(s.match(/\d+/)[0])}),
  setInterval:f=>{timer=f;return 1},clearInterval:()=>{timer=null},
  fetch:async(url,opts={})=>{requests.push({url,body:opts.body||null,credentials:opts.credentials,referrerPolicy:opts.referrerPolicy});return {ok:true,json:async()=>({enabled:true})};}
 };
 vm.runInNewContext(src,context);
 return {nodes,store,requests,window,change:(value)=>{if(value===null)store.delete("helpmap-analytics-consent-v3");else store.set("helpmap-analytics-consent-v3",value);winListeners.get("storage")({key:value===null?null:"helpmap-analytics-consent-v3"});},flush:async()=>{if(timer)await timer();await ticks();},batches:()=>requests.filter(x=>x.url.endsWith("/batch")).map(x=>JSON.parse(x.body).counts)};
}
(async()=>{
 const a=setup();
 await ticks();
 assert.equal(a.store.get("helpmap-analytics-consent-v3"),undefined);

 a.window.HelpMapAnalytics.stateSelected("IL");
 await a.flush();assert.equal(a.batches().length,0,"no prior-v2 automatic consent");
 a.store.set("helpmap-analytics-consent-v2","no");a.change("yes");
 assert.equal(a.store.get("helpmap-analytics-consent-v2"),"no");
 assert.equal(a.store.get("helpmap-analytics-consent-v3"),"yes");
 a.window.HelpMapAnalytics.stateSelected("IL");
 a.window.HelpMapAnalytics.stateSelected("60074");
 await a.flush();
 const b=a.batches().flat();
 assert.deepEqual(b,[
  {event:"map_view",category:"all",count:1},
  {event:"viewport_view",category:"compact",count:1},
  {event:"arrival_view",category:"search",count:1},
  {event:"state_select",category:"IL",count:1}
 ]);
 assert.ok(!JSON.stringify(a.requests).includes("sensitive-pii"));
 assert.ok(!JSON.stringify(a.requests).includes("60074"));
 assert.ok(a.requests.every(x=>x.credentials==="omit"&&x.referrerPolicy==="no-referrer"));
 // Force >16 distinct pairs before the bounded flush; none can exceed API spec.
 for(const state of "AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IN KS KY LA MA MD ME MI MN MO MS MT".split(" "))a.window.HelpMapAnalytics.stateSelected(state);
 await ticks();await a.flush();await a.flush();
 assert.ok(a.batches().every(x=>x.length<=16&&x.reduce((n,e)=>n+e.count,0)<=50));
 a.change("no");
 const sent=a.batches().length;a.window.HelpMapAnalytics.stateSelected("TX");await a.flush();assert.equal(a.batches().length,sent);
 assert.equal(a.store.get("helpmap-analytics-consent-v3"),"no");
 a.change("yes");a.window.HelpMapAnalytics.stateSelected("CA");a.change(null);await a.flush();assert.equal(a.batches().length,sent,"storage clear stops queued events");
 const bot=setup({webdriver:true,prior:null});await ticks();bot.change("yes");bot.window.HelpMapAnalytics.stateSelected("IL");await bot.flush();assert.equal(bot.batches().length,0);
 for(const [ref,width,arrival,size] of [["",1600,"direct_unknown","large"],["https://helpmap.example/a",1000,"internal","medium"],["https://www.reddit.com/r/example",390,"social","compact"],["https://private.example/path?secret",1600,"external_other","large"]]){
  const x=setup({referrer:ref,width,prior:null});await ticks();x.change("yes");await x.flush();const events=x.batches().flat();
  assert.equal(events.find(e=>e.event==="arrival_view").category,arrival);
  assert.equal(events.find(e=>e.event==="viewport_view").category,size);
 }
 console.log("PASS context analytics: fresh v3 consent, v2 revoke, coarse only, no raw referrer/ZIP, batch bounds, stop, recognized automation exclusion, arrival and viewport buckets.");
})().catch(e=>{console.error(e);process.exitCode=1});
