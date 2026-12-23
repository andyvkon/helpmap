"use strict";
(() => {
  const $=id=>document.getElementById(id);
  const fields={received_help:["outcome-help","Assistance received"],found_training:["outcome-training","Training opportunity found"],reported_employment:["outcome-employment","Employment obtained"]};
  const choice=id=>$(id).value===""?null:$(id).value==="true";
  let prior=null;
  async function loadSummary(){
    try{
      const response=await fetch("/api/v2/outcomes/summary",{cache:"no-store",credentials:"same-origin"});
      if(!response.ok)throw Error();
      const data=await response.json();
      if(data.state==="no_approved_reports"){
        $("outcome-summary").textContent="No approved anonymous outcome reports yet.";return;
      }
      const counts=Object.keys(fields).map(k=>{
        const value=data.counts[k];return fields[k][1]+": "+(Number.isSafeInteger(value)&&value>=5?"at least "+value+" anonymous affirmative reports":"not enough reports to display");
      });
      $("outcome-summary").textContent=counts.join(" · ")+". Counts are self-reports only, not unique users or independently verified outcomes.";
    }catch{$("outcome-summary").textContent="Outcome summary temporarily unavailable."}
  }
  $("outcome-form").addEventListener("submit",async e=>{
    e.preventDefault();
    const data={consent:$("outcome-consent").checked};
    for(const [k,[id]] of Object.entries(fields))data[k]=choice(id);
    if(!data.consent||Object.keys(fields).every(k=>data[k]===null)){
      $("outcome-status").textContent="Choose at least one answer and confirm voluntary consent.";return;
    }
    const key=JSON.stringify(data);
    if(!prior||prior.key!==key)prior={key,id:crypto.randomUUID()};
    data.submission_id=prior.id;
    $("outcome-submit").disabled=true;
    try{
      const response=await fetch("/api/v2/outcomes",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),cache:"no-store",credentials:"same-origin"});
      if(!response.ok)throw Error(response.status===429?"Too many reports. Try again later.":"Could not submit; try again later.");
      $("outcome-status").textContent="Thank you. Your report is awaiting moderation and is not counted yet.";
      e.target.reset();prior=null;
    }catch(error){$("outcome-status").textContent=error.message||"Submission unavailable."}
    finally{$("outcome-submit").disabled=false}
  });
  loadSummary();
})();
