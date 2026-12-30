"""HM-UX-v1 actual browser performance. No credentials, DOM, raw IDs or screenshots logged."""
import datetime,hashlib,json,math,os,platform,re,statistics,time
from zoneinfo import ZoneInfo
BASE="https://staging.myhelpmap.com"
LIMITS={"cold_map":(2,3,4,6),"zip_free_results":(.6,1,1.5,2.5),"resource_details":(.6,1,1.5,2.5),"warm_research":(.6,1,1.5,2.5)}
ZIP="60074"
READY="""()=>currentQuery==='60074' && searchMode==='zip' && searchRadiusMiles===25 &&
 selectedCategories.length===0 && selectedServiceCosts.length===1 && selectedServiceCosts[0]==='free' &&
 searchCenter?.state==='IL' && searchState==='ready' && results.length>0 &&
 Number(document.getElementById('count').textContent.replaceAll(',',''))===matchedTotal &&
 matchedTotal>=results.length && document.querySelectorAll('#resourceList .resource-item').length===results.length &&
 displayedMarkers.size>0 && document.getElementById('resourceList').getAttribute('aria-busy')!=='true'"""
INIT="""()=>coverageSnapshot&&Number.isSafeInteger(coverageSnapshot.mapped_resources)&&
 document.querySelector('#map .leaflet-tile-loaded')?.naturalWidth>0 &&
 document.querySelector('#findResources')&&!document.querySelector('#findResources').disabled"""
OBSERVER="""(()=>{const buckets=['CATEGORY','SEARCH_ACTION','DETAIL','DRAWER','MAP_CONTROL','OTHER'];
 const empty=()=>Object.fromEntries(buckets.map(k=>[k,{events:0,max_value:0}]));
 window.__hmPerf={lcp:null,cls:null,startupEndMs:null,cls_sources:{startup:empty(),later:empty()}};
 const bucket=node=>{
   if(!node||typeof node.closest!=='function')return 'OTHER';
   if(node.closest('.categories,[data-medical],[data-housing],#medicalAccessModels,#categoryStatesDetails'))return 'CATEGORY';
   if(node.closest('#drawerSearchActions,#findResources,#resetFilters'))return 'SEARCH_ACTION';
   if(node.closest('#detailCard,#resourcePage'))return 'DETAIL';
   if(node.closest('#resourceSidebar'))return 'DRAWER';
   if(node.closest('.hm-map-quick-controls,.leaflet-control,#stagingHistoryBadge,#stagingToast,#mapStatus'))return 'MAP_CONTROL';
   return 'OTHER';
 };try{
 if(PerformanceObserver.supportedEntryTypes.includes('largest-contentful-paint')){
 new PerformanceObserver(list=>{for(const e of list.getEntries())window.__hmPerf.lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true})}
 if(PerformanceObserver.supportedEntryTypes.includes('layout-shift')){
 window.__hmPerf.cls=0;let windowStart=-1,last=-1,current=0;new PerformanceObserver(list=>{for(const e of list.getEntries())if(!e.hadRecentInput){
 if(windowStart<0||e.startTime-last>=1000||e.startTime-windowStart>=5000){windowStart=e.startTime;current=0}
 current+=e.value;last=e.startTime;window.__hmPerf.cls=Math.max(window.__hmPerf.cls,current);
 // Per-entry attribution, not additive components of CLS: one shift may
 // affect several semantic buckets. Never retain nodes, text, IDs or bounds.
 const perf=window.__hmPerf,phase=perf.startupEndMs===null||e.startTime<=perf.startupEndMs?'startup':'later';
 const seen=new Set((e.sources||[]).map(x=>bucket(x.node)));
 if(!seen.size)seen.add('OTHER');
 for(const k of seen){const row=perf.cls_sources[phase][k];row.events++;row.max_value=Math.max(row.max_value,e.value)}
 }}).observe({type:'layout-shift',buffered:true})}
 }catch{}})();"""
def score(document):
    results={}
    for name,thresholds in LIMITS.items():
        trials=document.get("measurement_series",{}).get(name,[])
        valid=len(trials)==3 and all(t.get("status") in ("pass","functional_fail") and type(t.get("seconds")) in (int,float) and math.isfinite(t["seconds"]) and t["seconds"]>=0 for t in trials)
        if not valid:results[name]={"score":None,"trials":len(trials),"median_s":None};continue
        med=statistics.median(t["seconds"] for t in trials)
        points=0 if any(t["status"]=="functional_fail" for t in trials) else next((5-i for i,b in enumerate(thresholds) if med<=b),1)
        results[name]={"score":points,"trials":3,"median_s":med}
    vals=[r["score"] for r in results.values() if r["score"] is not None]
    total=max(1,sum(vals)) if document.get("protocol")=="HM-UX-v1" and document.get("status")=="measured" and len(vals)==4 else None
    return {"score_out_of_20":total,"complete_metrics":len(vals),"series":results}
def fixture_key(row):
    # Hash exact identity plus source record, not a name/address or bare numeric ID.
    # Never emit source_url, ID or title; future runs pin this opaque fixture key.
    return hashlib.sha256(json.dumps([row["id"],row["source"],row["sourceUrl"],row["source_record_id"]],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def choose_fixture(rows,expected=""):
    candidates=[]
    for r in rows:
        if not isinstance(r,dict) or type(r.get("id")) is not int or not all(isinstance(r.get(k),str) and r[k] for k in ("source","sourceUrl","source_record_id","name")):continue
        key=fixture_key(r);candidates.append((key,r))
    if expected:candidates=[(k,r) for k,r in candidates if k==expected]
    return min(candidates,key=lambda x:x[0]) if candidates else (None,None)
def metric_values(page):
    return page.evaluate("""()=>{
      const n=performance.getEntriesByType('navigation')[0],r=performance.getEntriesByType('resource');
      const own=r.filter(e=>{try{return new URL(e.name).origin===location.origin}catch{return false}});
      const perf=window.__hmPerf||{};
      return {headers_ttfb_ms:n&&n.responseStart>=n.requestStart?n.responseStart-n.requestStart:null,
        resource_requests:r.length,same_origin_requests:own.length,
        same_origin_transfer_bytes:own.reduce((s,e)=>s+e.transferSize,0),lcp_ms:perf.lcp??null,
        cls:perf.cls??null,cls_sources:perf.cls===null?null:perf.cls_sources??null,inp_ms:null};
    }""")
def measure(user,password,revision,route_read_only,expected_fixture=""):
    from playwright.sync_api import sync_playwright,expect
    report={"protocol":"HM-UX-v1","revision":revision,"status":"incomplete","measurement_series":{k:[] for k in LIMITS},
      "browser_profile":"Chromium iPhone 14 emulated 390x844, en-US, America/Chicago",
      "network":{"download_bps":10000000,"upload_bps":2000000,"latency_ms":80,"cpu_rate":1},
      "sampled_chicago":datetime.datetime.now(ZoneInfo("America/Chicago")).isoformat(),
      "runner":{"os":platform.system(),"arch":platform.machine(),"logical_cpus":os.cpu_count()},
      "http_cache_disabled_by_read_only_routing":True,"fixture_key":expected_fixture or None,
      "observed_counts":[],"supporting_metrics":[],"blocker":None,"raw_resources_emitted":False}
    budget=time.monotonic()+210
    with sync_playwright() as p:
        browser=p.chromium.launch();report["browser_version"]=browser.version
        try:
            for _ in range(3):
                if time.monotonic()>budget:report["blocker"]="TIME_BUDGET";break
                device={k:v for k,v in p.devices["iPhone 14"].items() if k!="default_browser_type"}
                device["viewport"]={"width":390,"height":844}
                context=browser.new_context(**device,locale="en-US",timezone_id="America/Chicago",service_workers="block",
                    http_credentials={"username":user,"password":password,"origin":BASE})
                phase=None;started=None
                try:
                    context.route("**/*",route_read_only)
                    page=context.new_page();page.add_init_script(OBSERVER)
                    page.set_default_timeout(12000);page.set_default_navigation_timeout(20000)
                    cdp=context.new_cdp_session(page);cdp.send("Network.enable")
                    cdp.send("Network.emulateNetworkConditions",{"offline":False,"latency":80,"downloadThroughput":1250000,"uploadThroughput":250000,"connectionType":"cellular4g"})
                    cdp.send("Emulation.setCPUThrottlingRate",{"rate":1})
                    def start(k):
                        nonlocal phase,started
                        if time.monotonic()>budget:raise RuntimeError("TIME_BUDGET")
                        phase=k;started=time.monotonic()
                    def finish():
                        nonlocal phase,started
                        report["measurement_series"][phase].append({"status":"pass","seconds":round(time.monotonic()-started,3)})
                        phase=None;started=None
                    start("cold_map")
                    response=page.goto(BASE+"/web/helpmap/index.html",wait_until="domcontentloaded")
                    if not response or response.status!=200:
                        report["blocker"]="AUTH_OR_NAVIGATION_NOT_200";break
                    page.wait_for_function(INIT,timeout=20000);finish()
                    page.evaluate("()=>{window.__hmPerf.startupEndMs=performance.now()}")
                    mapped=page.evaluate("coverageSnapshot.mapped_resources")
                    if not page.locator("#sidebarContent").is_visible():page.locator("#sidebarToggle").tap()
                    page.locator("#zipSearchToggle").tap();page.locator("#search").fill(ZIP)
                    page.locator("#searchRadius").select_option("25")
                    page.locator('[data-service-cost="free"]').tap()
                    page.wait_for_function("selectedServiceCosts.includes('free') && searchState!=='loading'")
                    start("zip_free_results");page.locator("#findResources").tap();page.wait_for_function(READY,timeout=20000);finish()
                    total=page.evaluate("matchedTotal")
                    if not page.locator("#sidebarContent").is_visible():page.locator("#sidebarToggle").tap()
                    # A public published record or exact official SSA public field
                    # office. Never choose a shelter/private address or unknown draft.
                    rows=page.evaluate("""()=>results.filter(r=>r.address&&!/confidential|private residence|shelter|safe house|domestic violence/i.test(r.name+' '+r.address) &&
                       ((r.status==='published'&&['jobs','education','food','benefits','utility','wic','legal','financial','tax-preparation'].includes(r.type)) ||
                        (r.type==='benefits'&&r.source==='Social Security Administration'&&
                         r.sourceUrl==='https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html'&&/^[A-Z0-9]{3}$/.test(String(r.source_record_id)))))
                       .map(r=>({id:Number(r.id),name:r.name,source:r.source,sourceUrl:r.sourceUrl,source_record_id:String(r.source_record_id)}))""")
                    key,row=choose_fixture(rows,report["fixture_key"] or "")
                    if not row:report["blocker"]="PUBLIC_FIXTURE_UNAVAILABLE";break
                    report["fixture_key"]=key
                    item=page.locator("#resourceList .resource-name").filter(has_text=re.compile("^"+re.escape(row["name"])+"$"))
                    if item.count()!=1:report["blocker"]="FIXTURE_AMBIGUOUS";break
                    item.scroll_into_view_if_needed()
                    start("resource_details");item.tap()
                    expect(page.locator("#detailCard.active #resourceDetailTitle")).to_have_text(row["name"])
                    expect(page.locator("#detailCard #detailAddress")).to_be_visible()
                    expect(page.locator("#detailCard .detail-back")).to_be_visible()
                    expect(page.locator("#detailCard #favoriteAction button")).to_have_count(1)
                    expect(page.locator("#detailCard .detail-share-btn")).to_be_visible()
                    expect(page.locator("#detailCard .hm-map-actions a")).to_have_count(2)
                    finish()
                    page.locator("#detailCard .detail-back").tap()
                    if not page.locator("#sidebarContent").is_visible():page.locator("#sidebarToggle").tap()
                    calls=[]
                    def count_req(req):
                        if req.url.startswith(BASE+"/api/v2/resources/nearby?"):calls.append(True)
                    page.on("request",count_req)
                    start("warm_research");page.locator("#findResources").tap();page.wait_for_function(READY,timeout=20000);finish()
                    page.remove_listener("request",count_req)
                    if page.evaluate("matchedTotal")!=total:report["blocker"]="COUNT_CHANGED";break
                    report["observed_counts"].append({"mapped":mapped,"matching_free_radius":total,"warm_nearby_requests":len(calls)})
                    report["supporting_metrics"].append(metric_values(page))
                except Exception:
                    if phase is not None and started is not None:
                        report["measurement_series"][phase].append({"status":"functional_fail","seconds":round(time.monotonic()-started,3)})
                    report["blocker"]="TIMED_FUNCTIONAL_FAILURE" if phase else "FIXTURE_OR_BROWSER_SETUP_FAILURE"
                    break
                finally:context.close()
        finally:browser.close()
    counts=report["observed_counts"]
    if not report["blocker"] and len(counts)==3 and len({(c["mapped"],c["matching_free_radius"]) for c in counts})==1:
        report["status"]="measured"
    elif not report["blocker"]:report["blocker"]="COUNT_CHANGED_OR_INCOMPLETE"
    report["score"]=score(report);return report
