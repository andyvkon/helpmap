"use strict";const assert=require("node:assert/strict"),a=require("../web/helpmap/resource-link.js");
const r={id:17,status:"published",category:"jobs",address:"Synthetic address"};
assert.equal(a.eligible(r),true);assert.equal(a.path(17),"./resource.html?id=17");assert.equal(a.readId("?id=17&zip=60074"),17);
for(const x of ["?id=2&id=3","?id=0","?id=-1","?id=1.2","?id=9007199254740992","?id=01","?id=1e2",""])assert.equal(a.readId(x),null);
for(const x of [{...r,status:"draft"},{...r,category:"domestic-violence"},{...r,category:"emergency-shelter"},{...r,category:"mental-health"},{...r,category:"refugee"},{...r,category:"childcare"},{...r,address:""},{...r,protected_address:true}])assert.equal(a.eligible(x),false);
for(const x of ["javascript:alert(1)","javascript:443","data:text/html,test","//evil.invalid","https://user:pwd@evil.invalid","https://evil.invalid/\nfoo"])assert.equal(a.safeUrl(x),null);
assert.equal(a.safeUrl("example.org"),"https://example.org/");assert.equal(a.safeUrl("https://example.org/info"),"https://example.org/info");
console.log("PASS public link eligibility and protected categories, safe ID/URL parsing, resource ID-only path.");
