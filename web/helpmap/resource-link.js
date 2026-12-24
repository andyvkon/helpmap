/* A public resource locator never includes user ZIP, search center or location. */
(function(root){
  "use strict";
  const categories=new Set(["food","medical","free-clinics","medical-financial-assistance","health-insurance-enrollment","legal","jobs","clothing","wic","affordable-housing","rental-assistance","dental","snap","utility","transportation","education","financial","tax-preparation","veterans","disability","benefits"]);
  function eligible(r){
    const kind=String(r?.category||r?.type||"").trim().toLowerCase();
    return !!r&&Number.isSafeInteger(r.id)&&r.id>0&&r.status==="published"&&categories.has(kind)&&
      String(r.address||"").trim().length>0&&
      !["confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"].some(k=>r[k]);
  }
  function addressText(r){
    return [r?.address,r?.city,[r?.state,r?.zip].filter(Boolean).join(' ')].map(v=>String(v||'').trim()).filter(Boolean).join(', ');
  }
  function navigation(r,hudEntry=null){
    const [street,city,rawState,zip]=[r?.address,r?.city,r?.state,r?.zip].map(v=>String(v||'').trim());
    const state=rawState.toUpperCase(), knownState=/^(?:AL|AK|AZ|AR|CA|CO|CT|DE|DC|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY)$/.test(state);
    const kind=String(r?.category||r?.type||'').trim().toLowerCase();
    // Narrow Staging exception requires existing same-origin active HUD address match.
    const hud=root.location?.hostname==='staging.myhelpmap.com'&&r?.status==='draft'&&kind==='affordable-housing'&&Number.isSafeInteger(r.id)&&r.id>0&&
      String(r.source_name??r.source??'')==='HUD Multifamily Properties - Assisted'&&String(r.source_url??r.sourceUrl??'')==='https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0'&&/^\d{9}$/.test(String(r.source_record_id??''))&&
      Array.isArray(hudEntry)&&hudEntry.length===8&&hudEntry[0]===state&&hudEntry[1]===zip&&hudEntry[2]===street.toUpperCase().replace(/[^A-Z0-9]/g,'')&&hudEntry[5]===1;
    if((!eligible(r)&&!hud)||["confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"].some(k=>r?.[k])||
       /\b(?:confidential|undisclosed|withheld|safe house|domestic violence|shelter|battered|survivors?)\b/i.test([r?.name,r?.title,street].filter(Boolean).join(' ')))return null;
    if(!knownState||!/^\d{5}(?:-\d{4})?$/.test(zip)||!/^\d{1,8}[a-z]?(?:-\d{1,8}[a-z]?)?\s+\S/i.test(street)||street.length>200||!/^\p{L}[\p{L}\p{M} .'-]{0,79}$/u.test(city)||/[\x00-\x1f\x7f<>@]/.test(street)||/https?:\/\/|\bp\.?\s*o\.?\s*box\b/i.test(street))return null;
    const address=[street,city,state+' '+zip].join(', ');
    const google=new URL('https://www.google.com/maps/search/');google.searchParams.set('api','1');google.searchParams.set('query',address);
    const apple=new URL('https://maps.apple.com/search');apple.searchParams.set('query',address);
    return {address,google:google.href,apple:apple.href};
  }
  function mountNavigation(host,r,i18n,hudEntry=null){
    if(!host)return;host.replaceChildren();
    const text=addressText(r);host.hidden=!text;if(!text)return;
    const label=document.createElement('div');label.className='hm-address-label';label.dataset.i18n='shareAddress';label.textContent=i18n.t('shareAddress');host.append(label);
    const nav=navigation(r,hudEntry),value=document.createElement(nav?'a':'span');value.className='hm-address-text';value.textContent=nav?nav.address:text;
    const secure=(a,url)=>{a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.referrerPolicy='no-referrer';};
    if(nav)secure(value,nav.google);host.append(value);if(!nav)return;
    const actions=document.createElement('div');actions.className='hm-map-actions';
    for(const [kind,url,key] of [['google',nav.google,'mapGoogle'],['apple',nav.apple,'mapApple']]){
      const link=document.createElement('a'),text=document.createElement('span'),icon=document.createElementNS('http://www.w3.org/2000/svg','svg'),path=document.createElementNS('http://www.w3.org/2000/svg','path');
      link.className='hm-map-action hm-map-'+kind;secure(link,url);
      icon.setAttribute('viewBox','0 0 24 24');icon.setAttribute('aria-hidden','true');icon.setAttribute('focusable','false');icon.setAttribute('fill','none');icon.setAttribute('stroke','currentColor');icon.setAttribute('stroke-width','2');
      path.setAttribute('d','M12 21s7-5.2 7-12a7 7 0 1 0-14 0c0 6.8 7 12 7 12Z M12 7a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z');icon.append(path);
      text.dataset.i18n=key;text.textContent=i18n.t(key);link.append(icon,text);actions.append(link);
    }host.append(actions);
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
  // User gesture only. The native share payload contains just the same-origin
  // resource URL; never copy location, address, title, query or personal data.
  async function shareOrCopy(resource,origin,nav){
    const url=publicUrl(resource,origin);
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
  const api=Object.freeze({eligible,path,readId,safeUrl,publicUrl,shareOrCopy,addressText,navigation,mountNavigation});
  if(typeof module==="object"&&module.exports)module.exports=api;else root.HelpMapResourceLink=api;
})(typeof globalThis!=="undefined"?globalThis:this);
