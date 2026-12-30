"use strict";
const $ = id => document.getElementById(id);
const i18n = window.HelpMapI18n;
const t = (key, params) => i18n.t(key, params);

const dimensions = {
  architecture:"reviewsDimArchitecture", data_quality:"reviewsDimDataQuality",
  performance:"reviewsDimPerformance", scalability:"reviewsDimScalability",
  security:"reviewsDimSecurity", privacy:"reviewsDimPrivacy",
  accessibility:"reviewsDimAccessibility", user_experience:"reviewsDimUX",
  practical_value:"reviewsDimValue", public_benefit:"reviewsDimBenefit"
};
const categories = {
  jobs:"reviewsCatJobs", education:"reviewsCatEducation", legal:"reviewsCatLegal",
  housing:"reviewsCatHousing", food:"reviewsCatFood", clothing:"reviewsCatClothing",
  refugee:"reviewsCatRefugee", "rental-assistance":"reviewsCatRental",
  "emergency-shelter":"reviewsCatShelter", snap:"reviewsCatSNAP", wic:"reviewsCatWIC",
  "tax-preparation":"reviewsCatTax", utility:"reviewsCatUtility",
  financial:"reviewsCatFinancial", transportation:"reviewsCatTransport",
  disability:"reviewsCatDisability", medical:"reviewsCatMedical",
  "affordable-housing":"catAffordableHousing", "free-clinics":"catFreeClinics",
  "medical-financial-assistance":"catMedicalFinancial", "health-insurance-enrollment":"catInsuranceEnrollment",
  dental:"catDental", veterans:"catVeterans", benefits:"catBenefits", other:"reviewsCatOther"
};
const expertFields = {
  role:"reviewsRoleCard", organization:"reviewsOrganization",
  qualifications:"reviewsQualificationCard", review_date:"reviewsDate",
  project_version:"reviewsVersion", method:"reviewsMethod", independence:"reviewsIndependence",
  conflicts:"reviewsConflictCard", shortcomings:"reviewsShortcomingCard",
  recommendations:"reviewsRecommendationCard"
};
const verificationLabels = {
  identity:"reviewsIdentityVerified", credentials:"reviewsCredentialsVerified",
  independence:"reviewsIndependenceVerified", interaction:"reviewsInteractionConfirmed",
  outcome:"reviewsOutcomeConfirmed"
};
const independenceValues = {"independent":"reviewsIndependent","not_independent":"reviewsNotIndependent","unspecified":"reviewsPreferNot"};
const translatedEnum = (labels,value) => Object.hasOwn(labels,value) ? t(labels[value]) : value;

// Only fixed interface labels use data-i18n; form values and authored content are never translated.
for (const [key,label] of Object.entries(dimensions)) {
  const box=document.createElement("div"),l=document.createElement("label"),s=document.createElement("select");
  l.dataset.i18n=label;l.textContent=t(label);l.htmlFor="d_"+key;s.id=l.htmlFor;
  for (const v of ["",1,2,3,4,5]) {
    const o=document.createElement("option");o.value=v;
    if (v==="") o.dataset.i18n="reviewsNotAssessed";
    o.textContent=v||t("reviewsNotAssessed");s.append(o);
  }
  box.append(l,s);$("ratings").append(box);
}

function sync() {
  const expert=$("kind").value==="expert";
  $("expertFields").hidden=!expert;$("communityFields").hidden=expert;
  for (const id of ["reviewDate","projectVersion","method"]) $(id).required=expert;
  $("identityConsent").disabled=!$("publicConsent").checked;
  if ($("identityConsent").disabled) $("identityConsent").checked=false;
  $("identityFields").hidden=!$("identityConsent").checked;
  $("name").required=$("identityConsent").checked;
  $("professionalIdentity").hidden=!expert;
}
const params=new URLSearchParams(location.search);
const requestedIds=params.getAll("resource_id"),scopedResource=requestedIds.length>0;
const requested=requestedIds[0];
const resourceId=requestedIds.length===1&&params.get("kind")!=="expert"&&/^[1-9][0-9]*$/.test(requested||"")&&Number.isSafeInteger(Number(requested))?Number(requested):null;
const requestedKind=scopedResource?"community":params.get("kind");
function renderHeading() {
  const key=requestedKind==="expert"?"reviewsExpertHeading":requestedKind==="community"?"reviewsCommunityHeading":"reviewsHeading";
  $("reviewHeading").dataset.i18n=key;$("reviewHeading").textContent=t(key);
  document.title="HelpMap | "+t(key);
}
function applyRequestedKind() {
  if (requestedKind==="expert"||requestedKind==="community") {
    $("kind").value=requestedKind;$("filter").value=requestedKind;
    $("kind").hidden=true;$("kindLabel").hidden=true;
  }
  if(scopedResource){
    $("filter").hidden=true;$("filterLabel").hidden=true;
    $("reviewForm").hidden=!resourceId;
  }
  renderHeading();
}
applyRequestedKind();
// A scoped resource review is not the general Community section.
if(!scopedResource&&(requestedKind==="community"||requestedKind==="expert")){
  const link=document.querySelector?.(requestedKind==="community"?".hm-nav-community":".hm-nav-professional");
  if(link&&link.tagName==="A"){
    const current=document.createElement("span");current.className=link.className;
    current.setAttribute("aria-current","page");
    const label=link.querySelector("span[data-i18n]");
    if(label){
      const wrapped=document.createElement("span");wrapped.className="hm-nav-current-label";
      const badge=document.createElement("small");badge.dataset.i18n="navCurrentPage";badge.textContent=t("navCurrentPage");
      label.replaceWith(wrapped);wrapped.append(label,badge);
    }
    current.append(...link.childNodes);link.replaceWith(current);
  }
}
for (const id of ["kind","publicConsent","identityConsent"]) $(id).addEventListener("change",sync);
sync();

function renderResourceContext() {
  $("resourceContext").hidden=!resourceId;
  $("resourceContext").textContent=resourceId?t("reviewsResourceContext",{id:resourceId}):"";
  $("resourceScopeNotice").hidden=!scopedResource||!!resourceId;
  $("resourceScopeNotice").textContent=t("reviewsResourceUnavailable");
}
renderResourceContext();

let lastSubmission=null,submitStatusKey=null;
const val=id=>$(id).value.trim(),boolean=id=>val(id)===""?null:val(id)==="true";
function renderSubmitStatus() { $("submitStatus").textContent=submitStatusKey?t(submitStatusKey):""; }
function setSubmitStatus(key) { submitStatusKey=key;renderSubmitStatus(); }

$("reviewForm").addEventListener("submit",async e=>{
  e.preventDefault();
  if(scopedResource&&!resourceId)return;
  const form=e.target,btn=form.querySelector("button[type=submit]"),expert=val("kind")==="expert",identity=$("identityConsent").checked;
  btn.disabled=true;setSubmitStatus("reviewsSubmitting");
  const p={kind:val("kind"),text:val("text"),public_consent:$("publicConsent").checked,identity_consent:identity};
  if (expert) {
    Object.assign(p,{evidence_use_consent:$("evidenceUseConsent").checked,review_date:val("reviewDate"),project_version:val("projectVersion"),
      method:val("method"),independence:val("independence"),conflicts:val("conflicts"),shortcomings:val("shortcomings"),
      recommendations:val("recommendations"),dimensions:{}});
    for (const k of Object.keys(dimensions)) if (val("d_"+k)) p.dimensions[k]=Number(val("d_"+k));
  } else {
    Object.assign(p,{resource_id:resourceId,rating:val("rating")?Number(val("rating")):null,category:val("category")||null,
      found:boolean("found"),received_help:boolean("received")});
  }
  if (identity) {
    p.name=val("name");
    if (expert) Object.assign(p,{role:val("role"),organization:val("org"),profile:val("profile"),qualifications:val("qualifications")});
  }
  const key=JSON.stringify(p);
  if (!lastSubmission||lastSubmission.key!==key) lastSubmission={key,id:crypto.randomUUID()};
  p.submission_id=lastSubmission.id;
  try {
    const r=await fetch("/api/v2/reviews",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(p)});
    if (!r.ok) {
      setSubmitStatus(r.status===409?"reviewsDuplicate":r.status===429?"reviewsRateLimit":"reviewsInvalid");return;
    }
    setSubmitStatus("reviewsThankYou");form.reset();lastSubmission=null;applyRequestedKind();sync();
  } catch {
    setSubmitStatus("reviewsSubmissionUnavailable");
  } finally {
    btn.disabled=false;
  }
});

let cursor=null,generation=0,renderedReviews=[],resultsState="loading";
function line(article,label,value) {
  if (value===null||value===undefined||value==="") return;
  const p=document.createElement("p");p.textContent=label+": "+value;article.append(p);
}
const answer = value => value===true?t("reviewsYes"):value===false?t("reviewsNo"):null;
function review(x) {
  const a=document.createElement("article"),h=document.createElement("h3");
  h.textContent=t(x.kind==="expert"?"reviewsCardExpert":"reviewsCardCommunity")+" — "+(x.name||t("reviewsAnonymous"));
  a.append(h);
  line(a,t("reviewsResource"),x.resource_id?"#"+x.resource_id:null);
  line(a,t("reviewsRating"),x.rating?x.rating+"/5":null);
  line(a,t("reviewsReview"),x.text);
  line(a,t("reviewsCategory"),translatedEnum(categories,x.category));
  line(a,t("reviewsFound"),answer(x.found));
  line(a,t("reviewsReceived"),answer(x.received_help));
  if (x.kind==="expert") {
    for (const [k,label] of Object.entries(expertFields)) {
      line(a,t(label),k==="independence"?translatedEnum(independenceValues,x[k]):x[k]);
    }
    for (const [k,v] of Object.entries(x.dimensions||{})) line(a,translatedEnum(dimensions,k),v+"/5");
    if (x.profile&&/^https:\/\/(?:www\.)?(?:linkedin\.com\/in|github\.com)\/[a-zA-Z0-9_.-]+\/?$/.test(x.profile)) {
      const l=document.createElement("a");l.href=x.profile;l.rel="noopener noreferrer";l.textContent=t("reviewsProfessionalProfile");a.append(l);
    }
  }
  const checks=Object.keys(verificationLabels).filter(k=>x.verification?.[k]===true).map(k=>t(verificationLabels[k]));
  line(a,t("reviewsVerification"),checks.length?checks.join("; "):t("reviewsNotVerified"));
  return a;
}
function renderResults() {
  const box=$("results");
  if (resultsState==="loading") {box.textContent=t("reviewsLoading");return;}
  if (resultsState==="empty") {box.textContent=t("reviewsEmpty");return;}
  if (resultsState==="error") {box.textContent=t("reviewsUnavailable");return;}
  box.replaceChildren(...renderedReviews.map(review));
}
async function load(reset) {
  const request=++generation;
  if (reset) {cursor=null;renderedReviews=[];resultsState="loading";renderResults();}
  $("more").disabled=true;
  if(scopedResource&&!resourceId){
    resultsState="empty";renderResults();$("more").hidden=true;return;
  }
  try {
    const q=new URLSearchParams({limit:"30"});
    if (scopedResource){q.set("kind","community");q.set("resource_id",resourceId);}
    else if (val("filter")) q.set("kind",val("filter"));
    if (cursor) q.set("before",cursor);
    const r=await fetch("/api/v2/reviews?"+q);
    if (!r.ok) throw Error();
    const data=await r.json();
    if (request!==generation) return;
    renderedReviews.push(...(scopedResource?data.items.filter(row=>row.kind==="community"&&row.resource_id===resourceId):data.items));
    resultsState=renderedReviews.length?"data":"empty";renderResults();
    cursor=data.items.at(-1)?.id||cursor;$("more").hidden=data.items.length<30;
  } catch {
    if (request===generation) {resultsState="error";renderResults();}
  } finally {
    if (request===generation) $("more").disabled=false;
  }
}

// Changing language rerenders only fixed text from cached responses; no new API request,
// payload, filter change, reset, or consent toggle is triggered.
document.addEventListener("helpmap:languagechange",()=>{
  renderHeading();renderResourceContext();renderSubmitStatus();renderResults();
});
$("filter").addEventListener("change",()=>load(true));
$("more").addEventListener("click",()=>load(false));
load(true);
