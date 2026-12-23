/* Program-level guidance, not verified individual service pricing. */
(function(root){
  "use strict";
  const UNKNOWN=Object.freeze({kind:"unknown",label:"costUnknown",note:"costUnknownNote",href:null});
  const programs=Object.freeze({
    snap:Object.freeze({kind:"program",free:true,label:"costFreeApply",note:"costSnapApplyNote",href:"https://www.fna.usda.gov/snap/recipient/eligibility"}),
    wic:Object.freeze({kind:"program",free:true,label:"costFreeEligible",note:"costWicEligibleNote",href:"https://www.fna.usda.gov/wic/benefits-services"}),
    heapMA:Object.freeze({kind:"program",free:true,label:"costFreeApply",note:"costHeapApplyNote",href:"https://www.mass.gov/info-details/learn-about-home-energy-assistance-heap"}),
    job:Object.freeze({kind:"program",label:"costJobCorps",note:"costJobCorpsNote",href:"https://www.jobcorps.gov/faqs/"}),
    hrsa:Object.freeze({kind:"program",label:"costHrsa",note:"costHrsaNote",href:"https://bphc.hrsa.gov/about-health-centers/what-health-center"}),
    carelink:Object.freeze({kind:"program",label:"costCareLink",note:"costCareLinkNote",href:"https://cookcountyhealth.org/carelink/"}),
    hud:Object.freeze({kind:"program",label:"costHudAssisted",note:"costHudAssistedNote",href:null})
  });
  const stableSource=r=>typeof r?.source_record_id==="string"||typeof r?.source_record_id==="number"
    ? String(r.source_record_id).trim().length>0&&String(r.source_record_id).length<=128:false;
  // Public-program cost is distinct from a listing's individual price and review
  // status. Require official source provenance and explicit intake/provider
  // naming. Never infer free services merely from the category or a .gov link.
  function officialHost(r){
    try {
      const u=new URL(r.sourceUrl);
      if(u.protocol!=="https:"||u.username||u.password||u.port)return "";
      const h=u.hostname.toLowerCase();
      return /(?:^|\.)gov$|(?:^|\.)state\.[a-z]{2}\.us$/.test(h)?h:"";
    } catch{return "";}
  }
  const applicantOffice=/\b(?:application|intake|eligibility|enrollment) (?:office|center|centre|site|clinic|agency)\b/i;
  const retail=/\b(?:retailer|retail|grocery|supermarket|store|vendor|market|restaurant)\b/i;
  // Optional explicit pricing conflicts must always defeat inferred no-cost policy.
  // The current map API does not supply verified structured pricing.
  function costConflict(r){
    return [r.cost,r.cost_status,r.cost_type,r.fee,r.fees,r.service_fee,r.copay,r.co_pay,r.price]
      .some(value=>value!=null&&!/^(?:\s*|0(?:\.0+)?|\$0(?:\.0+)?|free|no fee|no cost|free to apply|unknown|not listed|not confirmed)$/i.test(String(value).trim()));
  }
  function identifiedBenefit(r){
    const host=officialHost(r), name=String(r.name||"").trim(),
      state=String(r.state||"").toUpperCase(), source=String(r.source||"").trim();
    if(!host||!source||retail.test(name)||costConflict(r))return null;
    if(r.type==="snap"){
      const url=r.sourceUrl;
      const knownOffice=
        (state==="IL"&&source==="Illinois Department of Human Services"&&url==="https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5"&&/^Illinois DHS SNAP application office\b/i.test(name))||
        (state==="CA"&&source==="California CDSS County Offices"&&url==="https://www.cdss.ca.gov/county-offices"&&/^CalFresh applications\b/i.test(name))||
        (state==="PA"&&source==="PA Open Data DHS County Assistance Offices"&&url==="https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf"&&/^SNAP applications\b/i.test(name))||
        (state==="NV"&&source==="Nevada Division of Social Services"&&["https://www.dss.nv.gov/contact/welfare-district-offices-north/","https://www.dss.nv.gov/contact/welfare-district-offices-south/"].includes(url)&&/^Nevada DSS SNAP application office\b/i.test(name));
      if(knownOffice)return programs.snap;
    }
    if(r.type==="wic"&&/\bWIC\b/i.test(name)&&
       /\b(?:clinic|office|intake|agency|application|health department|program site)\b/i.test(name))return programs.wic;
    if(r.type==="utility"&&state==="MA"&&/(?:^|\.)mass\.gov$/.test(host)&&
       /\b(?:LIHEAP|HEAP|home energy assistance)\b/i.test(name)&&applicantOffice.test(name))return programs.heapMA;
    return null;
  }
  function profile(r,isHud=()=>false){
    if(!r||!stableSource(r))return UNKNOWN;
    const benefit=identifiedBenefit(r);
    if(benefit)return benefit;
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
  // Cost of the specific intake service, not the benefit or all services at the location.
  // Keep allowlisted source/title tuples and explicit fee evidence independent of program profiles.
  const SERVICE_UNKNOWN=Object.freeze({label:"serviceCostUnknown",note:"serviceCostUnknownNote",href:null});
  const SERVICE_IL_SNAP=Object.freeze({free:true,label:"serviceFree",note:"serviceIntakeOnly",href:"https://riverbendfoodbank.org/snap-assistance/"});
  const SERVICE_MA_HEAP=Object.freeze({free:true,label:"serviceFree",note:"serviceIntakeOnly",href:"https://www.mass.gov/how-to/apply-for-home-energy-assistance-heap"});
  function serviceProfile(r){
    if(!r||!stableSource(r)||costConflict(r))return SERVICE_UNKNOWN;
    // IDHS application offices: the existing exact source and title match confirms intake,
    // and the Illinois-serving SNAP assistance nonprofit explicitly confirms no application fee.
    if(identifiedBenefit(r)===programs.snap&&String(r.state||"").toUpperCase()==="IL")
      return SERVICE_IL_SNAP;
    // Massachusetts explicitly prohibits HEAP application fees at local administering agencies.
    if(identifiedBenefit(r)===programs.heapMA&&
       r.sourceUrl==="https://www.mass.gov/info-details/learn-about-home-energy-assistance-heap")
      return SERVICE_MA_HEAP;
    return SERVICE_UNKNOWN;
  }
  const api=Object.freeze({profile,serviceProfile});
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.HelpMapCostGuidance=api;
})(typeof globalThis!=="undefined"?globalThis:this);
