"use strict";
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=path.join(__dirname,'../web/helpmap');
const src=fs.readFileSync(path.join(root,'index.html'),'utf8');
const between=(a,b)=>src.slice(src.indexOf(a),src.indexOf(b,src.indexOf(a)));
const button=(type)=>({dataset:{type},append(e){this.badge=e},querySelector(){return this.badge},setAttribute(){},classList:{toggle(){}}});
const btns=['all','emergency-shelter','affordable-housing','rental-assistance','medical'].map(button);
const label={hidden:false,classList:{toggle(k,v){assert.equal(k,'visually-hidden');label.hidden=v}}};
const medicalBtns=['free-clinics','medical-financial-assistance','health-insurance-enrollment'].map(type=>({...button(type),dataset:{medical:type},hidden:true}));
const medicalMenu={hidden:true,open:false,querySelectorAll:selector=>{assert.equal(selector,'[data-medical]');return medicalBtns;}};
const medicalScope={textContent:''},emergencyMedical={hidden:true},marketIl={hidden:true};
const context=vm.createContext({console,buttons:btns,$:id=>({medicalAccessModels:medicalMenu,medicalAccessScope:medicalScope,categoryScopeLabel:label,medicalIllinoisEmergencyReferral:emergencyMedical,medicalMarketplaceIlApply:marketIl}[id]),searchMode:'overview',selectedState:null,searchCenter:null,selectedCategories:[],selectedServiceCosts:[],nationalCostCounts:null,document:{querySelectorAll:()=>[...btns,...medicalBtns],createElement:()=>({classList:{toggle(){}}}),activeElement:null},categoryGrid:{querySelectorAll:()=>btns,contains:()=>false,append(){}},t:x=>x,i18n:{number:String},coverageSnapshot:{mapped_resources:10263,mapped_breakdown:{category:[{label:"emergency-shelter",count:28},{label:"affordable-housing",count:10202},{label:"rental-assistance",count:33},{label:"shelter",count:99}]}},localCountsActive:false});
vm.runInContext(between('    const CATEGORY_KEYS =','    const NATIONAL_HELP')+between('    const categoryOrder =','    const categoryGrid =')+between('    function renderMedicalEligibilityReferrals()','    function renderFilterCount()')+between('    function drawCategoryBadges()','    function drawCoverage()')+'\ndrawCategoryBadges();',context)
assert.deepEqual(btns.slice(1,4).map(b=>b.badge.textContent),['28','10202','33']);assert(label.hidden);
context.selectedServiceCosts=['free'];context.nationalCostCounts={total:4,categories:{'emergency-shelter':1,'affordable-housing':2,'rental-assistance':1,medical:0}};
vm.runInContext('drawCategoryBadges()',context);assert.deepEqual(btns.slice(1,4).map(b=>b.badge.textContent),['1','2','1']);
context.selectedServiceCosts=[];context.nationalCostCounts=null;
context.searchMode='state';context.localCountsActive=true;context.localCounts={total:6,categories:{'emergency-shelter':1,'affordable-housing':2,'rental-assistance':3,shelter:6}};
vm.runInContext('drawCategoryBadges()',context);assert.deepEqual(btns.slice(1,4).map(b=>b.badge.textContent),['1','2','3']);assert(label.hidden);
context.localCountsActive=false;vm.runInContext('drawCategoryBadges()',context);assert(!label.hidden, 'A local result with nationwide category badges must show scope.');
assert(!/data-type="shelter"|data-housing="shelter"/.test(src));
console.log('PASS: actual national/local count implementation isolates all three categories');
// Exact extracted medical grouping/count functions. Distinct nationwide rows
// contribute once; an unavailable category stays hidden, but local zero remains.
assert(medicalMenu.hidden);assert(medicalBtns.every(b=>b.hidden));
context.coverageSnapshot.mapped_breakdown.category.push({label:"medical",count:10},{label:"free-clinics",count:4},{label:"medical-financial-assistance",count:2});
context.localCountsActive=false;context.selectedCategories=[];
vm.runInContext('drawCategoryBadges()',context);
assert.equal(btns[4].badge.textContent,'16');assert.equal(medicalMenu.hidden,false);
assert.deepEqual(medicalBtns.map(b=>b.hidden),[false,false,true]);
assert.deepEqual(Array.from(vm.runInContext('activeMedicalAccess()',context)),['medical','free-clinics','medical-financial-assistance']);
context.localCountsActive=true;context.localCounts={total:2,categories:{medical:2,'free-clinics':0,'medical-financial-assistance':0}};
vm.runInContext('drawCategoryBadges()',context);
assert.equal(btns[4].badge.textContent,'2');assert.equal(medicalBtns[0].badge.textContent,'0');assert.equal(medicalBtns[0].hidden,false);
assert.equal(medicalScope.textContent,'categoryScopeLocal');
context.selectedCategories=['free-clinics'];vm.runInContext('drawCategoryBadges()',context);
assert.equal(medicalMenu.open,true);
context.searchMode='state';context.selectedState='IL';vm.runInContext('drawCategoryBadges()',context);assert(!emergencyMedical.hidden&&!marketIl.hidden);
context.selectedState='IN';vm.runInContext('drawCategoryBadges()',context);assert(emergencyMedical.hidden&&marketIl.hidden);
context.searchMode='zip';context.searchCenter={state:'IL'};vm.runInContext('drawCategoryBadges()',context);assert(!emergencyMedical.hidden&&!marketIl.hidden);
context.searchMode='near-me';vm.runInContext('drawCategoryBadges()',context);assert(emergencyMedical.hidden&&marketIl.hidden);
console.log('PASS: exact medical union/count, nationally zero hidden, locally zero visible, current selection expands the access model menu, Illinois referral scope');
const handlers={},deleted=[],stored=['helpmap-public-offline-v1','helpmap-public-offline-v2','unrelated-cache'],fetches=[];
let originResponse=()=>new Response('ok',{status:200,statusText:'OK',headers:{'Cache-Control':'public,max-age=86400','Content-Type':'text/javascript','Content-Security-Policy':"default-src 'self'",'X-Content-Type-Options':'nosniff','X-Other-Fixture':'retain'}});
const sw=vm.createContext({URL,Request,Response,Headers,self:{location:{href:'https://fixture.invalid/web/helpmap/service-worker.js'},registration:{scope:'https://fixture.invalid/web/helpmap/'},addEventListener:(k,v)=>handlers[k]=v,skipWaiting:async()=>{},clients:{claim:async()=>{}}},caches:{keys:async()=>stored,delete:async k=>deleted.push(k),open:async()=>({match:async()=>undefined,addAll:async()=>{}})},fetch:async(req,options)=>{fetches.push([req.url,options]);return originResponse()}});
vm.runInContext(fs.readFileSync(path.join(root,'service-worker.js'),'utf8'),sw);
(async()=>{
 let promise;handlers.activate({waitUntil:p=>promise=p});await promise;assert.deepEqual(deleted,['helpmap-public-offline-v1']);
 const fire=(url,mode='cors',headers={})=>{let response;handlers.fetch({request:{method:'GET',url,mode,headers:new Headers(headers)},respondWith:p=>response=p});return response};
 const asset=await fire('https://fixture.invalid/web/helpmap/future-release.js?v=R02','cors',{'If-None-Match':'old','If-Modified-Since':'Wed, 21 Oct 2015 07:28:00 GMT','Accept':'text/javascript','Range':'bytes=0-4','Authorization':'fixture-auth','Cookie':'fixture-cookie'});
 assert.equal(asset.status,200);assert.equal(asset.statusText,'OK');assert.equal(await asset.text(),'ok');assert.equal(asset.headers.get('cache-control'),'no-store, max-age=0');assert.equal(asset.headers.get('content-type'),'text/javascript');assert.equal(asset.headers.get('content-security-policy'),"default-src 'self'");assert.equal(asset.headers.get('x-content-type-options'),'nosniff');assert.equal(asset.headers.get('x-other-fixture'),'retain');assert.equal(fetches[0][1].cache,'no-store');
 assert.equal(fetches[0][1].headers.has('if-none-match'),false);assert.equal(fetches[0][1].headers.has('if-modified-since'),false);assert.equal(fetches[0][1].headers.get('accept'),'text/javascript');assert.equal(fetches[0][1].headers.get('range'),'bytes=0-4');assert.equal(fetches[0][1].headers.get('authorization'),'fixture-auth');assert.equal(fetches[0][1].headers.get('cookie'),'fixture-cookie');
 const map=await fire('https://fixture.invalid/web/helpmap/index.html','navigate');assert.equal(await map.text(),'ok');assert.equal(map.headers.get('cache-control'),'no-store, max-age=0');assert.equal(fetches[1][1].cache,'no-store');
 const fresh=new Response('fresh',{headers:{'cache-control':'no-store, max-age=0'}});originResponse=()=>fresh;assert.equal(await fire('https://fixture.invalid/web/helpmap/index.html','navigate'),fresh);
 const unavailable=new Response('denied',{status:401,headers:{'WWW-Authenticate':'Basic realm="Fixture"'}});originResponse=()=>unavailable;assert.equal(await fire('https://fixture.invalid/web/helpmap/index.html','navigate'),unavailable);
 const redirected={status:200,redirected:true,type:'basic'};originResponse=()=>redirected;assert.equal(await fire('https://fixture.invalid/web/helpmap/index.html','navigate'),redirected);
 const outside={status:200,redirected:false,type:'basic',url:'https://another.invalid/'};originResponse=()=>outside;assert.equal(await fire('https://fixture.invalid/web/helpmap/index.html','navigate'),outside);
 for(const url of ['https://fixture.invalid/api/v2/resources/nearby','https://fixture.invalid/web/helpmap/future-release.js?zip=60074','https://other.invalid/web/helpmap/future-release.js','https://fixture.invalid/web/admin.js'])assert.equal(fire(url),undefined);
 console.log('PASS: actual worker revalidates public UI, deletes only obsolete HelpMap offline cache, leaves API/query/external/admin requests alone');
 const code=fs.readFileSync(path.join(root,'pwa-register.js'),'utf8'), guard='helpmap:pwa:reloaded-release',storage=new Map();
 const versions=['a','b','c'].map(c=>c.repeat(40));
 const worker=v=>v?{scriptURL:'https://fixture.invalid/web/helpmap/service-worker.js?v='+v}:null;
 async function fixture(original,marker,blocked=false){
   const h={},d={},state={controller:worker(original)},history=[];let reloads=0,updates=0,registration=null;
   const swContainer={get controller(){return state.controller},addEventListener:(k,v)=>h[k]=v,
      register:async(url,opt)=>{registration={url,opt};return {update:async()=>updates++}},
      getRegistration:async()=>({active:state.controller})};
   const env={URL,window:{isSecureContext:true},navigator:{serviceWorker:swContainer},
      location:{href:'https://fixture.invalid/web/helpmap/index.html',reload:()=>reloads++},
      performance:{now:()=>0},document:{visibilityState:'visible',addEventListener:(k,v)=>d[k]=v},
      sessionStorage:{getItem:k=>{if(blocked)throw Error('blocked');return storage.get(k)||null},setItem:(k,v)=>{if(blocked)throw Error('blocked');storage.set(k,v)}},
      fetch:async(url,opt)=>{history.push([url,opt]);return {ok:!!marker,json:async()=>({version:marker})}}};
   vm.runInNewContext(code,env);await new Promise(resolve=>setImmediate(resolve));
   assert.equal(registration.opt.updateViaCache,'none');assert.equal(updates,marker?0:1);
   assert.equal(registration.url,'./service-worker.js?v='+(marker||original));
   assert.equal(history[0][0],'./release-version.json');assert.equal(history[0][1].cache,'no-store');
   return {activate(v){state.controller=worker(v);h.controllerchange()},interact(){d.input({isTrusted:true})},
     hide(){env.document.visibilityState='hidden';d.visibilitychange()},reloads:()=>reloads};
 }
 const init=await fixture(null,versions[0]);init.activate(versions[0]);assert.equal(init.reloads(),0);
 const update=await fixture(versions[0],versions[1]);update.activate(versions[1]);update.activate(versions[1]);
 assert.equal(update.reloads(),1);assert.equal(storage.get(guard),versions[1]);
 const same=await fixture(versions[1],versions[1]);same.activate(versions[1]);assert.equal(same.reloads(),0);
 const guarded=await fixture(versions[0],versions[1]);guarded.activate(versions[1]);assert.equal(guarded.reloads(),0);
 const working=await fixture(versions[1],versions[2]);working.interact();working.activate(versions[2]);assert.equal(working.reloads(),0);
 const hidden=await fixture(versions[1],versions[2]);hidden.hide();hidden.activate(versions[2]);assert.equal(hidden.reloads(),0);
 const background=await fixture(versions[1],versions[1]);background.activate(versions[2]);assert.equal(background.reloads(),0);
 const noStorage=await fixture(versions[1],versions[2],true);noStorage.activate(versions[2]);assert.equal(noStorage.reloads(),0);
 const missing=await fixture(versions[2],null);missing.activate(versions[2]);assert.equal(missing.reloads(),0);
 console.log('PASS: deterministic release version, first install, exactly one startup reload, session guard, same release, form interaction, hidden tab, background change, blocked storage and marker fallback');

})().catch(e=>{console.error(e);process.exitCode=1});
