/* Optional anonymous event counting. No raw payload, identifiers, URLs or locations. */
"use strict";
(() => {
  const consentKey = "helpmap-analytics-consent-v3";
  const previousConsentKey="helpmap-analytics-consent-v2";
  const allowedCategories = new Set(["all", "food", "jobs", "education", "tax-preparation", "utility", "clothing"]);
  const events = new Set(["map_view", "search_click", "category_select", "resource_detail_open",
    "resource_website_click", "resource_phone_click","filter_use","search_no_results","language_select","viewport_view","arrival_view","state_select"]);
  const allowedLanguages=new Set(["en","es","uk","ru"]);
  const allowedStates=new Set("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split(" "));
  const viewportBuckets=new Set(["compact","medium","large"]);
  const arrivalBuckets=new Set(["direct_unknown","internal","search","social","external_other"]);
  const searchHosts=new Set(["google.com","www.google.com","bing.com","www.bing.com","duckduckgo.com","search.yahoo.com"]);
  const socialHosts=new Set(["facebook.com","www.facebook.com","reddit.com","www.reddit.com","linkedin.com","www.linkedin.com","instagram.com","www.instagram.com","x.com","twitter.com"]);
  function arrivalBucket(){
    try{
      if(!document.referrer)return "direct_unknown";
      const u=new URL(document.referrer);
      if(u.origin===location.origin)return "internal";
      if(searchHosts.has(u.hostname))return "search";
      if(socialHosts.has(u.hostname))return "social";
      return "external_other";
    }catch{return "external_other";}
  }
  function viewportBucket(){return matchMedia("(max-width: 820px)").matches?"compact":matchMedia("(max-width: 1200px)").matches?"medium":"large";}
  const counts = new Map();
  const yes = document.getElementById("analytics-consent-yes");
  const no = document.getElementById("analytics-consent-no");
  const status = document.getElementById("analytics-consent-status");
  let enabled = false, consent = false, controller = null, timer = null, viewed = false;
  const preference = () => { try { return localStorage.getItem(consentKey); } catch { return null; } };
  const priorPreference=()=>{try{return localStorage.getItem(previousConsentKey);}catch{return null;}};
  const savePreference = value => { try {
    // Stop older open tabs using the preceding consent version. Its aggregate
    // history remains under the previous terms; no new context without v3 opt-in.
    localStorage.setItem(previousConsentKey,"no");
    localStorage.setItem(consentKey, value);
  } catch { /* memory-only consent */ } };
  const tr = key => window.HelpMapI18n?.t(key) || key;
  const update = () => {
    yes.disabled = !enabled || consent;
    no.disabled = !consent && preference() !== "yes" && priorPreference()!=="yes";
    status.textContent = !enabled ? (tr("analyticsUnavailable") + (preference() === "yes" || priorPreference()==="yes" ? " " + tr("analyticsClearSaved") : "")) :
      consent ? tr("analyticsOn") : tr("analyticsOff");
  };

  function record(event, category = "all") {
    if (!enabled || !consent || !events.has(event) || navigator.webdriver===true) return;
    let dim="all";
    if(event==="category_select")dim=allowedCategories.has(category)?category:"other";
    else if(event==="language_select"){if(!allowedLanguages.has(category))return;dim=category;}
    else if(event==="viewport_view"){if(!viewportBuckets.has(category))return;dim=category;}
    else if(event==="arrival_view"){if(!arrivalBuckets.has(category))return;dim=category;}
    else if(event==="state_select"){if(!allowedStates.has(category))return;dim=category;}
    const queued = [...counts.values()].reduce((sum,value) => sum + value, 0);
    if (queued >= 50) return; // Bound memory; do not queue raw or durable event records.
    const key = event + "|" + dim;
    counts.set(key, (counts.get(key) || 0) + 1);
    if (queued + 1 >= 20) void flush();
  }
  async function flush() {
    if (!enabled || !consent || controller || !counts.size) return;
    const entries=[...counts.entries()].slice(0,16);
    const batch = entries.map(([key,count]) => {
      const [event,category] = key.split("|");
      return {event,category,count};
    });
    for(const [key] of entries)counts.delete(key); // Best effort, no replay or persistent queue.
    const pending = new AbortController();
    controller = pending;
    try {
      await fetch("/api/v2/analytics/batch", {
        method: "POST", credentials: "omit", cache: "no-store", referrerPolicy:"no-referrer",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({counts:batch}), signal:pending.signal
      });
    } catch { /* Analytics must never disrupt help search. */ }
    finally {
      if (controller === pending) controller = null;
    }
  }
  function begin() {
    if (!enabled || consent) return;
    consent = true;
    if (!viewed) {
      viewed = true;
      record("map_view");
      record("viewport_view",viewportBucket());
      record("arrival_view",arrivalBucket());
    }
    if (timer === null) timer = setInterval(flush, 15000);
    update();
  }
  function stop() {
    consent = false;
    counts.clear();
    if (timer !== null) { clearInterval(timer); timer = null; }
    controller?.abort();
    controller = null;
    update();
  }

  document.addEventListener("helpmap:languagechange", event => {update(); record("language_select",event.detail?.language);});
  yes.addEventListener("click", () => { savePreference("yes"); begin(); });
  no.addEventListener("click", () => { savePreference("no"); stop(); });
  window.addEventListener("storage", event => {
    if (event.key === consentKey) {
      if (event.newValue === "yes") begin(); else stop();
    }
  });
  window.addEventListener("pagehide", () => {
    // No unload beacon: never send queued data after consent/session context disappears.
    stop();
  });
  window.addEventListener("pageshow", event => {
    if (event.persisted && enabled && preference() === "yes") begin();
  });
  document.addEventListener("click", event => {
    if (!consent || !event.isTrusted || !(event.target instanceof Element)) return;
    const target = event.target;
    const category = target.closest(".category-btn,[data-housing],[data-medical]");
    if (category) record("category_select", category.dataset.type || category.dataset.housing || category.dataset.medical || "other");
    if (target.closest("#findResources")) record("search_click");
    if (target.closest("#multiCategories,#resetFilters,#searchThisArea,#nationalOverview")) record("filter_use");
    if (target.closest("#detailCard a[href^='tel:']")) record("resource_phone_click");
    if (target.closest('#detailCard a[data-i18n="openWebsite"],#detailCard a[data-i18n="programHudWebsite"]')) record("resource_website_click");
  }, true);
  // Only this allowlisted aggregate event can be called by the map detail renderer.
  window.HelpMapAnalytics = {detailOpened: () => record("resource_detail_open"), emptySearch:()=>record("search_no_results"),filterUsed:()=>record("filter_use"),stateSelected:code=>record("state_select",code)};
  fetch("/api/v2/analytics/config", {credentials:"omit",cache:"no-store",referrerPolicy:"no-referrer"})
    .then(response => response.ok ? response.json() : null)
    .then(data => {
      enabled = data?.enabled === true;
      if (enabled && preference() === "yes") begin();
      else update();
    }).catch(update);
})();
