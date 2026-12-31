"""Browser smoke test: current area, category union, and location privacy on local fixtures."""
import argparse
import json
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
                context = browser.new_context(**viewport, locale="en-US", reduced_motion="reduce", service_workers="block")
                page = context.new_page()
                # Deterministic permission success/denial; no real device location.
                page.add_init_script("""(() => {
                    window.__qaGeoCalls=0;window.__qaGeoMode="allow";window.__qaGeoOptions=null;
                    window.__qaGeoMock={
                        getCurrentPosition(success,error,options){
                            window.__qaGeoCalls++;window.__qaGeoOptions=options;
                            setTimeout(()=>{
                                const code={deny:1,unavailable:2,timeout:3}[window.__qaGeoMode];
                                if(code)error({code,message:"synthetic failure"});
                                else success({coords:{latitude:40.23424,longitude:-75.6789}});
                            },0);
                        }
                    };
                    Object.defineProperty(navigator,"geolocation",{configurable:true,value:window.__qaGeoMock});
                    // Delay consumption of the real native Fetch response, not
                    // a fabricated fixture response. Applies to one exact path.
                    const actualFetch=window.fetch.bind(window);
                    window.__qaResponseGate=null;
                    window.__qaStartResponseGate=path=>{let release;const pending=new Promise(resolve=>{release=resolve});window.__qaResponseGate={path,seen:0,pending,release};};
                    window.__qaFinishResponseGate=()=>{const gate=window.__qaResponseGate;window.__qaResponseGate=null;gate.release();};
                    window.fetch=(...args)=>{const input=args[0];const url=new URL(typeof input==='string'||input instanceof URL?input:input.url,location.href);const gate=window.__qaResponseGate;const response=actualFetch(...args);if(!gate||url.pathname!==gate.path)return response;gate.seen++;return Promise.all([response,gate.pending]).then(([actualResponse])=>actualResponse);};
                })()""")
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
                           lambda route: route.fulfill(json={"places": [{"latitude": "42.115", "longitude": "-88.016", "state abbreviation": "IL"}]},
                                                       headers={"Access-Control-Allow-Origin": "*"}))
                page.goto(base + "/web/helpmap/index.html")
                assert page.evaluate("navigator.geolocation === window.__qaGeoMock"), "Fixture geolocation injection failed on this engine"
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
                medical_models={"free-clinics","medical-financial-assistance","health-insurance-enrollment"}
                public_categories = set(LABELS) - {"shelter"} - medical_models
                expect(buttons).to_have_count(len(public_categories))
                assert set(buttons.evaluate_all("items => items.map(button => button.dataset.type)")) == public_categories
                # New models are canonical API filters, but stay inside the
                # one medical submenu rather than expanding the main grid.
                models=page.locator("#medicalAccessModels [data-medical]")
                assert set(models.evaluate_all("items=>items.map(button=>button.dataset.medical)"))==medical_models
                expect(models).to_have_count(3)
                expect(page.locator("#medicalAccessModels")).to_be_hidden()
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
                # Keep the selected-place radius visibly independent from Near me.
                page.locator("#zipSearchToggle").click()
                expect(page.locator("#searchThisArea")).to_have_count(0)
                expect(page.locator("#locateBtn")).to_have_attribute("aria-label","Nearby Help, 15-mile radius")
                expect(page.locator("#locateBtn [data-i18n=nearMeButton]")).to_have_text("Nearby Help")
                assert page.evaluate("window.__qaGeoCalls") == 0 and not requests
                drawer_before=page.locator("#resourceSidebar").get_attribute("data-drawer-position")
                page.evaluate("window.__qaStartResponseGate('/api/v2/resources/nearby')")
                try:
                    with page.expect_request("**/api/v2/resources/nearby?*"):
                        page.locator("#locateBtn").click()
                    page.wait_for_function("searchMode==='near-me' && searchState==='loading' && window.__qaResponseGate?.seen===1")
                    expect(page.locator("#mapLoading")).to_be_visible()
                    expect(page.locator("#resourceList")).to_have_attribute("aria-busy","true")
                    assert page.locator("#mapLoading").evaluate("(e)=>getComputedStyle(e).pointerEvents==='none'")
                    page.wait_for_timeout(200)
                    assert len(requests)==1 and page.evaluate("window.__qaResponseGate.seen")==1
                    expect(page.locator("#resourceList")).to_have_attribute("aria-busy","true")
                except Exception:
                    print("Near Me pending diagnostics",profile,page.evaluate("""()=>({geoMock:navigator.geolocation===window.__qaGeoMock,geoCalls:window.__qaGeoCalls,gateSeen:window.__qaResponseGate?.seen,searchMode,searchState,listBusy:document.querySelector('#resourceList').getAttribute('aria-busy'),locationBusy:document.querySelector('#locateBtn').getAttribute('aria-busy')})"""),"requests",requests,"page errors",errors,flush=True)
                    raise
                page.evaluate("window.__qaFinishResponseGate()")
                page.wait_for_function("searchMode==='near-me' && searchState==='ready'")
                expect(page.locator("#mapLoading")).to_be_hidden()
                expect(page.locator("#resourceList")).to_have_attribute("aria-busy","false")
                assert page.locator("#resourceSidebar").get_attribute("data-drawer-position")==drawer_before
                assert page.evaluate("window.__qaGeoCalls") == 1
                assert page.evaluate("window.__qaGeoOptions")=={"enableHighAccuracy":False,"timeout":7000,"maximumAge":0}
                expect(page.locator(".resource-name")).to_have_count(2)
                expect(page.locator("#resourceList")).to_contain_text("Mental area QA")
                expect(page.locator("#resourceList")).to_contain_text("Dental area QA")
                assert requests == [{"lat":["40.23"],"lng":["-75.68"],"radius":["15"],"limit":["400"],
                                     "categories":["mental-health","dental"],"include_cost_counts":["true"]}], requests
                expect(page.locator("#areaLabel")).to_have_text("Near me · 15 mi · approx.")
                expect(page.locator("#searchModeNote")).to_contain_text("Your exact location is not stored")
                assert page.evaluate("searchFootprint.getLayers().length") == 2
                assert page.evaluate("Math.abs(searchFootprint.getLayers()[0].getRadius()-15*1609.344)<1")
                assert page.evaluate("nearMeCenter")=={"lat":40.23,"lng":-75.68}
                assert page.evaluate("Math.abs(map.getCenter().lat-40.23)<.001 && Math.abs(map.getCenter().lng+75.68)<.001 && map.getZoom()===11")
                assert page.evaluate("localStorage.length === 0 && sessionStorage.length === 0")
                assert "40.23424" not in page.url and "-75.6789" not in page.url
                expect(page.locator("#search")).to_have_value("")
                if args.screenshots:
                    page.locator("#resultsHeading").scroll_into_view_if_needed()
                    page.screenshot(path=args.screenshots / f"{args.engine}-{profile}-area-results-fixture.png",
                                    animations="disabled", scale="css")
                page.locator("#searchRadius").select_option("25")
                page.wait_for_timeout(300)
                assert len(requests) == 1 and page.evaluate("window.__qaGeoCalls") == 1
                assert page.evaluate("Math.abs(searchFootprint.getLayers()[0].getRadius()-15*1609.344)<1")
                page.evaluate("map.panTo([40.250, -75.69], {animate:false})")
                page.wait_for_timeout(300)
                assert len(requests)==1 and not viewports
                multi.click() # explicit category-mode action reduces the selected set
                expect(multi).to_have_attribute("aria-pressed","false")
                page.wait_for_function("searchMode==='near-me' && searchState==='ready'")
                assert len(requests)==2 and requests[-1]["category"]==["mental-health"]
                page.locator("[data-type=food]").click()
                expect(page.locator("[data-type=food]")).to_have_attribute("aria-pressed","true")
                expect(page.locator("[data-type=dental]")).to_have_attribute("aria-pressed","false")
                expect(page.locator("#searchHint")).to_contain_text("No listed matches")
                assert len(requests)==3 and requests[-1]["category"]==["food"]
                for q in requests:
                    assert q["radius"]==["15"] and q["lat"]==["40.23"] and q["lng"]==["-75.68"],q
                assert page.evaluate("window.__qaGeoCalls")==1 and page.evaluate("nearMeCenter")=={"lat":40.23,"lng":-75.68}
                assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
                if page.locator("#search").is_hidden():
                    page.locator("#zipSearchToggle").click()
                before_zip=len(requests)
                page.locator("#search").fill("60074")
                page.locator("#searchRadius").select_option("10")
                page.wait_for_timeout(200)
                assert len(requests)==before_zip and page.evaluate("nearMeCenter===null")
                expect(page.locator("#count")).to_have_text("—")
                expect(page.locator("#areaLabel")).to_have_text("Search not run yet")
                expect(page.locator("#countNoun")).to_have_text("Resource count unavailable")
                page.get_by_role("button", name="Find Resources", exact=True).click()
                expect(page.locator(".resource-name")).to_have_text("Food QA Fixture")
                assert requests[-1]["lat"] == ["42.115"], requests
                page.locator("[data-type=medical]").click()
                expect(page.locator("#medicalCostCategoryNote")).to_be_visible()
                expect(page.locator("#medicalCostCategoryNote")).to_contain_text("Care may cost money")
                expect(page.locator(".resource-name")).to_have_text("Medical QA Fixture")
                assert requests[-1]["category"] == ["medical"], requests
                # Official links are guidance, not map resources; they remain
                # available even when every new medical subtype has zero pins.
                expect(page.locator("#medicalAccessModels")).to_be_hidden()
                referral=page.locator("#medicalReferralLinks")
                expect(referral.locator(":scope > summary")).to_be_visible()
                before_links=(len(requests), len(viewports), page.locator("#count").inner_text())
                assert referral.get_attribute("open") is None
                referral.locator(":scope > summary").click()
                market=page.locator("#medicalMarketplaceReferral")
                emergency=page.locator("#medicalIllinoisEmergencyReferral")
                expect(market).to_be_visible()
                expect(emergency).to_be_visible() # validated Palatine ZIP is IL
                expect(page.locator("#medicalMarketplaceIlApply")).to_be_visible()
                assert page.locator(".hm-medical-referral-card").count()==2
                assert page.locator(".hm-medical-referral-card [data-medical], .hm-medical-referral-card .hm-category-count").count()==0
                market.locator("summary").click()
                expect(market).to_contain_text("January 1, 2027")
                expect(market).to_contain_text("COFA migrants")
                emergency.locator("summary").click()
                expect(emergency).to_contain_text("Illinois residency")
                expect(emergency).to_contain_text("call 911")
                assert market.locator("a").evaluate_all("(links)=>links.map(a=>a.href)")==[
                    "https://www.healthcare.gov/quick-guide/eligibility/index.html",
                    "https://www.healthcare.gov/immigrants/immigration-status/",
                    "https://www.healthcare.gov/","https://www.healthcare.gov/find-assistance/","https://getcovered.illinois.gov/"]
                assert emergency.locator("a").evaluate_all("(links)=>links.map(a=>a.href)")==[
                    "https://hfs.illinois.gov/info/fedresctr/faqshowwillfedchimpactmedicaid.html",
                    "https://hfs.illinois.gov/medicalclients/healthbenefitsforimmigrants/hbiafaq.html",
                    "https://abe.illinois.gov/"]
                assert page.locator(".hm-medical-referral-card a").evaluate_all("(links)=>links.every(a=>a.rel==='noopener noreferrer' && a.referrerPolicy==='no-referrer')")
                for lang in ("es","uk","ru","en"):
                    page.evaluate("lang=>HelpMapI18n.setLanguage(lang)",lang)
                    expect(market.locator("[data-i18n=medicalMarketplaceSavings2027]")).not_to_have_text("medicalMarketplaceSavings2027")
                page.evaluate("localStorage.removeItem('helpmap.language')")
                page.evaluate("""()=>{const prior=searchCenter;searchCenter={...searchCenter,state:'IN'};renderMedicalEligibilityReferrals();window.__qaPreviousReferralCenter=prior;}""")
                expect(emergency).to_be_hidden()
                expect(page.locator("#medicalMarketplaceIlApply")).to_be_hidden()
                expect(market).to_be_visible()
                page.evaluate("""()=>{searchCenter=window.__qaPreviousReferralCenter;delete window.__qaPreviousReferralCenter;renderMedicalEligibilityReferrals()}""")
                expect(emergency).to_be_visible()
                market.locator("summary").click();emergency.locator("summary").click()
                assert (len(requests), len(viewports), page.locator("#count").inner_text())==before_links

                links=referral.locator("a")
                expect(links).to_have_count(11)
                assert links.evaluate_all("(as)=>as.map(a=>a.href)")==[
                    "https://findahealthcenter.hrsa.gov/",
                    "https://www.healthcare.gov/quick-guide/eligibility/index.html",
                    "https://www.healthcare.gov/immigrants/immigration-status/",
                    "https://www.healthcare.gov/","https://www.healthcare.gov/find-assistance/","https://getcovered.illinois.gov/",
                    "https://hfs.illinois.gov/info/fedresctr/faqshowwillfedchimpactmedicaid.html",
                    "https://hfs.illinois.gov/medicalclients/healthbenefitsforimmigrants/hbiafaq.html",
                    "https://abe.illinois.gov/","https://cookcountyhealth.org/carelink/","https://www.nyccare.nyc/enroll/"]
                expect(referral.locator("a[href='https://www.healthcare.gov/find-assistance/']")).to_have_count(1)
                expect(referral).to_contain_text("Cook County, Illinois only")
                expect(referral).to_contain_text("New York City only")
                expect(referral).to_contain_text("five boroughs")
                assert (len(requests), len(viewports), page.locator("#count").inner_text())==before_links
                referral.locator(":scope > summary").click()
                assert referral.get_attribute("open") is None

                # Utility assistance referrals remain official links, never
                # map points, category buttons, or count inputs. IL-only links
                # follow validated geography; the nationwide guides remain.
                page.locator("[data-type=utility]").click()
                page.wait_for_function("searchMode==='zip' && (searchState==='ready'||searchState==='empty')")
                utility=page.locator("#utilityReferralLinks")
                expect(utility).to_be_visible()
                utility_before=(len(requests),len(viewports),page.locator("#count").inner_text())
                utility.locator("summary").click()
                expect(utility.locator("#utilityIllinoisPrograms")).to_be_visible()
                expect(utility).to_contain_text("LIHEAP")
                expect(utility).to_contain_text("Weatherization Assistance Program")
                expect(utility).to_contain_text("Lifeline")
                assert utility.locator("a").evaluate_all("(links)=>links.map(a=>a.href)")==[
                    "https://liheapch.acf.gov/eligible/index.php",
                    "https://liheapch.acf.gov/db/states.php",
                    "https://www.usa.gov/help-with-energy-bills",
                    "https://www.energy.gov/cmei/scep/wap/how-apply-weatherization-assistance",
                    "https://dceo.illinois.gov/communityservices/utilitybillassistance/howtoapply.html",
                    "https://dceo.illinois.gov/communityservices/homeweatherization.html",
                    "https://www.lifelinesupport.org/how-to-apply/"]
                assert utility.locator("[data-type],[data-medical],.hm-category-count").count()==0
                assert utility.locator("a").evaluate_all("(links)=>links.every(a=>a.rel==='noopener noreferrer'&&a.referrerPolicy==='no-referrer')")
                page.evaluate("""()=>{const prior=searchCenter;searchCenter={...searchCenter,state:'IN'};renderMedicalEligibilityReferrals();window.__qaUtilityCenter=prior;}""")
                expect(utility.locator("#utilityIllinoisPrograms")).to_be_hidden()
                expect(utility.locator("a[href='https://liheapch.acf.gov/db/states.php']")).to_be_visible()
                page.evaluate("""()=>{searchCenter=window.__qaUtilityCenter;delete window.__qaUtilityCenter;renderMedicalEligibilityReferrals()}""")
                expect(utility.locator("#utilityIllinoisPrograms")).to_be_visible()
                page.evaluate("HelpMapI18n.setLanguage('es')")
                expect(utility.locator("summary")).to_have_text("Programas oficiales de energía y servicios públicos")
                page.evaluate("HelpMapI18n.setLanguage('en');localStorage.removeItem('helpmap.language')")
                utility.locator("summary").click()
                assert (len(requests),len(viewports),page.locator("#count").inner_text())==utility_before
                page.locator("[data-type=medical]").click()
                page.wait_for_function("searchMode==='zip' && searchState==='ready'")
                expect(page.locator(".resource-name")).to_have_text("Medical QA Fixture")
                expect(utility).to_be_hidden()

                # Denial preserves an existing ZIP result and actual map/drawer
                # state, without sending a request or changing its scope.
                page.evaluate("window.__qaGeoMode='deny'")
                request_count=len(requests)
                def ui_snapshot():
                    return page.evaluate("JSON.stringify([map.getCenter().lat,map.getCenter().lng,map.getZoom(),drawerSnap,searchMode,selectedCategories,searchState,document.getElementById('resourceList').textContent,document.getElementById('count').textContent])")
                before_denial=ui_snapshot()
                page.locator("#locateBtn").click()
                recovery=page.locator("#nearMeRecovery")
                message=page.locator("#nearMeRecoveryMessage")
                retry=page.locator("#nearMeRetry")
                fallback=page.locator("#nearMeChooseLocation")
                expect(recovery).to_be_visible()
                expect(message).to_contain_text("Location blocked")
                expect(message).to_contain_text("Website Settings")
                expect(message).to_contain_text("Ask or Allow")
                expect(page.locator("#mapStatus")).to_have_class("map-status hidden")
                expect(page.locator("#locateBtn")).to_be_enabled()
                assert recovery.evaluate("""e=>{const r=e.getBoundingClientRect();return r.top>=0 && r.bottom<=innerHeight && r.left>=0 && r.right<=innerWidth;}""")
                assert retry.evaluate("""e=>{const r=e.getBoundingClientRect();return r.height>=44 && e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));}""")
                assert fallback.evaluate("""e=>{const r=e.getBoundingClientRect();return r.height>=44 && e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));}""")
                page.wait_for_timeout(300)
                assert ui_snapshot()==before_denial
                assert len(requests)==request_count and not viewports
                assert page.evaluate("window.__qaGeoCalls")==2
                assert page.evaluate("nearMeCenter===null && localStorage.length===0 && sessionStorage.length===0")
                if args.screenshots:
                    page.screenshot(path=args.screenshots / f"{args.engine}-{profile}-location-denied-fixture.png",animations="disabled",scale="css")
                # Retry is an explicit user action. Distinguish transient errors
                # while preserving all prior results, and do not passively retry.
                for mode,label,expected_calls in (("timeout","timed out",3),("unavailable","Location unavailable",4)):
                    page.evaluate("mode=>window.__qaGeoMode=mode",mode)
                    retry.click()
                    expect(message).to_contain_text(label)
                    page.wait_for_timeout(200)
                    assert ui_snapshot()==before_denial and len(requests)==request_count
                    assert page.evaluate("window.__qaGeoCalls")==expected_calls
                page.evaluate("window.__qaGeoMode='allow'")
                retry.click()
                page.wait_for_function("searchMode==='near-me' && searchState==='ready'")
                expect(recovery).to_be_hidden()
                page.locator("#medicalReferralLinks > summary").click()
                expect(page.locator("#medicalIllinoisEmergencyReferral")).to_be_hidden()
                expect(page.locator("#medicalMarketplaceReferral")).to_be_visible()
                page.locator("#medicalReferralLinks > summary").click()
                assert page.evaluate("window.__qaGeoCalls")==5
                assert len(requests)==request_count+1 and requests[-1]["lat"]==["40.23"] and requests[-1]["lng"]==["-75.68"] and requests[-1]["radius"]==["15"]
                assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
                # Unsupported browser: no geolocation or API call, no data loss.
                page.evaluate("Object.defineProperty(navigator,'geolocation',{configurable:true,value:undefined})")
                before_unsupported=ui_snapshot()
                page.locator("#locateBtn").click()
                expect(message).to_contain_text("not available in this browser")
                expect(retry).to_be_hidden()
                expect(fallback).to_be_visible()
                assert ui_snapshot()==before_unsupported and len(requests)==request_count+1
                assert page.evaluate("window.__qaGeoCalls")==5
                # Choosing manual search deliberately opens the form and hides
                # the message without clearing results or sending coordinates.
                fallback.click()
                expect(recovery).to_be_hidden()
                expect(page.locator("#sidebarContent")).to_be_visible()
                expect(page.locator("#zipSearchToggle")).to_be_focused()
                if profile=="iphone14":
                    expect(page.locator("#resourceSidebar")).to_have_attribute("data-drawer-position","full")
                before_data=json.loads(before_unsupported);after_data=json.loads(ui_snapshot())
                assert before_data[:3]+before_data[4:]==after_data[:3]+after_data[4:]
                assert len(requests)==request_count+1 and page.evaluate("window.__qaGeoCalls")==5
                page.evaluate("Object.defineProperty(navigator,'geolocation',{configurable:true,value:window.__qaGeoMock})")
                # Manual fallback preserves the filtered Nearby search until an explicit return.
                assert page.evaluate("searchMode==='near-me' && selectedCategories.includes('medical')")
                expect(page.locator("#categoryNationalOverview")).to_be_visible()
                page.locator("#categoryNationalOverview").click()
                page.wait_for_function("searchMode==='overview' && !nearMeCenter && selectedCategories.includes('medical')")
                if profile=="iphone14":
                    expect(page.locator("#resourceSidebar")).to_have_attribute("data-drawer-position","peek")
                    page.locator("#sidebarToggle").click()
                expect(page.locator("#nationalOverview")).to_be_hidden()
                expect(page.locator("#categoryNationalOverview")).to_be_hidden()
                assert len(requests)==request_count+1 and page.evaluate("window.__qaGeoCalls")==5
                page.locator("[data-type=all]").click()
                # Nationwide coverage now lives in the same drawer, not
                # the standalone About document. Follow the actual count link.
                page.wait_for_function("searchMode==='overview' && Boolean(coverageSnapshot)")
                expect(page.locator("#coverageDisclosure")).to_be_hidden()
                page.locator("#resultsLink").click()
                expect(page.locator("#coverageDisclosure")).to_be_visible()
                expect(page.locator("#coverageStates")).to_have_js_property("open",True)
                expect(page.locator("#coverageStates summary")).to_be_focused()
                # The count link opens the state disclosure already; close it
                # via its visible control, then exercise the exact old closed,
                # keyboard-open, arrow rotation and close behavior on both.
                page.locator("#coverageStates summary").click()
                expect(page.locator("#coverageStates")).to_have_js_property("open",False)
                for disclosure,label in (("#coverageCategories","All category totals"),("#coverageStates","Map points by state")):
                    group=page.locator(disclosure)
                    heading=group.locator("summary")
                    arrow=heading.locator(".hm-search-disclosure-chevron")
                    expect(heading).to_have_text(label)
                    expect(arrow).to_have_attribute("aria-hidden","true")
                    expect(arrow).to_have_css("transform","none")
                    heading.scroll_into_view_if_needed()
                    assert heading.evaluate("""e=>{
                        const r=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect(),
                              l=e.querySelector('span').getBoundingClientRect(),c=e.querySelector('svg').getBoundingClientRect(),s=getComputedStyle(e);
                        return s.display==='flex' && s.flexDirection==='column' && s.listStyleType==='none' &&
                          r.height>=44 && Math.abs(r.width-p.width)<=2 &&
                          Math.abs(l.left+l.width/2-r.left-r.width/2)<=2 &&
                          Math.abs(c.left+c.width/2-r.left-r.width/2)<=2 && c.top>=l.bottom;
                    }"""), disclosure
                    heading.focus();page.keyboard.press("Enter")
                    expect(group).to_have_js_property("open",True)
                    page.wait_for_function("e=>new DOMMatrix(getComputedStyle(e).transform).a < -.99", arg=arrow.element_handle(), timeout=3000)
                    heading.click()
                    expect(group).to_have_js_property("open",False)
                    expect(arrow).to_have_css("transform","none")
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
                page.evaluate("window.__qaStartResponseGate('/api/v2/resources/viewport')")
                page.evaluate("viewportCache.splice(0); map.setZoom(11, {animate:false})")
                page.wait_for_function("searchState === 'loading' && browseRequest !== null && window.__qaResponseGate?.seen>0")
                assert page.evaluate("[...displayedMarkers.values()].some(v => v.marker === window.__qaMarker)")
                expect(page.locator("#resourceList")).to_contain_text("Dental area QA")
                page.wait_for_timeout(350)
                assert len(viewports)>cached_requests and page.evaluate("window.__qaResponseGate.seen")>0, "Expected a held real viewport response"
                page.evaluate("window.__qaFinishResponseGate()")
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
                page.get_by_role("button", name="Find Resources", exact=True).click()
                page.locator("[data-type=clothing]").click()
                expect(page.locator("#searchHint")).to_contain_text("No listed matches")
                detail=page.locator("#categoryStatesDetails")
                summary=page.locator("#categoryStatesHeading")
                chevron=summary.locator(".hm-search-disclosure-chevron")
                expect(summary).to_have_text("Where this help is listed")
                expect(detail).to_have_js_property("open",False)
                expect(chevron).to_have_attribute("aria-hidden","true")
                expect(chevron).to_have_attribute("focusable","false")
                expect(chevron).to_have_css("transform","none")
                summary.scroll_into_view_if_needed()
                assert summary.evaluate("""e=>{
                    const r=e.getBoundingClientRect(), p=e.parentElement.getBoundingClientRect(),
                          l=e.querySelector('[data-i18n=categoryStates]').getBoundingClientRect(),
                          c=e.querySelector('.hm-search-disclosure-chevron').getBoundingClientRect(), s=getComputedStyle(e);
                    const center=b=>b.left+b.width/2;
                    const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
                    return s.display==='flex' && s.flexDirection==='column' && s.alignItems==='center' &&
                      s.listStyleType==='none' && s.textAlign==='center' && r.height>=44 &&
                      Math.abs(r.width-p.width)<=2 && Math.abs(center(l)-center(r))<=2 &&
                      Math.abs(center(c)-center(r))<=2 && c.top>=l.bottom && hit && e.contains(hit);
                }"""), "Category discovery label and chevron must form one centered, full-width hit target"
                # Retain native keyboard activation and disclosure state, then repeat by pointer.
                summary.focus()
                page.keyboard.press("Enter")
                expect(detail).to_have_js_property("open",True)
                expect(summary).to_be_focused()
                page.wait_for_function("e=>new DOMMatrix(getComputedStyle(e).transform).a < -.99", arg=chevron.element_handle(), timeout=3000)
                summary.click()
                expect(detail).to_have_js_property("open",False)
                expect(chevron).to_have_css("transform","none")
                summary.click()
                expect(detail).to_have_js_property("open",True)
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
                # Price filter regression uses actual API and temporary SQLite fixtures,
                # added after previous assertions so existing baseline counts are unchanged.
                with db.get_conn() as conn:
                    conn.executemany("""INSERT INTO grants(title,category,status,lat,lng,state,city,zip,source_name,source_url,source_record_id)
                        VALUES (?, 'snap','published',42.115,-88.016,'IL','Palatine','60074',?,?,?)""",[
                            ("Illinois DHS SNAP application office — Price QA A","Illinois Department of Human Services","https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5","price-qa-a"),
                            ("Illinois DHS SNAP application office — Price QA B","Illinois Department of Human Services","https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5","price-qa-b"),
                            ("Unknown price QA","QA fixture","https://example.invalid/unknown","price-qa-u"),
                        ])
                try:
                    cost_requests=[]
                    page.on("request",lambda request: cost_requests.append((urlparse(request.url).path,parse_qs(urlparse(request.url).query))) if "/api/v2/resources/" in request.url else None)
                    page.evaluate("setDrawerCollapsed(false,false,'full')")
                    page.locator("#resetFilters").click()
                    free=page.locator('[data-service-cost="free"]')
                    all_cost=page.locator('[data-service-cost="all"]')
                    cost_buttons=page.locator('.hm-service-filter-chips button[aria-pressed=true]')
                    expect(all_cost).to_have_attribute('aria-pressed','true')
                    expect(cost_buttons).to_have_count(1)
                    expect(free).to_have_attribute("aria-pressed","false")
                    free.click()
                    expect(free).to_have_attribute("aria-pressed","true")
                    page.wait_for_function("nationalCostCounts?.total===2")
                    expect(page.locator("#count")).to_have_text("2")
                    expect(page.locator("#serviceUnknownCount")).to_be_hidden()
                    expect(page.locator('[data-type="snap"] .hm-category-count')).to_have_text("2")
                    expect(page.locator('[data-type="medical"] .hm-category-count')).to_have_text("0")
                    assert any(q.get("service_cost")==["free"] for path,q in cost_requests if path.endswith("state-coverage"))
                    expect(cost_buttons).to_have_count(1)
                    expect(all_cost).to_have_attribute('aria-pressed','false')
                    expect(page.locator('.hm-service-filter-chips button')).to_have_count(2)
                    # Active tab does not deselect or initiate new requests.
                    active_request_count=len(cost_requests)
                    free.click()
                    expect(free).to_have_attribute('aria-pressed','true')
                    expect(cost_buttons).to_have_count(1)
                    assert len(cost_requests)==active_request_count
                    all_cost.click()
                    page.wait_for_function('selectedServiceCosts.length===0')
                    page.wait_for_function("nationalCostCounts?.cost_counts && nationalCostCounts.cost_counts.all===nationalCostCounts.cost_counts.free+nationalCostCounts.cost_counts.paid+nationalCostCounts.cost_counts.copay+nationalCostCounts.cost_counts.unknown")
                    expect(page.locator("#serviceUnknownCount")).to_be_visible()
                    expect(all_cost).to_have_attribute('aria-pressed','true')
                    expect(free).to_have_attribute('aria-pressed','false')
                    expect(cost_buttons).to_have_count(1)
                    assert all(len(q.get('service_cost',[]))<=1 and q.get('service_cost',['free'])==['free'] for path,q in cost_requests)
                    before_cached=len([p for p,q in cost_requests if p.endswith("state-coverage") and "state" not in q])
                    free.click()
                    page.wait_for_function("nationalCostCounts?.total===2")
                    assert len([p for p,q in cost_requests if p.endswith("state-coverage") and "state" not in q])==before_cached, "Free overview must reuse its own cost-key cache"
                    # Cost-only selection must reveal the whole discovery panel,
                    # not merely unhide its child underneath a hidden ancestor.
                    expect(page.locator("#categoryContext")).to_be_visible()
                    expect(page.locator("#categoryStatesHeading")).to_be_visible()
                    if not page.locator("#categoryStatesDetails").evaluate("e=>e.open"):
                        page.locator("#categoryStatesDetails summary").click()
                    page.locator("#categoryStateList button[data-state=IL]").click()
                    page.wait_for_function("searchMode==='state' && searchState==='ready'")
                    expect(page.locator("#count")).to_have_text("2")
                    expect(page.locator("#resourceList")).not_to_contain_text("Unknown price QA")
                    assert any(q.get("state")==["IL"] and q.get("service_cost")==["free"] for path,q in cost_requests if path.endswith("state-coverage"))
                    page.locator(".resource-item").first.click()
                    expect(page.locator(".hm-service-status")).to_contain_text("Free service")
                    expect(page.locator(".hm-service-status")).to_have_class("hm-service-status is-free")
                    page.locator(".detail-back").click()
                    # Reuse mocked geolocation; only deliberate action sends coarse location.
                    page.evaluate("""()=>{window.__qaGeoMock.getCurrentPosition=(success)=>{window.__qaGeoCalls++;success({coords:{latitude:42.115,longitude:-88.016}})}}""")
                    if profile!="desktop":page.evaluate("setDrawerCollapsed(false,false,'half')")
                    page.locator("#locateBtn").click()
                    page.wait_for_function("searchMode==='near-me' && searchState==='ready'")
                    expect(page.locator("#count")).to_have_text("2")
                    assert requests[-1].get("service_cost")==["free"] and requests[-1]["radius"]==["15"]
                    page.locator("#categoryNationalOverview").click()
                    page.evaluate("armBrowse();map.setView([42.115,-88.016],11,{animate:false});queueBrowse()")
                    page.wait_for_function("searchMode==='browse' && searchState==='ready' && localCounts?.matched===2")
                    expect(page.locator("#count")).to_have_text("2")
                    assert any(q.get("service_cost")==["free"] for path,q in cost_requests if path.endswith("viewport"))
                    assert any(q.get("service_cost")==["free"] for path,q in cost_requests if path.endswith("viewport-counts"))
                    page.evaluate("setDrawerCollapsed(false,false,'full')")
                    page.locator("#resetFilters").click()
                    expect(free).to_have_attribute("aria-pressed","false")
                    expect(all_cost).to_have_attribute('aria-pressed','true')
                    expect(cost_buttons).to_have_count(1)
                    expect(page.locator("#categoryContext")).to_be_hidden()
                    if page.locator("#search").is_hidden():page.locator("#zipSearchToggle").click()
                    page.locator("#search").fill("60074")
                    page.locator('[data-type="snap"]').click()
                    page.locator("#findResources").click()
                    page.wait_for_function("searchMode==='zip' && searchState==='ready'")
                    expect(page.locator("#count")).to_have_text("3")
                    expect(page.locator("#resourceList")).to_contain_text("Unknown price QA")
                    assert "service_cost" not in requests[-1]
                    page.locator(".resource-item").filter(has_text="Unknown price QA").click()
                    expect(page.locator(".hm-service-status")).to_contain_text("Cost unknown")
                    expect(page.locator(".hm-service-status")).not_to_have_class("hm-service-status is-free")
                    expect(page.locator(".hm-service-status .hm-question")).to_be_visible()
                    expect(page.locator(".hm-service-status-info")).to_have_js_property("open",False)
                    page.locator(".hm-service-status").focus()
                    page.keyboard.press("Enter")
                    expect(page.locator(".hm-service-status-info")).to_have_js_property("open",True)
                    expect(page.locator(".hm-service-status-explanation")).to_contain_text("Ask the provider")
                    assert page.locator(".hm-service-status").bounding_box()["height"]>=43
                    page.locator(".detail-back").click()
                    if profile!="desktop":
                        page.set_viewport_size({"width":375,"height":667})
                        page.evaluate("setDrawerCollapsed(false,false,'full')")
                        page.locator(".hm-service-filter").scroll_into_view_if_needed()
                        assert page.locator(".hm-service-filter-chips").evaluate("""e=>{const b=e.getBoundingClientRect();return [...e.querySelectorAll('button')].every(x=>{const r=x.getBoundingClientRect();return r.height>=43&&r.left>=b.left-1&&r.right<=b.right+1;});}""")
                        if args.screenshots:
                            page.screenshot(path=args.screenshots/f"{args.engine}-{profile}-price-filter-375-fixture.png",animations="disabled",scale="css")
                    print(f"{args.engine}/{profile}: real API cost filters, exact counts, exclusive selection/cache, Nearby, viewport, reset, badges and 375px chip layout")
                finally:
                    with db.get_conn() as conn:
                        conn.execute("DELETE FROM grants WHERE source_record_id IN ('price-qa-a','price-qa-b','price-qa-u')")
                # Public detail must preserve the independent service status,
                # localized evidence note, and hide only the loading message.
                with db.get_conn() as conn:
                    job_id=conn.execute("""INSERT INTO grants(title,category,status,lat,lng,state,address,city,zip,source_name,source_url,source_record_id)
                        VALUES ('Synthetic Job Corps center','jobs','published',42.11,-88.01,'IL','1 Fixture Rd','Palatine','60074',
                        'U.S. Department of Labor / Job Corps','https://www.jobcorps.gov/api/location-search?query_type=get_all','984321')""").lastrowid
                    unknown_id=conn.execute("""INSERT INTO grants(title,category,status,lat,lng,state,address,city,zip,source_name,source_url,source_record_id)
                        VALUES ('Synthetic unknown service cost','jobs','published',42.11,-88.01,'IL','2 Fixture Rd','Palatine','60074',
                        'Synthetic source','https://example.invalid','price-unknown')""").lastrowid
                    hrsa_id=conn.execute("""INSERT INTO grants(title,category,status,lat,lng,state,address,city,zip,source_name,source_url,source_record_id)
                        VALUES ('Synthetic HRSA clinic','medical','published',42.11,-88.01,'IL','3 Fixture Rd, Palatine, IL, 60074','Palatine','60074',
                        'HRSA Bureau of Primary Health Care – Health Center Service Delivery and Look-Alike Sites',
                        'https://data.hrsa.gov/DataDownload/DD_Files/Health_Center_Service_Delivery_and_LookAlike_Sites.csv','BPS-H80-000001')""").lastrowid
                    conn.execute("UPDATE grants SET working_hours=? WHERE id=?", ("Mon 9am-noon; call before visiting.",job_id))
                    conn.execute("UPDATE grants SET working_hours=? WHERE id=?", ("2nd & 4th Friday 2:00-3:00pm | Holiday notice: Closed: December 25",hrsa_id))
                    conn.execute("UPDATE grants SET url=source_url WHERE id=?",(job_id,))
                    conn.execute("UPDATE grants SET url=?,phone=? WHERE id=?",("https://example.invalid/official","847-555-0100",hrsa_id))
                public_page=context.new_page()
                try:
                    # The embedded map uses the same guide, with a selectable
                    # English script and official references, not inferred cost.
                    page.evaluate("setDrawerCollapsed(false,false,'full')")
                    page.locator('[data-type="medical"]').click()
                    page.wait_for_function("searchMode==='zip' && searchState==='ready'")
                    page.locator(".resource-item").filter(has_text="Synthetic HRSA clinic").click()
                    expect(page.locator("#detailAddress .hm-address-label")).to_have_text("Address")
                    expect(page.locator("#detailAddress .hm-address-text")).to_have_text("3 Fixture Rd, Palatine, IL 60074")
                    expect(page.locator("#detailCard .hm-status-summary")).to_have_count(1)
                    expect(page.locator("#detailCard .hm-status-summary .hm-detail-status-line")).to_have_count(1)
                    expect(page.locator("#detailCard .hm-status-summary .hm-medical-call-guide")).to_have_count(1)
                    expect(page.locator("#detailCard .hm-contact-block #detailAddress")).to_have_count(1)
                    expect(page.locator("#detailCard .hm-contact-block .hm-contact-phone")).to_contain_text("847-555-0100")
                    expect(page.locator("#detailCard .hm-contact-block #detailOpeningHours")).to_have_count(1)
                    expect(page.locator("#detailAddress .hm-map-action.hm-map-google")).to_have_text("Google")
                    expect(page.locator("#detailAddress .hm-map-action.hm-map-apple")).to_have_text("Apple")
                    expect(page.locator("#detailAddress .hm-map-actions a")).to_have_count(2)
                    # Desktop detail transitions scale(.985) to scale(1); measure
                    # the real touch target after the animation, never transient geometry.
                    actions=page.locator("#detailAddress .hm-map-actions a")
                    links_info=actions.evaluate_all("(links)=>links.map(a=>[new URL(a.href).searchParams.get('destination'),a.rel,getComputedStyle(a).minHeight])")
                    assert links_info==[["3 Fixture Rd, Palatine, IL 60074","noopener noreferrer","44px"]]*2,links_info
                    page.wait_for_function("()=>[...document.querySelectorAll('#detailAddress .hm-map-actions a')].length===2 && [...document.querySelectorAll('#detailAddress .hm-map-actions a')].every(a=>a.getBoundingClientRect().height>=44)",timeout=3000)
                    expect(page.locator("#detailCard a[href*='google.com/maps']")).to_have_count(2)
                    address_control=page.locator("#detailAddress button.hm-address-text")
                    address_control.click()
                    directions_sheet=page.locator("#detailAddress dialog")
                    expect(directions_sheet).to_be_visible()
                    expect(directions_sheet.get_by_role("link",name="Google Maps")).to_be_focused()
                    directions_sheet.get_by_role("link",name="Google Maps").press("Escape")
                    expect(directions_sheet).to_be_hidden()
                    expect(address_control).to_be_focused()
                    expect(page.locator("#detailCard.active")).to_be_visible()
                    expect(page.locator("#housingProgramCard .hm-qualification a")).to_have_attribute("href","https://bphc.hrsa.gov/compliance/compliance-manual/chapter9")
                    qualify=page.locator("#housingProgramCard .hm-qualification a")
                    expect(qualify).to_be_visible()
                    # Measure after the card transition, keeping the full touch-target assertion.
                    page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
                    assert qualify.evaluate("e=>{const r=e.getBoundingClientRect(),parent=e.closest('.hm-program-card');return r.height>=44 && e.scrollWidth<=e.clientWidth+1 && r.width>=parent.clientWidth-32}")
                    expect(page.locator("#housingProgramCard dl .hm-qualification")).to_have_count(0)
                    expect(qualify).to_have_attribute("rel","noopener noreferrer")
                    expect(page.locator("#detailCard [data-i18n=photos]")).to_have_count(0)
                    expect(page.locator("#detailCard .detail-links-row > .detail-row")).to_have_count(2)
                    expect(page.locator(".hm-detail-status-line .hm-service-status")).to_contain_text("Income-based fees")
                    expect(page.locator(".hm-service-cost")).to_contain_text("A small charge may still apply")
                    expect(page.locator("[data-program-eligibility]")).to_have_count(1)
                    expect(page.locator("[data-program-eligibility]")).to_contain_text("not citizenship")
                    expect(page.locator("[data-program-eligibility] a")).to_have_attribute("href","https://bphc.hrsa.gov/compliance/compliance-manual/chapter9")
                    # Raw working_hours alone cannot confirm a schedule.
                    expect(page.locator("#detailAddress + #detailOpeningHours")).to_be_hidden()
                    expect(page.locator("#detailOpeningHours")).to_be_empty()
                    if args.screenshots:
                        page.screenshot(path=args.screenshots/f"{args.engine}-{profile}-reported-hours-fixture.png",animations="disabled",scale="css")
                    map_guide=page.locator(".hm-medical-call-guide")
                    expect(map_guide).to_have_js_property("open",False)
                    map_guide.locator("summary").click()
                    expect(map_guide).to_have_js_property("open",True)
                    expect(map_guide.locator(".hm-medical-call-script")).to_have_attribute("lang","en")
                    expect(map_guide.locator(".hm-medical-call-script")).to_contain_text("Sliding Fee Discount Program")
                    expect(map_guide.locator("a")).to_have_count(2)
                    expect(map_guide).to_contain_text("330(k)(3)(G)")
                    page.locator(".detail-back").click()
                    public_page.goto(base+f"/web/helpmap/resource.html?id={job_id}")
                    expect(public_page.locator("#resourcePage")).to_be_visible()
                    expect(public_page.locator("#resourcePageStatus")).to_be_hidden()
                    expect(public_page.locator("#publicServiceStatus")).to_be_visible()
                    expect(public_page.locator("#resourceAddress .hm-address-label")).to_have_text("Address")
                    expect(public_page.locator("#resourceAddress .hm-address-text")).to_have_text("1 Fixture Rd, Palatine, IL 60074")
                    expect(public_page.locator(".hm-status-summary #publicServiceStatus")).to_have_count(1)
                    expect(public_page.locator(".hm-status-summary .hm-public-published")).to_have_text("Published")
                    expect(public_page.locator(".hm-contact-block #resourceAddress")).to_have_count(1)
                    expect(public_page.locator(".hm-contact-block #resourceOpeningHours")).to_have_count(1)
                    expect(public_page.locator("#resourceAddress .hm-map-actions a")).to_have_count(2)
                    expect(public_page.locator("#resourceLinks > div")).to_have_count(1)
                    expect(public_page.locator("#resourceLinks dt")).to_have_text("Website / Source")
                    expect(public_page.locator("#resourceLinks a")).to_have_attribute("href","https://www.jobcorps.gov/api/location-search?query_type=get_all")
                    expect(public_page.locator("#resourceDirections")).to_have_count(0)
                    expect(public_page.locator("#resourcePage a[href*='google.com/maps']")).to_have_count(2)
                    expect(public_page.locator("#publicServiceStatus")).to_have_text("Free if eligible")
                    expect(public_page.locator("#resourceServiceCost p")).to_contain_text("career training")
                    expect(public_page.locator("#resourceServiceCostEvidence")).to_have_attribute("href","https://www.jobcorps.gov/faqs")
                    expect(public_page.locator("[data-public-qualification] a")).to_have_attribute("href","https://enrollmenthelp.jobcorps.gov/hc/en-us/articles/38111853723917-Am-I-eligible-for-Job-Corps")
                    expect(public_page.locator("[data-public-qualification] a")).to_contain_text("See if you qualify")
                    qualify_public=public_page.locator("[data-public-qualification] a")
                    assert qualify_public.evaluate("e=>{const r=e.getBoundingClientRect(),parent=e.closest('.hm-status-summary');return r.height>=44 && e.scrollWidth<=e.clientWidth+1 && r.width>=parent.clientWidth-32}")
                    expect(qualify_public).to_have_attribute("rel","noopener noreferrer")
                    if args.screenshots:
                        public_page.screenshot(path=args.screenshots/f"{args.engine}-{profile}-qualification-card-fixture.png",animations="disabled",scale="css",full_page=True)
                    address_button=public_page.locator("#resourceAddress button.hm-address-text")
                    address_button.click()
                    public_sheet=public_page.locator("#resourceAddress dialog")
                    expect(public_sheet).to_be_visible()
                    public_sheet.get_by_role("button",name="Cancel").click()
                    expect(public_sheet).to_be_hidden()
                    expect(address_button).to_be_focused()
                    # Raw working_hours alone cannot confirm a schedule.
                    expect(public_page.locator("#resourceAddress + #resourceOpeningHours")).to_be_hidden()
                    expect(public_page.locator("#resourceOpeningHours")).to_be_empty()
                    public_page.evaluate("HelpMapI18n.setLanguage('es')")
                    expect(public_page.locator("#publicServiceStatus")).to_have_text("Gratis si cumples los requisitos")
                    expect(public_page.locator("#resourceAddress .hm-address-label")).to_have_text("Dirección")
                    expect(public_page.locator("#resourceServiceCost p")).to_contain_text("formación laboral")
                    # Raw working_hours alone cannot confirm a schedule.
                    expect(public_page.locator("#resourceAddress + #resourceOpeningHours")).to_be_hidden()
                    expect(public_page.locator("#resourceOpeningHours")).to_be_empty()
                    public_page.evaluate("HelpMapI18n.setLanguage('en')")
                    public_page.goto(base+f"/web/helpmap/resource.html?id={unknown_id}")
                    expect(public_page.locator("#resourcePage")).to_be_visible()
                    expect(public_page.locator("#resourcePageStatus")).to_be_hidden()
                    expect(public_page.locator("#publicServiceStatus summary")).to_contain_text("Cost unknown")
                    expect(public_page.locator("#publicServiceStatus")).to_be_visible()
                    expect(public_page.locator("#resourceServiceCost")).to_be_hidden()
                    expect(public_page.locator("#publicServiceStatus .service-price-question")).to_be_visible()
                    expect(public_page.locator("#resourceOpeningHours")).to_be_hidden()
                    expect(public_page.locator("#resourceOpeningHours .hm-hours-text")).to_have_count(0)
                    # Existing local synthetic published card: actual API returns a
                    # literal unavailable-hours placeholder, not a reported schedule.
                    with db.get_conn() as conn:
                        conn.execute("UPDATE grants SET working_hours=? WHERE id=?",("Hours not confirmed",unknown_id))
                    with public_page.expect_response(lambda response:response.url.endswith(f"/api/v2/resources/public-detail/{unknown_id}")) as observed_hours:
                        public_page.reload()
                    assert observed_hours.value.status==200 and observed_hours.value.json().get("working_hours")=="Hours not confirmed"
                    expect(public_page.locator("#resourcePage")).to_be_visible()
                    expect(public_page.locator("#resourceOpeningHours")).to_be_hidden()
                    expect(public_page.locator("#resourceOpeningHours .hm-hours-text")).to_have_count(0)
                    public_page.locator("#publicServiceStatus summary").click()
                    expect(public_page.locator("#publicServiceStatus details")).to_have_js_property("open",True)
                    expect(public_page.locator("#publicServiceStatus details p")).to_contain_text("Ask the provider")
                    public_page.goto(base+f"/web/helpmap/resource.html?id={hrsa_id}")
                    expect(public_page.locator("#resourceAddress .hm-address-text")).to_have_text("3 Fixture Rd, Palatine, IL 60074")
                    expect(public_page.locator(".hm-status-summary #publicMedicalCallGuide")).to_have_count(1)
                    expect(public_page.locator(".hm-contact-block #resourceContactFields")).to_contain_text("847-555-0100")
                    expect(public_page.locator("#publicServiceStatus summary")).to_contain_text("Income-based fees")
                    expect(public_page.locator("#publicMedicalCostNote")).to_be_visible()
                    expect(public_page.locator("#publicMedicalCostNote")).to_contain_text("A small charge may still apply")
                    expect(public_page.locator("#resourceServiceCost")).to_be_hidden()
                    expect(public_page.locator("[data-program-eligibility]")).to_have_count(1)
                    expect(public_page.locator("[data-program-eligibility]")).to_contain_text("not citizenship")
                    public_page.locator("#publicServiceStatus summary").focus()
                    public_page.keyboard.press("Enter")
                    expect(public_page.locator("#publicServiceStatus details")).to_have_js_property("open",True)
                    expect(public_page.locator("#publicServiceStatus details a")).to_have_attribute("href","https://bphc.hrsa.gov/compliance/compliance-manual/chapter9")
                    public_page.locator("#publicServiceStatus .hm-popover-close").click()
                    expect(public_page.locator("#publicServiceStatus details")).to_have_js_property("open",False)
                    expect(public_page.locator("#publicMedicalCallGuide")).to_be_visible()
                    guide=public_page.locator("#publicMedicalCallGuide details")
                    expect(guide).to_have_js_property("open",False)
                    guide.locator("summary").click()
                    expect(guide).to_have_js_property("open",True)
                    expect(guide.locator(".medical-call-script")).to_have_attribute("lang","en")
                    expect(guide.locator(".medical-call-script")).to_contain_text("Sliding Fee Discount Program")
                    expect(guide.locator("a")).to_have_count(2)
                    expect(guide).to_contain_text("330(k)(3)(G)")
                    public_page.evaluate("HelpMapI18n.setLanguage('es')")
                    expect(guide.locator(".medical-call-script")).to_contain_text("Sliding Fee Discount Program")
                    expect(guide.locator("summary")).to_have_text("Cómo recibir atención de bajo costo")
                    expect(public_page.locator("[data-program-eligibility]")).to_have_count(1)
                    expect(public_page.locator("[data-program-eligibility]")).to_contain_text("no ciudadanía")
                finally:
                    public_page.close()
                    with db.get_conn() as conn:
                        conn.execute("DELETE FROM grants WHERE id IN (?,?,?)",(job_id,unknown_id,hrsa_id))
                # Exercise the actual empty/error view in both hosted engines.
                # This is an isolated rendering fixture, not a live directory lookup.
                expected_referrals = {
                    "snap": "https://www.usa.gov/food-stamps",
                    "education": "https://www.usa.gov/learn-english",
                    "rental-assistance": "https://www.usa.gov/emergency-pay-rent",
                    "financial": "https://www.usa.gov/benefit-finder",
                    "disability": "https://acl.gov/HousingandServices/FindHelp",
                }
                referral_fixture = """([category,state])=>{
                    const prevCategories=selectedCategories,prevState=searchState;
                    try{
                        selectedCategories=[category];searchState=state;
                        updateResourceList([]);
                        const item=document.querySelector('#resourceList .empty-results');
                        return {note:item.querySelector('p')?.textContent||'',
                            links:[...item.querySelectorAll('a')].map(a=>[a.href,a.target,a.rel]),
                            expectedNote:t('medicalReferralNote')};
                    }finally{selectedCategories=prevCategories;searchState=prevState;}
                }"""
                for category, url in expected_referrals.items():
                    for state in ("empty","error"):
                        result=page.evaluate(referral_fixture,[category,state])
                        assert result["links"]==[[url,"_blank","noopener noreferrer"],
                            ["https://211.org/","_blank","noopener noreferrer"]],result
                        assert result["note"] and result["note"]==result["expectedNote"],result
                for state in ("idle","loading"):
                    result=page.evaluate(referral_fixture,["education",state])
                    assert not result["links"] and not result["note"],result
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
