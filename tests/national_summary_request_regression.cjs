/* Verify exact production functions with controlled network and clock. */
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const path=require("node:path");
const src=fs.readFileSync(process.argv[2]||path.join(__dirname,"../web/helpmap/index.html"),"utf8");
const extract=(a,b)=>{const i=src.indexOf(a),j=src.indexOf(b,i+1);assert(i>=0&&j>i);return src.slice(i,j)};
let issued=[],timers=new Map(),nextTimer=0;
const c=vm.createContext({
 AbortController,URLSearchParams,Date,categoryCoverageSeq:0,categoryCoverageController:null,categoryCoverageFailed:false,categoryCoverageBusy:false,categoryRequestPending:false,
 coverageVersion:1,categoryStateCounts:null,nationalCostCounts:null,selectedServiceCosts:["free"],selectedCategories:[],
 STATE_ANCHORS:{IL:[],CA:[]},stateSummaryCache:new Map(),STATE_SUMMARY_TTL:120000,STATE_SUMMARY_LIMIT:12,
 setTimeout(fn,ms){const id=++nextTimer;timers.set(id,{fn,ms});return id},clearTimeout(id){timers.delete(id)},
 drawCategoryStates(){},drawStateTotals(){},drawCategoryBadges(){},updateLoadingIndicator(){},
 stateQuery(){return new URLSearchParams({service_cost:c.selectedServiceCosts[0]||"all"})},
 validateCostEcho(d,cost){assert.equal(cost.join(","),d.service_cost.join(","))},
 validAreaCounts(a){return Number.isSafeInteger(a.matched)},validCostPartition(){return true},
 fetch(url,{signal}){return new Promise((resolve,reject)=>{issued.push({url,resolve,signal});signal.addEventListener("abort",()=>reject(new Error("aborted")),{once:true})})}
});
vm.runInContext(extract("    async function loadCategoryCoverage(","    function drawCategoryStates()")+extract("    const categoryCacheKey =","\n"),c);
const load=()=>vm.runInContext("loadCategoryCoverage(true)",c);
const resolve=(i,state,count)=>issued[i].resolve({ok:true,json:async()=>({states:[{state,count}],service_cost:["free"],area_counts:{matched:count}})});
(async()=>{
 let first=load(),second=load(),third=load();
 assert.equal(issued.length,1,"three identical concurrent requests must share one fetch");
 assert.equal(timers.size,1,"one deadline for the shared request");
 resolve(0,"IL",4);await Promise.all([first,second,third]);
 assert.equal(c.categoryStateCounts.get("IL"),4);assert.equal(timers.size,0);assert.equal(c.categoryRequestPending,false);
 await load();assert.equal(issued.length,1,"warm cache must use zero network");
 c.stateSummaryCache.clear();const stalled=load();
 assert.equal(issued.length,2);assert.equal(timers.size,1);
 const [deadline]=timers.values();assert.equal(deadline.ms,12000);deadline.fn();await stalled;
 assert.equal(issued[1].signal.aborted,true);assert.equal(c.categoryCoverageFailed,true);assert.equal(c.categoryRequestPending,false);assert.equal(timers.size,0);
 const retry=load();assert.equal(issued.length,3);resolve(2,"CA",5);await retry;
 assert.equal(c.categoryCoverageFailed,false);assert.equal(c.categoryStateCounts.get("CA"),5);
 c.stateSummaryCache.clear();const obsolete=load();c.coverageVersion++;const fresh=load();
 assert.equal(issued.length,5,"new dataset generation must never join obsolete request");
 assert.equal(issued[3].signal.aborted,true);
 resolve(4,"IL",6);await Promise.all([obsolete,fresh]);assert.equal(c.categoryStateCounts.get("IL"),6);
 assert.equal(timers.size,0);assert.equal(c.categoryRequestPending,false);
 console.log("PASS shared in-flight summary, warm cache, 12s timeout, retry and dataset-version supersession (5 total actual fetches)");
})().catch(e=>{console.error(e);process.exitCode=1});
