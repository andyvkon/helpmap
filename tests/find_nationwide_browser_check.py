"""Regression for explicit Find, stale national data, failure recovery and shared card layout.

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
        for profile in ("desktop","iphone14"):
            config = {"viewport":{"width":1440,"height":900}} if profile=="desktop" else {
                k:v for k,v in pw.devices["iPhone 14"].items() if k!="default_browser_type"}
            with browser.new_context(**config, locale="en-US", reduced_motion="reduce", service_workers="block") as ctx:
                page = ctx.new_page()
                traffic, errors = [], []
                fail,empty=[False],[False]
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
                        if selected==[] and free:
                            if fail[0]:return route.fulfill(status=503,body="offline")
                            n=0 if empty[0] else 5
                            return route.fulfill(json={"states":state_rows({"IL":n} if n else {}),"service_cost":["free"],
                                "area_counts":{"matched":n,"total":n,"categories":{k:n if k=="jobs" else 0 for k in CATEGORIES}}})
                        if selected==["jobs"]:
                            if free:
                                return route.fulfill(json={"states":state_rows(FREE),"service_cost":["free"],
                                    "area_counts":{"matched":3,"total":5,
                                    "categories":{k:3 if k=="jobs" else 2 if k=="food" else 0 for k in CATEGORIES}}})
                            return route.fulfill(json={"states":state_rows(ALL),"cost_counts":{"all":15,"free":3,"paid":0,"copay":0,"unknown":12}})
                        if selected==[] and not free:
                            return route.fulfill(json={"states":state_rows({"IL":60,"CA":40}),
                                "cost_counts":{"all":100,"free":5,"paid":0,"copay":0,"unknown":95}})
                        raise AssertionError(f"Unexpected state summary request: {q}")
                    if u.path=="/api/v2/resources/state-coverage" and q.get("state")==["IL"]:
                        assert q.get("service_cost")==["free"] and q.get("categories")==["jobs"]
                        return route.fulfill(json={"resources":[{"id":1,"title":"Fixture jobs","category":"jobs","status":"published","lat":41.8,"lng":-87.6,"state":"IL","address":"123 Example Street","city":"Chicago","zip":"60602"}],"total":1,"service_cost":["free"]})
                    if u.path.startswith("/api/"):
                        return route.fulfill(status=404,body="fixture route not needed")
                    name=u.path.removeprefix("/web/helpmap/") or "index.html"
                    if not u.path.startswith("/web/helpmap/") or "/" in name or name.startswith("."):
                        return route.fulfill(status=404,body="fixture asset unavailable")
                    file=ROOT/"web/helpmap"/name
                    return route.fulfill(path=file,content_type=mimetypes.guess_type(file)[0] or "application/octet-stream") if file.is_file() else route.fulfill(status=404,body="fixture asset unavailable")
                page.route("**/*",route_request)
                page.goto(BASE,wait_until="domcontentloaded")
                page.wait_for_function("coverageSnapshot !== null && searchMode === 'overview'")
                if profile=="iphone14" and page.locator("#resourceSidebar").get_attribute("data-drawer-position")=="peek":
                    page.locator("#sidebarToggle").click()
                jobs=page.locator('[data-type="jobs"]')
                all_cost=page.locator('[data-service-cost="all"]')
                free_cost=page.locator('[data-service-cost="free"]')
                page.set_default_timeout(3500)
                mobile=profile=='iphone14'
                def find():
                    b=page.locator('#findResources')
                    if mobile:b.tap()
                    else:b.click()
                def reopen():
                    if mobile and page.evaluate('drawerCollapsed'):page.locator('#sidebarToggle').click()
                free_cost.click()
                page.wait_for_function('categoryStateCounts?.get("IL")===5')
                before=len(traffic)
                find()
                print(profile,page.evaluate('[searchMode,drawerSnap,hintKey,stateLayer.getLayers().length]'),flush=True)
                assert page.evaluate('searchMode==="overview" && stateLayer.getLayers().length===1')
                expect(page.locator('#count')).to_have_text('5')
                assert len(traffic)==before
                assert page.evaluate('drawerCollapsed')==mobile
                reopen()
                page.evaluate('stateSummaryCache.get(categoryCacheKey()).time-=150000')
                fail[0]=True
                find()
                page.wait_for_function('categoryCoverageFailed')
                assert not page.evaluate('drawerCollapsed')
                fail[0]=False
                empty[0]=True
                find()
                page.wait_for_function('categoryStateCounts?.size===0')
                assert not page.evaluate('drawerCollapsed')
                empty[0]=False
                page.evaluate('stateSummaryCache.clear()')
                page.locator('#zipSearchToggle').click()
                find()
                page.wait_for_function('categoryStateCounts?.get("IL")===5')
                assert page.evaluate('drawerCollapsed')==mobile
                reopen()
                jobs.click()
                page.wait_for_function('categoryStateCounts?.get("CA")===1')
                find()
                expect(page.locator('#count')).to_have_text('3')
                assert page.evaluate('drawerCollapsed')==mobile
                reopen()
                page.evaluate('searchEl.value="123"')
                find()
                assert page.evaluate('hintKey==="invalidZip" && !drawerCollapsed')
                page.evaluate('setLocationMode(true);selectState("IL")')
                find()
                page.wait_for_function('searchMode==="state" && searchState==="ready"')
                assert page.evaluate('results.length===1 && results[0].state==="IL"')
                checks=page.evaluate("""categories => categories.map((category,i)=>{
                  const r=normalizeResource({id:i+1,category,title:"Example "+category,
                    address:"123 Example Street",city:"Chicago",state:"IL",zip:"60602",
                    status:"published",lat:41.9,lng:-87.6,phone:"312-555-0100",
                    source_url:"https://example.org",url:"https://example.org"},i);
                  showDetail(r,null);
                  const card=document.querySelector("#detailCard");
                  const ok=card.querySelector("#resourceDetailTitle").textContent===r.name &&
                    card.querySelector(".detail-back") && card.querySelector("#detailAddress").textContent.includes("123 Example Street") &&
                    card.querySelector("#detailOpeningHours").nextElementSibling.matches(".hm-contact-phone") &&
                    card.querySelector("a[href^='tel:']") &&
                    Boolean(card.querySelector("#detailShare"))===window.HelpMapResourceLink.eligible(r) &&
                    card.scrollWidth<=card.clientWidth+1;
                  closeDetail(false);
                  return ok;
                })""",list(CATEGORIES))
                assert all(checks),[k for k,v in zip(CATEGORIES,checks) if not v]
                print(profile,len(checks),"card layouts PASS")
                page.evaluate("""()=>showDetail(normalizeResource({id:88,status:"published",title:"Example Center",category:"jobs",city:"Chicago",state:"IL",zip:"60602",lat:41.9,lng:-87.6,address:"123 Example St"},0),null)""")
                favorite=page.locator("#favoriteAction button")
                expect(favorite).to_have_attribute("aria-pressed","false")
                favorite.click()
                expect(favorite).to_have_attribute("aria-pressed","true")
                favorite.click()
                expect(favorite).to_have_attribute("aria-pressed","false")
                page.locator("#detailCard .detail-back").click()
                assert page.evaluate('!detailCardEl.classList.contains("active")')
                assert not errors,errors
                print(profile,'PASS',len(traffic),flush=True)
        browser.close()
if __name__=='__main__':main()
