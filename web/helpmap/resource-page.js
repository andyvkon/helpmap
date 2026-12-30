"use strict";
(()=>{
  const $=id=>document.getElementById(id), i18n=window.HelpMapI18n, L=window.HelpMapResourceLink;
  const categoryKeys={food:"catFood",medical:"catMedical","free-clinics":"catFreeClinics","medical-financial-assistance":"catMedicalFinancial","health-insurance-enrollment":"catInsuranceEnrollment",legal:"catLegal",jobs:"catJobs",clothing:"catClothing",wic:"catWic","affordable-housing":"catAffordableHousing","rental-assistance":"catRentalAssistance",dental:"catDental",snap:"catSnap",utility:"catUtility",transportation:"catTransportation",education:"catEducation",financial:"catFinancial","tax-preparation":"catTaxPreparation",veterans:"catVeterans",disability:"catDisability",benefits:"catBenefits"};
  const status=$("resourcePageStatus"),article=$("resourcePage");
  let resource=null, publicUrl=null;
  function message(node,key){node.dataset.i18n=key;node.textContent=i18n.t(key);}
  function field(parent,key,value,href=null){
    if(!value)return;
    const dt=document.createElement("dt"),dd=document.createElement("dd");
    message(dt,key);parent.append(dt,dd);
    if(href){const a=document.createElement("a");a.textContent=String(value);a.href=href;a.rel="noopener noreferrer";if(href.startsWith("http"))a.target="_blank";dd.append(a);}
    else dd.textContent=String(value);
  }
  function render(){
    if(!resource)return;
    const r=resource,fields=$("resourceFields"),contact=$("resourceContactFields");fields.replaceChildren();contact.replaceChildren();
    $("resourcePageTitle").textContent=r.title;
    message($("resourceCategory"),categoryKeys[r.category]||"details");
    const address=L.addressText?.(r)||[r.address,r.city,r.state,r.zip].filter(Boolean).join(", ");
    if(L.mountNavigation&&$("resourceAddress"))L.mountNavigation($("resourceAddress"),r,i18n);else field(fields,"shareAddress",address);
    if($("resourceDirections"))$("resourceDirections").hidden=true;
    const digits=String(r.phone||"").replace(/\D/g,"");
    const dial=/^(?:1)?[2-9]\d{9}$/.test(digits)?("+1"+digits.slice(-10)):null;
    field(contact,"phone",r.phone,dial?"tel:"+dial:null);contact.hidden=!contact.children.length;
    window.HelpMapOpeningHours?.mount($("resourceOpeningHours"), r);
    const website=L.safeUrl(r.url),src=L.safeUrl(r.source_url),links=$("resourceLinks");
    if(links){
      links.replaceChildren();
      const linkField=(key,value,href)=>{if(!value)return;const group=document.createElement("div");field(group,key,value,href);links.append(group);};
      if(website&&website===src)linkField("websiteSource",r.source_name||i18n.t("openSource"),src);
      else {if(website)linkField("website",i18n.t("openWebsite"),website);linkField("source",r.source_name||(src?i18n.t("openSource"):null),src);}
      links.hidden=!links.children.length;
    }else{
      if(website)field(fields,"website",i18n.t("openWebsite"),website);
      field(fields,"source",r.source_name||(src?i18n.t("openSource"):null),src);
    }
    field(fields,"reviewDate",r.verification_date);fields.hidden=!fields.children.length;
    const normalized={...r,type:r.category,name:r.title,source:r.source_name,sourceUrl:r.source_url};
    const favoriteHost=$("resourceFavoriteAction");
    if(favoriteHost&&!favoriteHost.querySelector("[data-favorite-control]"))window.HelpMapFavorites?.mountAction(favoriteHost,{...normalized,website:r.url},true);
    const service=window.HelpMapCostGuidance?.serviceProfile(normalized);
    const p=window.HelpMapCostGuidance?.profile(normalized,v=>window.HelpMapHousingPrograms?.isHud(v)===true);
    const serviceStatus=$("publicServiceStatus");
    const medical=window.HelpMapCostGuidance?.medicalCostProfile(normalized);
    const disclosureWasOpen=serviceStatus.querySelector("details")?.open===true;
    serviceStatus.classList.toggle("is-free",!!service?.free);
    if(service?.free)message(serviceStatus,service.label);
    else{
      delete serviceStatus.dataset.i18n;serviceStatus.replaceChildren();
      const disclosure=document.createElement("details"),summary=document.createElement("summary"),
        label=document.createElement("span"),icon=document.createElement("span"),explanation=document.createElement("p");
      disclosure.className="service-price-disclosure hm-cost-popover";disclosure.open=disclosureWasOpen;
      message(label,medical?.label||(p?.kind==="program"?p.label:"serviceCostUnknownShort"));
      icon.className="service-price-question";icon.setAttribute("aria-hidden","true");icon.textContent="?";
      summary.append(label,icon);message(explanation,medical?.detail||(p?.kind==="program"?p.note:"serviceUnknownDisclosure"));
      const panel=document.createElement("div");panel.className="hm-cost-popover-panel";panel.append(explanation);
      const addLink=(href,key)=>{if(!href)return;const source=document.createElement("a");source.href=href;source.rel="noopener noreferrer";source.target="_blank";source.referrerPolicy="no-referrer";message(source,key);panel.append(source);};
      const official=medical?.href||p?.href;
      addLink(official||website||src,official?"costOfficialPolicy":"costConfirmProvider");
      if(p?.applicationHref)addLink(p.applicationHref,p.applicationLabel);
      if(p?.kind==="program"){const note=document.createElement("p");message(note,"costNotVerification");panel.append(note);}
      disclosure.append(summary,panel);
      let hover=false;
      const close=document.createElement("button");close.type="button";close.className="hm-popover-close";close.textContent="×";close.setAttribute("aria-label",i18n.t("closeHelpPopover"));
      close.addEventListener("click",()=>{hover=false;disclosure.open=false;summary.focus();});panel.prepend(close);
      disclosure.addEventListener("pointerenter",e=>{if(e.pointerType==="mouse"&&!disclosure.open){hover=true;disclosure.open=true;}});
      disclosure.addEventListener("pointerleave",()=>{if(hover&&!disclosure.contains(document.activeElement))disclosure.open=false;hover=false;});
      summary.addEventListener("click",e=>{if(hover){e.preventDefault();hover=false;}});
      disclosure.addEventListener("keydown",e=>{if(e.key==="Escape"&&disclosure.open){e.stopPropagation();disclosure.open=false;summary.focus();}});
      serviceStatus.append(disclosure);
    }
    $("publicMedicalCostNote").hidden=!!service?.free||!medical;
    if(medical)message($("publicMedicalCostNote"),medical.note);
    const guideHost=$("publicMedicalCallGuide"),guide=medical?.guide,
      guideWasOpen=guideHost.querySelector("details")?.open===true;
    guideHost.hidden=!!service?.free||!guide;guideHost.replaceChildren();
    if(guide&&!service?.free){
      const details=document.createElement("details"),heading=document.createElement("summary"),
        englishLabel=document.createElement("p"),script=document.createElement("p");
      details.className="medical-call-guide";details.open=guideWasOpen;
      message(heading,"medicalCallGuideTitle");message(englishLabel,"medicalCallEnglishLabel");
      script.className="medical-call-script";script.lang="en";script.textContent=guide.script;
      details.append(heading,englishLabel,script);
      for(const key of ["medicalCallAdapt",guide.followup,guide.authority].filter(Boolean)){
        const note=document.createElement("p");message(note,key);details.append(note);
      }
      for(const link of guide.links){
        const source=document.createElement("a");source.href=link.href;source.rel="noopener noreferrer";source.target="_blank";message(source,link.label);details.append(source);
      }
      guideHost.append(details);
    }
    $("resourceServiceCost").hidden=!service?.free;
    if(service?.free){
      message($("resourceServiceCost").querySelector("p"),service.note);
      $("resourceServiceCostEvidence").href=service.href;
    }
    article.querySelector("[data-program-eligibility]")?.remove();
    const eligibility=window.HelpMapCostGuidance?.eligibilityProfile?.(normalized);
    if(eligibility){
      const box=document.createElement("section"), heading=document.createElement("strong");
      box.className="cost";box.dataset.programEligibility="true";message(heading,"eligibilityHeading");box.append(heading);
      for(const key of eligibility.labels){const row=document.createElement("p");message(row,key);box.append(row);}
      const link=document.createElement("a");link.href=eligibility.href;link.target="_blank";link.rel="noopener noreferrer";message(link,"serviceEligibilityPolicy");box.append(link);
      $("resourceServiceCost").after(box);
    }
    article.querySelector("[data-public-qualification]")?.remove();
    const qualification=window.HelpMapHousingPrograms?.qualification?.(normalized);
    if(qualification){
      const box=document.createElement("div"),link=document.createElement("a"),text=document.createElement("span");
      box.className="hm-qualification hm-detail-block";box.dataset.publicQualification="true";link.href=qualification.href;link.target="_blank";link.rel="noopener noreferrer";link.referrerPolicy="no-referrer";
      message(text,qualification.label);link.append(text);box.append(link);$("resourceServiceCost").after(box);
    }
    // A single price indicator: its popup contains the program and provider links.
    // Keep the existing free-service evidence separately from unconfirmed price guidance.
    $("resourceCost").hidden=true;
    $("resourcePublicLink").value=publicUrl;article.hidden=false;status.hidden=true;
  }
  document.addEventListener("helpmap:languagechange",()=>{render()});
  document.addEventListener("click",e=>{const disclosure=$("publicServiceStatus")?.querySelector("details");if(disclosure?.open&&!disclosure.contains(e.target))disclosure.open=false;});
  async function copy(){
    if(!publicUrl)return;
    try{await navigator.clipboard.writeText(publicUrl);message($("resourceActionStatus"),"shareCopied");}
    catch{$("resourcePublicLink").focus();$("resourcePublicLink").select();message($("resourceActionStatus"),"shareCopyManually");}
  }
  $("resourceCopy").addEventListener("click",copy);
  $("resourceShare").addEventListener("click",async()=>{
    if(!publicUrl||!resource)return;
    if(typeof navigator.share==="function"){
      try{await navigator.share({title:resource.title,url:publicUrl});return;}catch(e){if(e?.name==="AbortError")return;}
    }
    await copy();
  });
  $("resourcePrint").addEventListener("click",()=>{if(resource)window.print();});
  async function load(){
    const id=L.readId(location.search);
    if(!id){message(status,"shareUnavailable");return;}
    try{
      // The public route stays read-only; only the exact Staging HTTPS origin
      // needs its existing perimeter HTTP authentication/session cookie.
      const credentials=location.origin==="https://staging.myhelpmap.com"?"same-origin":"omit";
      const response=await fetch("/api/v2/resources/public-detail/"+id,{cache:"no-store",credentials,referrerPolicy:"no-referrer"});
      if(!response.ok){message(status,"shareUnavailable");return;}
      const value=await response.json();
      if(value.id!==id||!L.eligible(value)){message(status,"shareUnavailable");return;}
      resource=value;publicUrl=new URL(L.path(id),location.href).href;
      render();
    }catch{message(status,"shareUnavailable");}
  }
  load();
})();
