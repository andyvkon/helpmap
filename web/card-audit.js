"use strict";
(() => {
  // A strict, fixed transport contract. Never export arbitrary response strings or
  // raw record data. New schema/enum values require a reviewed UI update.
  const features=["favorite","share","google","apple","address","confirmed_hours"];
  const names=["Resource ID","Category","State","Review status","Favorites","Share","Google Maps","Apple Maps","Linked address","Confirmed hours"];
  const columns=["public_resource_id","category","state","status",...features,...features.map(f=>f+"_reason")];
  const outcomes=["Available","Fail","Protected","Unknown"], valid=new Set(outcomes);
  const states=new Set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(" "));
  const categories=new Set("food shelter medical free-clinics medical-financial-assistance health-insurance-enrollment legal jobs clothing wic emergency-shelter affordable-housing rental-assistance mental-health substance-use dental refugee childcare snap utility transportation education financial tax-preparation veterans disability domestic-violence benefits OTHER".split(" "));
  const reasons=new Set("PROTECTED_OR_SENSITIVE HUD_RUNTIME_LOOKUP_REQUIRED EXACT_PUBLIC_POLICY PUBLIC_ADDRESS_FORMAT LEDGER_BOUND_OR_UNAVAILABLE PUBLIC_DIRECTION_PROOF_REQUIRED FAVORITE_POLICY_ALLOWED PUBLIC_FAVORITE_POLICY_MISMATCH FAVORITE_UNPROVEN_CLIENT_SERVER PUBLIC_FAVORITE_PROOF_REQUIRED PUBLIC_DETAIL_POLICY OFFICIAL_PROVIDER_POLICY PUBLIC_PROVIDER_OR_ADDRESS_INVALID REPORTED_ONLY_NOT_CONFIRMED NO_CONFIRMED_HOURS".split(" "));
  // Exact server app/owner_card_audit.evaluate / aggregate policy reason contract.
  // Membership in a global enum alone is insufficient: malformed contradictory
  // public/protected evidence must never be rendered or exported as available.
  const reasonContract={
    favorite:{Available:["FAVORITE_POLICY_ALLOWED"],Fail:["PUBLIC_FAVORITE_POLICY_MISMATCH"],Protected:["PROTECTED_OR_SENSITIVE","PUBLIC_FAVORITE_PROOF_REQUIRED"],Unknown:["LEDGER_BOUND_OR_UNAVAILABLE","FAVORITE_UNPROVEN_CLIENT_SERVER"]},
    share:{Available:["PUBLIC_DETAIL_POLICY","OFFICIAL_PROVIDER_POLICY"],Fail:["PUBLIC_PROVIDER_OR_ADDRESS_INVALID"],Protected:["PROTECTED_OR_SENSITIVE","PUBLIC_DIRECTION_PROOF_REQUIRED"],Unknown:["LEDGER_BOUND_OR_UNAVAILABLE","HUD_RUNTIME_LOOKUP_REQUIRED"]},
    navigation:{Available:["EXACT_PUBLIC_POLICY"],Fail:["PUBLIC_ADDRESS_FORMAT"],Protected:["PROTECTED_OR_SENSITIVE","PUBLIC_DIRECTION_PROOF_REQUIRED"],Unknown:["LEDGER_BOUND_OR_UNAVAILABLE","HUD_RUNTIME_LOOKUP_REQUIRED"]},
    confirmed_hours:{Available:[],Fail:[],Protected:["PROTECTED_OR_SENSITIVE"],Unknown:["REPORTED_ONLY_NOT_CONFIRMED","NO_CONFIRMED_HOURS"]}
  };
  const reasonByFeature=[reasonContract.favorite,reasonContract.share,reasonContract.navigation,reasonContract.navigation,reasonContract.navigation,reasonContract.confirmed_hours];
  const same=(a,b)=>Array.isArray(a)&&a.length===b.length&&a.every((v,i)=>v===b[i]);
  const positiveId=id=>Number.isSafeInteger(id)&&id>0;
  function validateSnapshot(d){
    if(!d||d.schema_version!==1||!Array.isArray(d.rows)||!Number.isSafeInteger(d.mapped)||d.mapped<0||
      d.rows.length!==d.mapped||d.mapped>50000||!same(d.columns,columns)||!same(d.features,features)||
      typeof d.revision!=="string"||!/^[0-9a-f]{40}$/.test(d.revision)||
      typeof d.sampled_utc!=="string"||!/^[0-9T:+.Z-]{20,40}$/.test(d.sampled_utc)||
      !Number.isFinite(Date.parse(d.sampled_utc))||d.quick_check!=="ok")throw Error("Unexpected audit response");
    const tally=Object.fromEntries(features.map(f=>[f,Object.fromEntries(outcomes.map(o=>[o,0]))]));
    const seen=new Set();
    for(const r of d.rows){
      if(!Array.isArray(r)||r.length!==16||!(r[0]===null||positiveId(r[0]))||
         !categories.has(r[1])||!(states.has(r[2])||["UNKNOWN","WITHHELD"].includes(r[2]))||
         !["draft","published"].includes(r[3])||!r.slice(4,10).every(x=>valid.has(x))||
         !r.slice(10).every(x=>reasons.has(x)))throw Error("Unexpected audit response");
      if(!reasonByFeature.every((contract,i)=>contract[r[i+4]].includes(r[i+10]))||
         r[6]!==r[7]||r[7]!==r[8]||r[12]!==r[13]||r[13]!==r[14]||
         (r[5]==="Available"&&r[11]!== (r[3]==="published"?"PUBLIC_DETAIL_POLICY":"OFFICIAL_PROVIDER_POLICY")))
        throw Error("Unexpected audit reason contract");
      if((r[2]==="WITHHELD"||r.slice(10).includes("PROTECTED_OR_SENSITIVE"))&&
         (r[2]!=="WITHHELD"||r[0]!==null||!r.slice(4,10).every(x=>x==="Protected")||
          !r.slice(10).every(x=>x==="PROTECTED_OR_SENSITIVE")))throw Error("Unexpected protected identity");
      if(r[0]!==null){
        if(!states.has(r[2])||r[6]!=="Available"||r[7]!=="Available"||r[8]!=="Available"||
           r.slice(4,10).includes("Protected")||seen.has(r[0]))throw Error("Unexpected public identity");
        seen.add(r[0]);
      }
      for(let i=0;i<features.length;i++)tally[features[i]][r[i+4]]++;
    }
    for(const f of features)for(const o of outcomes)if(d.counts?.[f]?.[o]!==tally[f][o])throw Error("Audit totals mismatch");
    // Only validated fixed columns and minimal safe metadata survive in memory.
    return {mapped:d.mapped,rows:d.rows,counts:tally,revision:d.revision,sampled_utc:d.sampled_utc,quick_check:d.quick_check};
  }
  function matches(r,q){
    if(q.state&&r[2]!==q.state||q.category&&r[1]!==q.category||q.review&&r[3]!==q.review)return false;
    const checks=q.feature?[features.indexOf(q.feature)]:features.map((_,i)=>i);
    // Every constraint must match one and the same feature, never different
    // columns on a row (e.g. a Protected favorite + Unknown hours).
    return checks.some(i=>i>=0&&(!q.outcome||r[i+4]===q.outcome)&&(!q.reason||r[i+10]===q.reason)&&
      (!q.issues||["Fail","Unknown"].includes(r[i+4])));
  }
  function publicPath(r){
    // Draft map-proof identities are not public detail URLs. A published ID is
    // linked only if its public address and share action are policy-allowed.
    return r[3]==="published"&&positiveId(r[0])&&states.has(r[2])&&r[5]==="Available"&&r[6]==="Available"&&r[7]==="Available"&&r[8]==="Available"&&!r.slice(4,10).includes("Protected")?
      "/web/helpmap/resource.html?id="+r[0]:null;
  }
  const csvCell=v=>{
    let s=String(v??"");
    // Defense in depth: spreadsheet formula injection is never emitted, even
    // though the validated fixed enum contract excludes formula strings.
    if(/^[\s]*[=+\-@]|^[\t\r]/.test(s))s="'"+s;
    return '"'+s.replace(/"/g,'""')+'"';
  };
  function safeCsv(rows){return [columns.map(csvCell).join(","),...rows.map(r=>r.map(csvCell).join(","))].join("\r\n");}
  const compareText=new Intl.Collator("en",{numeric:true,sensitivity:"base"}).compare;
  function compareRows(a,b,sort,ascending){
    const x=a[sort],y=b[sort];
    if(x===null||y===null){if(x!==y)return x===null?1:-1;}
    const order=typeof x==="number"&&typeof y==="number"?x-y:compareText(String(x??""),String(y??""));
    return (ascending?order:-order)||compareText(a[1],b[1])||(a[0]??Number.MAX_SAFE_INTEGER)-(b[0]??Number.MAX_SAFE_INTEGER);
  }
  function pageSlice(view,page,size){
    size=[25,50,100,200].includes(size)?size:50;
    const max=Math.max(1,Math.ceil(view.length/size));
    page=Math.max(0,Math.min(Number.isInteger(page)?page:0,max-1));
    return {page,max,rows:view.slice(page*size,page*size+size)};
  }
  const reasonLabel=s=>s.toLowerCase().replaceAll("_"," ").replace(/^./,x=>x.toUpperCase());
  if(typeof module==="object"&&module.exports){module.exports={validateSnapshot,matches,publicPath,safeCsv,compareRows,pageSlice,columns,features,outcomes};return;}

  const $=id=>document.getElementById(id),form=$("scan-form"),token=$("audit-token"),status=$("audit-status");
  let rows=[],view=[],page=0,sort=1,ascending=true,snapshot=null,active=null,generation=0,reasonReturn=null;
  const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;return n;};
  function query(){return{state:$("state").value,category:$("category").value,review:$("review").value,
    outcome:$("outcome").value,feature:$("feature").value,reason:$("reason").value,issues:$("issues").checked};}
  function filters(){
    const q=query();view=rows.filter(r=>matches(r,q));view.sort((a,b)=>compareRows(a,b,sort,ascending));page=0;drawFilteredTotals();draw();
  }
  function closeReasons(){
    const d=$("reason-dialog");if(d.open&&typeof d.close==="function")d.close();else d.removeAttribute("open");
    $("reason-list").replaceChildren();
    if(reasonReturn?.isConnected)reasonReturn.focus({preventScroll:true});reasonReturn=null;
  }
  function showReasons(r,button){
    closeReasons();reasonReturn=button;const list=$("reason-list");
    for(let i=0;i<features.length;i++){const term=node("dt",names[i+4]),value=node("dd",r[i+4]+" · "+reasonLabel(r[i+10]));list.append(term,value);}
    const d=$("reason-dialog");if(typeof d.showModal==="function")d.showModal();else d.setAttribute("open","");
    $("reason-close").focus();
  }
  function draw(){
    const part=pageSlice(view,page,Number($("pagesize").value));page=part.page;const max=part.max;
    $("rows").replaceChildren();const frag=document.createDocumentFragment();
    for(const r of part.rows){
      const tr=node("tr");
      for(let i=0;i<10;i++){
        const td=node("td");
        if(i>=4){const badge=node("span",r[i],"badge "+r[i]);badge.title=reasonLabel(r[i+6]);badge.setAttribute("aria-label",r[i]+": "+reasonLabel(r[i+6]));td.append(badge);}
        else if(i===0&&publicPath(r)){const a=node("a",r[0]);a.href=publicPath(r);a.target="_blank";a.rel="noopener noreferrer";a.referrerPolicy="no-referrer";a.setAttribute("aria-label","Open published resource "+r[0]+" in a new tab");td.append(a);}
        else if(i===3)td.textContent=r[i]==="draft"?"Pending Review":"Published";
        else td.textContent=r[i]??"Withheld";
        tr.append(td);
      }
      const td=node("td"),button=node("button","Reasons","reason-button");button.type="button";button.setAttribute("aria-haspopup","dialog");
      button.addEventListener("click",()=>showReasons(r,button));td.append(button);tr.append(td);frag.append(tr);
    }
    $("rows").append(frag);
    $("shown").textContent=view.length.toLocaleString()+" of "+rows.length.toLocaleString()+" mapped records";
    $("page").textContent="Page "+(page+1)+" of "+max;$("prev").disabled=page===0;$("next").disabled=page>=max-1;
  }
  function drawFilteredTotals(){
    const f=$("feature").value,ix=f?4+features.indexOf(f):-1;
    const tally={Fail:0,Unknown:0,Protected:0};
    for(const r of view)for(const kind of Object.keys(tally))if(ix>=0?r[ix]===kind:r.slice(4,10).includes(kind))tally[kind]++;
    $("filtered-info").textContent="Records with "+(f?names[ix]:"any feature")+" — Fail "+tally.Fail.toLocaleString()+" · Unknown "+tally.Unknown.toLocaleString()+" · Protected "+tally.Protected.toLocaleString()+". Counts may overlap.";
  }
  function choices(id,values,label=x=>x){
    const el=$(id);el.replaceChildren(node("option","All"));el.options[0].value="";
    for(const value of values){const option=node("option",label(value));option.value=value;el.append(option);}
  }
  function show(data){
    snapshot=validateSnapshot(data);rows=snapshot.rows;
    $("meta").textContent=snapshot.mapped.toLocaleString()+" mapped · SQLite quick check "+snapshot.quick_check+" · "+snapshot.sampled_utc+" · revision "+snapshot.revision.slice(0,12);
    const summary=$("summary");summary.replaceChildren();
    for(const [i,f] of features.entries()){
      const box=node("div",undefined,"metric");box.append(node("strong",names[i+4]));
      for(const k of outcomes)box.append(node("span",k+": "+snapshot.counts[f][k].toLocaleString()));summary.append(box);
    }
    choices("state",[...new Set(rows.map(r=>r[2]))].sort());
    choices("category",[...new Set(rows.map(r=>r[1]))].sort());
    choices("reason",[...new Set(rows.flatMap(r=>r.slice(10)))].sort(),reasonLabel);
    $("result").hidden=false;$("clear").disabled=false;filters();
  }
  for(const [i,label] of names.entries()){
    const th=node("th");th.scope="col";const button=node("button",label);button.type="button";
    button.addEventListener("click",()=>{ascending=sort===i?!ascending:true;sort=i;for(const t of $("head").children)t.removeAttribute("aria-sort");th.setAttribute("aria-sort",ascending?"ascending":"descending");filters();});
    if(i===sort)th.setAttribute("aria-sort","ascending");th.append(button);$("head").append(th);
  }
  const reasonHead=node("th","Reason codes");reasonHead.scope="col";$("head").append(reasonHead);
  for(const [i,f] of features.entries()){const opt=node("option",names[i+4]);opt.value=f;$("feature").append(opt);}
  for(const id of ["state","category","review","feature","reason"])$(id).addEventListener("change",filters);
  $("issues").addEventListener("change",()=>{if($("issues").checked&&["Available","Protected"].includes($("outcome").value))$("outcome").value="";filters();});
  $("outcome").addEventListener("change",()=>{if(["Available","Protected"].includes($("outcome").value))$("issues").checked=false;filters();});
  $("pagesize").addEventListener("change",()=>{page=0;draw();});
  $("prev").addEventListener("click",()=>{page--;draw();});$("next").addEventListener("click",()=>{page++;draw();});
  $("reason-close").addEventListener("click",closeReasons);
  $("reason-dialog").addEventListener("close",()=>{$("reason-list").replaceChildren();if(reasonReturn?.isConnected)reasonReturn.focus({preventScroll:true});reasonReturn=null;});
  $("download").addEventListener("click",()=>{
    if(!snapshot)return;
    const url=URL.createObjectURL(new Blob([safeCsv(view)],{type:"text/csv;charset=utf-8"}));
    const a=node("a");a.href=url;a.download="helpmap-staging-card-audit.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  function clearSnapshot(message="Snapshot cleared. Run a new authorized scan."){
    generation++;active?.abort();active=null;token.value="";snapshot=null;rows=[];view=[];page=0;
    closeReasons();$("result").hidden=true;$("summary").replaceChildren();$("rows").replaceChildren();
    for(const id of ["meta","shown","filtered-info","page"])$(id).textContent="";
    for(const id of ["state","category","review","feature","reason","outcome"])$(id).value="";
    $("issues").checked=false;$("scan").disabled=false;$("clear").disabled=true;status.textContent=message;
  }
  $("clear").addEventListener("click",()=>clearSnapshot());
  window.addEventListener("pagehide",()=>clearSnapshot());
  form.addEventListener("submit",async e=>{
    e.preventDefault();const credential=token.value;clearSnapshot("Auditing the mapped population. One read-only snapshot…");
    const current=generation,controller=new AbortController();active=controller;$("scan").disabled=true;$("clear").disabled=false;
    try{
      const res=await fetch("/api/v2/control-center/card-audit",{method:"POST",headers:{"X-HelpMap-Scoped-Token":credential},cache:"no-store",credentials:"same-origin",referrerPolicy:"no-referrer",signal:controller.signal});
      if(current!==generation)return;
      if(!res.ok){status.textContent=res.status===401?"Authorization failed. Owner token required.":res.status===404?"Card audit available only on Staging.":res.status===429?"Audit is busy or cooling down. Retry shortly.":"Audit unavailable; try again later.";return;}
      const data=await res.json();if(current!==generation)return;
      show(data);status.textContent="Snapshot complete. No changes were made.";
    }catch{if(current===generation)status.textContent="Audit could not be loaded or its safe format was not recognized.";}
    finally{if(current===generation){active=null;$("scan").disabled=false;$("clear").disabled=!snapshot;}}
  });
})();
