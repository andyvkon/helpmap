"""Exercise real Census partitions and the local HelpMap API in a browser."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from mobile_layout_check import start_local_app
from app import db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("chromium", "webkit"), default="chromium")
    parser.add_argument("--executable")
    parser.add_argument("--leaflet-cache", type=Path, required=True)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory() as directory, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(directory) / "city-fixture.db")
        with db.get_conn() as conn:
            conn.executemany("INSERT INTO grants(title,category,status,lat,lng,state,city,zip) VALUES (?,?,?,?,?,?,?,?)",[
                ("Southern Illinois dental","dental","published",37.73,-89.22,"IL","Carbondale","62901"),
                ("Seattle dental","dental","published",47.61,-122.33,"WA","Seattle","98101")])
        browser = getattr(pw, args.engine).launch(**(
            {"executable_path": args.executable} if args.executable else {}
        ))
        try:
            for profile in ("iphone14", "desktop"):
                is_mobile = profile == "iphone14"
                device = {k: v for k, v in pw.devices["iPhone 14"].items()
                          if k != "default_browser_type"} if is_mobile else {
                    "viewport": {"width":1920,"height":1080}
                }
                ctx = browser.new_context(**device, locale="en-US",
                                          reduced_motion="reduce", service_workers="block")
                page = ctx.new_page()
                partitions, nearby, zips, errors = [], [], [], []
                resource_requests = []
                page.on("pageerror", lambda error: errors.append(str(error)))

                def route_request(route):
                    u = urlparse(route.request.url)
                    if u.netloc == urlparse(base).netloc:
                        if u.path.startswith("/api/v2/resources/"):
                            resource_requests.append((u.path.rsplit("/", 1)[-1], parse_qs(u.query)))
                        if "/census-places/" in u.path:
                            partitions.append(u.path.rsplit("/", 1)[1])
                            assert not u.query
                        if u.path == "/api/v2/resources/nearby":
                            nearby.append(parse_qs(u.query))
                            assert "city" not in nearby[-1] and "state" not in nearby[-1]
                        route.continue_()
                    elif u.netloc == "unpkg.com":
                        asset = args.leaflet_cache / u.path.rsplit("/", 1)[-1]
                        if asset.is_file():
                            route.fulfill(path=asset, content_type="text/css" if asset.suffix==".css"
                                          else "application/javascript")
                        else:
                            route.abort()
                    elif u.netloc == "api.zippopotam.us":
                        zips.append(u.path)
                        assert u.path == "/us/60074", u.path
                        route.fulfill(headers={"Access-Control-Allow-Origin":"*"}, json={
                            "places":[{"latitude":"42.115","longitude":"-88.016"}]
                        })
                    else:
                        route.abort()

                page.route("**/*", route_request)
                page.goto(base, wait_until="domcontentloaded")
                hint = page.locator("#searchHint")
                toggle = page.locator("#citySearchToggle")
                city = page.locator("#searchCity")
                state = page.locator("#stateInput")
                def choose_state(query, name):
                    state.fill(query)
                    page.locator("#stateChoices").get_by_role("option", name=name, exact=True).click()
                expect(page.locator("#search")).to_be_hidden()
                expect(city).to_be_visible()
                expect(toggle).to_have_attribute("aria-pressed","true")
                expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text("9")
                expect(page.locator('[data-type="dental"] .hm-category-count')).to_have_text("2")
                expect(page.locator("#categoryScopeLabel")).to_contain_text("nationwide")
                assert not (partitions or nearby or zips)
                page.locator("#zipSearchToggle").click()
                expect(page.locator("#search")).to_be_visible()
                toggle.focus()
                page.keyboard.press("Enter")
                expect(state).to_be_focused()
                expect(toggle).to_have_attribute("aria-pressed", "true")
                expect(hint).to_contain_text("Choose a state")
                choose_state("Ill", "Illinois")
                expect(city).to_have_attribute("placeholder", "All cities")
                expect(page.locator("#stateSearchAll")).to_have_count(0)
                expect(page.locator("#radiusWrap")).to_be_hidden()
                assert not (partitions or nearby or zips)
                city.fill("Palatine")
                choice = page.locator("#cityChoicesList button").filter(has_text="Palatine village")
                expect(choice).to_have_count(1)
                choice.click()
                expect(city).to_have_value("Palatine village")
                assert partitions == ["IL.json"] and not nearby and not zips
                page.locator("#findResources").tap() if is_mobile else page.locator("#findResources").click()
                expect(page.locator("#count")).to_have_text("7")
                expect(page.locator("#areaLabel")).to_have_text("Within 10 mi of Palatine, IL (approx.)")
                expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text("7")
                expect(page.locator('[data-type="dental"] .hm-category-count')).to_have_text("0")
                expect(page.locator("#categoryScopeLabel")).to_contain_text("selected area")
                assert partitions == ["IL.json"] and not zips
                assert nearby[-1]["lat"] == ["42.116467"] and nearby[-1]["lng"] == ["-88.044361"]
                page.locator("#multiCategories").click()
                page.locator('.category-btn[data-type="food"]').click()
                page.locator('.category-btn[data-type="wic"]').click()
                expect(page.locator("#count")).to_have_text("2")
                expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text("7")
                expect(page.locator('[data-type="jobs"] .hm-category-count')).to_have_text("1")
                assert sorted(nearby[-1]["categories"]) == ["food", "wic"], nearby[-1]
                assert partitions == ["IL.json"] and not zips
                if args.screenshots:
                    page.screenshot(path=args.screenshots / f"{args.engine}-{profile}-city-search.png", scale="css")
                for name, message in [
                    ("Citydoesnotexist", "Place not found"),
                    ("Lakewood", "Several places"),
                ]:
                    requests = len(nearby)
                    city.fill(name)
                    page.locator("#findResources").click()
                    expect(hint).to_contain_text(message)
                    assert len(nearby) == requests
                requests = len(nearby)
                choose_state("District", "District of Columbia")
                expect(city).to_have_value("")
                city.fill("Washington")
                page.locator("#findResources").click()
                expect(page.locator("#areaLabel")).to_have_text("Within 10 mi of Washington, DC (approx.)")
                expect(hint).to_contain_text("No listed matches")
                expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text("0")
                expect(page.locator('[data-type="dental"] .hm-category-count')).to_have_text("0")
                assert partitions == ["IL.json","DC.json"] and len(nearby) == requests + 1, nearby
                assert nearby[-1]["lat"] == ["38.904243"] and not zips
                page.locator("#searchThisArea").click()
                expect(page.locator("#areaLabel")).to_contain_text("searched map center")
                assert not zips
                # State-only search uses the existing state coverage API, not a
                # radius around a guessed point. The city is intentionally optional.
                choose_state("Ill", "Illinois")
                city.fill("")
                expect(page.locator("#radiusWrap")).to_be_hidden()
                requests = len(nearby)
                page.locator("#findResources").click()
                expect(page.locator("#areaLabel")).to_have_text("Illinois")
                expect(hint).to_contain_text("listed resources in Illinois")
                expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text("8")
                expect(page.locator('[data-type="dental"] .hm-category-count')).to_have_text("1")
                expect(page.locator("#count")).to_have_text("2")
                assert len(nearby) == requests and partitions == ["IL.json","DC.json"]
                # Select a city, reopen the selector and choose All cities.
                city.fill("Palatine")
                expect(page.locator("#cityChoicesList").get_by_role("option", name="Palatine village", exact=True)).to_be_visible()
                page.locator("#cityChoicesList").get_by_role("option", name="All cities", exact=True).click()
                expect(city).to_have_value("")
                page.locator("#findResources").click()
                expect(page.locator("#areaLabel")).to_have_text("Illinois")
                assert len(nearby) == requests
                page.locator("#languagePicker summary").click()
                page.locator('[data-language-option="es"]').click()
                expect(page.locator('html')).to_have_attribute("lang", "es")
                expect(toggle).to_have_text("Estado y ciudad")
                expect(city).to_have_attribute("placeholder","Todas las ciudades")
                expect(page.get_by_text("Ciudad o localidad", exact=True)).to_be_visible()
                page.locator("#languagePicker summary").click()
                page.locator('[data-language-option="uk"]').click()
                expect(toggle).to_have_text("Штат і місто")
                page.locator("#languagePicker summary").click()
                page.locator('[data-language-option="ru"]').click()
                expect(toggle).to_have_text("Штат и город")
                page.locator("#languagePicker summary").click()
                page.locator('[data-language-option="en"]').click()
                page.locator("#zipSearchToggle").click()
                expect(city).to_be_hidden()
                page.locator("#search").fill("60074")
                page.locator("#findResources").click()
                expect(page.locator("#count")).to_have_text("2")
                expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text("7")
                expect(page.locator('[data-type="dental"] .hm-category-count')).to_have_text("0")
                assert zips == ["/us/60074"]
                page.locator("#resetFilters").click()
                expect(page.locator("#citySearchToggle")).to_have_attribute("aria-pressed","true")
                expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text("9")
                expect(page.locator('[data-type="dental"] .hm-category-count')).to_have_text("2")
                expect(page.locator("#categoryScopeLabel")).to_contain_text("nationwide")
                # A state-only search must not download markers for other states
                # or automatically arm the viewport/radius query pipeline.
                for query, label, code, expected in (
                    ("Alab", "Alabama", "AL", "0"),
                    ("Ill", "Illinois", "IL", "8"),
                ):
                    choose_state(query, label)
                    cursor = len(resource_requests)
                    page.locator("#findResources").click()
                    expect(page.locator("#areaLabel")).to_have_text(label)
                    expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text(expected)
                    page.wait_for_function("searchState === 'ready' || searchState === 'empty'")
                    page.wait_for_timeout(450)  # allow debounced map events
                    requests_after = resource_requests[cursor:]
                    assert len(requests_after) == 1, requests_after
                    endpoint, params = requests_after[0]
                    assert endpoint == "state-coverage" and params.get("state") == [code], requests_after
                    assert 0 < int(params["limit"][0]) <= 500, params

                # A filter change while a state search is active should refresh
                # that state only. National category discovery can load on demand.
                cursor = len(resource_requests)
                page.locator('[data-type="dental"]').click()
                expect(page.locator("#count")).to_have_text("1")
                expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text("8")
                page.wait_for_timeout(450)
                assert resource_requests[cursor:] and all(
                    endpoint == "state-coverage" and params.get("state") == ["IL"]
                    for endpoint, params in resource_requests[cursor:]
                ), resource_requests[cursor:]
                cursor = len(resource_requests)
                page.locator("#sidebarContent").evaluate(
                    "(el) => { el.scrollTop = el.scrollHeight; el.scrollTop = 0; }"
                )
                page.wait_for_timeout(450)
                assert len(resource_requests) == cursor, resource_requests[cursor:]
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors, errors
                print(f"{args.engine} {profile}: PASS city radius, duplicate/unknown, category union, area, ZIP and language switches")
                ctx.close()
        finally:
            browser.close()
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
