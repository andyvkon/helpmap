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
