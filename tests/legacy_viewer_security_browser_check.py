"""Real local Chromium regression for legacy viewer DOM injection; synthetic rows only."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from mobile_layout_check import start_local_app


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--executable");a=p.parse_args()
    with TemporaryDirectory() as work,sync_playwright() as pw:
        server,thread,base=start_local_app(Path(work)/"viewer-security-fixture.db")
        try:
            browser=pw.chromium.launch(**({"executable_path":a.executable} if a.executable else {}))
            page=browser.new_page(service_workers="block"); page.add_init_script("localStorage.setItem('API_BASE',location.origin)")
            bad='<img src=x onerror="window.__syntheticXss=true">'
            payload=[{"title":bad,"description":bad,"location":bad,"deadline":bad,"link":"javascript:void(0)"},
                     {"title":"Public synthetic link","link":"https://example.test/resource"}]
            def intercept(route):
                u=urlsplit(route.request.url)
                if u.netloc!=urlsplit(base).netloc:route.abort()
                elif u.path=="/grants":route.fulfill(json=payload)
                elif u.path in ("/courses","/scholarships","/nonprofits"):route.fulfill(json=[])
                else:route.continue_()
            page.route("**/*",intercept)
            page.goto(base+"/web/viewer.html")
            expect(page.locator("#grants table")).to_be_visible()
            expect(page.locator("#grants")).to_contain_text(bad)
            assert page.locator("#grants img").count()==0
            assert page.locator("#grants a").count()==1
            assert page.locator("#grants a").get_attribute("href")=="https://example.test/resource"
            assert page.locator("#grants a").get_attribute("rel")=="noopener noreferrer"
            assert page.evaluate("typeof window.__syntheticXss === 'undefined'")
            page.locator("#toggleView").click()
            expect(page.locator(".grant-card")).to_have_count(2)
            expect(page.locator(".grant-card").first).to_contain_text(bad)
            assert page.locator("#grants img").count()==0
            assert page.locator("#grants a").count()==1
            assert page.evaluate("typeof window.__syntheticXss === 'undefined'")
            print("PASS Chromium legacy table/card: malicious fixture rendered literally, no injected element/execution, unsafe scheme omitted, valid URL retained")
            browser.close()
        finally:server.should_exit=True;thread.join(5)
if __name__=="__main__":main()
