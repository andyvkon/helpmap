/* A public resource locator never includes user ZIP, search center or location. */
(function(root){
  "use strict";
  const categories=new Set(["food","medical","free-clinics","medical-financial-assistance","health-insurance-enrollment","legal","jobs","clothing","wic","affordable-housing","rental-assistance","dental","snap","utility","transportation","education","financial","tax-preparation","veterans","disability","benefits"]);
  const draftCategories=new Set([...categories,"childcare","emergency-shelter"]);
  function publicPadsIdentity(r){
    return (r?.category||r?.type)==="emergency-shelter"&&(r.title||r.name)==="PADS of Elgin Overnight Shelter"&&
      r.address==="1730 Berkley St"&&r.city==="Elgin"&&r.state==="IL"&&r.zip==="60123"&&
      (r.source_name||r.source)==="PADS of Elgin"&&(r.source_url||r.sourceUrl)==="https://padsofelgin.org/pads-of-elgin-services/"&&r.source_record_id==="s52-il-pads-elgin";
  }
  function protectedActions(r){
    const protectedFlags=["confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"].some(k=>r?.[k]);
    const protectedText=/\b(?:confidential|undisclosed|withheld|safe house|domestic[- ]violence|shelter|battered|survivors?|private residence|home[- ]based|residential)\b/i.test([r?.name,r?.title,r?.address].filter(Boolean).join(" "));
    const kind=String(r?.category||r?.type||"").trim().toLowerCase().replaceAll("_","-");
    return protectedFlags || kind==="domestic-violence" ||
      ((protectedText || kind.includes("shelter")) && !publicPadsIdentity(r));
  }
  function eligible(r){
    const kind=String(r?.category||r?.type||"").trim().toLowerCase();
    return !!r&&Number.isSafeInteger(r.id)&&r.id>0&&r.status==="published"&&categories.has(kind)&&!protectedActions(r)&&
      String(r.address||"").trim().length>0&&
      !["confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"].some(k=>r[k]);
  }
  function displayStreet(r){
    const [street,city,state,zip]=[r?.address,r?.city,r?.state,r?.zip].map(v=>String(v||'').trim());
    // Remove only an exact comma-delimited trailing copy of ALL three
    // locality fields. No fuzzy city match or data/geo change.
    if(!street||!city||!state||!zip)return street;
    const escapeRegExp=value=>value.replace(/[.*+?^$(){}|[\]\\]/g,'\\$&');
    const suffix=new RegExp(',\\s*'+escapeRegExp(city)+'\\s*,?\\s+'+escapeRegExp(state)+'\\s*,?\\s*'+escapeRegExp(zip)+'\\s*$','i');
    const cleaned=street.replace(suffix,'').trim();
    return cleaned||street;
  }
  function addressText(r){
    return [displayStreet(r),r?.city,[r?.state,r?.zip].filter(Boolean).join(' ')].map(v=>String(v||'').trim()).filter(Boolean).join(', ');
  }
  // A proof comes only from the same-origin, closed Staging endpoint. Match
  // the complete displayed identity so stale asynchronous replies fail closed.
  function draftProofMatches(r,p){
    if(root.location?.hostname!=='staging.myhelpmap.com'||r?.status!=='draft'||!Number.isSafeInteger(r.id)||r.id<=0||!p||p.status!=='draft'||p.id!==r.id)return false;
    const fields={category:r.category||r.type,title:r.title||r.name,address:r.address,city:r.city,state:r.state,zip:r.zip,
      source_name:r.source_name||r.source,source_url:r.source_url||r.sourceUrl,source_record_id:r.source_record_id};
    return draftCategories.has(String(fields.category||'').trim().toLowerCase())&&(fields.category!=="emergency-shelter"||publicPadsIdentity(r))&&Object.entries(fields).every(([k,v])=>typeof v==='string'&&v.trim().length>0&&typeof p[k]==='string'&&p[k].trim()===v.trim());
  }
  async function draftNavigationProof(r){
    if(protectedActions(r)||root.location?.hostname!=='staging.myhelpmap.com'||r?.status!=='draft'||!Number.isSafeInteger(r.id)||r.id<=0||
      !draftCategories.has(String(r.category||r.type||'').trim().toLowerCase())||["confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"].some(k=>r[k]))return null;
    try{
      const response=await root.fetch('/api/v2/resources/staging-directions',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({resource_id:r.id}),credentials:'same-origin',cache:'no-store',referrerPolicy:'no-referrer'});
      if(!response.ok)return null;
      const proof=await response.json();return draftProofMatches(r,proof)?proof:null;
    }catch{return null;}
  }
  function navigation(r,hudEntry=null,proof=null){
    const [street,city,rawState,zip]=[r?.address,r?.city,r?.state,r?.zip].map(v=>String(v||'').trim());
    const state=rawState.toUpperCase(), knownState=/^(?:AL|AK|AZ|AR|CA|CO|CT|DE|DC|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY)$/.test(state);
    const kind=String(r?.category||r?.type||'').trim().toLowerCase();
    // Narrow Staging exception requires existing same-origin active HUD address match.
    const hud=root.location?.hostname==='staging.myhelpmap.com'&&r?.status==='draft'&&kind==='affordable-housing'&&Number.isSafeInteger(r.id)&&r.id>0&&
      String(r.source_name??r.source??'')==='HUD Multifamily Properties - Assisted'&&String(r.source_url??r.sourceUrl??'')==='https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0'&&/^\d{9}$/.test(String(r.source_record_id??''))&&
      Array.isArray(hudEntry)&&hudEntry.length===8&&hudEntry[0]===state&&hudEntry[1]===zip&&hudEntry[2]===street.toUpperCase().replace(/[^A-Z0-9]/g,'')&&hudEntry[5]===1;
    const publicShelter=publicPadsIdentity(r)&&draftProofMatches(r,proof);
    if((!eligible(r)&&!hud&&!draftProofMatches(r,proof))||["confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"].some(k=>r?.[k])||
       (/\b(?:confidential|undisclosed|withheld|safe house|domestic violence|shelter|battered|survivors?)\b/i.test([r?.name,r?.title,street].filter(Boolean).join(' '))&&!publicShelter))return null;
    if(!knownState||!/^\d{5}(?:-\d{4})?$/.test(zip)||!/^\d{1,8}[a-z]?(?:-\d{1,8}[a-z]?)?\s+\S/i.test(street)||street.length>200||!/^\p{L}[\p{L}\p{M} .'-]{0,79}$/u.test(city)||/[\x00-\x1f\x7f<>@]/.test(street)||/https?:\/\/|\bp\.?\s*o\.?\s*box\b/i.test(street))return null;
    const address=[displayStreet(r),city,state+' '+zip].join(', ');
    const google=new URL('https://www.google.com/maps/dir/');google.searchParams.set('api','1');google.searchParams.set('destination',address);
    const apple=new URL('https://maps.apple.com/directions');apple.searchParams.set('destination',address);
    return {address,google:google.href,apple:apple.href};
  }
  let navigationSequence=0;
  function mountNavigation(host,r,i18n,hudEntry=null,proof=null,onNavigate=null,checking=false){
    if(!host)return;host.replaceChildren();
    if(protectedActions(r)){
      host.hidden=true;
      return;
    }
    const text=publicPadsIdentity(r)&&!draftProofMatches(r,proof)?"":addressText(r);host.hidden=false;
    host.classList.add('hm-detail-block');
    const label=document.createElement('div');label.className='hm-address-label';label.dataset.i18n='shareAddress';label.textContent=i18n.t('shareAddress');host.append(label);
    const nav=navigation(r,hudEntry,proof),value=document.createElement(nav?'button':'span');value.className='hm-address-text';value.textContent=nav?nav.address:text;
    if(!nav){
      if(!text){value.dataset.i18n="mapAddressUnavailable";value.textContent=i18n.t("mapAddressUnavailable");}
      host.append(value);
      const actions=document.createElement("div");actions.className="hm-map-actions";
      const reasonId="hm-direction-reason-"+(++navigationSequence);
      for(const [kind,key,short] of [["google","mapGoogle","mapGoogleShort"],["apple","mapApple","mapAppleShort"]]){
        const button=document.createElement("button");button.type="button";button.disabled=true;
        const reason=checking?"mapActionsChecking":"mapActionsUnavailable";
        button.setAttribute("aria-describedby",reasonId);
        button.className="hm-map-action hm-map-"+kind+" hm-card-action-unavailable";button.dataset.i18nTitle=reason;button.title=i18n.t(reason);
        button.dataset.i18nLabel=key;button.setAttribute("aria-label",i18n.t(key));
        button.dataset.i18n=short;button.textContent=i18n.t(short);actions.append(button);
      }
      const note=document.createElement("p");note.id=reasonId;note.className="hm-map-action-note";note.dataset.i18n=checking?"mapActionsChecking":"mapActionsUnavailable";note.textContent=i18n.t(note.dataset.i18n);note.setAttribute("role","status");
      host.append(actions,note);return;
    }
    const secure=(a,url)=>{a.href=url;a.target='_self';a.rel='noopener noreferrer';a.referrerPolicy='no-referrer';};
    const body=document.createElement('div'),actions=document.createElement('div');
    body.className='hm-address-body';actions.className='hm-map-actions';body.append(value,actions);host.append(body);
    value.type='button';value.setAttribute('aria-haspopup','dialog');
    const dialog=document.createElement('dialog'),heading=document.createElement('h3'),cancel=document.createElement('button');
    const ident='hm-navigation-choice-'+(++navigationSequence);
    dialog.id=ident;dialog.className='hm-navigation-choice';dialog.setAttribute('aria-labelledby',ident+'-title');
    value.setAttribute('aria-controls',ident);
    heading.id=ident+'-title';heading.dataset.i18n='mapChooseApp';heading.textContent=i18n.t('mapChooseApp');
    cancel.type='button';cancel.className='hm-navigation-cancel';cancel.dataset.i18n='mapCancel';cancel.textContent=i18n.t('mapCancel');
    dialog.append(heading);host.append(dialog);
    const focusBack=()=>{if(value.isConnected)value.focus({preventScroll:true});};
    const close=()=>{if(typeof dialog.close==='function'&&dialog.open)dialog.close();else{dialog.removeAttribute('open');focusBack();}};
    dialog.addEventListener('close',focusBack);
    dialog.addEventListener('cancel',event=>{event.preventDefault();event.stopPropagation();close();});
    dialog.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();close();}});
    cancel.addEventListener('click',close);
    function iconFor(kind){
      const ns='http://www.w3.org/2000/svg',icon=document.createElementNS(ns,'svg');
      icon.setAttribute('viewBox','0 0 24 24');icon.setAttribute('aria-hidden','true');icon.setAttribute('focusable','false');icon.setAttribute('fill','none');icon.setAttribute('stroke','currentColor');icon.setAttribute('stroke-width','2');icon.setAttribute('stroke-linecap','round');icon.setAttribute('stroke-linejoin','round');
      const path=(d,color,fill='none')=>{const p=document.createElementNS(ns,'path');p.setAttribute('d',d);p.setAttribute('stroke',color);p.setAttribute('fill',fill);icon.append(p);};
      // Generic navigation glyphs, not unlicensed proprietary app artwork.
      if(kind==='google'){
        path('M12 22s7-6 7-13a7 7 0 1 0-14 0c0 7 7 13 7 13Z','currentColor');
        path('M12 7a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z','currentColor');
      } else {
        path('M21 3 3 11l8 2 2 8 8-18Z','currentColor');
      }
      return icon;
    }
    for(const [kind,url,key] of [['google',nav.google,'mapGoogle'],['apple',nav.apple,'mapApple']]){
      for(const direct of [true,false]){
        const link=document.createElement('a'),label=document.createElement('span');
        link.className=direct?'hm-map-action hm-map-'+kind:'hm-navigation-option hm-map-'+kind;
        secure(link,url);if(typeof onNavigate==='function')link.addEventListener('click',()=>onNavigate(r,!!hudEntry));link.dataset.i18nLabel=key;link.setAttribute('aria-label',i18n.t(key));link.title=i18n.t(key);
        const visibleKey=direct?(kind==='google'?'mapGoogleShort':'mapAppleShort'):key;
        label.dataset.i18n=visibleKey;label.textContent=i18n.t(visibleKey);if(direct)label.className='hm-map-action-label';
        link.append(iconFor(kind),label);
        if(direct)actions.append(link);else{link.addEventListener('click',close);dialog.append(link);}
      }
    }
    dialog.append(cancel);
    value.addEventListener('click',()=>{
      if(dialog.open)return;
      if(typeof dialog.showModal==='function')dialog.showModal();else dialog.setAttribute('open','');
      dialog.querySelector('.hm-navigation-option')?.focus();
    });
  }
  function path(id){return Number.isSafeInteger(id)&&id>0?"./resource.html?id="+id:null;}
  function readId(query){
    const p=new URLSearchParams(query),values=p.getAll("id");
    if(values.length!==1||!/^[1-9]\d{0,15}$/.test(values[0]))return null;
    const id=Number(values[0]); return Number.isSafeInteger(id)&&id>0?id:null;
  }
  function safeUrl(value){
    if(typeof value!=="string"||!value.trim())return null;
    const v=value.trim();
    if(/[\x00-\x20]/.test(v)||v.startsWith("//")||(/^[a-z][a-z0-9+.-]*:/i.test(v)&&!/^https?:\/\//i.test(v)))return null;
    try{
      const u=new URL(/^https?:\/\//i.test(v)?v:"https://"+v);
      return ["https:","http:"].includes(u.protocol)&&!u.username&&!u.password?u.href:null;
    }catch{return null;}
  }
  function publicUrl(resource,origin){
    if(!eligible(resource))return null;
    try{
      const base=new URL(origin);
      if(!["https:","http:"].includes(base.protocol)||base.origin!==origin)return null;
      return new URL(path(resource.id),base.origin+"/web/helpmap/").href;
    }catch{return null;}
  }
  function applicationHref(r,profile,hudEntry=null,proof=null){
    if(!r||!profile)return null;
    if(["confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"].some(k=>r[k]))return null;
    if(publicPadsIdentity(r)&&navigation(r,hudEntry,proof))return "https://padsofelgin.org/pads-of-elgin-services/";
    const official=root.HelpMapCostGuidance?.profile?.(r,v=>root.HelpMapHousingPrograms?.isHud?.(v)===true);
    if(official?.applicationHref)return safeUrl(official.applicationHref);
    // A provider phone or website is preferable to an unrelated registry or policy.
    if(!navigation(r,hudEntry,proof))return null;
    const digits=String(r.phone||"").replace(/\D/g,"");
    if(/^(?:1)?[2-9]\d{9}$/.test(digits))return "tel:+1"+digits.slice(-10);
    const website=safeUrl(r.website||r.url);
    return website||null;
  }
  // Pending Review has no public HelpMap detail URL. A proven public intake
  // may share its official source instead; a protected or unproven row cannot.
  function draftProviderUrl(resource,proof,hudEntry=null){
    if(resource?.status!=="draft"||!navigation(resource,hudEntry,proof))return null;
    return providerCandidate(proof?.source_url||resource.source_url||resource.sourceUrl);
  }
  // This precheck can suppress an impossible action. Only draftProviderUrl authorizes sharing.
  function canCheckProvider(r){
    return !protectedActions(r) && !!providerCandidate(r.source_url||r.sourceUrl);
  }
  function providerCandidate(value){
    try{
      const u=new URL(value);
      if(u.protocol!=="https:"||u.port||u.username||u.password||
         !/^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/i.test(u.hostname)||
         !/[a-z]/i.test(u.hostname.split(".").at(-1))||
         /(?:^|\.)(?:localhost|local|internal|invalid|test|example)$/i.test(u.hostname)||
         /(?:^|\.)myhelpmap\.com$/i.test(u.hostname))return null;
      return u.origin+u.pathname;
    }catch{return null;}
  }
  // Only a single ID/scope, never a resource snapshot, search ZIP or personal
  // location. Same-tab session state survives Safari reload after app handoff.
  const RETURN_KEY="helpmap:direction-return:v1";
  // Durable same-document fragment survives storage eviction and browser Back.
  // Only a guarded resource ID/scope, never an address or user location.
  function clearReturnFragment(){
    try{if(/^#hm-resource=[1-9]\d{0,15}&scope=(?:published|draft)&hud=[01]$/.test(root.location.hash))root.history.replaceState(root.history.state,"",root.location.pathname+root.location.search);}catch{}
  }
  function returnFragment(){
    const match=/^#hm-resource=([1-9]\d{0,15})&scope=(published|draft)&hud=([01])$/.exec(root.location?.hash||"");
    if(!match||!Number.isSafeInteger(Number(match[1]))||(match[2]==="draft"&&root.location?.hostname!=="staging.myhelpmap.com"))return null;
    return {id:Number(match[1]),scope:match[2],hud:match[3]==="1"};
  }
  function rememberReturn(resource,hud=false,storage){
    if(!Number.isSafeInteger(resource?.id)||resource.id<=0||!["published","draft"].includes(resource.status))return false;
    if(resource.status==="draft"&&root.location?.hostname!=="staging.myhelpmap.com")return false;
    let durable=false;
    if(!storage){try{const fragment="#hm-resource="+resource.id+"&scope="+resource.status+"&hud="+Number(!!hud);
      root.history.replaceState(root.history.state,"",root.location.pathname+root.location.search+fragment);durable=true;
    }catch{}}
    try{(storage||root.sessionStorage).setItem(RETURN_KEY,JSON.stringify({id:resource.id,scope:resource.status,hud:!!hud,time:Date.now()}));return true;}catch{return durable;}
  }
  function clearReturn(storage){try{(storage||root.sessionStorage).removeItem(RETURN_KEY);}catch{}if(!storage)clearReturnFragment();}
  function takeReturn(storage){
    try{
      storage=storage||root.sessionStorage;
      const record=JSON.parse(storage.getItem(RETURN_KEY));try{storage.removeItem(RETURN_KEY);}catch{}
      if(!Number.isSafeInteger(record?.id)||record.id<=0||!["published","draft"].includes(record.scope)||
        !Number.isFinite(record.time)||Date.now()-record.time>86400000||record.time>Date.now()||
        (record.scope==="draft"&&root.location?.hostname!=="staging.myhelpmap.com"))return null;
      return record;
    }catch{return null;}
  }
  // User gesture only; native share payload contains a URL, never search data.
  async function shareUrlOrCopy(url,nav){
    if(!url)return {status:"unavailable",url:null};
    if(typeof nav?.share==="function"){
      try{await nav.share({url});return {status:"shared",url};}
      catch(error){if(error?.name==="AbortError")return {status:"cancelled",url};}
    }
    try{
      await nav.clipboard.writeText(url);
      return {status:"copied",url};
    }catch{return {status:"manual",url};}
  }
  async function shareOrCopy(resource,origin,nav){
    return shareUrlOrCopy(publicUrl(resource,origin),nav);
  }
  async function shareDraftProviderOrCopy(resource,proof,nav,hudEntry=null){
    return shareUrlOrCopy(draftProviderUrl(resource,proof,hudEntry),nav);
  }
  // Both detail entry points use the same slots. No provider text enters the template.
  function cardTemplate({standalone=false,share=false,checking=false}={}){
    const prefix=standalone?"resource":"detail";
    const label=share?(standalone||root.location.hostname!=="staging.myhelpmap.com"?"shareResource":"shareStagingResource"):
      checking?"shareCheckingShort":"shareUnavailableShort";
    const favorite=standalone?"resourceFavoriteAction":"favoriteAction";
    const toolbar=`<div class="detail-toolbar ${standalone?"public-resource-toolbar":""}">
      ${standalone?"":'<button class="detail-back hm-nav-link hm-nav-back" type="button" data-i18n="back">← Back to map</button>'}
      <div class="${standalone?"public-resource-actions":"detail-toolbar-actions"}">
        <div class="detail-share-action"><button type="button" id="${prefix}Share" class="${standalone?"public-resource-share":"detail-share-btn"}"
          data-i18n-label="${label}" data-i18n-title="${label}" aria-describedby="${prefix}ShareStatus" ${share?"":"disabled"}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 15V3m-4 4 4-4 4 4M5 10v9a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-9"/></svg></button></div>
        <div id="${favorite}"></div>
      </div>
      <div class="detail-action-messages" id="${prefix}ActionMessages">
        <p class="detail-share-status hm-card-action-note" id="${prefix}ShareStatus" role="status" aria-live="polite" ${share?"":'data-i18n="'+label+'"'}></p>
      </div>
    </div>`;
    const contact=`<section id="${prefix}Address" class="hm-address-block" hidden></section><div id="${prefix}OpeningHours"></div>`;
    function mount(record,i18n,onNavigate=null){
      const get=id=>document.getElementById(id);
      mountNavigation(get(prefix+"Address"),record,i18n,null,null,onNavigate,checking);
      const hours=get(prefix+"OpeningHours");
      const schedule=root.HelpMapOpeningHours, now=new Date();
      const status=schedule?.profile(record,now).status;
      hours.hidden=true;
      hours.replaceChildren();
      if(status==="hoursOpenScheduled" || status==="hoursClosedScheduled"){
        schedule.mount(hours,record,now);
      }
      const host=get(favorite);
      if(!host.querySelector("[data-favorite-control]"))root.HelpMapFavorites?.mountAction(host,record,true);
      const toolbar=host.closest(".detail-toolbar");
      if(protectedActions(record) || (record.status==="draft" && !checking)){
        toolbar.querySelector(".detail-share-action").remove();
        get(prefix+"ShareStatus").remove();
      }
      i18n.updateText(toolbar);
    }
    return {toolbar,contact,mount};
  }
  const api=Object.freeze({canCheckProvider,protectedActions,cardTemplate,eligible,path,readId,safeUrl,publicUrl,shareOrCopy,addressText,navigation,mountNavigation,draftNavigationProof,draftProviderUrl,shareDraftProviderOrCopy,rememberReturn,clearReturn,takeReturn,returnFragment,publicPadsIdentity,applicationHref});
  if(typeof module==="object"&&module.exports)module.exports=api;else root.HelpMapResourceLink=api;
})(typeof globalThis!=="undefined"?globalThis:this);
