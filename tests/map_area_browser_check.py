"""Browser smoke test: current area, category union, and location privacy on local fixtures."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from mobile_layout_check import start_local_app
from app import db
from app.resource_categories import LABELS


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", choices=("chromium", "webkit"), default="chromium")
    p.add_argument("--executable")
    p.add_argument("--leaflet-cache", required=True, type=Path)
    p.add_argument("--screenshots", type=Path)
    args = p.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as work, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(work) / "area-fixture.db")
        try:
            with db.get_conn() as conn:
                # Keep controlled two-state shelter/rental fixtures isolated from
                # the shared mobile fixture's synthetic Illinois homeless shelter.
                conn.execute("DELETE FROM grants WHERE category IN ('clothing','emergency-shelter')")
                conn.executemany("""INSERT INTO grants (title, category, status, lat, lng, state, city, zip)
                   VALUES (?,?,?,?,?,?,?,?)""", [
                        ("Dental area QA", "dental", "published", 40.239, -75.681, "PA", "Test", "18000"),
                        ("Mental area QA", "mental-health", "published", 40.241, -75.681, "PA", "Test", "18000"),
                        ("Medical area QA", "medical", "published", 40.235, -75.681, "PA", "Test", "18000"),
                        ("Draft area QA", "dental", "draft", 40.232, -75.681, "PA", "Test", "18000"),
                        ("Remote clothing QA", "clothing", "published", 47.60, -122.33, "WA", "Seattle", "98101"),
                        ("Remote clothing QA 2", "clothing", "published", 46.06, -118.34, "WA", "Walla Walla", "99362"),
                        ("Draft clothing QA", "clothing", "draft", 42.11, -88.01, "IL", "Test", "60000"),
                        ("West emergency shelter QA", "emergency-shelter", "published", 34.05, -118.24, "CA", "Los Angeles", "90012"),
                        ("East emergency shelter QA", "emergency-shelter", "published", 40.71, -74.01, "NY", "New York", "10007"),
                        ("West rental QA", "rental-assistance", "published", 34.06, -118.25, "CA", "Los Angeles", "90012"),
                        ("East rental QA", "rental-assistance", "published", 40.72, -74.00, "NY", "New York", "10007")])
            browser = getattr(pw, args.engine).launch(**({"executable_path": args.executable}
                                                        if args.executable else {}))
            for profile in ("desktop", "iphone14"):
                viewport = ({"viewport": {"width": 1440, "height": 900}} if profile == "desktop" else
                            {k: v for k, v in pw.devices["iPhone 14"].items() if k != "default_browser_type"})
                context = browser.new_context(**viewport, locale="en-US", reduced_motion="reduce")
                page = context.new_page()
                errors, requests, viewports, state_summaries = [], [], [], []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                page.on("request", lambda req: requests.append(parse_qs(urlparse(req.url).query))
                        if "/api/v2/resources/nearby?" in req.url else None)

                page.on("request", lambda req: viewports.append(parse_qs(urlparse(req.url).query))
                        if "/api/v2/resources/viewport?" in req.url else None)

                page.on("request", lambda req: state_summaries.append(parse_qs(urlparse(req.url).query))
                        if "/api/v2/resources/state-coverage?" in req.url and "state" not in parse_qs(urlparse(req.url).query) else None)

                def leaflet(route):
                    filename = urlparse(route.request.url).path.rsplit("/", 1)[-1]
                    local = args.leaflet_cache / filename
                    if local.is_file():
                        route.fulfill(path=local, content_type="text/css" if local.suffix == ".css"
                                      else "application/javascript", headers={"Access-Control-Allow-Origin":"*"})
                    else:
                        route.abort()

                page.route("https://unpkg.com/**", leaflet)
                page.route("https://tiles.stadiamaps.com/**", lambda route: route.abort())
                page.route("https://api.zippopotam.us/us/**",
                           lambda route: route.fulfill(json={"places": [{"latitude": "42.115", "longitude": "-88.016"}]},
                                                       headers={"Access-Control-Allow-Origin": "*"}))
                page.goto(base + "/web/helpmap/index.html")
                floor = 4 if profile == "desktop" else 3
                assert page.evaluate("map.getZoom()") == floor
                expect(page.locator(".leaflet-control-zoom-out")).to_have_class("leaflet-control-zoom-out leaflet-disabled")
                page.evaluate("map.zoomOut(10)")
                assert page.evaluate("map.getZoom()") == floor
                page.locator("#map").focus()
                page.keyboard.press("-")
                assert page.evaluate("map.getZoom()") == floor
                assert not page.evaluate("browseInteracted"), "No-op zoom must not arm auto-browse"
                page.evaluate("map.zoomIn()")
                assert page.evaluate("map.getZoom()") == floor + 1
                page.evaluate("map.zoomOut(10)")
                assert page.evaluate("map.getZoom()") == floor
                expect(page.locator(".leaflet-control-attribution")).to_contain_text("Stadia Maps")
                if profile == "desktop":
                    page.set_viewport_size({"width": 600, "height": 800})
                    page.wait_for_function("map.getMinZoom() === 3")
                    page.evaluate("map.zoomOut(10)")
                    assert page.evaluate("map.getZoom()") == 3
                    page.set_viewport_size({"width": 1440, "height": 900})
                    page.wait_for_function("map.getZoom() === 4")
                page.evaluate("map.setView([40.23424, -75.6789], 13, {animate:false})")
                page.wait_for_timeout(400)
                assert not requests and not viewports, (requests, viewports)
                multi = page.locator("#multiCategories")
                multi.focus()
                page.keyboard.press("Enter")
                expect(multi).to_have_attribute("aria-pressed","true")
                buttons = page.locator(".category-btn:not([data-type=all])")
                # The legacy umbrella remains in the backend taxonomy to retain
                # compatibility, but is deliberately not a public filter.
                public_categories = set(LABELS) - {"shelter"}
                expect(buttons).to_have_count(len(public_categories))
                assert set(buttons.evaluate_all("items => items.map(button => button.dataset.type)")) == public_categories
                for category in ("mental-health","dental"):
                    choice = page.locator(f'.category-btn[data-type="{category}"]')
                    choice.click()
                    expect(choice).to_have_attribute("aria-pressed","true")
                expect(page.locator("#categoryContext")).to_be_visible()
                expect(page.locator("#housingSubcategories")).to_be_hidden()
                expect(page.locator("#medicalSubcategories")).to_be_hidden()
                if args.screenshots:
                    page.screenshot(path=args.screenshots / f"{args.engine}-{profile}-category-union-fixture.png",
                                    animations="disabled", scale="css")
                assert not requests, requests
                assert page.locator(".category-btn").count() == 25
                page.get_by_role("button", name="Search map center").click()
                expect(page.locator(".resource-name")).to_have_count(2)
                expect(page.locator("#resourceList")).to_contain_text("Mental area QA")
                expect(page.locator("#resourceList")).to_contain_text("Dental area QA")
                assert requests == [{"lat":["40.23"],"lng":["-75.68"],"radius":["10"],"limit":["400"],
                                     "categories":["mental-health","dental"]}], requests
                expect(page.locator("#areaLabel")).to_contain_text("searched map center")
                expect(page.locator("#searchModeNote")).to_contain_text("map center")
                assert page.evaluate("searchFootprint.getLayers().length") == 2
                assert page.evaluate("Math.abs(searchFootprint.getLayers()[0].getRadius()-10*1609.344)<1")

                assert page.evaluate("Math.abs(map.getCenter().lat - 40.23424) < .001")
                assert page.evaluate("localStorage.length === 0 && sessionStorage.length === 0")
                if args.screenshots:
                    page.locator("#resultsHeading").scroll_into_view_if_needed()
                    page.screenshot(path=args.screenshots / f"{args.engine}-{profile}-area-results-fixture.png",
                                    animations="disabled", scale="css")
                page.locator("#searchRadius").select_option("25")
                expect(page.locator("#searchHint")).to_contain_text("current map center")
                page.evaluate("map.panTo([40.250, -75.69], {animate:false})")
                multi.click()
                expect(multi).to_have_attribute("aria-pressed","false")
                page.locator("[data-type=food]").click()
                expect(page.locator("[data-type=food]")).to_have_attribute("aria-pressed","true")
                expect(page.locator("[data-type=dental]")).to_have_attribute("aria-pressed","false")
                assert len(requests) == 1, requests
                page.get_by_role("button", name="Search map center").click()
                expect(page.locator("#searchHint")).to_contain_text("No listed matches")
                assert requests[-1]["radius"] == ["25"] and requests[-1]["category"] == ["food"], requests
                if page.locator("#search").is_hidden():
                    page.locator("#zipSearchToggle").click()
                page.locator("#search").fill("60074")
                page.get_by_role("button", name="Find Resources").click()
                expect(page.locator(".resource-name")).to_have_text("Food QA Fixture")
                assert requests[-1]["lat"] == ["42.115"], requests
                page.locator("[data-type=medical]").click()
                expect(page.locator(".resource-name")).to_have_text("Medical QA Fixture")
                assert requests[-1]["category"] == ["medical"], requests
                context.grant_permissions(["geolocation"], origin=base)
                context.set_geolocation({"latitude": 40.3012, "longitude": -75.7823})
                request_count = len(requests)
                page.get_by_role("button", name="Use my location").click()
                page.wait_for_function("Math.abs(map.getCenter().lat - 40.3012) < 0.001")
                assert len(requests) == request_count, requests
                assert not viewports, viewports
                page.locator("#nationalOverview").click()
                page.locator("[data-type=all]").click()
                page.locator("#aboutHelpMap > summary").click()
                page.locator("#coverageStates summary").click()
                page.locator("#coverageStateList button").filter(has_text="PA").click()
                page.wait_for_function("searchMode === 'browse' && searchState !== 'loading' && searchState !== 'idle'")
                page.evaluate("map.setView([40.23424, -75.6789], 12, {animate:false})")
                expect(page.locator("#resourceList")).to_contain_text("Dental area QA")
                expect(page.locator("#resourceList")).not_to_contain_text("Draft area QA")
                expect(page.locator("#categoryScopeLabel")).to_contain_text("selected area")
                expect(page.locator('[data-type="dental"] .hm-category-count')).to_have_text("1")
                expect(page.locator('[data-type="clothing"] .hm-category-count')).to_have_text("0")
                assert viewports, viewports
                # Small zoom changes within a loaded region must reuse data and
                # retain the exact same Leaflet marker objects, rather than blink.
                page.wait_for_function("searchState === 'ready'")
                page.evaluate("window.__qaMarker = [...displayedMarkers.values()].find(v => v.marker.options.title.startsWith('Dental area QA')).marker")
                cached_requests = len(viewports)
                page.evaluate("map.setZoom(13, {animate:false}); map.setZoom(12, {animate:false})")
                page.wait_for_timeout(450)
                expect(page.locator("#resourceList")).to_contain_text("Dental area QA")
                assert len(viewports) == cached_requests, viewports
                assert page.evaluate("[...displayedMarkers.values()].some(v => v.marker === window.__qaMarker)")
                # Expired cache: hold the network response and prove the marker
                # stays present while the next region is being loaded.
                held = []
                def hold_viewport(route):
                    held.append(route)
                page.route("**/api/v2/resources/viewport?*", hold_viewport)
                page.evaluate("viewportCache.splice(0); map.setZoom(11, {animate:false})")
                page.wait_for_function("searchState === 'loading' && browseRequest !== null")
                assert page.evaluate("[...displayedMarkers.values()].some(v => v.marker === window.__qaMarker)")
                expect(page.locator("#resourceList")).to_contain_text("Dental area QA")
                page.wait_for_timeout(350)
                assert held, "Expected a held viewport request"
                page.unroute("**/api/v2/resources/viewport?*", hold_viewport)
                for route in held:
                    route.continue_()
                page.wait_for_function("searchState === 'ready'")
                expect(page.locator("#resourceList")).to_contain_text("Dental area QA")
                # At regional scale, bounded requests return actual coordinates;
                # state bubbles are removed only once the results are available.
                page.evaluate("map.setView([40.23424, -75.6789], 6, {animate:false})")
                page.wait_for_function("searchState === 'ready' && !browseWaitingForDetail")
                expect(page.locator("#resourceList")).to_contain_text("Dental area QA")
                assert page.evaluate("stateLayer.getLayers().length === 0")
                for q in viewports:
                    assert 0 < float(q["north"][0])-float(q["south"][0]) <= 12.000001, q
                    assert 0 < (float(q["east"][0])-float(q["west"][0]))%360 <= 18.000001, q
                if args.screenshots:
                    page.screenshot(path=args.screenshots / f"{args.engine}-{profile}-regional-clusters-fixture.png",animations="disabled",scale="css")
                # The chosen ZIP has no public clothing points. State listing must
                # identify remote resources without guessing a ZIP or map center.
                if page.locator("#search").is_hidden():
                    page.locator("#zipSearchToggle").click()
                page.locator("#search").fill("60074")
                page.get_by_role("button", name="Find Resources").click()
                page.locator("[data-type=clothing]").click()
                expect(page.locator("#searchHint")).to_contain_text("No listed matches")
                page.locator("#categoryStatesDetails summary").click()
                expect(page.locator("#categoryStateList button")).to_have_count(1)
                expect(page.locator("#categoryStateList")).to_contain_text("Washington (WA)")
                expect(page.locator("#categoryStatesMeta")).to_contain_text("2 listed resources")
                if args.screenshots:
                    page.locator("#categoryStates").scroll_into_view_if_needed()
                    page.screenshot(path=args.screenshots / f"{args.engine}-{profile}-category-state-coverage-fixture.png",animations="disabled",scale="css")
                page.locator("#categoryStateList button").click()
                expect(page.locator("#resourceList")).to_contain_text("Remote clothing QA")
                expect(page.locator("#resourceList")).to_contain_text("Remote clothing QA 2")
                expect(page.locator("#areaLabel")).to_have_text("Washington")
                expect(page.locator("#resourceList")).not_to_contain_text("Draft clothing QA")
                # Explicit nationwide view must discard the last state scope and
                # report both West and East Coast state totals, not an empty list.
                if page.locator("#multiCategories").get_attribute("aria-pressed") == "true":
                    page.locator("#multiCategories").click()
                assert page.locator('[data-type="shelter"]').count() == 0
                page.locator('[data-type="rental-assistance"]').click()
                expect(page.locator("#housingCategoryNote")).to_contain_text("rent")
                page.wait_for_function("categoryStateCounts?.size === 2")
                page.locator("#categoryNationalOverview").click()
                page.wait_for_function("searchMode === 'overview' && selectedState === null && stateLayer.getLayers().length === 2")
                expect(page.locator("#count")).to_have_text("2")
                assert page.evaluate("stateLayer.getLayers().map(m=>m.options.title.slice(0,2)).sort().join(',')") == "CA,NY"
                if profile != "desktop":
                    page.locator("#sidebarToggle").click()
                page.locator('[data-type="emergency-shelter"]').click()
                page.wait_for_function("categoryStateCounts?.size === 2")
                summary_calls=len(state_summaries)
                page.locator('[data-type="rental-assistance"]').click()
                page.wait_for_function("selectedCategories.join(',')==='rental-assistance' && categoryStateCounts?.size===2")
                page.locator('[data-type="emergency-shelter"]').click()
                page.wait_for_function("selectedCategories.join(',')==='emergency-shelter' && categoryStateCounts?.size===2")
                assert len(state_summaries)==summary_calls, "Repeated categories must reuse lightweight state summaries"
                page.locator("#categoryStatesDetails summary").click()
                page.locator("#categoryStateList button[data-state=CA]").click()
                expect(page.locator("#resourceList")).to_contain_text("West emergency shelter QA")
                expect(page.locator("#resourceList")).not_to_contain_text("East emergency shelter QA")
                page.wait_for_function("searchMode === 'state' && searchState === 'ready'")
                page.locator("#map").focus()
                page.keyboard.press("-")
                page.evaluate("map.setView([39,-94], map.getMinZoom(), {animate:false})")
                page.wait_for_function("searchMode === 'overview' && selectedState === null && stateLayer.getLayers().length === 2")
                expect(page.locator("#count")).to_have_text("2")
                assert page.evaluate("stateLayer.getLayers().map(m=>m.options.title.slice(0,2)).sort().join(',')") == "CA,NY"
                assert not errors, errors
                print(f"{args.engine}/{profile}: exact category union, coarse on-demand coordinates, "
                      "no location storage or automatic area requests, ZIP flow, focus restoration passed")
                context.close()
            browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=10)


if __name__ == "__main__":
    main()
