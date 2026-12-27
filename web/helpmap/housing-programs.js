/* Read-only, source-specific program labels. No inferred local eligibility or availability. */
(function(root) {
  const awaiting = new Map();
  const housingTypes = new Set(["shelter", "affordable-housing", "emergency-shelter", "rental-assistance"]);
  const source = "HUD Multifamily Properties - Assisted";
  const sourcePath = "https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0";
  const maskKeys = [[1,"programSection8"],[2,"programSection202"],[4,"programSection811"],[8,"programSection515"]];
  const audienceKeys = {elderly:"programOlderAdults",disabled:"programDisability",family:"programFamilies"};
  const normalizeAddress = value => String(value ?? "").toUpperCase().replace(/[^A-Z0-9]/g,"");
  function isHud(r) {
    return r.type === "affordable-housing" && r.source === source &&
      r.sourceUrl === sourcePath && /^\d{9}$/.test(String(r.source_record_id ?? ""));
  }
  function checkEntry(r, candidate) {
    if (!isHud(r) || !Array.isArray(candidate) || candidate.length !== 8) return null;
    const [state,zip,address,mask,audience,active,assisted,phone] = candidate;
    if (state !== String(r.state ?? "").trim().toUpperCase() || zip !== r.zip ||
        address !== normalizeAddress(r.address) || !Number.isInteger(mask) || mask < 0 || mask > 15 ||
        !["elderly","disabled","family","other"].includes(audience) || (active !== 0 && active !== 1) ||
        (assisted !== null && (!Number.isSafeInteger(assisted) || assisted < 0)) ||
        (phone !== null && (typeof phone !== 'string' || !/^[2-9]\d{2}[2-9]\d{6}$/.test(phone)))) return null;
    return candidate;
  }
  function profile(r, candidate) {
    if (!housingTypes.has(r.type)) return serviceProfile(r);
    const verified = checkEntry(r, candidate);
    if (isHud(r)) {
      const [, , , mask, audience, active, assisted, phone] = verified || [];
      const names = verified && active === 1 ? maskKeys.filter(([bit]) => (mask & bit) !== 0).map(([,key])=>key) : [];
      return {
        names: names.length ? names : ["programHudAssisted"],
        description: "programHudDescription",
        cost: verified && active === 1 ? "programSubsidizedRent" : "programHudRentUnknown",
        audience: verified ? audienceKeys[audience] || "programEligibilityUnknown" : "programEligibilityUnknown",
        requirements: names.includes("programSection202") ? "programSection202Requirements" : null,
        application: "programApplyProperty", caution: "programAvailabilityUnknown",
        link: "https://www.hud.gov/hud-partners/multifamily-programs",
        assisted: verified && active === 1 ? assisted : null,
        phone: verified && phone && !r.phone ? phone : null
      };
    }
    const generic = {
      "affordable-housing": ["programAffordableHousing","programAffordableDescription","programCostUnknown","programApplyProperty","programAvailabilityUnknown"],
      "emergency-shelter": ["programEmergencyShelter","programShelterDescription","programCostUnknown","programContactShelter","programBedUnknown"],
      "rental-assistance": ["programRentalHelp","programRentalDescription","programFinancialAid","programApplyAssistance","programFundingUnknown"],
      shelter: ["programHousingReferral","programReferralDescription","programCostUnknown","programApplyAssistance","programAvailabilityUnknown"]
    }[r.type];
    return {names:[generic[0]],description:generic[1],cost:generic[2],audience:"programEligibilityUnknown",application:generic[3],caution:generic[4]};
  }
  const categoryNames = Object.freeze({
    food:"catFood", medical:"catMedical", legal:"catLegal", jobs:"catJobs",
    clothing:"catClothing", wic:"catWic", "mental-health":"catMentalHealth",
    "substance-use":"catSubstanceUse", dental:"catDental", refugee:"catRefugee",
    childcare:"catChildcare", snap:"catSnap", utility:"catUtility",
    transportation:"catTransportation", education:"catEducation", financial:"catFinancial",
    "tax-preparation":"catTaxPreparation", veterans:"catVeterans", disability:"catDisability",
    "domestic-violence":"catDomesticViolence", benefits:"catBenefits"
  });
  const shared = {cost:"programCostUnknown", audience:"programEligibilityUnknown",
    application:"programApplyAssistance", caution:"programServiceUnknown"};
  function sourced(r, category, name, url) {
    return r.type === category && r.source === name && r.sourceUrl === url;
  }
  function serviceProfile(r) {
    const generic = { ...shared, names:[categoryNames[r.type] || "programUnspecified"], description:"programGenericDescription" };
    const hrsa = ["HRSA Health Center Service Delivery and Look-Alike Sites",
      "HRSA Bureau of Primary Health Care – Health Center Service Delivery and Look-Alike Sites"];
    const hrsaUrls = ["xlsx","csv"].map(ext=>"https://data.hrsa.gov/DataDownload/DD_Files/Health_Center_Service_Delivery_and_LookAlike_Sites."+ext);
    if (["medical","dental","mental-health","substance-use"].includes(r.type) &&
      hrsa.includes(r.source) && hrsaUrls.includes(r.sourceUrl)) {
      return {...shared,names:["programHRSA"],description:"programHRSADescription",cost:"programReducedCost",
        audience:"programHRSAEligibility",requirements:"programHRSAIncome",application:"programAskClinic",
        link:"https://bphc.hrsa.gov/compliance/compliance-manual/chapter9"};
    }
    if (sourced(r,"jobs","U.S. Department of Labor / Job Corps","https://www.jobcorps.gov/api/location-search?query_type=get_all")) {
      return {...shared,names:["programJobCorps"],description:"programJobCorpsDescription",cost:"programNoCostEligible",
        audience:"programJobCorpsAge",requirements:"programJobCorpsEligibility",link:"https://enrollmenthelp.jobcorps.gov/hc/en-us/articles/38111853723917-Am-I-eligible-for-Job-Corps"};
    }
    if (sourced(r,"wic","New York State Department of Health","https://health.data.ny.gov/Health/Women-Infants-and-Children-WIC-Program-Site-Inform/g4i5-r6zx")) {
      return {...shared,names:["catWic"],description:"programWicDescription",cost:"programBenefitEligible",
        audience:"programWicAudience",requirements:"programWicEligibility",link:"https://www.health.ny.gov/prevention/nutrition/wic/eligibility.htm"};
    }
    if (sourced(r,"childcare","HHS Office of Head Start — Service Location Dataset","https://headstart.gov/about-us/article/head-start-service-location-datasets")) {
      return {...shared,names:["programHeadStart"],description:"programHeadStartDescription",cost:"programNoCostEligible",
        audience:"programHeadStartAudience",requirements:"programHeadStartEligibility",link:"https://headstart.gov/how-apply"};
    }
    if (sourced(r,"benefits","Social Security Administration","https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html")) {
      return {...shared,names:["programSSA"],description:"programSSADescription",audience:"programEligibilityUnknown",
        link:"https://www.ssa.gov/benefits/"};
    }
    if (sourced(r,"legal","U.S. DOJ EOIR Pro Bono Legal Service Providers","https://www.justice.gov/eoir/list-pro-bono-legal-service-providers")) {
      return {...shared,names:["programEOIR"],description:"programEOIRDescription",cost:"programProBono",link:r.sourceUrl};
    }
    if (sourced(r,"tax-preparation","Community Action Partnership of Kern","https://www.capk.org/programs/locations-hours/") ||
      sourced(r,"tax-preparation","Montgomery County Community Action Development Commission","https://www.cadcom.org/vita")) {
      return {...shared,names:["programVITA"],description:"programVITADescription",cost:"programNoCostEligible",
        requirements:"programVITAEligibility",link:"https://www.irs.gov/individuals/free-tax-return-preparation-for-qualifying-taxpayers"};
    }
    return generic;
  }
  // Only exact, existing named public programs get an official qualification
  // link. This opens the administering agency's own site, never asks HelpMap
  // visitors for income, citizenship, SSN, or other eligibility inputs.
  function qualification(r){
    if(!r)return null;
    const named=serviceProfile(r).names[0];
    const urlByProgram={
      programJobCorps:"https://enrollmenthelp.jobcorps.gov/hc/en-us/articles/38111853723917-Am-I-eligible-for-Job-Corps",
      programSSA:"https://www.ssa.gov/prepare/check-eligibility-for-benefits",
      programHeadStart:"https://headstart.gov/how-apply",
      programVITA:"https://www.irs.gov/individuals/free-tax-return-preparation-for-qualifying-taxpayers"
    };
    if(named==="programHRSA")return {href:"https://bphc.hrsa.gov/compliance/compliance-manual/chapter9",label:"qualifySlidingFees"};
    if(Object.hasOwn(urlByProgram,named))return {href:urlByProgram[named],label:"qualifyOfficial"};
    if(named==="catWic"&&sourced(r,"wic","New York State Department of Health","https://health.data.ny.gov/Health/Women-Infants-and-Children-WIC-Program-Site-Inform/g4i5-r6zx"))
      return {href:"https://www.health.ny.gov/prevention/nutrition/wic/eligibility.htm",label:"qualifyOfficial"};
    if(r.type==="snap"&&r.state==="IL"&&r.source==="Illinois Department of Human Services"&&
      r.sourceUrl==="https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5"&&/^Illinois DHS SNAP application office\b/i.test(r.name||r.title||"")&&String(r.source_record_id||"").trim())
      return {href:"https://fscalc.dhs.illinois.gov/FSCalc/",label:"qualifyEstimate"};
    if(root.HelpMapCostGuidance?.eligibilityProfile?.(r)?.href==="https://cookcountyhealth.org/carelink/")
      return {href:"https://cookcountyhealth.org/carelink/",label:"qualifyCareLink"};
    return null;
  }
  async function lookup(r, fetcher = root.fetch?.bind(root)) {
    if (!isHud(r) || !fetcher) return null;
    const id = String(r.source_record_id);
    const shard = id.at(-1);
    if (!awaiting.has(shard)) {
      awaiting.set(shard, fetcher("./program-data/hud-"+shard+".json")
        .then(response => { if (!response.ok) throw Error("HUD metadata unavailable"); return response.json(); })
        .catch(() => { awaiting.delete(shard); return null; }));
    }
    const data = await awaiting.get(shard);
    if (!data || !Object.hasOwn(data, id)) return null;
    return checkEntry(r, data[id]);
  }
  const api = Object.freeze({profile, lookup, isHud, normalizeAddress, qualification});
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.HelpMapHousingPrograms = api;
})(typeof window === "undefined" ? globalThis : window);
