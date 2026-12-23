"""Synthetic browser regression for nationwide reset and import-driven scope refresh."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse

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
                # Import polling must not replay explicit map-area or device coordinate search.
                page.evaluate("map.setView([42.1,-88.03],12,{animate:false})")
                page.get_by_role("button",name="Search map center").click()
                page.wait_for_function("searchMode==='area' && searchState==='ready'")
                count = count_nearby()
                add("New area "+profile,"food")
                page.evaluate("loadCoverage()")
                page.wait_for_timeout(400)
                assert count_nearby()==count
                assert not errors,errors
                assert all(method=="GET" for method,_ in traffic),traffic
                print(profile+": reset, scoped state/city/ZIP refresh, unchanged poll, stale-response cancellation, map stability, area privacy, GET-only passed")
                context.close()
            browser.close()
        finally:
            server.should_exit=True
            thread.join(timeout=10)


if __name__ == "__main__": main()
