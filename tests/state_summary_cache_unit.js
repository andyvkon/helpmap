const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const src=fs.readFileSync(path.join(__dirname,"../web/helpmap/index.html"),"utf8");
const begin=src.indexOf("    let categoryStateCounts ="), end=src.indexOf("    function drawCategoryStates()",begin);
const costState=src.slice(src.indexOf("    let selectedServiceCosts ="),src.indexOf("    // Presets are exact existing category IDs"));
const cacheKey=src.slice(src.indexOf("    const categoryCacheKey ="),src.indexOf("\n",src.indexOf("    const categoryCacheKey =")))+"\n";
const code=costState+cacheKey+"let nationalCostCounts=null;\n"+src.slice(begin,end);
let calls=0;
const ctx=vm.createContext({categoryRequestPending:false,updateLoadingIndicator(){},console,URLSearchParams,AbortController,STAGING_PREVIEW:false,selectedCategories:["rental-assistance"],coverageVersion:0,stateEl:{options:[]},STATE_ANCHORS:{CA:[],NY:[]},drawCategoryStates(){},drawStateTotals(){},drawCategoryBadges(){},fetch:async()=>{calls++;return {ok:true,json:async()=>({states:[{state:"CA",count:3},{state:"NY",count:4}]})}}});
vm.runInContext(code,ctx);
(async()=>{
 await vm.runInContext("loadCategoryCoverage()",ctx);assert.equal(calls,1);
 ctx.selectedCategories=["emergency-shelter"];await vm.runInContext("loadCategoryCoverage()",ctx);assert.equal(calls,2);
 ctx.selectedCategories=["rental-assistance"];await vm.runInContext("loadCategoryCoverage()",ctx);assert.equal(calls,2);assert.equal(vm.runInContext('categoryStateCounts.get("CA")',ctx),3);
 ctx.coverageVersion++;await vm.runInContext("loadCategoryCoverage()",ctx);assert.equal(calls,3);
 vm.runInContext('stateSummaryCache.get(categoryCacheKey()).time=Date.now()-121000',ctx);await vm.runInContext("loadCategoryCoverage()",ctx);assert.equal(calls,4);
 console.log("PASS: repeat category switch avoids state summary network call, version change and TTL revalidate");
})().catch(e=>{console.error(e);process.exitCode=1});
