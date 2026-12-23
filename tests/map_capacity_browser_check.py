"""Hosted browser: overload is retryable, never falls back to the whole dataset."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright,expect
from mobile_layout_check import start_local_app, CATEGORIES
from app import db

def main():
    p=argparse.ArgumentParser();p.add_argument("--leaflet-cache",type=Path,required=True);args=p.parse_args()
    with TemporaryDirectory() as t,sync_playwright() as pw:
        server,thread,base=start_local_app(Path(t)/"synthetic.db")
        try:
            with db.get_conn() as c:
                c.execute("INSERT INTO grants(title,category,status,address,city,state,zip,lat,lng) VALUES('Synthetic public office','jobs','published','Synthetic address','Palatine','IL','60074',42.115,-88.016)")
            browser=pw.chromium.launch()
            try:
                page=browser.new_page(viewport={"width":1280,"height":900},locale="en-US",reduced_motion="reduce",service_workers="block")
                traffic=[];busy=True;errors=[];page.on("request",lambda r:traffic.append(r.url));page.on("pageerror",lambda e:errors.append(str(e)))
                def route_request(route):
                    u=urlparse(route.request.url)
                    if u.netloc==urlparse(base).netloc:
                        if u.path=="/api/v2/resources/nearby" and busy:route.fulfill(status=429,json={"detail":"Map is busy; please retry shortly."},headers={"Retry-After":"2"})
                        else:route.continue_()
                    elif u.netloc=="unpkg.com":
                        f=args.leaflet_cache/u.path.rsplit("/",1)[-1]
                        if f.is_file():route.fulfill(path=f,content_type="text/css" if f.suffix==".css" else "application/javascript",headers={"Access-Control-Allow-Origin":"*"})
                        else:route.abort()
                    elif u.netloc=="api.zippopotam.us":route.fulfill(json={"places":[{"latitude":"42.115","longitude":"-88.016"}]},headers={"Access-Control-Allow-Origin":"*"})
                    else:route.abort()
                page.route("**/*",route_request)
                page.goto(base);page.locator("#zipSearchToggle").click();page.locator("#search").fill("60074");page.locator("#findResources").click()
                expect(page.locator("#searchHint")).to_contain_text("The map is busy")
                assert page.evaluate("searchState==='error'")
                assert not any("/api/v2/grants/" in u for u in traffic)
                busy=False
                with page.expect_response(lambda r:urlparse(r.url).path=="/api/v2/resources/nearby" and r.status==200) as success:
                    page.locator("#findResources").click()
                payload=success.value.json()
                # start_local_app seeds seven category fixtures; the extra synthetic
                # public office is the eighth. Verify API and UI independently.
                assert payload["total"]==payload["area_counts"]["matched"]==len(CATEGORIES)+1
                assert len(payload["resources"])==len(CATEGORIES)+1
                expect(page.locator("#resourceList")).to_contain_text("Synthetic public office")
                expect(page.locator("#resourceList")).not_to_contain_text("Unpublished fixture")
                assert page.evaluate("searchState==='ready'")
                expect(page.locator("#count")).to_have_text(str(payload["total"]))
                assert not any("/api/v2/grants/" in u for u in traffic)
                assert not errors,errors
                print("PASS hosted Chromium: bounded-read 429 friendly retry, no legacy full-dataset fallback, successful subsequent search.")
            finally:browser.close()
        finally:server.should_exit=True;thread.join(5)
if __name__=="__main__":main()
