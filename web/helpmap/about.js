/* Read-only About: a single aggregate request, no map or search storage. */
"use strict";
(()=>{
  const $=id=>document.getElementById(id),i18n=window.HelpMapI18n;
  const staging=location.origin==="https://staging.myhelpmap.com";
  $("coverageAdminLink").hidden=!staging;$("swaggerLink").hidden=!staging;
  const cameFromMap=(()=>{try{const u=new URL(document.referrer);return u.origin===location.origin&&["/","/web/helpmap/index.html"].includes(u.pathname);}catch{return false;}})();
  $("aboutBack").addEventListener("click",e=>{
    if(cameFromMap&&history.length>1&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!e.altKey){e.preventDefault();history.back();}
  });
  let data=null,failed=false;
  function render(){
    const t=i18n.t;
    $("aboutTotal").textContent=data?i18n.number(data.mapped_resources):"—";
    const status=$("aboutCoverageStatus");status.removeAttribute("data-i18n");
    status.textContent=data?(staging&&data.scope==="staging"?t("stagingCoverageMeta",{published:i18n.number(data.published_resources),pending:i18n.number(data.pending_resources),states:i18n.number(data.states_and_dc_covered)}):t("coverageMeta",{published:i18n.number(data.total_resources),states:i18n.number(data.states_and_dc_covered)})):t(failed?"coverageUnavailable":"coverageLoading");
  }
  document.addEventListener("helpmap:languagechange",render);
  fetch("/api/v2/statistics"+(staging?"?scope=staging":""),{cache:"no-store",credentials:staging?"same-origin":"omit",referrerPolicy:"no-referrer"})
    .then(r=>{if(!r.ok)throw Error("unavailable");return r.json();})
    .then(r=>{const keys=["mapped_resources","total_resources","states_and_dc_covered"];
      if(staging&&r.scope==="staging")keys.push("published_resources","pending_resources");
      if(!keys.every(k=>Number.isSafeInteger(r[k])&&r[k]>=0))throw Error("invalid");
      data=r;render();
    }).catch(()=>{failed=true;render();});
})();
