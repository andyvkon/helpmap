"use strict";
/* Isolated unit harness for actual i18n + reviews scripts. No browser, database or network. */
const assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const root=path.resolve(__dirname,"../web/helpmap");
const html=fs.readFileSync(path.join(root,"reviews.html"),"utf8");
const source=fs.readFileSync(path.join(root,"reviews.js"),"utf8");
const i18nSource=fs.readFileSync(path.join(root,"i18n.js"),"utf8");
class Element {
  constructor(tag="div"){Object.assign(this,{tag,children:[],dataset:{},listeners:{},attrs:{},value:"",checked:false,disabled:false,required:false,hidden:false,_text:""});}
  get textContent(){return this._text+this.children.map(x=>x.textContent).join("");}
  set textContent(v){this._text=String(v);this.children=[];}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;this._text="";}
  addEventListener(name,cb){(this.listeners[name]??=[]).push(cb);}
  emit(name,event={target:this,preventDefault(){}}){return Promise.all((this.listeners[name]||[]).map(fn=>fn(event)));}
  setAttribute(k,v){this.attrs[k]=String(v);}
  getAttribute(k){return this.attrs[k];}
  querySelector(s){return s==="button[type=submit]"?this.submitButton:null;}
}
const flush=()=>new Promise(r=>setImmediate(r));
const originalName="Original Reviewer";
const originalOrg="Original Organization";
const originalText="<img src=x onerror=alert(1)> original text";
function harness(search="",saved=null){
  const ids={};
  for(const match of html.matchAll(/\bid="([^"]+)"/g)) ids[match[1]]=new Element();
  const nodes=Object.values(ids), staticNodes=[];
  // Ensure the common i18n handles all fixed labels, including nav's aria-label.
  for(const match of html.matchAll(/data-i18n="([^"]+)"/g)){
    const n=new Element();n.dataset.i18n=match[1];staticNodes.push(n);
  }
  const nav=new Element();nav.setAttribute("data-i18n-label","reviewsNav");staticNodes.push(nav);
  const defaults={kind:"community",filter:"",rating:"",category:"",found:"",received:"",independence:"unspecified"};
  for(const [id,v] of Object.entries(defaults))ids[id].value=v;
  const submit=new Element("button");ids.reviewForm.submitButton=submit;
  ids.reviewForm.reset=()=>{for(const [id,v] of Object.entries(defaults))ids[id].value=v;for(const id of ["publicConsent","identityConsent","evidenceUseConsent"])ids[id].checked=false;};
  const listeners={}, storage=new Map(saved?[["helpmap.language",saved]]:[]),requests=[];
  const result={id:12,kind:"expert",name:originalName,organization:originalOrg,text:originalText,category:"jobs",
    independence:"independent",found:true,received_help:false,dimensions:{security:4},verification:{identity:true},role:"Engineer",
    profile:"https://github.com/example-user"};
  const scopedFixture={...result,id:13,kind:"community",resource_id:17,organization:undefined};
  const unrelated={id:14,kind:"community",resource_id:99,text:"Unrelated organization fixture"};
  let response={status:201,ok:true},throwNetwork=false,feed=search.includes("resource_id=17")?[scopedFixture,result,unrelated]:[result],sequence=0;
  const all=()=>{const out=[];function add(n){out.push(n);n.children.forEach(add);} [...nodes,...staticNodes].forEach(add);return out;};
  const document={
    documentElement:{lang:"en"},title:"",
    getElementById(id){return ids[id]||all().find(n=>n.id===id)||null;},
    createElement(tag){return new Element(tag);},
    querySelectorAll(s){if(s==="[data-i18n]")return all().filter(n=>n.dataset.i18n);const m=/^\[(data-i18n-\w+)\]$/.exec(s);return m?all().filter(n=>n.attrs[m[1]]):[];},
    addEventListener(k,cb){(listeners[k]??=[]).push(cb);},
    dispatchEvent(e){for(const f of listeners[e.type]||[])f(e);}
  };
  const localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)};
  const window={localStorage};
  const context=vm.createContext({document,window,location:{search},URLSearchParams,Intl,CustomEvent:class{constructor(type,opts){this.type=type;this.detail=opts?.detail;}},
    navigator:{language:"ru"},crypto:{randomUUID:()=>String(++sequence)},
    fetch:async(url,opts={})=>{requests.push({url,opts});if(opts.method==="POST"){if(throwNetwork)throw Error("internal details");return response;}return {ok:true,json:async()=>({items:feed})};}
  });
  vm.runInContext(i18nSource,context,{filename:"i18n.js"});vm.runInContext(source,context,{filename:"reviews.js"});
  return {context,document,ids,storage,requests,i18n:window.HelpMapI18n,setResponse:(status)=>response={status,ok:status<400},setNetwork:(v)=>throwNetwork=v,setFeed:(v)=>feed=v,
    async lang(code){ids.helpmapLanguage.value=code;await ids.helpmapLanguage.emit("change");},async submit(){await ids.reviewForm.emit("submit");},
    async event(id,name="change"){await ids[id].emit(name);}};
}
function payload(h){return JSON.parse(h.requests.filter(r=>r.opts.method==="POST").at(-1).opts.body);}
(async()=>{
  const community=harness("?kind=community&resource_id=17");
  await flush();
  assert.equal(community.i18n.language,"en","default must ignore browser locale");
  assert(community.requests[0].url.includes("kind=community")&&community.requests[0].url.includes("resource_id=17"));
  assert(community.ids.filter.hidden&&community.ids.filterLabel.hidden);
  assert(!community.ids.results.textContent.includes("Unrelated organization fixture"));
  assert(!community.ids.results.textContent.includes(originalOrg));
  const expectedHeadings={en:"Community Reviews",es:"Reseñas de la comunidad",uk:"Відгуки громади",ru:"Отзывы сообщества"};
  const expectedExpert={en:"Independent Professional Reviews",es:"Evaluaciones profesionales independientes",uk:"Незалежні професійні оцінки",ru:"Независимые профессиональные оценки"};
  community.ids.text.value="Existing draft text stays unchanged";
  community.ids.publicConsent.checked=true;await community.event("publicConsent");
  community.ids.identityConsent.checked=true;await community.event("identityConsent");
  community.ids.name.value="Name stays unchanged";
  community.ids.rating.value="4";community.ids.category.value="jobs";community.ids.found.value="true";community.ids.received.value="false";
  const before=community.requests.length;
  for(const lang of ["en","es","uk","ru"]){
    await community.lang(lang);
    assert.equal(community.document.documentElement.lang,lang);
    assert.equal(community.ids.reviewHeading.textContent,expectedHeadings[lang]);
    assert.equal(community.storage.get("helpmap.language"),lang);
    assert.equal(community.ids.text.value,"Existing draft text stays unchanged");
    assert.equal(community.ids.name.value,"Name stays unchanged");
    assert.equal(community.ids.rating.value,"4");assert.equal(community.ids.category.value,"jobs");
    assert.equal(community.ids.publicConsent.checked,true);assert.equal(community.ids.identityConsent.checked,true);
    assert(community.ids.resourceContext.textContent.includes("17"));
    assert(community.ids.results.textContent.includes(originalName));
    assert(!community.ids.results.textContent.includes(originalOrg));
    assert(community.ids.results.textContent.includes(originalText));
    for(const node of community.document.querySelectorAll("[data-i18n]"))
      assert.notEqual(node.textContent,node.dataset.i18n,"every fixed key must resolve in "+lang);
  }
  assert.equal(community.requests.length,before,"language changes are local, no fetches");
  community.setResponse(429);await community.submit();
  const first=payload(community);
  assert.deepEqual(first,{kind:"community",text:"Existing draft text stays unchanged",public_consent:true,identity_consent:true,
    resource_id:17,rating:4,category:"jobs",found:true,received_help:false,name:"Name stays unchanged",submission_id:"1"});
  assert.equal(community.ids.submitStatus.textContent,community.i18n.t("reviewsRateLimit"));
  await community.lang("es");
  assert.equal(community.ids.submitStatus.textContent,community.i18n.t("reviewsRateLimit"));
  community.setResponse(409);await community.submit();
  assert.deepEqual(payload(community),first,"language change did not alter exact payload or retry ID");
  assert.equal(community.ids.submitStatus.textContent,community.i18n.t("reviewsDuplicate"));
  community.setNetwork(true);await community.submit();assert.equal(community.ids.submitStatus.textContent,community.i18n.t("reviewsSubmissionUnavailable"));
  community.setNetwork(false);community.setResponse(400);await community.submit();assert.equal(community.ids.submitStatus.textContent,community.i18n.t("reviewsInvalid"));
  community.setResponse(201);await community.submit();assert.equal(community.ids.submitStatus.textContent,community.i18n.t("reviewsThankYou"));

  // All seven newly supported public-map categories are selectable, localized,
  // submitted unchanged, and rendered with a human-readable category label.
  const added={"affordable-housing":"catAffordableHousing","free-clinics":"catFreeClinics",
    "medical-financial-assistance":"catMedicalFinancial","health-insurance-enrollment":"catInsuranceEnrollment",
    dental:"catDental", veterans:"catVeterans", benefits:"catBenefits"};
  const categoryHtml=html.match(/<select id="category">([\s\S]*?)<\/select>/)[1];
  for(const [category,key] of Object.entries(added)){
    assert(categoryHtml.includes('value="'+category+'" data-i18n="'+key+'"'));
    const item=harness("?kind=community");await flush();
    item.setFeed([{id:12,kind:"community",text:"Synthetic category review",category}]);
    await item.event("filter");await flush();
    item.ids.category.value=category;item.ids.text.value="Synthetic category review";
    item.ids.publicConsent.checked=true;await item.event("publicConsent");
    for(const lang of ["en","es","uk","ru"]){
      await item.lang(lang);
      assert.notEqual(item.i18n.t(key),key);
      assert(item.ids.results.textContent.includes(item.i18n.t(key)));
      assert.equal(item.ids.category.value,category);
    }
    item.setResponse(429);await item.submit();assert.equal(payload(item).category,category);
  }
  for(const guarded of ["domestic-violence","mental-health","substance-use","childcare","shelter"])
    assert(!categoryHtml.includes('value="'+guarded+'"'));

  const expert=harness("?kind=expert","uk");await flush();
  assert(expert.ids.results.textContent.includes(originalOrg));
  assert.equal(expert.i18n.language,"uk");assert.equal(expert.ids.reviewHeading.textContent,expectedExpert.uk);
  assert.equal(expert.ids.kind.value,"expert");assert.equal(expert.ids.filter.value,"expert");
  assert.equal(expert.ids.identityConsent.disabled,true);
  assert.equal(expert.ids.publicConsent.checked,false);
  expert.ids.evidenceUseConsent.checked=true;
  expert.ids.text.value="Independent test evaluation";
  expert.ids.reviewDate.value="2026-12-23";expert.ids.projectVersion.value="Synthetic version";expert.ids.method.value="Synthetic method";
  expert.ids.independence.value="independent";expert.ids.conflicts.value=expert.ids.shortcomings.value=expert.ids.recommendations.value="";
  expert.document.getElementById("d_security").value="4";
  for(const lang of ["ru","en","es","uk"]){
    await expert.lang(lang);
    assert.equal(expert.ids.reviewHeading.textContent,expectedExpert[lang]);
    assert.equal(expert.ids.filter.value,"expert");assert(expert.ids.evidenceUseConsent.checked);
    assert(!expert.ids.publicConsent.checked);assert(expert.ids.identityConsent.disabled);
    assert.equal(expert.document.getElementById("d_security").value,"4");
  }
  expert.setResponse(429);await expert.submit();
  assert.deepEqual(payload(expert),{kind:"expert",text:"Independent test evaluation",public_consent:false,identity_consent:false,
    evidence_use_consent:true,review_date:"2026-12-23",project_version:"Synthetic version",method:"Synthetic method",
    independence:"independent",conflicts:"",shortcomings:"",recommendations:"",dimensions:{security:4},submission_id:"1"});
  for(const bad of ["?resource_id=private@example.test","?resource_id=0","?resource_id=17&resource_id=99","?kind=expert&resource_id=17"]){
    const invalid=harness(bad);await flush();assert.equal(invalid.requests.length,0);
    assert(invalid.ids.reviewForm.hidden&&!invalid.ids.resourceScopeNotice.hidden);
    await invalid.submit();assert.equal(invalid.requests.length,0);
  }
  const invalidSaved=harness("","bogus");await flush();assert.equal(invalidSaved.i18n.language,"en");
  assert(html.includes('<div lang="en"><p>Do not include immigration status'));
  assert(html.includes('This is optional and does not authorize public publication or file sharing.'));
  assert(!html.match(/id="(?:publicConsent|identityConsent|evidenceUseConsent)"[^>]*\bchecked\b/));
  console.log("PASS review localization: 4 locales, default/persistence, unchanged authored text/inputs, local-only language changes, exact community/expert consent payload, idempotent retry, localized status, English originals.");
})().catch(e=>{console.error(e);process.exitCode=1;});
