const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const {serviceProfile}=require("../web/helpmap/cost-guidance.js");
const cases=require("./fee_candidate_39.json");
const f=["category","title","state","source_name","source_url","source_record_id"];
const i18n=fs.readFileSync(path.join(__dirname,"../web/helpmap/i18n.js"),"utf8");
assert.equal(cases.length,230);
let n=0,mutations=0,conflicts=0;
for(const item of cases){
 const r={...item.resource,status:"draft"},p=serviceProfile(r);
 assert.equal(p.free===true,item.expected==="free",r.source_record_id);
 if(!item.newProfile)continue;
 n++;
 assert.deepEqual(p,item.newProfile);
 assert.equal(r.status,"draft","fee policy never promotes a resource");
 for(const key of ["label","scope","note"])assert(new RegExp("^\\s*"+p[key]+":","m").test(i18n),p[key]);
 assert.equal(new URL(p.href).protocol,"https:");
 f.forEach((k,i)=>{
   const changed={...r,[k]:({0:"unsupported",2:"XX",4:"https://invalid.example.test"}[i]??r[k]+"-changed")};
   assert.notEqual(serviceProfile(changed).free,true,JSON.stringify(changed));mutations++;
 });
 for(const conflict of [{cost:"paid"},{fee:25},{copay:"possible"}]){
  assert.notEqual(serviceProfile({...r,...conflict}).free,true);conflicts++;
 }
}
assert.equal(n,39);assert.equal(mutations,234);assert.equal(conflicts,117);
console.log("PASS 230 exact fee outcomes; 39 exact profiles, 234 spoof negatives, 117 fee-conflict negatives; status/labels/scopes preserved");
