/* Read-only, source-specific housing program labels. No private data or live vacancy claims. */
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
    if (!housingTypes.has(r.type)) return null;
    const verified = checkEntry(r, candidate);
    if (isHud(r)) {
      const [, , , mask, audience, active, assisted, phone] = verified || [];
      const names = verified && active === 1 ? maskKeys.filter(([bit]) => (mask & bit) !== 0).map(([,key])=>key) : [];
      return {
        names: names.length ? names : ["programHudAssisted"],
        description: "programHudDescription",
        cost: verified && active === 1 ? "programSubsidizedRent" : "programHudRentUnknown",
        audience: verified ? audienceKeys[audience] || "programEligibilityUnknown" : "programEligibilityUnknown",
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
  const api = Object.freeze({profile, lookup, isHud, normalizeAddress});
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.HelpMapHousingPrograms = api;
})(typeof window === "undefined" ? globalThis : window);
