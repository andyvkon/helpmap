"use strict";
(()=>{
  const $=id=>document.getElementById(id),add=(parent,tag,text)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n};
  const fields={received_help:"Assistance received",found_training:"Training found",reported_employment:"Employment obtained"};
  let cursor=null,sequence=0;
  const auth=()=>({"X-HelpMap-Scoped-Token":$("token").value});
  const value=x=>x===null?"Not answered":x===1?"Yes":"No";
  function item(r){
    const article=document.createElement("article");
    add(article,"h3","Anonymous report #"+r.id+" — "+r.state);
    for(const [k,label] of Object.entries(fields))add(article,"p",label+": "+value(r[k]));
    if(r.state==="withdrawn")return article;
    const label=add(article,"label","Aggregation decision");
    const select=document.createElement("select");label.append(select);
    for(const [v,t] of [["","Choose a decision"],["approved","Approve for aggregation only"],["rejected","Reject"],["withdrawn","Withdraw"]]){
      const o=document.createElement("option");o.value=v;o.textContent=t;select.append(o)
    }
    const button=add(article,"button","Save outcome decision");button.type="button";button.disabled=true;
    select.addEventListener("change",()=>button.disabled=!select.value);
    const status=add(article,"p","");status.setAttribute("role","status");
    button.addEventListener("click",async()=>{
      button.disabled=true;
      try{
        const response=await fetch("/api/v2/admin/outcomes/"+r.id,{method:"PATCH",headers:{...auth(),"Content-Type":"application/json"},body:JSON.stringify({state:select.value}),cache:"no-store"});
        if(!response.ok)throw Error("Decision refused ("+response.status+").");
        article.remove();$("outcome-admin-status").textContent="Decision saved. Aggregation approval is not verification.";
      }catch(error){status.textContent=error.message||"Could not save."}
      finally{button.disabled=!select.value}
    });
    return article;
  }
  async function load(reset){
    const seq=++sequence;
    if(reset){cursor=null;$("outcome-items").replaceChildren()}
    $("outcome-admin-status").textContent="Loading…";
    $("outcome-load").disabled=$("outcome-next").disabled=true;
    try{
      const q=new URLSearchParams({state:$("outcome-filter").value,limit:"30"});
      if(cursor)q.set("before",cursor);
      const response=await fetch("/api/v2/admin/outcomes?"+q,{headers:auth(),cache:"no-store"});
      if(seq!==sequence)return;
      if(!response.ok)throw Error("Queue refused ("+response.status+").");
      const data=await response.json();
      if(seq!==sequence)return;
      for(const r of data.items)$("outcome-items").append(item(r));
      cursor=data.items.at(-1)?.id||cursor;
      $("outcome-next").hidden=data.items.length<30;
      $("outcome-admin-status").textContent=data.items.length?"Outcome queue loaded.":"No outcome reports in this queue.";
    }catch(error){if(seq===sequence)$("outcome-admin-status").textContent=error.message||"Queue unavailable."}
    finally{if(seq===sequence)$("outcome-load").disabled=$("outcome-next").disabled=false}
  }
  $("outcome-load").addEventListener("click",()=>load(true));
  $("outcome-next").addEventListener("click",()=>load(false));
  $("outcome-filter").addEventListener("change",()=>{++sequence;cursor=null;$("outcome-items").replaceChildren();$("outcome-next").hidden=true;$("outcome-load").disabled=$("outcome-next").disabled=false;$("outcome-admin-status").textContent="Select Load outcome queue."});
  window.addEventListener("pagehide",()=>{++sequence;cursor=null;$("outcome-items").replaceChildren();$("outcome-next").hidden=true;$("outcome-admin-status").textContent="Select Load outcome queue."});
})();
