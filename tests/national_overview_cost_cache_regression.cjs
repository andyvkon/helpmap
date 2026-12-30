const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
let src=fs.readFileSync(process.argv[2] || path.join(__dirname,"../web/helpmap/index.html"),"utf8");
const extract=(a,b)=>{let i=src.indexOf(a),j=src.indexOf(b,i+1);assert(i>=0&&j>i);return src.slice(i,j);};
let count,fetches=0;
const fakeElement={replaceChildren(){},setAttribute(){},hidden:false};
const c=vm.createContext({
 setTimeout,clearTimeout,
 localCountsActive:false,localCounts:null,matchedTotal:null,searchMode:"overview",searchState:"ready",
 selectedCategories:["jobs"],selectedServiceCosts:["free"],nationalCostCounts:{matched:3,total:5,categories:{jobs:3}},categoryStateCounts:new Map([["IL",3]]),
 coverageSnapshot:{mapped_resources:100,mapped_breakdown:{state:[{label:"IL",count:100}]}},coverageVersion:7,
 stateSummaryCache:new Map([['[["jobs"],[]]',{counts:new Map([["IL",10],["CA",5]]),areaCounts:{cost_counts:{all:15,free:3,paid:0,copay:0,unknown:12}},version:7,time:Date.now()}]]),
 STATE_SUMMARY_TTL:120000,STATE_SUMMARY_LIMIT:12,STATE_ANCHORS:{},favoritesMapMode:false,browseEnabled:true,browseWaitingForDetail:false,
 categoryCoverageSeq:0,categoryCoverageController:null,categoryCoverageFailed:false,categoryCoverageBusy:false,categoryRequestPending:false,
 updateCount(v){count=v},results:[],updateLoadingIndicator(){},drawCategoryStates(){},drawCategoryBadges(){},renderFilterCount(){},
 closeDetail(){},searchOptionsChanged(){},setLocalCounts(v){c.localCounts=v},cancelViewportCounts(){},clearLocalCounts(){c.localCountsActive=false},
 updateAreaLabel(){},stateLayer:{clearLayers(){}},viewportBounds(){return null},
 $(){return fakeElement},document:{querySelectorAll(){return []}},
 fetch:async()=>{fetches++;throw Error("Unexpected network for warm cache")}
});
const code=extract("    function showResultCount()", "    // Retain unchanged markers")+
 extract("    function setServiceCosts(","    document.querySelectorAll(\"[data-service-cost]\").forEach(button=>button.addEventListener")+
 extract("    async function loadCategoryCoverage(","    function drawCategoryStates()")+
 extract("    const categoryCacheKey =","\n")+
 extract("    function drawStateTotals()","    function presentBrowse(");
vm.runInContext(code,c);
const actual=vm.runInContext('setServiceCosts([]); categoryStateCounts.size',c);
assert.equal(actual,2,"warm cached all-cost national state totals restored");
assert.equal(fetches,0);
assert.equal(count,15,"switching Free to All with Jobs selected must not blank an exact warm cached nationwide count");
c.categoryStateCounts=new Map();vm.runInContext("showResultCount()",c);assert.equal(count,0,"known empty selection");
c.categoryStateCounts=null;vm.runInContext("showResultCount()",c);assert.equal(count,null,"unknown count stays unknown");
c.selectedCategories=[];vm.runInContext("showResultCount()",c);assert.equal(count,100,"unfiltered national uses snapshot");
c.selectedServiceCosts=["free"];c.nationalCostCounts={matched:3};vm.runInContext("showResultCount()",c);assert.equal(count,3,"Free count uses filtered national total");
c.localCountsActive=true;c.matchedTotal=2;vm.runInContext("showResultCount()",c);assert.equal(count,2,"local count wins over national");
console.log("PASS exact cache-path Free→All category count; zero/unknown/local/national invariants");
