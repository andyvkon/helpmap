"""Browser proves same-origin shell assets load and inline script is blocked."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright,expect
from mobile_layout_check import start_local_app

PAGES=("resource","roadmap","impact","reviews","services","statistics","favorites")
def main():
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        server,thread,base=start_local_app(Path(temp)/"isolated.sqlite")
        try:
            browser=pw.chromium.launch()
            try:
                for name in PAGES:
                    page=browser.new_page(viewport={"width":390,"height":844},locale="en-US",service_workers="block")
                    errors=[];outside=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    def route_request(route):
                        if urlparse(route.request.url).netloc==urlparse(base).netloc:route.continue_()
                        else:outside.append(route.request.url);route.abort()
                    page.route("**/*",route_request)
                    # Observe violations from document startup, then inject only
                    # a harmless marker script on this isolated local fixture.
                    page.add_init_script("""(() => {window.__qaViolations=[];document.addEventListener('securitypolicyviolation',e=>window.__qaViolations.push(e.violatedDirective));})()""")
                    query="?id=999999" if name=="resource" else ""
                    resp=page.goto(base+"/web/helpmap/"+name+".html"+query)
                    assert resp.status==200 and "frame-ancestors 'none'" in resp.headers["content-security-policy"]
                    assert resp.headers["referrer-policy"]=="no-referrer"
                    expect(page.locator("body")).to_be_visible()
                    page.wait_for_load_state("networkidle")
                    assert not errors,(name,errors)
                    assert not outside,(name,outside)
                    assert page.evaluate("window.__qaViolations")==[],(name,page.evaluate("window.__qaViolations"))
                    page.evaluate("""()=>{const script=document.createElement('script');script.textContent='window.__qaInlineExecuted=true';document.body.append(script);}""")
                    page.wait_for_function("window.__qaViolations.some(v=>v.startsWith('script-src'))")
                    assert not page.evaluate("window.__qaInlineExecuted===true"),name
                    page.close()
                print("PASS seven actual public shells: headers, successful same-origin assets, no unexpected CSP violations, blocked inline marker")
            finally:browser.close()
        finally:server.should_exit=True;thread.join(10)
if __name__=="__main__":main()
