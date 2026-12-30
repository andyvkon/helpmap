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
 // Submit Free nationwide with stale summary. While pending, user changes
 // cost filter twice; final filter is Free again and no geographic search.
 tap();await wait();assert.equal(issued.length,1);
 c.selectedServiceCosts=[];vm.runInContext("loadCategoryCoverage(true)",c);await wait();assert.equal(issued.length,2);
 c.selectedServiceCosts=["free"];vm.runInContext("loadCategoryCoverage(true)",c);await wait();assert.equal(issued.length,3);
 resolve(2,5);await wait();await wait();assert.equal(c.drawerSnap,"full");
 resolve(0,4);await wait();await wait();
 console.log("Superseded original Find:",{drawer:c.drawerSnap,count,seq:c.categoryCoverageSeq});
 assert.equal(c.drawerSnap,"full","stale submit must not close newer selected filter result");
})().catch(e=>{console.error(e);process.exitCode=1});
