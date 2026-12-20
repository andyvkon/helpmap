"""Exercise real Census partitions and the local HelpMap API in a browser."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from mobile_layout_check import start_local_app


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
                page.on("pageerror", lambda error: errors.append(str(error)))

                def route_request(route):
                    u = urlparse(route.request.url)
                    if u.netloc == urlparse(base).netloc:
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
                state = page.locator("#searchState")
                expect(page.locator("#search")).to_be_visible()
                expect(city).to_be_hidden()
                assert not (partitions or nearby or zips)
                toggle.focus()
                page.keyboard.press("Enter")
                expect(state).to_be_focused()
                expect(toggle).to_have_attribute("aria-expanded", "true")
                expect(hint).to_contain_text("not the city boundary")
                state.select_option("IL")
                expect(page.locator("#stateSearchAll")).to_be_visible()
                assert not (partitions or nearby or zips)
                city.fill("Palatine")
                page.locator("#cityBrowse summary").click()
                choice = page.locator("#cityChoicesList button").filter(has_text="Palatine village")
                expect(choice).to_have_count(1)
                choice.click()
                expect(city).to_have_value("Palatine village")
                assert partitions == ["IL.json"] and not nearby and not zips
                page.locator("#findResources").tap() if is_mobile else page.locator("#findResources").click()
                expect(page.locator("#count")).to_have_text("7")
                expect(page.locator("#areaLabel")).to_have_text("Within 10 mi of Palatine, IL (approx.)")
                assert partitions == ["IL.json"] and not zips
                assert nearby[-1]["lat"] == ["42.116467"] and nearby[-1]["lng"] == ["-88.044361"]
                expect(page.locator("#advancedCategories")).to_be_attached()
                page.locator("#advancedCategories summary").click()
                page.locator('#advancedCategories input[value="food"]').check()
                page.locator('#advancedCategories input[value="wic"]').check()
                page.locator("#applyCategories").click()
                expect(page.locator("#count")).to_have_text("2")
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
                city.fill("Washington")
                state.select_option("DC")
                page.locator("#findResources").click()
                expect(page.locator("#areaLabel")).to_have_text("Within 10 mi of Washington, DC (approx.)")
                expect(hint).to_contain_text("No listed matches")
                assert partitions == ["IL.json","DC.json"] and len(nearby) == requests + 1, nearby
                assert nearby[-1]["lat"] == ["38.904243"] and not zips
                page.locator("#searchThisArea").click()
                expect(page.locator("#areaLabel")).to_contain_text("searched map center")
                assert not zips
                # State-only search uses the existing state coverage API, not a
                # radius around a guessed point. The city is intentionally optional.
                state.select_option("IL")
                city.fill("")
                expect(page.locator("#radiusWrap")).to_be_hidden()
                requests = len(nearby)
                page.locator("#stateSearchAll").click()
                expect(page.locator("#areaLabel")).to_have_text("Illinois")
                expect(hint).to_contain_text("listed resources in Illinois")
                assert len(nearby) == requests and partitions == ["IL.json","DC.json"]
                city.fill("")
                page.locator("#findResources").click()
                expect(page.locator("#areaLabel")).to_have_text("Illinois")
                assert len(nearby) == requests
                page.locator("#languagePicker summary").click()
                page.locator('[data-language-option="es"]').click()
                expect(page.locator('html')).to_have_attribute("lang", "es")
                expect(toggle).to_have_text("Buscar por código postal")
                expect(page.get_by_text("Ciudad o localidad", exact=True)).to_be_visible()
                page.locator("#languagePicker summary").click()
                page.locator('[data-language-option="uk"]').click()
                expect(toggle).to_have_text("Шукати за поштовим індексом")
                page.locator("#languagePicker summary").click()
                page.locator('[data-language-option="ru"]').click()
                expect(toggle).to_have_text("Искать по почтовому индексу")
                page.locator("#languagePicker summary").click()
                page.locator('[data-language-option="en"]').click()
                toggle.click()
                expect(city).to_be_hidden()
                page.locator("#search").fill("60074")
                page.locator("#findResources").click()
                expect(page.locator("#count")).to_have_text("2")
                assert zips == ["/us/60074"]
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
