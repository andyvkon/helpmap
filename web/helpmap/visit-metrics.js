/* Optional Stage-only, separate coarse UX observations. No inputs or URLs ever sent. */
"use strict";
(() => {
  if (location.origin !== "https://staging.myhelpmap.com" || navigator.webdriver === true) return;
  const pages={index:"map",resource:"resource",favorites:"favorites",roadmap:"roadmap",impact:"impact",reviews:"reviews",services:"services",statistics:"statistics",partnership:"partnership"};
  const page=pages[location.pathname.split("/").pop()?.replace(".html","")];
  if (!page) return;
  // Unconsented non-map pages do not send even the optional config request.
  if(page!=="map"){try{if(localStorage.getItem("helpmap-visit-metrics-v1-consent")!=="yes")return;}catch{return;}}
  const pref="helpmap-visit-metrics-v1-consent", session="helpmap-visit-metrics-v1-tab";
  let allowed=false, enabled=false, heartbeatTimer=null, flushTimer=null, token=null, lastActive=0, lastSent=0;
  let counts=new Map(), controllers=new Set();
  const get=(store,key)=>{try{return store.getItem(key);}catch{return null;}};
  const set=(store,key,value)=>{try{store.setItem(key,value);}catch{}};
  const remove=(store,key)=>{try{store.removeItem(key);}catch{}};
  function newToken(){return Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,"0")).join("");}
  function record(event,bucket) {
    if(!allowed||!enabled||get(localStorage,pref)!=="yes") return;
    if([...counts.values()].reduce((a,b)=>a+b,0)>=40)return;
    const key=event+"|"+bucket;counts.set(key,(counts.get(key)||0)+1);
  }
  async function send(path,body) {
    if(!enabled||!allowed||get(localStorage,pref)!=="yes"||controllers.size>=2)return;
    const ctrl=new AbortController();controllers.add(ctrl);
    try {
      await fetch("/api/v2/visit-metrics/"+path,{method:"POST",credentials:"omit",cache:"no-store",referrerPolicy:"no-referrer",
        headers:{"Content-Type":"application/json"},body:JSON.stringify(body),signal:ctrl.signal});
    } catch {} finally {controllers.delete(ctrl);}
  }
  function flush(){
    if(!allowed||document.visibilityState!=="visible"||!counts.size)return;
    const batch=[...counts.entries()].slice(0,12).map(([key,count])=>{counts.delete(key);const [event,bucket]=key.split("|");return{event,bucket,count};});
    send("batch",{counts:batch});
  }
  function pulse(){
    if(!allowed||get(localStorage,pref)!=="yes"||document.visibilityState!=="visible"||performance.now()-lastActive>120000)return;
    if(performance.now()-lastSent<45000&&lastSent!==0)return;
    if(lastSent!==0&&performance.now()-lastSent>=1800000)token=newToken();
    lastSent=performance.now();send("pulse",{token,active:true});
    // Persist only random token/time in this tab; no visited pages, input or IP.
    set(sessionStorage,session,JSON.stringify({token,seen:Date.now()}));
  }
  function stop(){
    allowed=false;counts.clear();token=null;remove(sessionStorage,session);
    clearInterval(heartbeatTimer);clearInterval(flushTimer);heartbeatTimer=flushTimer=null;
    controllers.forEach(c=>c.abort());controllers.clear();
  }
  function start(){
    if(!enabled||allowed||get(localStorage,pref)!=="yes")return;
    allowed=true;
    let prior;try{prior=JSON.parse(get(sessionStorage,session)||"null");}catch{}
    token=prior&&/^[0-9a-f]{32}$/.test(prior.token)&&Date.now()-prior.seen<1800000&&Date.now()>=prior.seen?prior.token:newToken();
    lastActive=performance.now();lastSent=0;
    record("page_view",page);record("device_class",matchMedia("(max-width:820px)").matches?"compact":matchMedia("(max-width:1200px)").matches?"medium":"large");
    pulse();heartbeatTimer=setInterval(pulse,60000);flushTimer=setInterval(flush,15000);
  }
  function syncPreference(){if(get(localStorage,pref)==="yes")start();else stop();}
  window.addEventListener("storage",e=>{if(e.key===pref||e.key===null)syncPreference();});
  window.addEventListener("pageshow",e=>{if(e.persisted)syncPreference();});
  document.addEventListener("pointerdown",e=>{if(e.isTrusted&&allowed)lastActive=performance.now();}, {passive:true});
  document.addEventListener("keydown",e=>{if(e.isTrusted&&allowed)lastActive=performance.now();}, {passive:true});
  document.addEventListener("click",e=>{
    if(!e.isTrusted||!(e.target instanceof Element)||!allowed)return;
    const cost=e.target.closest("[data-service-cost]");
    if(page==="map"&&cost&&["free","all"].includes(cost.dataset.serviceCost))record("cost_filter",cost.dataset.serviceCost);
  },true);
  document.addEventListener("submit",e=>{
    if(!e.isTrusted||!(e.target instanceof HTMLFormElement)||!allowed)return;
    if(page==="map"&&e.target.id==="resourceSearch")record("form_interaction","search");
    else if(page==="reviews")record("form_interaction","review");
    else if(page==="partnership")record("form_interaction","partnership");
    // No FormData, field value, input, URLs, resource identity or free-text access.
  },true);
  document.addEventListener("visibilitychange",()=>{
    if(!allowed)return;
    if(document.visibilityState==="hidden"){
      // No unload beacon. Ending an active interval is approximate.
      counts.clear();lastActive=-Infinity;
    }else{lastActive=performance.now();pulse();}
  });
  window.addEventListener("pagehide",()=>{counts.clear();controllers.forEach(c=>c.abort());});
  fetch("/api/v2/visit-metrics/config",{credentials:"omit",cache:"no-store",referrerPolicy:"no-referrer"})
    .then(r=>r.ok?r.json():null).then(data=>{enabled=data?.enabled===true;if(enabled&&get(localStorage,pref)==="yes")start();}).catch(()=>{});
})();
