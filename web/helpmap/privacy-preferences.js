/* About-only privacy preferences. This module does not collect or send events. */
"use strict";
(() => {
  if (document.documentElement.dataset.hmPage !== "about") return;
  const byId=id=>document.getElementById(id);
  const panel=byId("analytics-privacy");
  if(!panel)return;
  const keys={aggregate:"helpmap-analytics-consent-v3",legacy:"helpmap-analytics-consent-v2",visit:"helpmap-visit-metrics-v1-consent"};
  const controls={
    aggregate:{yes:byId("analytics-consent-yes"),no:byId("analytics-consent-no"),status:byId("analytics-consent-status"),enabled:false},
    visit:{yes:byId("visit-consent-yes"),no:byId("visit-consent-no"),status:byId("visit-consent-status"),enabled:false}
  };
  const get=key=>{try{return localStorage.getItem(key);}catch{return null;}};
  const set=(key,value)=>{try{localStorage.setItem(key,value);}catch{}};
  const tr=key=>window.HelpMapI18n?.t(key)||key;
  function render(){
    for(const [type,c] of Object.entries(controls)){
      const saved=get(keys[type])==="yes";
      const revoke=saved||(type==="aggregate"&&get(keys.legacy)==="yes");
      c.yes.disabled=!c.enabled||saved;
      c.no.disabled=!revoke;
      c.status.removeAttribute("data-i18n");
      c.status.textContent=!c.enabled?(tr("analyticsUnavailable")+(revoke?" "+tr("analyticsClearSaved"):"")):
        tr(type==="aggregate"?(saved?"analyticsOn":"analyticsOff"):(saved?"visitMetricsOn":"visitMetricsOff"));
    }
  }
  controls.aggregate.yes.addEventListener("click",()=>{if(!controls.aggregate.enabled)return;set(keys.legacy,"no");set(keys.aggregate,"yes");render();});
  controls.aggregate.no.addEventListener("click",()=>{set(keys.legacy,"no");set(keys.aggregate,"no");set(keys.visit,"no");render();});
  controls.visit.yes.addEventListener("click",()=>{if(!controls.visit.enabled)return;set(keys.visit,"yes");render();});
  controls.visit.no.addEventListener("click",()=>{set(keys.visit,"no");render();});
  document.addEventListener("helpmap:languagechange",render);
  window.addEventListener("storage",e=>{if(e.key===null||Object.values(keys).includes(e.key))render();});
  window.addEventListener("pageshow",render);
  let requested=false;
  function getConfig(){
    if(requested||!panel.open)return;
    requested=true;
    const paths={aggregate:"/api/v2/analytics/config"};
    if(location.origin==="https://staging.myhelpmap.com")paths.visit="/api/v2/visit-metrics/config";
    for(const [type,path] of Object.entries(paths)){
      fetch(path,{credentials:"omit",cache:"no-store",referrerPolicy:"no-referrer"})
        .then(r=>r.ok?r.json():null).then(data=>{controls[type].enabled=data?.enabled===true;render();}).catch(()=>{render();});
    }
  }
  panel.addEventListener("toggle",getConfig);
  render();getConfig();
})();
