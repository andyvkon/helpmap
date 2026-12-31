"use strict";
const assert=require("node:assert/strict");
const {profile}=require("../web/helpmap/cost-guidance.js");
const job={type:"jobs",source:"U.S. Department of Labor / Job Corps",sourceUrl:"https://www.jobcorps.gov/api/location-search?query_type=get_all",source_record_id:"fixture-123"};
const hrsa={type:"medical",source:"HRSA",sourceUrl:"https://data.hrsa.gov/",source_record_id:"123"};
const bulk={...hrsa,source:"HRSA Bureau of Primary Health Care – Health Center Service Delivery and Look-Alike Sites",sourceUrl:"https://data.hrsa.gov/DataDownload/DD_Files/Health_Center_Service_Delivery_and_LookAlike_Sites.csv"};
const care={type:"medical",sourceUrl:"https://cookcountyhealth.org/carelink/",source_record_id:"fixture",name:"CareLink application",state:"IL"};
const hud={type:"affordable-housing",source_record_id:"123456789"};
assert.equal(profile(job).label,"costJobCorps");
assert.equal(profile({...job,status:"draft"}).label,"costJobCorps"); // program policy ≠ review status
assert.equal(profile(hrsa).label,"costHrsa");
assert.equal(profile(bulk).label,"costHrsa");
assert.equal(profile(care).label,"costCareLink");
assert.equal(profile(hud,()=>true).label,"costHudAssisted");
for(const r of [{...job,source_record_id:""},{...job,sourceUrl:job.sourceUrl+".evil"},{...job,type:"food"},
 {...hrsa,sourceUrl:"https://data.hrsa.gov.evil.invalid/"},{...hrsa,type:"dental"},
 {...care,state:"TX"},{...care,name:"Different clinic"},{...care,sourceUrl:"https://cookcountyhealth.org.evil.invalid/carelink/"},
 {type:"medical",source:"generic free clinic",source_record_id:"1"},{type:"food",name:"Free food",source_record_id:"2"},
 {type:"jobs",title:"Free Job Corps-looking service"},{type:"affordable-housing",source_record_id:"abc"},null]) {
 assert.equal(profile(r).label,"costUnknown");
}
assert.equal(profile(hud,()=>false).label,"costUnknown");
assert.ok(!Object.values(profile(hrsa)).includes("free_if_eligible"));
console.log("PASS conservative program policy guidance: exact HRSA/Job Corps/CareLink/HUD conditions, pending separate, missing identity/spoof/generic unknown.");

// Exact existing queue row metadata matches owner screenshot; no live DB read.
const snap={type:"snap",name:"Illinois DHS SNAP application office — Blue Island (3301 Wireton Rd)",source:"Illinois Department of Human Services",sourceUrl:"https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5",source_record_id:"IDHS-FCRC-113",state:"IL",status:"draft"};
const wic={type:"wic",name:"County WIC clinic",source:"County Health Department",sourceUrl:"https://www.example.gov/wic",source_record_id:"synthetic-wic",state:"IL"};
const heap={type:"utility",name:"HEAP application office",source:"Massachusetts",sourceUrl:"https://www.mass.gov/info-details/learn-about-home-energy-assistance-heap",source_record_id:"synthetic-heap",state:"MA"};
assert.equal(profile(snap).label,"costFreeApply");assert.equal(profile(snap).free,true);
assert.equal(profile({...snap,status:"published"}).label,"costFreeApply");
assert.equal(profile(wic).label,"costFreeEligible");assert.equal(profile(heap).label,"costFreeApply");
for(const r of [
 {...snap,name:"SNAP grocery store"}, {...snap,name:"SNAP retailer application office"},
 {...snap,sourceUrl:"https://dhs.state.il.us.evil.com/page.aspx"}, {...snap,sourceUrl:"https://dhs.state.il.us@evil.com/"},
 {...snap,sourceUrl:"http://dhs.state.il.us/"}, {...snap,source_record_id:""},
 {...snap,source:"private consultant"}, {...snap,cost:"Paid"}, {...snap,copay:"$5"}, {...snap,fee:20},
 {...wic,name:"WIC vendor clinic"}, {...wic,sourceUrl:"https://clinic.example.com/wic"}, {...wic,cost_status:"copay"},
 {...heap,state:"IL"}, {...heap,name:"HEAP utility service"}, {...heap,sourceUrl:"https://www.mass.gov.evil.com/"},
 {type:"medical",name:"CHIP application office",source:"Agency",sourceUrl:"https://www.example.gov/chip",source_record_id:"a"},
 {type:"utility",name:"HIP assistance",source:"Agency",sourceUrl:"https://www.example.gov/",source_record_id:"b"},
 {type:"financial",name:"SEED",source:"Agency",sourceUrl:"https://www.example.gov/",source_record_id:"c"}
])assert.equal(profile(r).label,"costUnknown",JSON.stringify(r));
assert.ok(!profile(hrsa).free);assert.ok(!profile(hud,()=>true).free);
console.log("PASS official application/program cost: SNAP, WIC, MA HEAP; 18 negative spoof/retail/private/fee/copay/unknown cases; medical and housing not free.");

// Representative existing queue source schemas (not a statement of live coverage).
const ca={...snap,state:"CA",name:"CalFresh applications — Alameda County, Oakland",source:"California CDSS County Offices",sourceUrl:"https://www.cdss.ca.gov/county-offices"};
const pa={...snap,state:"PA",name:"SNAP applications — Alle-Kiski District",source:"PA Open Data DHS County Assistance Offices",sourceUrl:"https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf"};
const nv={...snap,state:"NV",name:"Nevada DSS SNAP application office — Carson",source:"Nevada Division of Social Services",sourceUrl:"https://www.dss.nv.gov/contact/welfare-district-offices-north/"};
for(const r of [ca,pa,nv])assert.equal(profile(r).label,"costFreeApply");
for(const r of [{...ca,sourceUrl:"https://www.cdss.ca.gov/not-office"},{...nv,state:"TX"},{...pa,name:"SNAP retailer applications"},{...snap,sourceUrl:"https://www.dhs.state.il.us/page.aspx?module=12"}])assert.equal(profile(r).label,"costUnknown");
const fs=require("node:fs"),vm=require("node:vm");
const html=fs.readFileSync(require("node:path").join(__dirname,"../web/helpmap/index.html"),"utf8");
const from=html.indexOf("    function costBadge("),to=html.indexOf("    function updateResourceList(",from);
const ctx=vm.createContext({costProfile:profile,escapeAttr:x=>x,escapeHtml:x=>x,window:{HelpMapCostGuidance:require("../web/helpmap/cost-guidance.js")}});
vm.runInContext(html.slice(from,to),ctx);
const badge=ctx.costBadge(snap),detail=ctx.serviceCostStatus(snap,{cost:"programCostUnknown"});
assert.match(badge,/is-free/);assert.match(badge,/✓/);assert.match(badge,/serviceFree/);assert.match(badge,/serviceCostScope/);
assert.match(detail,/<summary class="hm-service-status is-free">.*✓.*serviceFree/);assert.match(detail,/costFreeApply/);assert.match(detail,/costSnapApplyNote/);
assert.doesNotMatch(detail,/programCostUnknown/);assert.match(detail,/costNotVerification/);
const unknown=ctx.costBadge({...snap,fee:20});
assert.doesNotMatch(unknown,/\? /);assert.match(unknown,/costUnknown/);assert.doesNotMatch(unknown,/is-free/);
assert.match(ctx.serviceCostStatus({...snap,fee:20},{cost:"programCostUnknown"}),/serviceCostUnknownShort/);assert.doesNotMatch(ctx.serviceCostStatus({...snap,fee:20}),/is-free/);
console.log("PASS four exact official SNAP source cohorts and actual index badge/details rendering.");

// Actual intake price is independent of program policy and review status.
const {serviceProfile}=require("../web/helpmap/cost-guidance.js");
assert.equal(serviceProfile(snap).label,"serviceFree");
assert.equal(serviceProfile({...snap,status:"published"}).label,"serviceFree");
assert.equal(serviceProfile(heap).label,"serviceFree");
for(const r of [ca,pa,nv,wic,hrsa,bulk,care,hud,job,null,
 {...snap,source_record_id:""},{...snap,fee:20},{...snap,copay:"$5"},
 {...snap,name:"Illinois DHS SNAP application office grocery store"},
 {...snap,source:"Private consultant"},{...snap,sourceUrl:"https://www.dhs.state.il.us.evil.com/"},
 {...heap,sourceUrl:"https://www.mass.gov/unrelated"}, {...heap,name:"HEAP utility service"}]) {
 assert.equal(serviceProfile(r).label,"serviceCostUnknown",JSON.stringify(r));
 assert.ok(!serviceProfile(r).free);
}
const {medicalCostProfile}=require("../web/helpmap/cost-guidance.js");
ctx.window={HelpMapCostGuidance:require("../web/helpmap/cost-guidance.js")};
const serviceBadge=ctx.serviceCostGuidance(snap);
assert.match(ctx.serviceCostStatus(snap),/is-free.*✓.*serviceFree/);
const strictHrsa={...bulk,source_record_id:"BPS-H80-000001"};
assert.match(ctx.serviceCostStatus(strictHrsa),/medicalIncomeBasedFees/);
assert.match(ctx.serviceCostStatus(hrsa),/serviceCostUnknownShort/);
assert.match(ctx.serviceCostStatus(hrsa),/<details class="hm-service-status-info hm-cost-popover hm-detail-popover" id="costGuidance"><summary class="hm-service-status">/);
assert.match(ctx.serviceCostStatus(strictHrsa),/medicalHrsaAsk/);
assert.match(ctx.serviceCostStatus(hrsa),/aria-hidden="true">⌄/);
assert.doesNotMatch(ctx.serviceCostStatus(hrsa),/is-free/);
assert.match(serviceBadge,/serviceIntakeOnly/);
assert.match(serviceBadge,/serviceCostEvidence/);
assert.equal(ctx.serviceCostGuidance({...snap,fee:20}),"");
assert.match(ctx.serviceCostGuidance(strictHrsa),/medicalHrsaVisible/);
const hrsaGuide=ctx.serviceCostGuidance(strictHrsa);
assert.match(hrsaGuide,/medicalCallGuideTitle/);
assert.match(hrsaGuide,/lang="en".*Sliding Fee Discount Program/);
assert.match(hrsaGuide,/medicalHrsaAuthority/);
assert.match(hrsaGuide,/chapter9/);
assert.match(hrsaGuide,/chapter16/);
assert.match(ctx.serviceCostGuidance(care),/30%, 50%, or 100% discount/);
assert.match(ctx.serviceCostGuidance(hrsa),/medicalCallGuideTitle/);
assert.match(ctx.serviceCostGuidance(hrsa),/Are you part of the HRSA Health Center Program/);
assert.match(ctx.serviceCostGuidance(hrsa),/medicalLegacyHrsaCallFollowup/);
assert.equal(medicalCostProfile(hrsa).label,"serviceCostUnknownShort");
assert.match(ctx.serviceCostGuidance({type:"medical",name:"Generic clinic"}),/financial assistance or sliding fee program/);
assert.doesNotMatch(ctx.serviceCostGuidance({type:"medical",name:"Generic clinic"}),/chapter9|chapter16/);
assert.doesNotMatch(ctx.serviceCostGuidance({type:"medical",name:"Generic clinic"}),/Sliding Fee Discount Program/);
assert.match(ctx.serviceCostGuidance(hrsa),/medicalCostVisible/);
assert.equal(medicalCostProfile(strictHrsa).label,"medicalIncomeBasedFees");
assert.equal(medicalCostProfile({...strictHrsa,source_record_id:"BPS-LAL-012345"}).label,"medicalIncomeBasedFees");
assert.equal(medicalCostProfile({...strictHrsa,source_record_id:"unknown"}).label,"serviceCostUnknownShort");
assert.equal(medicalCostProfile({...strictHrsa,source_record_id:"BPS-H80-000001\n"}).label,"serviceCostUnknownShort");
assert.equal(medicalCostProfile({...strictHrsa,source_url:"https://example.invalid"}).label,"serviceCostUnknownShort");
assert.equal(medicalCostProfile(care).label,"medicalCareLinkDiscount");
assert.equal(medicalCostProfile({...care,type:"medical-financial-assistance"}).label,"medicalCareLinkDiscount");
assert.match(ctx.serviceCostGuidance({...care,type:"medical-financial-assistance"}),/30%, 50%, or 100% discount/);
assert.ok(!serviceProfile({...care,type:"medical-financial-assistance"}).free);
assert.match(ctx.serviceCostGuidance({type:"free-clinics",name:"Generic unknown clinic"}),/financial assistance or sliding fee program/);

assert.equal(medicalCostProfile({...hrsa,sourceUrl:"https://example.invalid"}).label,"serviceCostUnknownShort");
assert.equal(medicalCostProfile({...care,state:"TX"}).label,"serviceCostUnknownShort");
assert.equal(medicalCostProfile(snap),null);
for(const r of [hrsa,care,{type:"dental",name:"Generic dental clinic"}])assert.ok(!serviceProfile(r).free);
assert.match(ctx.serviceCostGuidance(care),/medicalCareLinkVisible/);
assert.match(ctx.serviceCostGuidance({type:"medical",name:"Generic clinic"}),/medicalCostVisible/);
assert.match(ctx.serviceCostStatus(hud),/serviceUnknownDisclosure/);
assert.match(ctx.serviceCostStatus(snap),/costFreeApply/);
console.log("PASS scoped free service (IL SNAP public intake, MA HEAP application only), separate program/review status and 18+ negative cases.");

// Cost filter client contract is part of the existing hosted Node gate.
require("./service_filter_unit.cjs");


// One shared synthetic fixture set exercises matching JS badges and Python SQL policy.
const priceCases=require("./service_price_cohort_cases.json");
for(const c of priceCases) {
 const price=serviceProfile(c.row);
 assert.equal(!!price.free,c.free,c.test);
 if(c.free) {
   assert.equal(price.label,c.label,c.test);
   assert.equal(price.scope,c.scope,c.test);
   assert.equal(price.note,c.note,c.test);
   assert.match(ctx.costBadge(c.row),new RegExp(c.scope));
   assert.match(ctx.serviceCostStatus(c.row),new RegExp(c.label));
   assert.match(ctx.serviceCostGuidance(c.row),new RegExp(c.note));
   // Explicit conflicting service cost defeats policy-based no-fee evidence.
   for(const conflict of [{fee:"$20"},{copay:10},{cost_status:"paid"}])
     assert.equal(serviceProfile({...c.row,...conflict}).label,"serviceCostUnknown",c.test);
 } else assert.equal(price.label,"serviceCostUnknown",c.test);
}
const publicPage=fs.readFileSync(require("node:path").join(__dirname,"../web/helpmap/resource-page.js"),"utf8");
assert.match(publicPage,/const serviceStatus=\$\("publicServiceStatus"\)/);
assert.match(publicPage,/message\(serviceStatus,service.label\)/);
assert.match(publicPage,/serviceStatus.replaceChildren\(\)/);
assert.match(publicPage,/medicalCostProfile\(normalized\)/);
assert.match(publicPage,/message\(\$\("resourceServiceCost"\).querySelector\("p"\),service.note\)/);
console.log("PASS exact 5 additional source cohorts; shared positive/negative fixture contract, source scopes, fee conflicts and public detail status/notes.");

require("./opening_hours_unit.cjs");

// Exact reviewed existing policy cohorts, not locations or published counts.
const exactRows=require("./service_cost_exact_cohorts.json");
assert.equal(exactRows.length,168);
for(const [type,name,state,source,sourceUrl,source_record_id,kind] of exactRows){
 const r={type,name,state,source,sourceUrl,source_record_id};
 const v=serviceProfile(r);
 assert.equal(v.free,true,source_record_id);
 assert.match(ctx.costBadge(r),/is-free/);
 assert.match(ctx.serviceCostGuidance(r),new RegExp(v.note));
 for(const k of ["type","name","state","source","sourceUrl","source_record_id"]){
   assert.equal(!!serviceProfile({...r,[k]:r[k]+"__spoof__"}).free,false,kind+":"+k);
 }
 for(const conflict of [{fee:"$20"},{cost_status:"paid"},{copay:10}])
   assert.ok(!serviceProfile({...r,...conflict}).free);
}
for(const r of [ca,pa,nv,wic])if(!serviceProfile(r).free){
 assert.doesNotMatch(ctx.costBadge(r),/is-free/);
 assert.match(ctx.costBadge(r),/costUnknown/);
}
const {eligibilityProfile}=require("../web/helpmap/cost-guidance.js");
assert.deepEqual(eligibilityProfile(strictHrsa).labels,["eligibilityHrsaDiscount"]);
assert.equal(eligibilityProfile(hrsa),null);
assert.equal(eligibilityProfile({...strictHrsa,source_record_id:"unknown"}),null);
assert.deepEqual(eligibilityProfile(care).labels,["eligibilityCitizenshipNotRequired","eligibilityCookConditions"]);
assert.equal(eligibilityProfile({...care,state:"TX"}),null);
assert.equal(eligibilityProfile({...care,sourceUrl:"https://example.invalid"}),null);
const cms=priceCases.find(c=>c.free&&c.row.type==="health-insurance-enrollment");
assert.ok(cms);
assert.deepEqual(eligibilityProfile(cms.row).labels,["eligibilityUsCitizens","eligibilityEligibleNoncitizens","eligibilitySavings2027"]);
assert.equal(eligibilityProfile({...cms.row,name:"Unknown listing"}),null);
assert.equal(eligibilityProfile({...cms.row,copay:20}),null);
assert.match(ctx.serviceCostGuidance(strictHrsa),/data-program-eligibility/);
assert.doesNotMatch(ctx.serviceCostGuidance(hrsa),/data-program-eligibility/);
assert.match(ctx.serviceCostGuidance(cms.row),/eligibilityEligibleNoncitizens/);
assert.match(publicPage,/eligibilityProfile\?\.\(normalized\)/);
assert.match(publicPage,/querySelector\("\[data-program-eligibility\]"\)\?\.remove\(\)/);
console.log("PASS 168 exact additional source service cohorts with 6 field spoofs and fee conflicts; eligibility guard and display are separate from free pricing.");

// Exact 132 prior signed imports, scoped SNAP application/WIC service only.
const importedRows=require("./service_cost_imported_cohorts.json");
assert.equal(importedRows.length,132);
for(const [type,name,state,source,sourceUrl,source_record_id,kind] of importedRows){
 const r={type,name,state,source,sourceUrl,source_record_id};
 const v=serviceProfile(r);assert.equal(v.free,true,source_record_id);
 assert.equal(v.scope,kind==="snap_intake"?"serviceCostScope":"serviceScopeWic");
 for(const key of ["type","name","state","source","sourceUrl","source_record_id"])assert.ok(!serviceProfile({...r,[key]:r[key]+"__spoof__"}).free,kind+":"+key);
 assert.ok(!serviceProfile({...r,fee:"$5"}).free);
}
assert.ok(!serviceProfile(nv).free); // Nevada SNAP policy withheld until more direct evidence.
console.log("PASS exact signed prior SNAP application and WIC service policies (132); no retailer or NV SNAP inference.");

// 79 previously signed inserted identities: free job-search assistance / eligible adult instruction, not training tuition or GED exam.
const fee79=require("./service_cost_existing_imported_79.json");
assert.equal(fee79.length,79);
for(const [type,name,state,source,sourceUrl,source_record_id,kind] of fee79){
 const r={type,name,state,source,sourceUrl,source_record_id};
 const v=serviceProfile(r);assert.equal(v.free,true,source_record_id);
 assert.equal(v.scope,kind==="mn_careerforce"?"serviceScopeJobSearch":"serviceScopeAdultEducation");
 for(const key of ["type","name","state","source","sourceUrl","source_record_id"])assert.ok(!serviceProfile({...r,[key]:r[key]+"__spoof__"}).free,kind+":"+key);
 assert.ok(!serviceProfile({...r,fee:"$5"}).free);
}
console.log("PASS 79 exact historical inserted fee identities, source spoofer and fee conflict guards.");

// Free pantry and program-funding guidance are distinct.
const food10=require("./service_cost_food_10.json");
assert.equal(food10.length,10);
for(const [type,name,state,source,sourceUrl,source_record_id] of food10){
 const r={type,name,state,source,sourceUrl,source_record_id};
 assert.equal(serviceProfile(r).free,true,source_record_id);
 assert.equal(serviceProfile(r).scope,"serviceScopeFood");
 for(const key of ["type","name","state","source","sourceUrl","source_record_id"])assert.ok(!serviceProfile({...r,[key]:r[key]+"__spoof__"}).free,key);
 assert.ok(!serviceProfile({...r,fee:"$5"}).free);
}
const wioa52=require("./wioa_guidance_52.json");
assert.equal(wioa52.length,52);
for(const [type,name,state,source,sourceUrl,source_record_id] of wioa52){
 const r={type,name,state,source,sourceUrl,source_record_id};
 assert.equal(profile(r).label,"costWioaFunding");assert.ok(!profile(r).free);
 assert.equal(profile(r).applicationHref,"https://www.twc.texas.gov/find-locations");assert.equal(profile(r).applicationLabel,"costFindWorkforce");
 assert.ok(!serviceProfile(r).free);
 for(const key of ["type","name","state","source","sourceUrl","source_record_id"])assert.equal(profile({...r,[key]:r[key]+"__spoof__"}).kind,"unknown",key);
}
console.log("PASS 10 exact food services and 52 exact WIOA funding guidance identities; WIOA remains Unknown for price filtering.");
