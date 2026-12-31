"""Real-browser regression: warm national state summary must retain selected-category counts.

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
            config = {"viewport":{"width":1901,"height":1000}} if profile=="desktop" else {
                k:v for k,v in pw.devices["iPhone 14"].items() if k!="default_browser_type"}
            with browser.new_context(**config, locale="en-US", reduced_motion="reduce", service_workers="block") as ctx:
                page = ctx.new_page()
                traffic, errors = [], []
                education = "empty"
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                def state_rows(d):
                    return [{"state":k, "count":v} for k,v in d.items()]
                def route_request(route):
                    u=urlparse(route.request.url)
                    q=parse_qs(u.query)
                    if u.netloc=="unpkg.com" and u.path.rsplit("/",1)[-1] in PINNED:
                        name=u.path.rsplit("/",1)[-1]
                        return route.fulfill(path=args.leaflet_cache/name,content_type="text/css" if name.endswith(".css") else "application/javascript",headers={"Access-Control-Allow-Origin":"*"})
                    if u.netloc=="api.zippopotam.us":
                        return route.fulfill(json={"places":[{"latitude":41.88,"longitude":-87.63}]},
                            headers={"Access-Control-Allow-Origin":"*"})
                    if u.netloc != HOST:
                        return route.abort()
                    if u.path.endswith("/census-places/IL.json"):
                        return route.fulfill(json=[["Chicago city",41.88,-87.63]])
                    if u.path=="/api/v2/resources/nearby" or (u.path.endswith("/state-coverage") and "state" in q):
                        assert q.get("category",q.get("categories"))==["education"], q
                        if education=="error":
                            return route.fulfill(status=503,body="Unavailable")
                        rows=[] if education=="empty" else [{"id":123,"category":"education",
                            "status":"published","address":"123 Fixture Rd","city":"Chicago","state":"IL","zip":"60601",
                            "title":"Example school","lat":41.88,"lng":-87.63}]
                        return route.fulfill(json={"total":len(rows),"resources":rows})
                    if u.path=="/api/v2/statistics":
                        return route.fulfill(json={"mapped_resources":TOTAL,"total_resources":TOTAL,"published_resources":TOTAL,
                            "pending_resources":0,"states_and_dc_covered":2,"mapped_breakdown":{
                            "category":[{"label":"jobs","count":15},{"label":"food","count":82},{"label":"education","count":3}],
                            "state":[{"label":"IL","count":60},{"label":"CA","count":40}]}})
                    if u.path=="/api/v2/resources/state-coverage" and "state" not in q:
                        traffic.append(q)
                        selected=q.get("categories",[])
                        free=q.get("service_cost")==["free"]
                        if selected==["education"]:
                            return route.fulfill(json={"states":state_rows({} if education=="empty" else FREE)})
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
                jobs.click()
                # Exact state summary, no selected geographic radius.
                page.wait_for_function("categoryStateCounts?.get('IL')===10 && stateSummaryCache.has(categoryCacheKey())")
                expect(page.locator("#count")).to_have_text("15")
                free_cost.click()
                page.wait_for_function("categoryStateCounts?.get('IL')===2 && stateSummaryCache.has(categoryCacheKey())")
                expect(page.locator("#count")).to_have_text("3")
                expect(free_cost).to_have_attribute("aria-pressed","true")
                before=len(traffic)
                all_cost.click()
                expect(all_cost).to_have_attribute("aria-pressed","true")
                assert page.evaluate("categoryStateCounts?.get('IL')===10 && selectedCategories.join(',')==='jobs' && selectedServiceCosts.length===0")
                # The warm request is restored synchronously. Under the bug the count
                # immediately becomes an em dash and stays there; do not wait for a fetch.
                assert page.locator("#count").inner_text()=="15", f"{profile}: cached count overwritten: {page.locator('#count').inner_text()!r}"
                assert len(traffic)==before, traffic
                page.wait_for_timeout(200)
                assert len(traffic)==before, traffic
                expect(page.locator("#count")).to_have_text("15")
                assert not errors,errors
                if args.screenshots:
                    page.screenshot(path=args.screenshots/f"{args.engine}-{profile}-warm-national-counter.png",scale="css")
                print(f"PASS {args.engine} {profile}: nationwide Jobs All=15, Free=3, cached All=15; no new summary request")
                page.set_default_timeout(6000)
                page.evaluate("document.getElementById('stagingHistoryBadge').hidden=false")
                def box(selector):
                    return page.locator(selector).bounding_box()
                badge=box("#stagingHistoryBadge")
                for selector in ("#locateBtn","#themeToggle"):
                    control=box(selector)
                    assert any(a[axis]+a[size]+4<=b[axis] for a,b in ((badge,control),(control,badge))
                               for axis,size in (("x","width"),("y","height"))), (badge,control)
                page.evaluate("document.getElementById('stagingHistoryBadge').hidden=true")
                page.locator('[data-type="education"]').click()
                count=page.locator("#count")
                find=page.locator("#findResources")
                expect(count).to_have_text("0")
                expect(page.locator("#categoryNationalOverview")).to_be_hidden()
                education="ready"
                find.click()
                expect(count).to_have_text("3")
                expect(page.locator(".hm-state-bubble")).to_have_count(2)
                page.locator("#stateInput").fill("Illinois")
                find.click()
                expect(count).to_have_text("1")
                expect(page.locator("#resourceList")).to_contain_text("Example school")
                assert page.evaluate("clusters.getLayers().length===1")
                page.locator(".resource-item").click()
                expect(page.locator("#favoriteAction button")).to_be_enabled()
                expect(page.locator("#detailShare")).to_be_enabled()
                expect(page.locator('#detailAddress .hm-map-actions a[href^="https://www.google.com/maps/"]')).to_have_count(1)
                expect(page.locator('#detailAddress .hm-map-actions a[href^="https://maps.apple.com/"]')).to_have_count(1)
                page.locator("#detailAddress .hm-address-text").click()
                expect(page.locator("#detailAddress dialog")).to_be_visible()
                page.locator(".hm-navigation-cancel").click()
                page.locator(".detail-back").click()
                expect(count).to_have_text("1")
                page.locator("#searchCity").fill("Chicago")
                find.click()
                page.wait_for_function("searchMode==='city' && searchState==='ready'")
                expect(count).to_have_text("1")
                page.locator("#zipSearchToggle").click()
                page.locator("#search").fill("60601")
                find.click()
                page.wait_for_function("searchMode==='zip' && searchState==='ready'")
                expect(count).to_have_text("1")
                education="empty"
                find.click()
                expect(count).to_have_text("0")
                expect(page.locator(".resource-item")).to_have_count(0)
                education="error"
                find.click()
                page.wait_for_function("searchState==='error'")
                expect(count).to_have_text("—")
                education="ready"
                page.locator("#categoryStatesDetails summary").click()
                page.locator('#categoryStateList [data-state="IL"]').click()
                expect(page.locator("#stateInput")).to_have_value("Illinois")
                find.click()
                page.wait_for_function("searchMode==='state' && searchState==='ready'")
                page.locator("#categoryNationalOverview").click()
                expect(count).to_have_text("3")
                if page.locator("#resourceSidebar").get_attribute("data-drawer-position")=="peek":
                    page.locator("#sidebarToggle").click()
                page.locator("#zipSearchToggle").click()
                page.locator("#search").fill("60601")
                page.locator("#clearSearch").click()
                find.click()
                expect(count).to_have_text("3")
                page.locator("#resetFilters").click()
                expect(count).to_have_text("100")
                assert not errors,errors
                print(f"PASS {profile} Education national, state, city, ZIP, empty, error, clear, reset and controls")
        browser.close()

if __name__=="__main__":
    main()
