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
    if(["medical","financial","medical-financial-assistance"].includes(r.type)&&r.sourceUrl==="https://cookcountyhealth.org/carelink/"&&
       /\bcarelink\b/i.test(String(r.name||""))&&String(r.state||"").toUpperCase()==="IL")return programs.carelink;
    if(r.type==="affordable-housing"&&isHud(r)===true)return programs.hud;
    return UNKNOWN;
  }
  // Cost of the specific intake service, not the benefit or all services at the location.
  // Keep allowlisted source/title tuples and explicit fee evidence independent of program profiles.
  const SERVICE_UNKNOWN=Object.freeze({label:"serviceCostUnknown",note:"serviceCostUnknownNote",href:null});
  const SERVICE_IL_SNAP=Object.freeze({free:true,label:"serviceFree",scope:"serviceCostScope",note:"serviceIntakeOnly",href:"https://riverbendfoodbank.org/snap-assistance/"});
  const SERVICE_MA_HEAP=Object.freeze({free:true,label:"serviceFree",scope:"serviceCostScope",note:"serviceIntakeOnly",href:"https://www.mass.gov/how-to/apply-for-home-energy-assistance-heap"});
  const SERVICE_SSA=Object.freeze({free:true,label:"serviceFree",scope:"serviceCostScope",note:"serviceSsaNote",href:"https://www.ssa.gov/OP_Home/handbook/handbook.15/handbook-1512.html"});
  const SERVICE_JOBCORPS=Object.freeze({free:true,label:"serviceFreeEligible",scope:"serviceScopeTraining",note:"serviceJobCorpsNote",href:"https://www.jobcorps.gov/faqs"});
  const SERVICE_NY_WIC=Object.freeze({free:true,label:"serviceFree",scope:"serviceScopeWicScreening",note:"serviceNyWicNote",href:"https://www.health.ny.gov/prevention/nutrition/wic/faqs.htm"});
  const SERVICE_AUSTIN_WIC=Object.freeze({free:true,label:"serviceFreeEligible",scope:"serviceScopeWic",note:"serviceAustinWicNote",href:"https://www.austintexas.gov/health/programs/women-infants-and-children-wic"});
  const SERVICE_HEADSTART=Object.freeze({free:true,label:"serviceFreeEligible",scope:"serviceScopeHeadStart",note:"serviceHeadStartNote",href:"https://uscode.house.gov/us/usc/119-120/t42/s9840/"});
  // Explicit operator evidence (2026-12-23), not all state registry entries.
  const CA_FREE_CLINICS = new Map([["306014245", {"title": "Order of Malta Clinic of Northern California", "href": "https://www.orderofmaltaclinic.com/services/"}], ["306190383", {"title": "Hollywood Sunset Free Clinic", "href": "https://hsfreeclinic.org/about"}], ["306300230", {"title": "Lestonnac Free Clinic – Orange Main Clinic", "href": "https://www.lestonnacfreeclinic.org/medical"}], ["306384025", {"title": "San Francisco Free Clinic", "href": "https://sffc.org/primary-care"}], ["306384231", {"title": "Clinic by the Bay", "href": "https://www.clinicbythebay.org/services"}], ["306404079", {"title": "SLO Noor Clinic", "href": "https://www.slonoorfoundation.org/medical"}], ["306414089", {"title": "Samaritan House Free Clinic – San Mateo", "href": "https://samaritanhousesanmateo.org/service/health-dental/"}], ["306414104", {"title": "Samaritan House Free Clinic – Redwood City", "href": "https://samaritanhousesanmateo.org/service/health-dental/"}]]);
  // Only nine independently corroborated institutional CMS assister offices.
  const CMS_ENROLLMENT_OFFICES = new Map([["cms-flh-nav:983461", ["TX", "Health insurance enrollment help – Civic Heart Community Services (Houston)"]], ["cms-flh-nav:1067556", ["TX", "Health insurance enrollment help – Light & Salt Association (Houston)"]], ["cms-flh-nav:1904174", ["MI", "Health insurance enrollment help – Arab Community Center for Economic and Social Services (ACCESS) (Dearborn)"]], ["cms-flh-cac:990274", ["MI", "Health insurance enrollment help – District Health Department #10 (Manistee)"]], ["cms-flh-cac:990275", ["MI", "Health insurance enrollment help – District Health Department #10 (Ludington)"]], ["cms-flh-cac:990276", ["MI", "Health insurance enrollment help – District Health Department #10 (Hart)"]], ["cms-flh-cac:990278", ["MI", "Health insurance enrollment help – District Health Department #10 (Big Rapids)"]], ["cms-flh-cac:990282", ["MI", "Health insurance enrollment help – District Health Department #10 (Grayling)"]], ["cms-flh-cac:57551", ["MI", "Health insurance enrollment help – Health Department of Northwest Michigan (Bellaire)"]]]);
  const SERVICE_CMS_ENROLLMENT=Object.freeze({free:true,label:"serviceFree",scope:"serviceScopeEnrollmentHelp",note:"serviceCmsEnrollmentNote",href:"https://www.healthcare.gov/apply-and-enroll/get-help-applying/"});
  function serviceProfile(r){
    if(!r||!stableSource(r)||costConflict(r))return SERVICE_UNKNOWN;
    // Explicit, existing archive cohorts only. Mirrored in app/service_cost.py.
    // Use raw canonical category when available: a legacy UI alias must not
    // acquire a cost label that the backend's exact price filter would omit.
    const clean=value=>String(value??"").replace(/^[ \t\r\n\f\v]+|[ \t\r\n\f\v]+$/g,"");
    const type=clean(r.category??r.type).toLowerCase(),name=clean(r.title??r.name),
          source=clean(r.source_name??r.source),url=clean(r.source_url??r.sourceUrl),
          state=String(r.state||"").toUpperCase(),id=String(r.source_record_id);
    if(typeof r.source_record_id==="number"&&!Number.isSafeInteger(r.source_record_id))return SERVICE_UNKNOWN;
    if(!source||!name||retail.test(name)||!id||id.length>128||/[^!-~]/.test(id))return SERVICE_UNKNOWN;
    // IDHS public application offices and MA local intake, not benefit costs.
    if(type==="snap"&&state==="IL"&&source==="Illinois Department of Human Services"&&
       url==="https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5"&&/^Illinois DHS SNAP application office\b/i.test(name))return SERVICE_IL_SNAP;
    if(type==="utility"&&state==="MA"&&url==="https://www.mass.gov/info-details/learn-about-home-energy-assistance-heap"&&
       /\b(?:LIHEAP|HEAP|home energy assistance)\b/i.test(name)&&applicantOffice.test(name))return SERVICE_MA_HEAP;
    if(type==="benefits"&&source==="Social Security Administration"&&
       url==="https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html"&&
       /^Social Security field office[ 	]*[–-][ 	]*.+$/i.test(name)&&/^[A-Z0-9]{3}$/.test(id))return SERVICE_SSA;
    if(type==="jobs"&&source==="U.S. Department of Labor / Job Corps"&&
       url==="https://www.jobcorps.gov/api/location-search?query_type=get_all"&&
       /\bJob Corps\b/i.test(name)&&/^[0-9]+$/.test(id))return SERVICE_JOBCORPS;
    if(type==="wic"&&state==="NY"&&source==="New York State Department of Health"&&
       url==="https://health.data.ny.gov/Health/Women-Infants-and-Children-WIC-Program-Site-Inform/g4i5-r6zx"&&
       /^[0-9]{3}-[0-9]{2}$/.test(id))return SERVICE_NY_WIC;
    if(type==="wic"&&state==="TX"&&source==="Austin Public Health"&&
       url==="https://www.austintexas.gov/health/wic-locations"&&
       /\bWIC (?:Clinic|Center)\b/i.test(name)&&/^[a-z]+(?:-[a-z]+)*$/.test(id))return SERVICE_AUSTIN_WIC;
    if(type==="childcare"&&source==="HHS Administration for Children and Families / Office of Head Start"&&
       url==="https://www.arcgis.com/home/item.html?id=ce6b4b99b7644c54b52b70f15c8f9d11"&&
       /\b(?:Early )?Head Start\b/i.test(name)&&/^[0-9]+$/.test(id))return SERVICE_HEADSTART;
    if(type==="free-clinics"&&state==="CA"&&source==="California HCAI Licensed Healthcare Facility Listing"&&url==="https://publish.data.ca.gov/dataset/licensed-healthcare-facility-listing"){
      const entry=CA_FREE_CLINICS.get(id);
      if(entry&&entry.title===name)return Object.freeze({free:true,label:"serviceFreeEligible",scope:"serviceScopeFreeClinic",note:"serviceFreeClinicNote",href:entry.href});
    }
    if(type==="health-insurance-enrollment"&&source==="CMS HealthCare.gov Find Local Help"&&url==="https://data.healthcare.gov/dataset/3ddf85bc-f71b-4417-b271-410cbf9e0905"){
      const entry=CMS_ENROLLMENT_OFFICES.get(id);
      if(entry&&entry[0]===state&&entry[1]===name)return SERVICE_CMS_ENROLLMENT;
    }
    return SERVICE_UNKNOWN;
  }
  // Medical price context is not a verified individual fee and does not feed
  // the Free/Paid/Co-pay search predicate. Only exact existing HRSA/CareLink
  // program provenance qualifies for a named policy.
  const HRSA_CALL_GUIDE=Object.freeze({
    script:"Hello, I found your health center in the HRSA directory. I don't have insurance [or I can't afford care]. Could you screen me for your Sliding Fee Discount Program and help me schedule an appointment? What services and providers are available, what documents do you accept if I have no income, and what would I pay?",
    followup:"medicalHrsaCallFollowup",authority:"medicalHrsaAuthority",
    links:Object.freeze([
      Object.freeze({href:"https://bphc.hrsa.gov/compliance/compliance-manual/chapter9",label:"medicalHrsaChapter9"}),
      Object.freeze({href:"https://bphc.hrsa.gov/compliance/compliance-manual/chapter16",label:"medicalHrsaChapter16"})
    ])
  });
  const CARELINK_CALL_GUIDE=Object.freeze({
    script:"Hello, I am calling about CareLink at Cook County Health. Could I speak with a financial counselor to find out whether I qualify for a 30%, 50%, or 100% discount? What documents do I need, do I need an appointment, and what would I pay for the service I need?",
    followup:"medicalCareLinkCallFollowup",authority:null,
    links:Object.freeze([Object.freeze({href:"https://cookcountyhealth.org/carelink/",label:"medicalCareLinkOfficial"})])
  });
  const GENERAL_MEDICAL_CALL_GUIDE=Object.freeze({
    script:"Hello, I need medical care and I don't have insurance [or I can't afford care]. Do you see patients without insurance? Is there a financial assistance or sliding fee program? Could someone screen me for eligibility, explain what documents I need, and tell me the estimated cost before scheduling?",
    followup:"medicalGeneralCallFollowup",authority:null,links:Object.freeze([])
  });
  const LEGACY_HRSA_CALL_GUIDE=Object.freeze({
    script:"Hello, I found your clinic through a listing that references HRSA. Are you part of the HRSA Health Center Program, and do you offer a Sliding Fee Discount Program? I don't have insurance [or I can't afford care]. Can you explain eligibility, accepted documents if I have no income, appointment availability and my estimated cost?",
    followup:"medicalLegacyHrsaCallFollowup",authority:null,links:HRSA_CALL_GUIDE.links
  });
  const MEDICAL_GENERIC=Object.freeze({label:"serviceCostUnknownShort",note:"medicalCostVisible",detail:"medicalCostAsk",href:null,guide:GENERAL_MEDICAL_CALL_GUIDE});
  const MEDICAL_LEGACY_HRSA=Object.freeze({...MEDICAL_GENERIC,guide:LEGACY_HRSA_CALL_GUIDE});
  const MEDICAL_HRSA=Object.freeze({label:"medicalIncomeBasedFees",note:"medicalHrsaVisible",detail:"medicalHrsaAsk",href:"https://bphc.hrsa.gov/compliance/compliance-manual/chapter9",guide:HRSA_CALL_GUIDE});
  const MEDICAL_CARELINK=Object.freeze({label:"medicalCareLinkDiscount",note:"medicalCareLinkVisible",detail:"medicalCareLinkAsk",href:"https://cookcountyhealth.org/carelink/",guide:CARELINK_CALL_GUIDE});
  function medicalCostProfile(r){
    if(!r)return null;
    const category=String(r.category??r.type??"").trim().toLowerCase();
    const policy=profile(r);
    // Name the sliding-fee policy only for the exact archived HRSA project
    // source and stable BPS site ID; a generic agency homepage is insufficient.
    if(category==="medical"&&policy===programs.hrsa&&
       String(r.source_name??r.source??"").trim()==="HRSA Bureau of Primary Health Care – Health Center Service Delivery and Look-Alike Sites"&&
       String(r.source_url??r.sourceUrl??"").trim()==="https://data.hrsa.gov/DataDownload/DD_Files/Health_Center_Service_Delivery_and_LookAlike_Sites.csv"&&
       /^BPS-(?:H[0-9]{2}|LAL)-[0-9]{6}$/.test(String(r.source_record_id))&&
       String(r.source_record_id)===String(r.source_record_id).trim())return MEDICAL_HRSA;
    // A historical generic HRSA homepage reference is not enough to assert participation.
    // Give the caller a conditional screening question, retaining unknown pricing.
    if(category==="medical"&&policy===programs.hrsa)return MEDICAL_LEGACY_HRSA;
    if(["medical","financial","medical-financial-assistance"].includes(category)&&policy===programs.carelink)return MEDICAL_CARELINK;
    if(["medical","free-clinics","dental","mental-health","substance-use"].includes(category)||
       ["medical","free-clinics","dental","mental-health","substance-use"].includes(r.type))return MEDICAL_GENERIC;
    return null;
  }
  const api=Object.freeze({profile,serviceProfile,medicalCostProfile});
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.HelpMapCostGuidance=api;
})(typeof globalThis!=="undefined"?globalThis:this);
