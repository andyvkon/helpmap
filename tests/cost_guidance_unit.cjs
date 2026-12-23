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
