"use strict";
const $ = (id) => document.getElementById(id);
const tiles = {
  AK:[1,1], ME:[12,1], WA:[2,2], ID:[3,2], MT:[4,2], ND:[5,2], MN:[6,2], WI:[7,2], MI:[8,2], VT:[10,2], NH:[11,2],
  OR:[2,3], NV:[3,3], WY:[4,3], SD:[5,3], IA:[6,3], IL:[7,3], IN:[8,3], OH:[9,3], NY:[10,3], MA:[11,3],
  CA:[2,4], UT:[3,4], CO:[4,4], NE:[5,4], MO:[6,4], KY:[7,4], WV:[8,4], PA:[9,4], NJ:[10,4], CT:[11,4], RI:[12,4],
  AZ:[3,5], NM:[4,5], KS:[5,5], AR:[6,5], TN:[7,5], VA:[8,5], MD:[9,5], DE:[10,5],
  HI:[1,6], OK:[5,6], LA:[6,6], MS:[7,6], AL:[8,6], NC:[9,6], SC:[10,6], DC:[11,6],
  TX:[5,7], GA:[9,7], FL:[10,8]
};
const nf = new Intl.NumberFormat("en-US");
const region = typeof Intl.DisplayNames === "function"
  ? new Intl.DisplayNames(["en"], {type:"region"}) : null;
const stateNames = {
  AK:"Alaska", AL:"Alabama", AR:"Arkansas", AZ:"Arizona", CA:"California", CO:"Colorado",
  CT:"Connecticut", DC:"District of Columbia", DE:"Delaware", FL:"Florida", GA:"Georgia", HI:"Hawaii",
  IA:"Iowa", ID:"Idaho", IL:"Illinois", IN:"Indiana", KS:"Kansas", KY:"Kentucky", LA:"Louisiana",
  MA:"Massachusetts", MD:"Maryland", ME:"Maine", MI:"Michigan", MN:"Minnesota", MO:"Missouri",
  MS:"Mississippi", MT:"Montana", NC:"North Carolina", ND:"North Dakota", NE:"Nebraska",
  NH:"New Hampshire", NJ:"New Jersey", NM:"New Mexico", NV:"Nevada", NY:"New York", OH:"Ohio",
  OK:"Oklahoma", OR:"Oregon", PA:"Pennsylvania", RI:"Rhode Island", SC:"South Carolina",
  SD:"South Dakota", TN:"Tennessee", TX:"Texas", UT:"Utah", VA:"Virginia", VT:"Vermont",
  WA:"Washington", WI:"Wisconsin", WV:"West Virginia", WY:"Wyoming"
};
const stateLabel = (code) => stateNames[code] || (region && /^[A-Z]{2}$/.test(code) ? region.of(code) : code);
let data = null;
let activeRequest = 0;
let selectedState = null;
const stagingHost = location.hostname === "staging.myhelpmap.com";
function text(tag, value) {
  const node = document.createElement(tag);
  node.textContent = value;
  return node;
}
const numeric = (value) => value === null ? "Not tracked" : nf.format(value);
function renderBreakdown() {
  if (!data) return;
  const grouping = $("breakdown").value;
  const labels = {state:"state or territory",category:"category",source:"source",field:"field presence"};
  $("table-title").textContent = "Nationwide counts by " + labels[grouping];
  const records = grouping === "field"
    ? Object.entries(data.coverage_fields).map(([label,count]) => ({label,count}))
    : data.breakdown[grouping];
  const mapped = new Map((data.mapped_breakdown?.[grouping] || []).map(item => [item.label, item.count]));
  const hasMapped = grouping !== "field" && Array.isArray(data.mapped_breakdown?.[grouping]);
  $("mapped-col").hidden = !hasMapped;
  const body = $("rows");
  body.replaceChildren();
  if (!records.length) {
    const line = document.createElement("tr");
    const cell = text("td","No matching records.");
    cell.colSpan = hasMapped ? 3 : 2;
    line.append(cell); body.append(line);
  }
  records.forEach(({label,count}) => {
    const line = document.createElement("tr");
    const header = text("th",grouping === "state" ? stateLabel(label) : label.replace(/_/g," "));
    header.scope = "row";
    line.append(header,text("td",nf.format(count)));
    if (hasMapped) line.append(text("td",nf.format(mapped.get(label) || 0)));
    body.append(line);
  });
}
function render() {
  const stats = [
    ["Resource records",numeric(data.total_resources)],
    ["With map coordinates",numeric(data.mapped_resources)],
    ["States and DC",numeric(data.states_and_dc_covered) + " / 51"],
    ["Cities (city + jurisdiction)",numeric(data.cities_covered)],
    ["County equivalents (approx.)",numeric(data.counties_covered)],
    ["Categories",numeric(data.categories_covered)],
    ["Named data sources",numeric(data.data_sources)],
    ["Unique organizations",numeric(data.unique_organizations)],
    ["Distinct resource titles (proxy)",numeric(data.distinct_resource_titles_proxy)],
    ["Verification dates recorded",numeric(data.verification_dates_recorded)],
    ["Published records",numeric(data.published_resources)],
    ["Pending review",["review","staging"].includes(data.scope) ? numeric(data.records_requiring_review) : "Admin view"],
    ["Duplicates removed",data.duplicate_records_removed === null ? "See import reports" : numeric(data.duplicate_records_removed)],
    ["Last recorded import",data.last_recorded_import || "Not recorded"],
    ["Field presence",data.field_completeness_percent === null ? "No records" : numeric(data.field_completeness_percent) + "%"]
  ];
  const metrics = $("metrics");
  metrics.replaceChildren();
  stats.forEach(([label,val]) => {
    const cell = document.createElement("div");
    cell.append(text("dt",label),text("dd",val));
    metrics.append(cell);
  });
  const stateData = data.mapped_breakdown?.state;
  const counts = new Map((stateData || data.breakdown.state).map((item) => [item.label,item.count]));
  const map = $("state-tiles");
  map.replaceChildren();
  Object.keys(tiles).sort().forEach((code) => {
    const amount = counts.get(code) || 0;
    const tile = text("button",code);
    tile.className = "tile"; tile.type = "button";
    tile.style.gridColumn = tiles[code][0]; tile.style.gridRow = tiles[code][1];
    tile.dataset.density = amount >= 100 ? "3" : amount >= 10 ? "2" : amount ? "1" : "0";
    const label = stateLabel(code) + ": " + nf.format(amount) + (stateData ? " mapped points" : " records");
    tile.setAttribute("aria-label",label);
    tile.setAttribute("aria-pressed",String(selectedState === code));
    tile.addEventListener("click",() => {
      selectedState = code;
      map.querySelectorAll(".tile").forEach(item => item.setAttribute("aria-pressed",String(item === tile)));
      $("selected-state").textContent = label;
    });
    map.append(tile);
  });
  $("selected-state").textContent = selectedState && tiles[selectedState]
    ? stateLabel(selectedState) + ": " + nf.format(counts.get(selectedState) || 0) + (stateData ? " mapped points" : " records")
    : "Choose a state to see its count.";
  $("public-mode").hidden = !["review","staging"].includes(data.scope);
  $("status").textContent = data.scope === "review"
    ? "Administrator view: includes drafts and published records. Drafts have not been released."
    : data.scope === "staging" ? "Closed Staging preview: published and map-eligible pending-review records. Not public release." : "Public view: published records only.";
  renderBreakdown();
}
async function load(token = "", publicOnly = false) {
  const request = ++activeRequest;
  $("status").textContent = "Loading coverage…";
  try {
    const res = await fetch("/api/v2/statistics" + (token ? "?scope=review" : stagingHost && !publicOnly ? "?scope=staging" : ""), {
      cache:"no-store", headers: token ? {"X-Admin-Token":token} : {}
    });
    if (!res.ok) throw new Error(res.status === 401 || res.status === 403 ? "Access was not authorized." : "Statistics are currently unavailable.");
    const stat = await res.json();
    if (request !== activeRequest) return;
    data = stat; render();
  } catch (error) {
    if (request !== activeRequest) return;
    $("status").textContent = error instanceof TypeError ? "Could not reach the statistics service." : error.message;
  }
}
$("breakdown").addEventListener("change",renderBreakdown);
$("public-mode").addEventListener("click",() => {
  data = null;
  ["state-tiles","rows","metrics"].forEach((id) => $(id).replaceChildren());
  $("public-mode").hidden = true;
  $("selected-state").textContent = "";
  selectedState = null;
  load("", true);
});
$("review-form").addEventListener("submit",(event) => {
  event.preventDefault();
  const token = $("review-token").value.trim();
  $("review-token").value = "";
  if (token) load(token);
});
load();

