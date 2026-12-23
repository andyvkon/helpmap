"""Synthetic browser regression for nationwide reset and import-driven scope refresh."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app
from app import db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", default="chromium")
    parser.add_argument("--executable")
    parser.add_argument("--leaflet-cache", type=Path, required=True)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(tmp) / "fixture.db")
        try:
            browser = getattr(pw, args.engine).launch(**({"executable_path":args.executable} if args.executable else {}))
            for profile in ("desktop","iphone14"):
                device = {"viewport":{"width":1440,"height":900}} if profile == "desktop" else {
                    k:v for k,v in pw.devices["iPhone 14"].items() if k != "default_browser_type"}
                context = browser.new_context(**device, locale="en-US", reduced_motion="reduce", service_workers="block")
                page = context.new_page()
                # Deterministic permission success/denial; no real device location.
                page.add_init_script("""(() => {
                    window.__qaGeoCalls=0;window.__qaGeoMode="allow";window.__qaGeoOptions=null;
                    Object.defineProperty(navigator,"geolocation",{configurable:true,value:{
                        getCurrentPosition(success,error,options){
                            window.__qaGeoCalls++;window.__qaGeoOptions=options;
                            setTimeout(()=>window.__qaGeoMode==="deny"?error({code:1,message:"synthetic denial"}):
                                success({coords:{latitude:42.10491,longitude:-88.03123}}),0);
                        }
                    }});
                })()""")
                traffic, errors = [], []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                def observe(req):
                    if "/api/" in req.url: traffic.append((req.method, req.url))
                page.on("request", observe)
                def route_request(route):
                    u = urlparse(route.request.url)
                    if u.netloc == urlparse(base).netloc: route.continue_()
                    elif u.netloc == "unpkg.com":
                        asset = args.leaflet_cache / u.path.rsplit("/",1)[-1]
                        if asset.is_file(): route.fulfill(path=asset, content_type="text/css" if asset.suffix==".css" else "application/javascript", headers={"Access-Control-Allow-Origin":"*"})
                        else: route.abort()
                    elif u.netloc == "api.zippopotam.us":
                        route.fulfill(json={"places":[{"latitude":"42.115","longitude":"-88.016"}]}, headers={"Access-Control-Allow-Origin":"*"})
                    else: route.abort()
                page.route("**/*", route_request)
                page.goto(base)
                page.wait_for_function("coverageSnapshot !== null")
                def choose_il():
                    page.locator("#stateInput").fill("Ill")
                    page.locator("#stateChoices").get_by_role("option", name="Illinois", exact=True).click()
                def count_state_requests():
                    return sum("state-coverage?" in u and "state=IL" in u for _,u in traffic)
                def count_nearby():
                    return sum("/resources/nearby?" in u for _,u in traffic)
                def add(title, category):
                    with db.get_conn() as conn:
                        conn.execute("INSERT INTO grants(title,category,status,lat,lng,state,city,zip,imported_at) VALUES (?,?,?,?,?,?,?,?,?)",
                                     (title, category, "published", 42.105, -88.03, "IL","Palatine","60074","2026-12-22T23:55:00Z"))
                def snapshot():
                    return page.evaluate("JSON.stringify([map.getCenter().lat,map.getCenter().lng,map.getZoom()])")
                choose_il()
                page.locator("#findResources").click()
                page.wait_for_function("searchMode === 'state' && searchState === 'ready'")
                page.locator('[data-type="food"]').click()
                expect(page.locator("#areaLabel")).to_have_text("Illinois")
                expect(page.locator("#count")).not_to_have_text("—")
                before, map_before = int(page.locator("#count").inner_text()), snapshot()
                add("New food state "+profile,"food")
                page.evaluate("loadCoverage()")
                expect(page.locator("#count")).to_have_text(str(before+1))
                expect(page.locator("#resourceList")).to_contain_text("New food state "+profile)
                assert snapshot()==map_before
                assert page.evaluate("selectedState==='IL' && selectedCategories.join(',')==='food'")
                requested = count_state_requests()
                page.evaluate("loadCoverage()")
                page.wait_for_timeout(300)
                assert count_state_requests()==requested, traffic
                # Stale refresh is aborted by the nationwide reset; no stale state result is applied.
                held = []
                def hold_state(route):
                    if "state=IL" in route.request.url: held.append(route)
                    else: route.continue_()
                page.route("**/api/v2/resources/state-coverage?*", hold_state)
                add("New held state "+profile,"food")
                page.evaluate("loadCoverage()")
                page.wait_for_function("scopedRefreshController !== null")
                page.wait_for_timeout(200)
                assert held
                page.locator("#categoryNationalOverview").click()
                expect(page.locator("#stateInput")).to_have_value("")
                expect(page.locator("#searchCity")).to_have_value("")
                expect(page.locator("#search")).to_have_value("")
                assert page.evaluate("searchMode==='overview' && selectedState===null && selectedCategories.join(',')==='food'")
                page.unroute("**/api/v2/resources/state-coverage?*",hold_state)
                for route in held:
                    try: route.continue_()
                    except Exception: pass
                page.wait_for_timeout(300)
                assert page.evaluate("searchMode==='overview' && selectedState===null")
                if profile=="iphone14": page.locator("#sidebarToggle").click()
                if args.screenshots:
                    page.screenshot(path=args.screenshots / f"{profile}-national-reset-fixture.png",scale="css")
                choose_il()
                page.locator("#findResources").click()
                page.wait_for_function("searchMode==='state' && searchState==='ready'")
                page.locator("#map").focus()
                page.keyboard.press("-")
                page.evaluate("map.setView([39,-94], map.getMinZoom(), {animate:false})")
                page.wait_for_function("searchMode==='overview'")
                expect(page.locator("#stateInput")).to_have_value("")
                assert page.evaluate("selectedCategories.join(',')==='food'")
                choose_il()
                page.locator("#searchCity").fill("Palatine")
                choice = page.locator("#cityChoicesList button").filter(has_text="Palatine village")
                expect(choice).to_have_count(1)
                choice.click()
                page.locator("#findResources").click()
                page.wait_for_function("searchMode==='city' && searchState==='ready'")
                before, map_before = int(page.locator("#count").inner_text()),snapshot()
                add("New food city "+profile,"food")
                page.evaluate("loadCoverage()")
                expect(page.locator("#count")).to_have_text(str(before+1))
                expect(page.locator("#resourceList")).to_contain_text("New food city "+profile)
                assert snapshot()==map_before
                if args.screenshots:
                    page.screenshot(path=args.screenshots / f"{profile}-city-refresh-fixture.png",scale="css")
                count = count_nearby()
                page.evaluate("loadCoverage()")
                page.wait_for_timeout(300)
                assert count_nearby()==count
                # Reset keeps selected categories, clears city and radius mode without silently querying.
                page.locator("#categoryNationalOverview").click()
                expect(page.locator("#stateInput")).to_have_value("")
                expect(page.locator("#searchCity")).to_have_value("")
                assert page.evaluate("searchMode==='overview' && selectedCategories.join(',')==='food'")
                if profile=="iphone14": page.locator("#sidebarToggle").click()
                page.locator("#zipSearchToggle").click()
                page.locator("#search").fill("60074")
                page.locator("#findResources").click()
                page.wait_for_function("searchMode==='zip' && searchState==='ready'")
                before, map_before = int(page.locator("#count").inner_text()),snapshot()
                add("New food ZIP "+profile,"food")
                page.evaluate("loadCoverage()")
                expect(page.locator("#count")).to_have_text(str(before+1))
                expect(page.locator("#resourceList")).to_contain_text("New food ZIP "+profile)
                assert snapshot()==map_before
                page.locator("#resetFilters").click()
                expect(page.locator("#search")).to_have_value("")
                assert page.evaluate("searchMode==='overview' && selectedCategories.length===0 && searchRadiusMiles===10")
                # Explicit Near me uses only a rounded coordinate and a fixed
                # 15mi radius. Import polling never repeats that scope.
                expect(page.locator("#searchThisArea")).to_have_count(0)
                assert page.evaluate("window.__qaGeoCalls")==0
                if profile=="iphone14":
                    # Map controls sit behind the full search drawer. Use the
                    # normal green control to reveal the map before tapping.
                    if page.locator("#resourceSidebar").get_attribute("data-drawer-position") != "peek":
                        page.locator("#sidebarToggle").click()
                    expect(page.locator("#resourceSidebar")).to_have_attribute("data-drawer-position","peek")
                assert page.locator("#locateBtn").evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));}")
                page.locator("#locateBtn").click()
                page.wait_for_function("searchMode==='near-me' && searchState==='ready'")
                expect(page.locator("#areaLabel")).to_have_text("Within 15 mi of your approximate location")
                assert page.evaluate("window.__qaGeoCalls")==1 and page.evaluate("nearMeCenter")=={"lat":42.1,"lng":-88.03}
                count = count_nearby()
                def last_nearby():
                    return parse_qs(urlparse([u for _,u in traffic if "/resources/nearby?" in u][-1]).query)
                q=last_nearby()
                assert q["lat"]==["42.1"] and q["lng"]==["-88.03"] and q["radius"]==["15"]
                map_before=snapshot();before=int(page.locator("#count").inner_text())
                add("New area "+profile,"food")
                page.evaluate("loadCoverage()")
                page.wait_for_timeout(400)
                assert count_nearby()==count and snapshot()==map_before
                assert page.evaluate("window.__qaGeoCalls")==1
                expect(page.locator("#count")).to_have_text(str(before))
                expect(page.locator("#resourceList")).not_to_contain_text("New area "+profile)
                page.evaluate("loadCoverage()")
                page.wait_for_timeout(250)
                assert count_nearby()==count
                # A deliberate category choice reuses coarse memory, but not a
                # new geolocation call or background fetch.
                if profile=="iphone14":
                    expect(page.locator("#resourceSidebar")).to_have_attribute("data-drawer-position","peek")
                    page.locator("#sidebarToggle").click()
                    expect(page.locator("#resourceSidebar")).to_have_attribute("data-drawer-position","full")
                page.locator('[data-type="food"]').click()
                expect(page.locator("#resourceList")).to_contain_text("New area "+profile)
                assert count_nearby()==count+1 and page.evaluate("window.__qaGeoCalls")==1
                q=last_nearby()
                assert q["lat"]==["42.1"] and q["lng"]==["-88.03"] and q["radius"]==["15"] and q["category"]==["food"]
                assert snapshot()==map_before
                assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
                page.locator("#resetFilters").click()
                assert page.evaluate("nearMeCenter===null && selectedCategories.length===0")
                assert count_nearby()==count+1
                assert not errors,errors
                assert all(method=="GET" for method,_ in traffic),traffic
                print(profile+": reset, scoped state/city/ZIP refresh, unchanged poll, stale-response cancellation, map stability, fixed near-me privacy and no polling replay, GET-only passed")
                context.close()
            browser.close()
        finally:
            server.should_exit=True
            thread.join(timeout=10)


if __name__ == "__main__": main()
