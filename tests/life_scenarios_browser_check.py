"""Real Chromium life scenario regression against temporary synthetic SQLite only."""
import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlparse
from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app
from app import db

CASES = {
    "job-loss": ["jobs", "benefits"], "food": ["food"], "rent": ["rental-assistance"],
    "english": ["education"], "profession": ["jobs", "education"], "legal": ["legal"],
    "utility": ["utility"], "business": ["jobs", "benefits"],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable")
    parser.add_argument("--leaflet-cache", required=True, type=Path)
    parser.add_argument("--screenshots", required=True, type=Path)
    args = parser.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    os.environ["ADMIN_TOKEN"] = "scenario-fixture-only"
    os.environ.pop("HELPMAP_ANALYTICS_DB", None)
    os.environ.pop("HELPMAP_REVIEW_QUARANTINE_DIR", None)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(tmp) / "fixture.db")
        with db.get_conn() as conn:
            for title, category, city, state, z, lat, lng in [
                ("Illinois education QA fixture", "education", "Palatine", "IL", "60074", 42.108, -88.03),
                ("Illinois rental QA fixture", "rental-assistance", "Palatine", "IL", "60074", 42.109, -88.03),
                ("Illinois benefits QA fixture", "benefits", "Palatine", "IL", "60074", 42.11, -88.03),
                ("Texas utility QA fixture", "utility", "Austin", "TX", "78701", 30.27, -97.74),
                ("Texas food QA fixture", "food", "Austin", "TX", "78701", 30.27, -97.74),
            ]:
                conn.execute("INSERT INTO grants(title,category,city,state,zip,lat,lng,status) VALUES(?,?,?,?,?,?,?,'published')",
                             (title,category,city,state,z,lat,lng))
        try:
            browser = pw.chromium.launch(**({"executable_path":args.executable} if args.executable else {}))
            for profile in ("desktop", "iphone14"):
                device={"viewport":{"width":1440,"height":900}} if profile=="desktop" else {
                    k:v for k,v in pw.devices["iPhone 14"].items() if k!="default_browser_type"}
                context=browser.new_context(**device,locale="en-US",reduced_motion="reduce",service_workers="block")
                page=context.new_page()
                errors=[];traffic=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("request",lambda req:traffic.append(req.url))
                def route_request(route):
                    u=urlparse(route.request.url)
                    if u.netloc==urlparse(base).netloc:route.continue_()
                    elif u.netloc=="unpkg.com":
                        asset=args.leaflet_cache/u.path.rsplit("/",1)[-1]
                        if asset.is_file():route.fulfill(path=asset,content_type="text/css" if asset.suffix==".css" else "application/javascript")
                        else:route.abort()
                    elif u.netloc=="api.zippopotam.us":
                        route.fulfill(json={"places":[{"latitude":"42.115","longitude":"-88.016"}]},
                                      headers={"Access-Control-Allow-Origin":"*"})
                    else:route.abort()
                page.route("**/*",route_request)
                page.goto(base)
                page.wait_for_function("coverageSnapshot !== null")
                scenario=page.locator("#lifeScenarios")
                expect(scenario).not_to_have_attribute("open","")
                scenario.locator("summary").focus()
                page.keyboard.press("Enter")
                expect(scenario).to_have_attribute("open","")
                scenario.locator("button[data-scenario='job-loss']").focus()
                page.keyboard.press("Enter")
                expect(scenario.locator("button[data-scenario='job-loss']")).to_have_attribute("aria-pressed","true")
                assert page.evaluate("selectedCategories.join(',')")=="jobs,benefits"
                expect(page.locator("#lifeScenarioStatus")).to_contain_text("Choose a state/city")
                assert not any("/resources/nearby?" in url for url in traffic)
                for language, title in [
                    ("es","Ayuda según tu situación"),("uk","Допомога за життєвою ситуацією"),("ru","Помощь по жизненной ситуации")
                ]:
                    page.evaluate("(lang)=>window.HelpMapI18n.setLanguage(lang)", language)
                    expect(scenario.locator("summary")).to_have_text(title)
                page.evaluate("window.HelpMapI18n.setLanguage('en')")
                page.locator("#stateInput").fill("Ill")
                page.locator("#stateChoices").get_by_role("option",name="Illinois",exact=True).click()
                page.locator("#findResources").click()
                page.wait_for_function("searchMode==='state' && searchState==='ready'")
                for key, cats in CASES.items():
                    button=scenario.locator(f"button[data-scenario='{key}']")
                    button.click()
                    expect(button).to_have_attribute("aria-pressed","true")
                    assert page.evaluate("selectedCategories")==cats
                    page.wait_for_function("searchMode==='state' && ['ready','empty'].includes(searchState)")
                    expect(page.locator("#areaLabel")).to_have_text("Illinois")
                    assert page.evaluate("selectedState==='IL' && stateEl.value==='IL'")
                    assert "Texas" not in page.locator("#resourceList").inner_text()
                    expected=2 if len(cats)==2 else (0 if key=="utility" else 1)
                    expect(page.locator("#count")).to_have_text(str(expected))
                    if key=="utility":
                        expect(page.locator("#lifeScenarioStatus")).to_contain_text("No matching listings in your current area")
                        button.scroll_into_view_if_needed()
                        page.screenshot(path=args.screenshots/f"{profile}-zero-fixture.png",scale="css")
                    if key=="business":
                        expect(page.locator("#lifeScenarioNote")).to_contain_text("There is no dedicated small-business filter")
                        button.scroll_into_view_if_needed()
                        page.screenshot(path=args.screenshots/f"{profile}-business-fixture.png",scale="css")
                assert page.evaluate("multiCategoryMode") is True
                # An ordinary category button invalidates preset context.
                page.locator('[data-type="food"]').click()
                assert page.evaluate("activeLifeScenario===null")
                expect(scenario.locator('[aria-pressed="true"]')).to_have_count(0)
                # State -> city and then ZIP: existing selected geography remains.
                page.locator("#searchCity").fill("Palatine")
                choice=page.locator("#cityChoicesList button").filter(has_text="Palatine village")
                expect(choice).to_have_count(1);choice.click()
                city_before=page.locator("#searchCity").input_value()
                page.locator("#findResources").click()
                page.wait_for_function("searchMode==='city' && searchState==='ready'")
                scenario.locator("[data-scenario='english']").click()
                page.wait_for_function("searchMode==='city' && searchState==='ready' && selectedCategories.join(',')==='education'")
                expect(page.locator("#stateInput")).to_have_value("Illinois")
                expect(page.locator("#searchCity")).to_have_value(city_before)
                expect(page.locator("#count")).to_have_text("1")
                page.locator("#zipSearchToggle").click()
                page.locator("#search").fill("60074")
                page.locator("#findResources").click()
                page.wait_for_function("searchMode==='zip' && searchState==='ready'")
                scenario.locator("[data-scenario='profession']").click()
                page.wait_for_function("searchMode==='zip' && searchState==='ready' && selectedCategories.join(',')==='jobs,education'")
                expect(page.locator("#search")).to_have_value("60074")
                expect(page.locator("#count")).to_have_text("2")
                # Explicit area search must not be implicitly resubmitted for preset changes.
                page.locator("#resetFilters").click()
                expect(scenario.locator('[aria-pressed="true"]')).to_have_count(0)
                assert page.evaluate("selectedCategories.length===0 && activeLifeScenario===null && searchRadiusMiles===10")
                page.evaluate("map.setView([42.1,-88.03],12,{animate:false})")
                page.locator("#searchThisArea").click()
                page.wait_for_function("searchMode==='area' && searchState==='ready'")
                near_count=sum("/resources/nearby?" in url for url in traffic)
                center=page.evaluate("[map.getCenter().lat,map.getCenter().lng,map.getZoom()]")
                scenario.locator("[data-scenario='rent']").click()
                expect(page.locator("#lifeScenarioStatus")).to_contain_text("Press Search map center")
                page.wait_for_timeout(300)
                assert sum("/resources/nearby?" in url for url in traffic)==near_count
                assert page.evaluate("[map.getCenter().lat,map.getCenter().lng,map.getZoom()]")==center
                page.locator("#searchThisArea").click()
                page.wait_for_function("searchMode==='area' && searchState==='ready'")
                expect(page.locator("#count")).to_have_text("1")
                expect(page.locator("#resourceList")).to_contain_text("Illinois rental QA fixture")
                page.locator("#resetFilters").click()
                expect(scenario.locator('[aria-pressed="true"]')).to_have_count(0)
                expect(page.locator("#search")).to_have_value("")
                expect(page.locator("#stateInput")).to_have_value("")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert not errors,errors
                assert not any("/api/v2/analytics/batch" in url for url in traffic)
                print(f"PASS {profile}: all 8 presets, exact taxonomy, keyboard and translations, state/city/ZIP preserved, zero guidance, explicit area privacy, reset and no analytics, no overflows/errors")
                context.close()
            browser.close()
        finally:
            server.should_exit=True;thread.join(timeout=5)

if __name__=="__main__":main()
