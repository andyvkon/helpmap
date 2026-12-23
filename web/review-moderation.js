"use strict";
const $=id=>document.getElementById(id);
const labels={identity:"Identity independently verified",credentials:"Professional credentials verified",independence:"Independence verified",interaction:"Resource interaction confirmed",outcome:"Outcome confirmed"};
function add(p,tag,text){const e=document.createElement(tag);e.textContent=text;p.append(e);return e}
function field(p,label){const l=add(p,"label",label),t=document.createElement("textarea");l.append(t);return t}
function card(r){const a=document.createElement("article"),p=r.payload;add(a,"h3",r.kind||p.kind+" review #"+r.id);for(const [k,v] of Object.entries(p)){if(v!==null&&v!==""&&!(typeof v==="object"&&Object.keys(v).length===0))add(a,"p",k+": "+(typeof v==="object"?JSON.stringify(v):String(v)))}if(r.state==="withdrawn")return a;const sel=document.createElement("select"),lab=add(a,"label","Moderation decision");lab.append(sel);for(const v of ["approved","rejected","withdrawn"]){const o=document.createElement("option");o.value=v;o.textContent=v;sel.append(o)}if(!p.public_consent)sel.options[0].disabled=true;sel.value=p.public_consent?"approved":"rejected";const note=field(a,"Moderation rationale (private, no sensitive details)");note.maxLength=300;const group=document.createElement("fieldset");add(group,"legend","Separate verification claims — not required for publication");const checks={};for(const [k,v] of Object.entries(labels)){if(p.kind==="community"&&["credentials","independence"].includes(k)||p.kind==="expert"&&["interaction","outcome"].includes(k))continue;const l=add(group,"label",v),input=document.createElement("input");input.type="checkbox";input.checked=r.verification?.[k]===true;l.prepend(input);checks[k]=input}a.append(group);const evidence=field(a,"Private evidence reference and rationale (not a document or URL)");evidence.maxLength=500;evidence.value=r.verification_evidence||"";const b=add(a,"button","Save decision");b.type="button";const result=add(a,"p","");result.setAttribute("role","status");b.addEventListener("click",async()=>{b.disabled=true;try{const verification={};for(const [k,v] of Object.entries(checks))if(v.checked&&sel.value==="approved")verification[k]=true;const res=await fetch("/api/v2/admin/reviews/"+r.id,{method:"PATCH",headers:{"Content-Type":"application/json","X-HelpMap-Scoped-Token":$("token").value},body:JSON.stringify({state:sel.value,note:note.value,verification,evidence:evidence.value})});if(!res.ok)throw Error("Decision refused ("+res.status+"). Confirm consent, token and verification evidence.");result.textContent="Saved.";a.remove()}catch(err){result.textContent=err.message||"Could not save."}finally{b.disabled=false}});return a}
let cursor=null,requestNo=0;
async function load(reset){const seq=++requestNo;if(reset){cursor=null;$("items").replaceChildren()}$("status").textContent="Loading…";$("load").disabled=true;$("next").disabled=true;try{const q=new URLSearchParams({state:$("filter").value,limit:"30"});if(cursor)q.set("before",cursor);const r=await fetch("/api/v2/admin/reviews?"+q,{headers:{"X-HelpMap-Scoped-Token":$("token").value}});if(seq!==requestNo)return;if(!r.ok)throw Error("Queue refused ("+r.status+").");const data=await r.json();for(const x of data.items)$("items").append(card(x));cursor=data.items.at(-1)?.id||cursor;$("next").hidden=data.items.length<30;$("status").textContent=data.items.length?"Queue loaded.":"No reviews in this queue."}catch(err){if(seq===requestNo)$("status").textContent=err.message||"Queue unavailable."}finally{if(seq===requestNo)$("load").disabled=$("next").disabled=false}}
$("load").addEventListener("click",()=>load(true));$("next").addEventListener("click",()=>load(false));$("filter").addEventListener("change",()=>{$("items").replaceChildren();$("next").hidden=true;cursor=null;++requestNo;$("load").disabled=$("next").disabled=false;$("status").textContent="Select Load queue."});

window.addEventListener("pagehide",()=>{$("token").value="";$("items").replaceChildren();$("status").textContent="Select Load queue.";cursor=null;++requestNo});

// A private evidence export is explicit, bounded, never cached or transmitted elsewhere.
let evidenceCursor=null,evidenceRequest=0;
async function downloadEvidence(reset){
  const seq=++evidenceRequest,status=$("evidence-status"),download=$("evidence-download"),more=$("evidence-more");
  if(reset){evidenceCursor=null;more.hidden=true;}
  download.disabled=more.disabled=true;status.textContent="Preparing private export…";
  try{
    const q=new URLSearchParams({limit:"25"});
    if(evidenceCursor)q.set("before",String(evidenceCursor));
    const r=await fetch("/api/v2/admin/reviews/evidence-export?"+q,{cache:"no-store",headers:{"X-HelpMap-Scoped-Token":$("token").value}});
    if(seq!==evidenceRequest)return;
    if(!r.ok)throw Error("Export refused ("+r.status+"). Full owner/admin token required.");
    const data=await r.json();
    if(!Array.isArray(data.items)||data.items.length>25)throw Error("Unexpected export response.");
    evidenceCursor=Number.isSafeInteger(data.next_before)&&data.next_before>0?data.next_before:null;
    more.hidden=evidenceCursor===null;
    if(!data.items.length){status.textContent="No eligible reviews. Nothing downloaded.";return;}
    const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+"\n"],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download="helpmap-expert-evidence-"+data.items[0].id+".json";
    document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
    status.textContent=data.items.length+" eligible review(s) downloaded. Keep this file private.";
  }catch(err){if(seq===evidenceRequest)status.textContent=err.message||"Export unavailable."}
  finally{if(seq===evidenceRequest)download.disabled=more.disabled=false;}
}
$("evidence-download").addEventListener("click",()=>downloadEvidence(true));
$("evidence-more").addEventListener("click",()=>downloadEvidence(false));
$("token").addEventListener("input",()=>{++evidenceRequest;evidenceCursor=null;$("evidence-more").hidden=true;$("evidence-download").disabled=$("evidence-more").disabled=false;$("evidence-status").textContent="";});
window.addEventListener("pagehide",()=>{++evidenceRequest;evidenceCursor=null;$("evidence-more").hidden=true;$("evidence-status").textContent="";});
