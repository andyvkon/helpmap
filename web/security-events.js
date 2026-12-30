"use strict";
(() => {
 const by=id=>document.getElementById(id),form=by("security-control"),out=by("security-result"),list=by("security-event-list");
 function card(key,value){const dt=document.createElement("dt"),dd=document.createElement("dd");dt.textContent=key;dd.textContent=value;list.append(dt,dd);}
 form.addEventListener("submit",async e=>{
   e.preventDefault();list.replaceChildren();out.textContent="Working…";
   const op=by("security-op").value,token=by("security-token").value;
   by("security-token").value="";
   if(!["read","block","unblock"].includes(op))return;
   const headers={"X-Admin-Token":token};
   const opts={method:"GET",headers,cache:"no-store",credentials:"same-origin",referrerPolicy:"no-referrer"};
   if(op!=="read"){
     if(!confirm("Apply this temporary public-search IP control?")){out.textContent="Cancelled.";return;}
     headers["Content-Type"]="application/json";opts.method="POST";
     const body={ip:by("security-ip").value};
     if(op==="block"){body.minutes=Number(by("security-minutes").value);body.reason=by("security-reason").value;}
     opts.body=JSON.stringify(body);
   }
   try{
     const r=await fetch("/api/v2/admin/security-events"+(op==="read"?"":"/"+op),opts);
     if(!r.ok){out.textContent=r.status===401?"Owner authorization required.":"Action unavailable or rejected.";return;}
     const d=await r.json();
     if(op==="read"){
       out.textContent=d.status==="enabled"?"Sampled 24-hour security observations":"Security controls disabled or unavailable";
       for(const b of d.blocks||[])card("Temporary block: "+b.ip,b.reason+" · expires "+new Date(b.expires_utc*1000).toISOString());
       for(const row of d.events||[])card(row.kind,row.ip+" · "+new Date(row.utc*1000).toISOString());
     }else out.textContent="Action accepted; refresh to inspect. Enforcement cache refreshes within 5 seconds.";
   }catch{out.textContent="Security controls unavailable.";}
 });
})();
