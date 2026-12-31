'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync('web/helpmap/privacy-preferences.js','utf8');
const keys=['helpmap-analytics-consent-v2','helpmap-analytics-consent-v3','helpmap-visit-metrics-v1-consent'];
const tick=()=>new Promise(r=>setImmediate(r));
async function check(origin,enabled){
 const calls=[],storage=new Map([[keys[0],'yes']]), winEvents={},docEvents={};
 const nodes={};
 for(const id of ['analytics-privacy','analytics-consent-yes','analytics-consent-no','analytics-consent-status','visit-consent-yes','visit-consent-no','visit-consent-status']){
   nodes[id]={open:false,disabled:true,textContent:'',events:{},removeAttribute(){},addEventListener(k,f){this.events[k]=f;}};
 }
 vm.runInNewContext(src,{document:{documentElement:{dataset:{hmPage:'about'}},getElementById:k=>nodes[k],addEventListener:(k,f)=>docEvents[k]=f},
   window:{HelpMapI18n:{t:k=>k},addEventListener:(k,f)=>winEvents[k]=f},location:{origin},
   localStorage:{getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)},
   fetch:async(url,opts)=>{calls.push([url,opts]);return {ok:enabled,json:async()=>({enabled})};}});
 assert.equal(calls.length,0);
 assert(nodes['analytics-consent-yes'].disabled);
 assert(!nodes['analytics-consent-no'].disabled);
 nodes['analytics-privacy'].open=true;nodes['analytics-privacy'].events.toggle();await tick();
 assert.equal(calls.length,origin==='https://staging.myhelpmap.com'?2:1);
 assert(calls.every(([url,o])=>url.endsWith('/config')&&o.credentials==='omit'&&o.referrerPolicy==='no-referrer'&&!o.method));
 assert.equal(storage.get(keys[1]),undefined);
 if(enabled){
  nodes['analytics-consent-yes'].events.click();assert.equal(storage.get(keys[0]),'no');assert.equal(storage.get(keys[1]),'yes');
  if(origin==='https://staging.myhelpmap.com'){nodes['visit-consent-yes'].events.click();assert.equal(storage.get(keys[2]),'yes');}
 }
 nodes['analytics-consent-no'].events.click();assert(keys.every(k=>storage.get(k)==='no'));
 storage.set(keys[2],'yes');winEvents.storage({key:keys[2]});assert(!nodes['visit-consent-no'].disabled);
 nodes['visit-consent-no'].events.click();assert.equal(storage.get(keys[2]),'no');
 assert(calls.every(([url])=>url.endsWith('/config')));
}
(async()=>{await check('https://staging.myhelpmap.com',true);await check('https://staging.myhelpmap.com',false);await check('https://myhelpmap.com',true);console.log('PASS privacy settings: lazy config, legacy no migration, scope, revoke on unavailable, separate consent, no POST');})().catch(e=>{console.error(e);process.exitCode=1});
