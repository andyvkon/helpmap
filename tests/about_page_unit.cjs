'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.join(__dirname,'../web/helpmap');
const code=fs.readFileSync(path.join(root,'about.js'),'utf8');
const html=fs.readFileSync(path.join(root,'about.html'),'utf8');
const map=fs.readFileSync(path.join(root,'index.html'),'utf8');
const locales=fs.readFileSync(path.join(root,'i18n.js'),'utf8');
async function run(origin,ref,record,shouldBack){
 const ids=['coverageAdminLink','swaggerLink','aboutBack','aboutTotal','aboutCoverageStatus'].reduce((a,id)=>(a[id]={hidden:true,textContent:'',removeAttribute(){},addEventListener(name,fn){this.fn=fn;}},a),{});
 const calls=[];let back=0,event={};
 const context={location:{origin},history:{length:2,back(){back++;}},URL,
  document:{referrer:ref,getElementById:id=>ids[id],addEventListener(name,fn){event[name]=fn;}},
  window:{HelpMapI18n:{t:(key,p={})=>key+JSON.stringify(p),number:String}},
  fetch:(url,opts)=>{calls.push([url,opts]);return Promise.resolve({ok:true,json:()=>Promise.resolve(record)})}};
 vm.runInNewContext(code,context);
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(calls.length,1);assert.equal(calls[0][0],'/api/v2/statistics'+(origin==='https://staging.myhelpmap.com'?'?scope=staging':''));
 assert.equal(calls[0][1].credentials,origin==='https://staging.myhelpmap.com'?'same-origin':'omit');
 assert.equal(calls[0][1].cache,'no-store');assert.equal(calls[0][1].referrerPolicy,'no-referrer');
 let prevent=0;ids.aboutBack.fn({preventDefault(){prevent++}});assert.equal(back,shouldBack?1:0);assert.equal(prevent,back);
 const valid=record&&Number.isSafeInteger(record.mapped_resources)&&record.mapped_resources>=0;
 assert.equal(ids.aboutTotal.textContent,valid?String(record.mapped_resources):'—');
 assert.equal(ids.coverageAdminLink.hidden,origin!=='https://staging.myhelpmap.com');
 event['helpmap:languagechange']();assert.equal(calls.length,1);
}
(async()=>{
 const counts={mapped_resources:123,total_resources:234,states_and_dc_covered:50,published_resources:100,pending_resources:23,scope:'staging'};
 await run('https://staging.myhelpmap.com','https://staging.myhelpmap.com/web/helpmap/index.html',counts,true);
 await run('https://myhelpmap.com','https://unrelated.invalid/',counts,false);
 await run('https://myhelpmap.com','', {...counts,mapped_resources:-1},false);
 assert.ok(!/<script[^>]*>[^<]+<\/script>/i.test(html));assert.ok(!/leaflet|resource-page\.js|analytics\.js/i.test(html));
 assert.ok(!/localStorage|sessionStorage|POST|Authorization|credentials:"include"/.test(code));
 for(const id of ['analytics-privacy','analytics-consent-yes','analytics-consent-no','analytics-consent-status','visit-consent-yes','visit-consent-no','visit-consent-status']){assert.equal((html.match(new RegExp('id="'+id+'"','g'))||[]).length,1,id);assert.equal((map.match(new RegExp('id="'+id+'"','g'))||[]).length,0,id);}
 for(const id of ['themeToggle','coverageStates','coverageCategories'])assert.equal((map.match(new RegExp('id="'+id+'"','g'))||[]).length,1,id);
 assert.ok(map.includes('id="aboutHelpMap" href="./about.html"'));
 assert.ok(map.includes('id="coverageDisclosure" hidden'));
 for(const key of ['aboutHelpMap','aboutHelpMapAuthor','aboutHelpMapMission','aboutHelpMapAvailability','analyticsPrivacyCopy','mapSettings','aboutSettings'])assert.ok(locales.includes(key+': ['));
 console.log('PASS 3 route/aggregate scenarios, one GET only, same-origin Back, fixed consent IDs, four locale keys; no analytics/storage/Leaflet');
})().catch(e=>{console.error(e);process.exitCode=1;});
