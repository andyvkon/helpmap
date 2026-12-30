"""Mobile Find with empty geography must retain a selected nationwide scope.

Static exact repository UI and deterministic synthetic responses; all network requests intercepted.
The pinned Leaflet files are the same offline fixtures used by existing CI.
"""
import argparse
import hashlib
import mimetypes
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://helpmap-browser-fixture.invalid/web/helpmap/"
HOST = urlparse(BASE).netloc
PINNED = {
    "leaflet.css": "a7837102824184820dfa198d1ebcd109ff6d0ff9a2672a074b9a1b4d147d04c6",
    "leaflet.js": "db49d009c841f5ca34a888c96511ae936fd9f5533e90d8b2c4d57596f4e5641a",
    "MarkerCluster.css": "614dea0a98ff3f4ead74f04918f6b1d1b9ba435c25b5fc23b21a394d1e3e4d87",
    "leaflet.markercluster.js": "1e4e1d22972a3926f48598e0caf14e3fe7049835d428a344fed4f9e3665b3508",
}
CATEGORIES = ("food", "shelter", "medical", "legal", "free-clinics", "medical-financial-assistance",
    "health-insurance-enrollment", "jobs", "clothing", "wic", "emergency-shelter", "affordable-housing",
    "rental-assistance", "mental-health", "substance-use", "dental", "refugee", "childcare", "snap",
    "utility", "transportation", "education", "financial", "tax-preparation", "veterans", "disability",
    "domestic-violence", "benefits")
ALL = {"IL": 10, "CA": 5}
FREE = {"IL": 2, "CA": 1}
TOTAL = 100

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tree",choices=("baseline","candidate"))
    parser.add_argument("--engine", default="chromium", choices=("chromium","webkit"))
    parser.add_argument("--executable")
    parser.add_argument("--leaflet-cache", type=Path, required=True)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    for name, digest in PINNED.items():
        assert hashlib.sha256((args.leaflet_cache / name).read_bytes()).hexdigest() == digest
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = getattr(pw,args.engine).launch(**({"executable_path":args.executable} if args.executable else {}))
        for profile in ("iphone14",):
            config = {"viewport":{"width":1440,"height":900}} if profile=="desktop" else {
                k:v for k,v in pw.devices["iPhone 14"].items() if k!="default_browser_type"}
            with browser.new_context(**config, locale="en-US", reduced_motion="reduce", service_workers="block") as ctx:
                page = ctx.new_page()
                traffic, errors = [], []
                held, defer = [], [False]
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                def state_rows(d):
                    return [{"state":k, "count":v} for k,v in d.items()]
                def route_request(route):
                    u=urlparse(route.request.url)
                    q=parse_qs(u.query)
                    if u.netloc=="unpkg.com" and u.path.rsplit("/",1)[-1] in PINNED:
                        name=u.path.rsplit("/",1)[-1]
                        return route.fulfill(path=args.leaflet_cache/name,content_type="text/css" if name.endswith(".css") else "application/javascript",headers={"Access-Control-Allow-Origin":"*"})
                    if u.netloc != HOST:
                        return route.abort()
                    if u.path=="/api/v2/statistics":
                        return route.fulfill(json={"mapped_resources":TOTAL,"total_resources":TOTAL,"published_resources":TOTAL,
                            "pending_resources":0,"states_and_dc_covered":2,"mapped_breakdown":{
                            "category":[{"label":"jobs","count":15},{"label":"food","count":85}],
                            "state":[{"label":"IL","count":60},{"label":"CA","count":40}]}})
                    if u.path=="/api/v2/resources/state-coverage" and "state" not in q:
                        traffic.append(q)
                        selected=q.get("categories",[])
                        free=q.get("service_cost")==["free"]
                        if selected==["jobs"]:
                            if free:
                                return route.fulfill(json={"states":state_rows(FREE),"service_cost":["free"],
                                    "area_counts":{"matched":3,"total":5,
                                    "categories":{k:3 if k=="jobs" else 2 if k=="food" else 0 for k in CATEGORIES}}})
                            return route.fulfill(json={"states":state_rows(ALL),"cost_counts":{"all":15,"free":3,"paid":0,"copay":0,"unknown":12}})
                        if selected==[] and free:
                            payload={"states":state_rows({"IL":4,"CA":1}),"service_cost":["free"],"area_counts":{"matched":5,"total":5,"categories":{k:3 if k=="jobs" else 2 if k=="food" else 0 for k in CATEGORIES}}}
                            if defer[0]:
                                held.append((route,payload))
                                return
                            return route.fulfill(json=payload)
                        if selected==[] and not free:
                            return route.fulfill(json={"states":state_rows({"IL":60,"CA":40}),
                                "cost_counts":{"all":100,"free":5,"paid":0,"copay":0,"unknown":95}})
                        raise AssertionError(f"Unexpected state summary request: {q}")
                    if u.path.startswith("/api/"):
                        return route.fulfill(status=404,body="fixture route not needed")
                    name=u.path.removeprefix("/web/helpmap/") or "index.html"
                    if not u.path.startswith("/web/helpmap/") or "/" in name or name.startswith("."):
                        return route.fulfill(status=404,body="fixture asset unavailable")
                    file=(ROOT/args.tree if args.tree else ROOT)/"web/helpmap"/name
                    return route.fulfill(path=file,content_type=mimetypes.guess_type(file)[0] or "application/octet-stream") if file.is_file() else route.fulfill(status=404,body="fixture asset unavailable")
                page.route("**/*",route_request)
                page.goto(BASE,wait_until="domcontentloaded")
                page.wait_for_function("coverageSnapshot !== null && searchMode === 'overview'")
                if profile=="iphone14" and page.locator("#resourceSidebar").get_attribute("data-drawer-position")=="peek":
                    page.locator("#sidebarToggle").click()
                jobs=page.locator('[data-type="jobs"]')
                all_cost=page.locator('[data-service-cost="all"]')
                free_cost=page.locator('[data-service-cost="free"]')
                free_cost.tap()
                page.wait_for_function("categoryStateCounts?.get('IL')===4 && selectedServiceCosts.join(',')==='free'")
                expect(page.locator("#count")).to_have_text("5")
                assert page.evaluate("!stateEl.value && !cityEl.value && !searchEl.value")
                # Age the cached response to reproduce a previously opened page;
                # the Find submit must refresh the scoped summary, not clear it.
                page.evaluate("stateSummaryCache.get(categoryCacheKey()).time=Date.now()-180000")
                before=len(traffic)
                page.locator("#findResources").tap()
                page.wait_for_function("searchMode==='overview' && drawerSnap==='peek' && categoryStateCounts?.size===2",timeout=6000)
                state=page.evaluate("({mode:searchMode,state:searchState,count:document.getElementById('count').textContent,hint:hintKey,drawer:drawerSnap,bubbles:stateLayer.getLayers().length,free:selectedServiceCosts.slice()})")
                print(args.tree,state,"requests",len(traffic)-before,flush=True)
                if args.screenshots: page.screenshot(path=args.screenshots/f"{args.tree}-{args.engine}-blank-free-find.png",scale="css")
                assert state["mode"]=="overview" and state["count"]=="5" and state["drawer"]=="peek" and state["bubbles"]==2,state
                assert state["free"]==["free"] and len(traffic)-before==1,traffic
                # Three taps on a slow mobile connection share one actual API request.
                page.locator("#sidebarToggle").tap()
                page.evaluate("stateSummaryCache.get(categoryCacheKey()).time=Date.now()-180000")
                defer[0]=True
                before=len(traffic)
                page.locator("#findResources").tap()
                page.wait_for_function("categoryRequestPending")
                for _ in range(2):
                    page.locator("#findResources").tap()
                page.wait_for_timeout(150)
                assert len(traffic)-before==1 and len(held)==1, traffic[before:]
                defer[0]=False
                pending,payload=held.pop()
                pending.fulfill(json=payload)
                page.wait_for_function("drawerSnap==='peek' && !categoryRequestPending")
                expect(page.locator("#count")).to_have_text("5")
                # Warm, same filter: preserve the exact cached summary without traffic.
                page.locator("#sidebarToggle").tap()
                before=len(traffic)
                page.locator("#findResources").tap()
                page.wait_for_function("drawerSnap==='peek'")
                assert len(traffic)==before
                # No category or service cost selection: nationwide All scope.
                page.locator("#sidebarToggle").tap()
                all_cost.tap()
                page.wait_for_function("selectedServiceCosts.length===0 && stateSummaryCache.has(categoryCacheKey())")
                page.evaluate("stateSummaryCache.get(categoryCacheKey()).time=Date.now()-180000")
                before=len(traffic)
                page.locator("#findResources").tap()
                page.wait_for_function("drawerSnap==='peek' && searchMode==='overview'")
                expect(page.locator("#count")).to_have_text("100")
                assert len(traffic)-before==1
                assert not errors,errors
                print("PASS mobile Free nationwide Find after expired summary cache, warm Free and national All")

        browser.close()

if __name__=="__main__":
    main()
