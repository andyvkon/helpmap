const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const src=fs.readFileSync(process.argv[2]||require("node:path").join(__dirname,"../web/helpmap/index.html"),"utf8");
const extract=(a,b)=>{let i=src.indexOf(a),j=src.indexOf(b,i+1);assert(i>=0&&j>i,[a,b]);return src.slice(i,j);};
const code=extract("    async function performSearch()","    searchEl.addEventListener")+
extract("    let findPressedByTouch = false;","    searchRadiusEl.addEventListener")+
extract("    function showResultCount()","    // Retain unchanged markers")+
extract("    async function loadCategoryCoverage(","    function drawCategoryStates()")+
extract("    const categoryCacheKey =","\n")+
extract(src.includes("    function showNationalOverview(")?"    function showNationalOverview(":'    $("nationalOverview").addEventListener("click",()=>{','    $("categoryNationalOverview").addEventListener');
let issued=[],count,callbacks={},hint;
const makeEl=()=>({value:"",open:false,addEventListener(e,fn){callbacks[e]=fn},classList:{add(){}},setAttribute(){}});
const elements={"aboutHelpMap":makeEl(),"nationalOverview":makeEl(),"findResources":makeEl()};
const c=vm.createContext({
 AbortController,URLSearchParams,Date,setTimeout:(fn,ms)=>setTimeout(fn,ms).unref(),clearTimeout,categoryCoverageSeq:0,categoryCoverageController:null,categoryCoverageFailed:false,categoryCoverageBusy:false,categoryRequestPending:false,coverageVersion:1,
 categoryStateCounts:new Map([["IL",4],["CA",1]]),nationalCostCounts:{matched:5,total:5,categories:{}},
 selectedServiceCosts:["free"],selectedCategories:[],searchMode:"overview",searchState:"idle",searchActivated:false,selectedState:null,results:[],localCountsActive:false,
 coverageSnapshot:{mapped_resources:100},STATE_ANCHORS:{IL:[],CA:[]},stateSummaryCache:new Map([['[[],["free"]]',{counts:new Map([["IL",4],["CA",1]]),areaCounts:{matched:5,total:5},version:1,time:Date.now()-180000}]]),STATE_SUMMARY_TTL:120000,STATE_SUMMARY_LIMIT:12,
 locationMode:"city",cityEl:makeEl(),searchEl:makeEl(),stateEl:makeEl(),stateInput:makeEl(),stateChoices:makeEl(),searchFormEl:makeEl(),
 drawerSnap:"full",mobileDrawerQuery:{matches:true},favoritesMapMode:null,zipRequestId:9,searchCenter:null,searchRadiusMiles:10,
 $:id=>elements[id]||makeEl(), map:{stop(){},setView(){}},nationalZoom:()=>4,closePicker(){},closeCityPicker(){},placeKey:x=>x,
 clearGeographyInputs(){c.cityEl.value=c.searchEl.value=c.stateEl.value="";},
 resetSearch(){c.zipRequestId++;c.searchMode=null;c.searchState="idle";c.results=[];c.localCountsActive=false;},
 setHint(x){hint=x},render(){vm.runInContext("showResultCount()",c)},drawCategoryStates(){},drawStateTotals(){if(c.browseEnabled)vm.runInContext("showResultCount()",c)},
 drawCategoryBadges(){},updateLoadingIndicator(){},updateCount(v){count=v},
 setDrawerSnap(v){c.drawerSnap=v},stateQuery(){return new URLSearchParams(c.selectedServiceCosts.length?{service_cost:"free"}:{include_cost_counts:"true"})},
 validateCostEcho(d,cost){assert.deepEqual(Array.from(cost),d.service_cost||[])},validCostPartition:()=>true,validAreaCounts:a=>a&&Number.isInteger(a.matched),
 window:{}, fetch:async url=>new Promise(resolve=>issued.push({url,resolve})),
 openStateResults:async code=>{c.zipRequestId++;c.searchMode="state";c.searchState="ready";c.selectedState=code}
});
vm.runInContext(code,c);
function tap(){callbacks.pointerdown({pointerType:"touch"});callbacks.submit({preventDefault(){}})}
function resolve(i,count){issued[i].resolve({ok:true,json:async()=>({states:[{state:"IL",count}],service_cost:["free"],area_counts:{total:count,matched:count}})});}
const wait=()=>new Promise(r=>setImmediate(r));
(async()=>{
 tap();await wait();
 if(!issued.length){console.log("REPRO baseline:",{mode:c.searchMode,hint,count,drawer:c.drawerSnap,requests:issued.length});}
 assert.equal(issued.length,1,"expired selected nationwide scope must make one summary lookup");
 assert.match(issued[0].url,/service_cost=free/);
 resolve(0,5);await wait();await wait();
 assert.equal(c.searchMode,"overview");assert.equal(count,5);assert.equal(c.drawerSnap,"peek");assert.equal(c.selectedServiceCosts[0],"free");
 // Warm cache should make zero additional calls.
 c.drawerSnap="full";tap();await wait();assert.equal(issued.length,1);assert.equal(c.drawerSnap,"peek");assert.equal(count,5);
 // Explicit new state search supersedes an outstanding nationwide result;
 // late nationwide response may update its cache but must never collapse or overwrite the newer scope.
 c.drawerSnap="full"; c.stateSummaryCache.clear(); tap();await wait();assert.equal(issued.length,2);
 c.stateEl.value="IL";tap();await wait();assert.equal(c.searchMode,"state");assert.equal(c.selectedState,"IL");
 resolve(1,4);await wait();await wait();assert.equal(c.searchMode,"state");assert.equal(c.selectedState,"IL");
 // Nonempty malformed ZIP remains non-destructive validation, not a national fallback.
 c.drawerSnap="full";c.locationMode="zip";c.searchEl.value="xyz";tap();await wait();assert.equal(hint,"invalidZip");assert.equal(c.drawerSnap,"full");assert.equal(issued.length,2);
 // Nonblank invalid state text must not silently become nationwide.
 c.locationMode="city";c.searchEl.value="";c.stateEl.value="";c.stateInput.value="Not a state";tap();await wait();
 assert.equal(hint,"invalidCity");assert.equal(c.drawerSnap,"full");assert.equal(issued.length,2);
 c.stateInput.value="";
 // Known nationwide zero results retain the drawer and filter selection.
 c.searchEl.value="";c.stateEl.value="";c.cityEl.value="";c.locationMode="city";c.stateSummaryCache.clear();tap();await wait();assert.equal(issued.length,3);
 resolve(2,0);await wait();await wait();assert.equal(c.searchMode,"overview");assert.equal(count,0);assert.equal(c.drawerSnap,"full");
 // A failed refresh must keep the retry panel visible and not auto-collapse.
 c.stateSummaryCache.clear();tap();await wait();assert.equal(issued.length,4);
 issued[3].resolve({ok:false,status:429});await wait();await wait();assert.equal(c.categoryCoverageFailed,true);assert.equal(c.drawerSnap,"full");
 // Empty form with no cost/category filters uses the all-resource national count.
 c.selectedServiceCosts=[];c.stateSummaryCache.clear();tap();await wait();assert.equal(issued.length,5);
 assert.doesNotMatch(issued[4].url,/service_cost/);
 issued[4].resolve({ok:true,json:async()=>({states:[{state:"IL",count:60},{state:"CA",count:40}],cost_counts:{all:100,free:5,paid:0,copay:0,unknown:95}})});
 await wait();await wait();assert.equal(c.searchMode,"overview");assert.equal(count,100);assert.equal(c.drawerSnap,"peek");
 c.drawerSnap="full";tap();await wait();assert.equal(issued.length,5);assert.equal(c.drawerSnap,"peek");assert.equal(count,100);
 console.log("PASS exact shipped functions: expired cold Free, warm cache, superseded request, malformed ZIP, known zero, network error, All nationwide cold and warm.");
})().catch(e=>{console.error(e);process.exitCode=1});
