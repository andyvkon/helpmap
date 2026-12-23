"""Browser proves same-origin shell assets load and inline script is blocked."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright,expect
from mobile_layout_check import start_local_app
from app import db

PAGES=("resource","roadmap","impact","reviews","services","statistics","favorites")
def main():
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        server,thread,base=start_local_app(Path(temp)/"isolated.sqlite")
        try:
            with db.get_conn() as c:
                rid=c.execute("INSERT INTO grants(title,category,status,address,city,state,zip,lat,lng) VALUES('Synthetic CSP office','jobs','published','Synthetic public office','Palatine','IL','60074',42.11,-88.01)").lastrowid
            browser=pw.chromium.launch()
            try:
                for name in PAGES:
                    page=browser.new_page(viewport={"width":390,"height":844},locale="en-US",service_workers="block")
                    errors=[];outside=[];asset_status={}
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.on("response",lambda r:asset_status.update({r.url:r.status}) if r.request.resource_type in ("script","stylesheet") else None)
                    def route_request(route):
                        if urlparse(route.request.url).netloc==urlparse(base).netloc:route.continue_()
                        else:outside.append(route.request.url);route.abort()
                    page.route("**/*",route_request)
                    # Observe violations from document startup, then inject only
                    # a harmless marker script on this isolated local fixture.
                    page.add_init_script("""(() => {window.__qaViolations=[];document.addEventListener('securitypolicyviolation',e=>window.__qaViolations.push(e.violatedDirective));})()""")
                    query=f"?id={rid}" if name=="resource" else ""
                    print("Checking isolated public shell:",name,flush=True)
                    resp=page.goto(base+"/web/helpmap/"+name+".html"+query,wait_until="load")
                    assert resp.status==200 and "frame-ancestors 'none'" in resp.headers["content-security-policy"]
                    assert resp.headers["referrer-policy"]=="no-referrer"
                    expect(page.locator("body")).to_be_visible()
                    # Wait for each actual UI's readiness contract instead of a
                    # generic network-idle signal (potentially long-lived fetch).
                    if name=="resource":expect(page.locator("#resourcePage")).to_be_visible()
                    elif name=="roadmap":expect(page.locator("#roadmapCount")).to_contain_text("Showing")
                    elif name=="impact":expect(page.locator("#outcome-summary")).to_contain_text("No approved anonymous outcome reports")
                    elif name=="reviews":expect(page.locator("#results")).to_contain_text("No reviews have been published yet")
                    elif name=="services":expect(page.locator("#directory-status")).to_contain_text("public directory links")
                    elif name=="statistics":expect(page.locator("#status")).to_contain_text("Public view: published records only")
                    elif name=="favorites":expect(page.locator("#favoritesEmpty")).to_contain_text("No favorites saved yet")
                    assets=page.evaluate("""()=>Array.from(document.querySelectorAll('script[src],link[rel="stylesheet"]'),e=>e.src||e.href)""")
                    assert assets and all(asset_status.get(u)==200 for u in assets),(name,[(u.rsplit("/",1)[-1],asset_status.get(u)) for u in assets])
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
