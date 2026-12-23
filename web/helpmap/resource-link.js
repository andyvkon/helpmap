/* A public resource locator never includes user ZIP, search center or location. */
(function(root){
  "use strict";
  const categories=new Set(["food","medical","legal","jobs","clothing","wic","affordable-housing","rental-assistance","dental","snap","utility","transportation","education","financial","tax-preparation","veterans","disability","benefits"]);
  function eligible(r){
    const kind=String(r?.category||r?.type||"").trim().toLowerCase();
    return !!r&&Number.isSafeInteger(r.id)&&r.id>0&&r.status==="published"&&categories.has(kind)&&
      String(r.address||"").trim().length>0&&
      !["confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"].some(k=>r[k]);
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
  const api=Object.freeze({eligible,path,readId,safeUrl});
  if(typeof module==="object"&&module.exports)module.exports=api;else root.HelpMapResourceLink=api;
})(typeof globalThis!=="undefined"?globalThis:this);
