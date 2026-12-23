/* Owner credential and private content are memory-only; no external requests. */
(() => {
"use strict";
const $=id=>document.getElementById(id),token=$("inbox-token"),items=$("inbox-items"),status=$("inbox-status"),more=$("inbox-more"),lock=$("inbox-lock");
let credential="",before=null,generation=0,controller;
function clear(){++generation;controller?.abort();credential="";token.value="";items.replaceChildren();more.hidden=lock.hidden=true;before=null;status.textContent="Locked.";}
function text(parent,tag,value){const node=document.createElement(tag);node.textContent=String(value);parent.appendChild(node);return node;}
function row(record){
 const article=document.createElement("article");
 text(article,"h2",record.organization);text(article,"p",record.name);text(article,"p",record.email);text(article,"p",record.proposal);
 text(article,"p","Received "+new Date(record.created_at*1000).toISOString().slice(0,10));
 text(article,"p","Consent: "+record.consent_version);
 const button=text(article,"button",record.reviewed_at?"Reviewed":"Mark reviewed");button.type="button";button.disabled=Boolean(record.reviewed_at);
 button.addEventListener("click",async ()=>{
   const seq=generation;button.disabled=true;
   try{const result=await fetch("/api/v2/admin/partnerships/"+encodeURIComponent(record.id)+"/reviewed",{method:"PATCH",headers:{"X-Admin-Token":credential},cache:"no-store"});
     if(seq!==generation)return;if(!result.ok)throw Error();button.textContent="Reviewed";
   }catch{if(seq===generation){button.disabled=false;status.textContent="Could not update review status.";}}
 });
 items.appendChild(article);
}
async function load(append=false){
 if(!credential)return;controller?.abort();controller=new AbortController();const seq=++generation;
 more.disabled=true;status.textContent="Loading private inbox…";
 try{
 const response=await fetch("/api/v2/admin/partnerships?limit=30"+(append&&before?"&before="+encodeURIComponent(before):""),{headers:{"X-Admin-Token":credential},cache:"no-store",signal:controller.signal});
 if(seq!==generation)return;
 if(response.status===401||response.status===403){clear();status.textContent="Authorization failed.";return;}
 if(!response.ok)throw Error();
 const data=await response.json();if(seq!==generation)return;
 if(!append)items.replaceChildren();data.items.forEach(row);before=data.next_before;
 status.textContent=items.children.length?"Private proposals loaded.":"No partnership proposals.";
 more.hidden=!before;lock.hidden=false;
 }catch{if(seq===generation)status.textContent="Private inbox unavailable.";}
 finally{if(seq===generation)more.disabled=false;}
}
$("inbox-form").addEventListener("submit",event=>{event.preventDefault();const value=token.value;clear();credential=value;token.value="";lock.hidden=false;load();});
more.addEventListener("click",()=>load(true));lock.addEventListener("click",clear);
window.addEventListener("pagehide",clear);
})();
