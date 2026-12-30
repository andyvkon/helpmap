"use strict";
(() => {
  const $=id=>document.getElementById(id);
  const t=(key,params)=>window.HelpMapPublicContent.t(key,params);
  let summary=null, statusKey="", summaryFailed=false;
  function showStatus(key){statusKey=key; $("outcome-status").textContent=t(key);}
  function renderSummary(){
    const node=$("outcome-summary");node.removeAttribute("data-page-text");
    if(summaryFailed){node.textContent=t("Outcome summary temporarily unavailable.");return;}
    if(!summary){node.textContent=t("Outcome summary not loaded.");return;}
    if(summary.state==="no_approved_reports"){node.textContent=t("No approved anonymous outcome reports yet.");return;}
    const values=Object.keys(fields).map(k=>{const value=summary.counts[k];return t(fields[k][1])+": "+(Number.isSafeInteger(value)&&value>=5?t("at least {n} anonymous affirmative reports",{n:window.HelpMapI18n.number(value)}):t("not enough reports to display"));});
    node.textContent=values.join(" · ")+t(". Counts are self-reports only, not unique users or independently verified outcomes.");
  }
  const fields={received_help:["outcome-help","Assistance received"],found_training:["outcome-training","Training opportunity found"],reported_employment:["outcome-employment","Employment obtained"]};
  const choice=id=>$(id).value===""?null:$(id).value==="true";
  let prior=null;
  async function loadSummary(){
    try{
      const response=await fetch("/api/v2/outcomes/summary",{cache:"no-store",credentials:"same-origin"});
      if(!response.ok)throw Error();
      summary=await response.json();renderSummary();
    }catch{summaryFailed=true;renderSummary();}
  }
  $("outcome-form").addEventListener("submit",async e=>{
    e.preventDefault();
    const data={consent:$("outcome-consent").checked};
    for(const [k,[id]] of Object.entries(fields))data[k]=choice(id);
    if(!data.consent||Object.keys(fields).every(k=>data[k]===null)){
      showStatus("Choose at least one answer and confirm voluntary consent.");return;
    }
    const key=JSON.stringify(data);
    if(!prior||prior.key!==key)prior={key,id:crypto.randomUUID()};
    data.submission_id=prior.id;
    $("outcome-submit").disabled=true;
    try{
      const response=await fetch("/api/v2/outcomes",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),cache:"no-store",credentials:"same-origin"});
      if(!response.ok)throw Error(response.status===429?"Too many reports. Try again later.":"Could not submit; try again later.");
      showStatus("Thank you. Your report is awaiting moderation and is not counted yet.");
      e.target.reset();prior=null;
    }catch(error){showStatus(["Too many reports. Try again later.","Could not submit; try again later."].includes(error.message)?error.message:"Submission unavailable.")}
    finally{$("outcome-submit").disabled=false}
  });
  document.addEventListener("helpmap:languagechange",()=>{renderSummary();if(statusKey)showStatus(statusKey);});
  loadSummary();
})();
