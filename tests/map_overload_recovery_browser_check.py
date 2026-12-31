"""Isolated Chromium: explicit state summary, viewport and count retry."""
import argparse
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse,parse_qs
from playwright.sync_api import sync_playwright,expect
from mobile_layout_check import start_local_app

def main():
    p=argparse.ArgumentParser();p.add_argument("--leaflet-cache",type=Path,required=True);a=p.parse_args()
    capture=os.getenv("HELPMAP_QA_SCREENSHOTS")
    if capture:Path(capture).mkdir(parents=True,exist_ok=True)
    def screenshot(page,name):
        if capture:page.screenshot(path=str(Path(capture)/("overload-"+name+"-fixture.png")))
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        server,thread,base=start_local_app(Path(temp)/"isolated.db")
        try:
            browser=pw.chromium.launch()
            try:
                page=browser.new_page(viewport={"width":1440,"height":900},locale="en-US",service_workers="block",reduced_motion="reduce")
                errors=[];traffic=[];blocked={"state":True,"points":True,"counts":True}
                page.on("pageerror",lambda e:errors.append(str(e)))
                def route_request(route):
                    u=urlparse(route.request.url)
                    if u.netloc==urlparse(base).netloc:
                        path=u.path;key=None
                        if path=="/api/v2/resources/state-coverage" and "state" not in parse_qs(u.query):key="state"
                        elif path=="/api/v2/resources/viewport":key="points"
                        elif path=="/api/v2/resources/viewport-counts":key="counts"
                        if key:
                            traffic.append(key)
                            if blocked[key]:
                                route.fulfill(status=429,json={"detail":"Map busy"},headers={"Retry-After":"2"});return
                        route.continue_()
                    elif u.netloc=="unpkg.com":
                        f=a.leaflet_cache/u.path.rsplit("/",1)[-1]
                        if f.is_file():route.fulfill(path=f,content_type="text/css" if f.suffix==".css" else "application/javascript",headers={"Access-Control-Allow-Origin":"*"})
                        else:route.abort()
                    else:route.abort()
                page.route("**/*",route_request)
                page.goto(base);page.wait_for_function("typeof coverageSnapshot!=='undefined' && coverageSnapshot!==null")
                page.locator('[data-type="food"]').click()
                details=page.locator("#categoryStatesDetails")
                if details.get_attribute("open") is None:details.locator("summary").click()
                expect(page.locator("#categoryStatesMeta")).to_contain_text("The map is busy")
                expect(page.locator("#retryCategoryCoverage")).to_be_visible()
                expect(page.locator("#categoryStateList li")).to_have_count(0)
                screenshot(page,"category-busy")
                before=traffic.count("state");page.wait_for_timeout(350);assert traffic.count("state")==before
                blocked["state"]=False
                page.locator("#retryCategoryCoverage").focus();page.keyboard.press("Enter")
                expect(page.locator("#categoryStateList")).to_contain_text("IL")
                expect(page.locator("#retryCategoryCoverage")).to_be_hidden()
                assert traffic.count("state")==before+1
                # Explicit all-state selection and map browse; no nearby ZIP search.
                page.locator("#resetFilters").click()
                # Nationwide coverage is now a normal drawer disclosure,
                # opened by the actual results count link (not About).
                page.wait_for_function("searchMode==='overview' && Boolean(coverageSnapshot) && !selectedCategories.length && !selectedServiceCosts.length")
                expect(page.locator("#nationalOverview")).to_be_hidden()
                expect(page.locator("#categoryNationalOverview")).to_be_hidden()
                expect(page.locator("#coverageDisclosure")).to_be_hidden()
                page.locator("#resultsLink").click()
                expect(page.locator("#coverageDisclosure")).to_be_visible()
                expect(page.locator("#coverageStates")).to_have_js_property("open",True)
                expect(page.locator("#coverageStates summary")).to_be_focused()
                page.locator("#coverageStateList button").filter(has_text=re.compile("^IL$")).click()
                # Actual state click arms browse, then put fixture points in view.
                page.evaluate("map.setView([42.115,-88.016],12,{animate:false})")
                expect(page.locator("#searchHint")).to_contain_text("The map is busy")
                expect(page.locator("#retryBrowse")).to_be_visible()
                expect(page.locator("#viewportCountRetryBox")).to_be_visible()
                expect(page.locator("#count")).to_have_text("—")
                screenshot(page,"viewport-busy")
                before=traffic.count("points");page.wait_for_timeout(350);assert traffic.count("points")==before
                blocked["points"]=False
                page.locator("#retryBrowse").click()
                expect(page.locator("#resourceList")).to_contain_text("Food QA Fixture")
                expect(page.locator("#retryBrowse")).to_be_hidden()
                expect(page.locator("#viewportCountRetryBox")).to_be_visible()
                expect(page.locator("#count")).to_have_text("—")
                blocked["counts"]=False
                before=traffic.count("points")
                with page.expect_response(lambda r:urlparse(r.url).path=="/api/v2/resources/viewport-counts" and r.status==200) as recovered:
                    page.locator("#retryViewportCount").click()
                data=recovered.value.json()
                expect(page.locator("#count")).to_have_text(str(data["matched"]))
                assert data["matched"]>0
                expect(page.locator("#viewportCountRetryBox")).to_be_hidden()
                screenshot(page,"count-recovered")
                assert traffic.count("points")==before
                # The footer return is available only after browsing an unfiltered area.
                assert page.evaluate("searchMode==='browse' && !selectedCategories.length && !selectedServiceCosts.length")
                expect(page.locator("#nationalOverview")).to_be_visible()
                page.locator("#nationalOverview").click()
                page.wait_for_function("searchMode==='overview' && !localCountsActive")
                expect(page.locator("#nationalOverview")).to_be_hidden()
                assert traffic.count("points")==before
                assert not errors,errors
                print("PASS actual Chromium: explicit 429 recovery for category, viewport, exact count; count stays unknown until success; no extra point fetch on count retry")
            finally:browser.close()
        finally:server.should_exit=True;thread.join(10)
if __name__=="__main__":main()
