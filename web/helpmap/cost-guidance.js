/* Program-level guidance, not verified individual service pricing. */
(function(root){
  "use strict";
  const UNKNOWN=Object.freeze({kind:"unknown",label:"costUnknown",note:"costUnknownNote",href:null});
  const programs=Object.freeze({
    job:Object.freeze({kind:"program",label:"costJobCorps",note:"costJobCorpsNote",href:"https://www.jobcorps.gov/faqs/"}),
    hrsa:Object.freeze({kind:"program",label:"costHrsa",note:"costHrsaNote",href:"https://bphc.hrsa.gov/about-health-centers/what-health-center"}),
    carelink:Object.freeze({kind:"program",label:"costCareLink",note:"costCareLinkNote",href:"https://cookcountyhealth.org/carelink/"}),
    hud:Object.freeze({kind:"program",label:"costHudAssisted",note:"costHudAssistedNote",href:null})
  });
  const stableSource=r=>typeof r?.source_record_id==="string"||typeof r?.source_record_id==="number"
    ? String(r.source_record_id).trim().length>0&&String(r.source_record_id).length<=128:false;
  function profile(r,isHud=()=>false){
    if(!r||!stableSource(r))return UNKNOWN;
    if(r.type==="jobs"&&r.source==="U.S. Department of Labor / Job Corps"&&
       r.sourceUrl==="https://www.jobcorps.gov/api/location-search?query_type=get_all")return programs.job;
    if(r.type==="medical"&&(
       (r.source==="HRSA"&&r.sourceUrl==="https://data.hrsa.gov/")||
       (r.source==="HRSA Bureau of Primary Health Care – Health Center Service Delivery and Look-Alike Sites"&&
        r.sourceUrl==="https://data.hrsa.gov/DataDownload/DD_Files/Health_Center_Service_Delivery_and_LookAlike_Sites.csv")
    ))return programs.hrsa;
    // Only an explicitly named CareLink program record tied to its official
    // program page; never infer a program from an unrelated health center.
    if(["medical","financial"].includes(r.type)&&r.sourceUrl==="https://cookcountyhealth.org/carelink/"&&
       /\bcarelink\b/i.test(String(r.name||""))&&String(r.state||"").toUpperCase()==="IL")return programs.carelink;
    if(r.type==="affordable-housing"&&isHud(r)===true)return programs.hud;
    return UNKNOWN;
  }
  const api=Object.freeze({profile});
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.HelpMapCostGuidance=api;
})(typeof globalThis!=="undefined"?globalThis:this);
