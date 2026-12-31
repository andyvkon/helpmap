"use strict";const assert=require("node:assert/strict"),a=require("../web/helpmap/resource-link.js");
const r={id:17,status:"published",category:"jobs",address:"Synthetic address"};
assert.equal(a.eligible(r),true);assert.equal(a.path(17),"./resource.html?id=17");assert.equal(a.readId("?id=17&zip=60074"),17);
for(const x of ["?id=2&id=3","?id=0","?id=-1","?id=1.2","?id=9007199254740992","?id=01","?id=1e2",""])assert.equal(a.readId(x),null);
for(const x of [{...r,status:"draft"},{...r,category:"domestic-violence"},{...r,category:"emergency-shelter"},{...r,category:"mental-health"},{...r,category:"refugee"},{...r,category:"childcare"},{...r,address:""},{...r,protected_address:true}])assert.equal(a.eligible(x),false);
for(const x of ["javascript:alert(1)","javascript:443","data:text/html,test","//evil.invalid","https://user:pwd@evil.invalid","https://evil.invalid/\nfoo"])assert.equal(a.safeUrl(x),null);
assert.equal(a.safeUrl("example.org"),"https://example.org/");assert.equal(a.safeUrl("https://example.org/info"),"https://example.org/info");
console.log("PASS public link eligibility and protected categories, safe ID/URL parsing, resource ID-only path.");

(async()=>{
  const stage="https://staging.myhelpmap.com",publicOrigin="https://myhelpmap.com";
  assert.equal(a.publicUrl(r,stage),stage+"/web/helpmap/resource.html?id=17");
  assert.equal(a.publicUrl(r,publicOrigin),publicOrigin+"/web/helpmap/resource.html?id=17");
  for(const badOrigin of ["javascript:alert(1)",stage+"/?zip=60074","https://user:secret@myhelpmap.com","null"])
    assert.equal(a.publicUrl(r,badOrigin),null);
  let shares=[],copies=[];
  const nav={share:async payload=>{shares.push(payload);},clipboard:{writeText:async value=>copies.push(value)}};
  assert.deepEqual(await a.shareOrCopy(r,stage,nav),{status:"shared",url:stage+"/web/helpmap/resource.html?id=17"});
  assert.deepEqual(shares,[{url:stage+"/web/helpmap/resource.html?id=17"}]);assert.equal(copies.length,0);
  nav.share=async()=>{const e=new Error("cancelled");e.name="AbortError";throw e;};
  assert.equal((await a.shareOrCopy(r,stage,nav)).status,"cancelled");assert.equal(copies.length,0);
  delete nav.share;
  assert.equal((await a.shareOrCopy(r,stage,nav)).status,"copied");
  nav.share=async()=>{throw Error("not supported");};
  assert.equal((await a.shareOrCopy(r,publicOrigin,nav)).status,"copied");
  assert.deepEqual(copies,[stage+"/web/helpmap/resource.html?id=17",publicOrigin+"/web/helpmap/resource.html?id=17"]);
  nav.clipboard.writeText=async()=>{throw Error("denied");};
  assert.equal((await a.shareOrCopy(r,stage,nav)).status,"manual");
  for(const bad of [{...r,status:"draft"},{...r,protected_address:true},{...r,category:"emergency-shelter"},{...r,category:"domestic-violence"},{...r,address:""},{...r,id:"17"}]){
    const denied=await a.shareOrCopy(bad,stage,nav);assert.deepEqual(denied,{status:"unavailable",url:null});
  }
  console.log("PASS explicit Share URL-only payload, same-origin staging scope, cancellation no-copy, unavailable share and denied clipboard fallbacks, unsafe resource denial.");
})().catch(error=>{console.error(error);process.exitCode=1;});

const navR={...r,address:'10 Fixture Rd',city:'Palatine',state:'IL',zip:'60074',title:'Synthetic resource title not shared',origin:'private',lat:42,lng:-88};
for (const title of ['Home-based service', 'Private residence', 'Residential program', 'Domestic-violence program']) {
  assert.equal(a.navigation({...navR, title}), null, title);
}
const n=a.navigation(navR);assert.equal(n.address,'10 Fixture Rd, Palatine, IL 60074');
for(const link of [n.google,n.apple]){const u=new URL(link);assert.equal(u.searchParams.get('destination'),n.address);assert(!link.includes('Synthetic+resource')&&!link.includes('private'));assert(!u.searchParams.has('origin'));}
for(const x of [{...navR,status:'draft'},{...navR,category:'domestic-violence'},{...navR,category:'refugee'},{...navR,category:'emergency-shelter'},{...navR,protected_address:true},{...navR,title:'Confidential office'},{...navR,title:'Public shelter'},{...navR,state:'ZZ'},{...navR,zip:'000'},{...navR,city:''},{...navR,address:'PO Box 12'},{...navR,address:'1 Bad\nRoad'},{...navR,address:'1 https://outside.test'}])assert.equal(a.navigation(x),null);
const hud={...navR,status:'draft',category:'affordable-housing',title:'Fixture HUD property',source_name:'HUD Multifamily Properties - Assisted',source_url:'https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0',source_record_id:'800001167'};
const entry=['IL','60074','10FIXTURERD',1,'family',1,10,null], oldLocation=globalThis.location;
try {globalThis.location={hostname:'staging.myhelpmap.com'};assert(a.navigation(hud,entry));assert.equal(a.publicUrl(hud,'https://staging.myhelpmap.com'),null);for(const e of [null,[],['IL','60074','OTHER',1,'family',1,10,null],['IL','60074','10FIXTURERD',1,'family',0,10,null]])assert.equal(a.navigation(hud,e),null);assert.equal(a.navigation({...hud,source_record_id:'bad'},entry),null);assert.equal(a.navigation({...hud,protected_address:true},entry),null);globalThis.location={hostname:'myhelpmap.com'};assert.equal(a.navigation(hud,entry),null);assert(a.navigation(navR));}finally{if(oldLocation===undefined)delete globalThis.location;else globalThis.location=oldLocation;}
console.log("PASS address-only navigation, protected/draft refusal, exact active HUD Staging exception and no public share.");

(async()=>{
  const savedLocation=globalThis.location,savedFetch=globalThis.fetch;
  const draft={...navR,status:'draft',category:'legal',title:'Public fixture legal office',
    source_name:'U.S. DOJ EOIR Recognized Organizations Roster',
    source_url:'https://www.justice.gov/eoir/media/1398081/dl?inline=',source_record_id:'eoir:'+ 'a'.repeat(24)};
  const fields=['id','status','category','title','address','city','state','zip','source_name','source_url','source_record_id'];
  const proof=Object.fromEntries(fields.map(k=>[k,draft[k]]));
  const calls=[];
  try{
    globalThis.location={hostname:'staging.myhelpmap.com'};
    globalThis.fetch=async(url,options)=>{calls.push([url,options]);return {ok:true,json:async()=>proof};};
    assert.equal(a.navigation(draft),null);
    assert.deepEqual(await a.draftNavigationProof(draft),proof);
    assert.equal(calls[0][0],'/api/v2/resources/staging-directions');
    assert.deepEqual(JSON.parse(calls[0][1].body),{resource_id:draft.id});
    assert.equal(calls[0][1].referrerPolicy,'no-referrer');
    assert.equal(a.navigation(draft,null,proof).address,n.address);
    assert.equal(a.publicUrl(draft,'https://staging.myhelpmap.com'),null);
    assert.equal(a.navigation({...draft,protected_address:true},null,proof),null);
    assert.equal(a.navigation(draft,null,{...proof,address:'Other address'}),null);
    assert.equal(a.navigation({...draft,id:18},null,proof),null);
    globalThis.fetch=async()=>({ok:false});assert.equal(await a.draftNavigationProof(draft),null);
    globalThis.fetch=async()=>({ok:true,json:async()=>({...proof,id:50})});
    assert.equal(await a.draftNavigationProof(draft),null);
    globalThis.fetch=async()=>{throw Error('offline')};assert.equal(await a.draftNavigationProof(draft),null);
    assert.equal(await a.draftNavigationProof({...draft,protected_address:true}),null);
    globalThis.location={hostname:'myhelpmap.com'};
    assert.equal(a.navigation(draft,null,proof),null);
    assert.equal(await a.draftNavigationProof(draft),null);
    console.log('PASS exact same-origin draft proof, no user coordinates, no public share, stale/failed/production/protected denial.');
  }finally{globalThis.fetch=savedFetch;if(savedLocation===undefined)delete globalThis.location;else globalThis.location=savedLocation;}
})().catch(error=>{console.error(error);process.exitCode=1;});

require('./opening_hours_unit.cjs');

const Q=require("../web/helpmap/housing-programs.js");
const job={type:"jobs",source:"U.S. Department of Labor / Job Corps",sourceUrl:"https://www.jobcorps.gov/api/location-search?query_type=get_all",title:"IndyPendence Job Corps Center",source_record_id:"335"};
assert.equal(Q.qualification(job).href,"https://enrollmenthelp.jobcorps.gov/hc/en-us/articles/38111853723917-Am-I-eligible-for-Job-Corps");
assert.equal(Q.qualification({...job,sourceUrl:"https://evil.invalid"}),null);
const snap={type:"snap",state:"IL",name:"Illinois DHS SNAP application office — Fixture",source:"Illinois Department of Human Services",sourceUrl:"https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5",source_record_id:"fixture"};
assert.equal(Q.qualification(snap).href,"https://fscalc.dhs.illinois.gov/FSCalc/");
assert.equal(Q.qualification({...snap,name:"SNAP retail store"}),null);
assert.equal(Q.qualification({...snap,state:"NY"}),null);
const ssa={type:"benefits",source:"Social Security Administration",sourceUrl:"https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html"};
assert.equal(Q.qualification(ssa).href,"https://www.ssa.gov/prepare/check-eligibility-for-benefits");
const hrsa={type:"medical",source:"HRSA Health Center Service Delivery and Look-Alike Sites",sourceUrl:"https://data.hrsa.gov/DataDownload/DD_Files/Health_Center_Service_Delivery_and_LookAlike_Sites.xlsx"};
assert.equal(Q.qualification(hrsa).label,"qualifySlidingFees");
assert.equal(Q.qualification({...hrsa,source:"generic provider"}),null);
const oldCost=globalThis.HelpMapCostGuidance;
try{globalThis.HelpMapCostGuidance={eligibilityProfile:r=>r.type==="medical-financial-assistance"?{href:"https://cookcountyhealth.org/carelink/"}:null};
assert.equal(Q.qualification({type:"medical-financial-assistance"}).href,"https://cookcountyhealth.org/carelink/");
assert.equal(Q.qualification({type:"medical"}),null);}finally{globalThis.HelpMapCostGuidance=oldCost;}
console.log("PASS exact named qualification links and unknown/spoof refusal; no local eligibility form.");

const duplicated={...navR,address:'3226 Route 111, Piasa, IL, 62079-2051',city:'Piasa',state:'IL',zip:'62079-2051'};
assert.equal(a.addressText(duplicated),'3226 Route 111, Piasa, IL 62079-2051');
assert.equal(a.navigation(duplicated).address,'3226 Route 111, Piasa, IL 62079-2051');
assert.equal(new URL(a.navigation(duplicated).google).searchParams.get('destination'),'3226 Route 111, Piasa, IL 62079-2051');
const mismatch={...duplicated,zip:'62079-2052'};
assert.ok(a.addressText(mismatch).includes('62079-2051'), 'do not erase unmatched source locality');
assert.equal(a.addressText({...navR,address:'12 Fixture Rd, Suite 4'}),'12 Fixture Rd, Suite 4, Palatine, IL 60074');
assert.equal(a.addressText({...navR,address:'3 Fixture Rd, Palatine, IL 60074'}),'3 Fixture Rd, Palatine, IL 60074');
assert.equal(a.navigation({...duplicated,protected_address:true}),null);
console.log('PASS conservative exact duplicated locality display and directions; no proof/geocode mutation');

{
 const old=globalThis.location,store=new Map(),storage={setItem:(k,v)=>store.set(k,v),getItem:k=>store.get(k)||null,removeItem:k=>store.delete(k)};
 try {globalThis.location={hostname:'staging.myhelpmap.com'};
 const d={...navR,status:'draft',category:'utility',title:'Public LIHEAP intake',source_name:'North Dakota Health and Human Services',source_url:'https://www.hhs.nd.gov/applyforhelp/liheap',source_record_id:'s70-nd-fixture'};
 const pr=Object.fromEntries(['id','status','category','title','address','city','state','zip','source_name','source_url','source_record_id'].map(k=>[k,d[k]]));
 assert.equal(a.draftProviderUrl(d,pr),'https://www.hhs.nd.gov/applyforhelp/liheap');assert.equal(a.draftProviderUrl(d,null),null);assert.equal(a.draftProviderUrl({...d,protected_address:true},pr),null);assert.equal(a.publicUrl(d,'https://staging.myhelpmap.com'),null);
 assert(a.rememberReturn(d,false,storage));const obj=JSON.parse([...store.values()][0]);assert.deepEqual(Object.keys(obj).sort(),['hud','id','scope','time']);assert.equal(a.takeReturn(storage).id,d.id);assert.equal(a.takeReturn(storage),null);
 assert(a.rememberReturn(d,false,storage));globalThis.location={hostname:'myhelpmap.com'};assert.equal(a.takeReturn(storage),null);assert.equal(a.rememberReturn(d,false,storage),false);
 } finally{if(old===undefined)delete globalThis.location;else globalThis.location=old;}
 console.log('PASS guarded public provider share and one-time local navigation return without draft GET or search data');
}

{
 const old=globalThis.location; try {globalThis.location={hostname:"staging.myhelpmap.com"};
 const r={...navR,status:"draft",category:"childcare",title:"Head Start — Synthetic Elementary",source_name:"HHS Office of Head Start — Service Location Dataset",source_url:"https://headstart.gov/about-us/article/head-start-service-location-datasets",source_record_id:"fixture-school"};
 const proof=Object.fromEntries(["id","status","category","title","address","city","state","zip","source_name","source_url","source_record_id"].map(k=>[k,r[k]]));
 assert(a.navigation(r,null,proof));assert(a.draftProviderUrl(r,proof));assert.equal(a.publicUrl(r,"https://staging.myhelpmap.com"),null);assert.equal(a.navigation(r,null,null),null);assert.equal(a.navigation({...r,protected_address:true},null,proof),null);
 } finally {if(old===undefined)delete globalThis.location;else globalThis.location=old;}
}

{
 const old=globalThis.location,oldHistory=globalThis.history,oldStorage=globalThis.sessionStorage;
 const r={id:567,status:"draft",category:"emergency-shelter",title:"PADS of Elgin Overnight Shelter",address:"1730 Berkley St",city:"Elgin",state:"IL",zip:"60123",source_name:"PADS of Elgin",source_url:"https://padsofelgin.org/pads-of-elgin-services/",source_record_id:"s52-il-pads-elgin"};
 try{
   globalThis.location={hostname:"staging.myhelpmap.com",pathname:"/web/helpmap/index.html",search:"",hash:""};
   globalThis.history={state:null,replaceState:(_,__,url)=>{globalThis.location.hash=url.includes("#")?url.slice(url.indexOf("#")):"";}};
   globalThis.sessionStorage={setItem(){throw Error("storage unavailable");},getItem(){throw Error("storage unavailable");},removeItem(){}};
   assert(a.navigation(r,null,r));assert(a.draftProviderUrl(r,r));
   assert.equal(a.applicationHref(r,{application:"programContactShelter"},null,r),r.source_url);
   assert.equal(a.navigation({...r,title:"Other shelter"},null,r),null);
   assert.equal(a.navigation({...r,protected_address:true},null,r),null);
   assert.equal(a.navigation(r),null);assert.equal(a.applicationHref(r,{}),null);
   assert(a.rememberReturn(r));assert.equal(a.returnFragment().id,567);
   assert.equal(a.returnFragment().scope,"draft");a.clearReturn();assert.equal(a.returnFragment(),null);
 }finally{globalThis.location=old;globalThis.history=oldHistory;globalThis.sessionStorage=oldStorage;}
}
