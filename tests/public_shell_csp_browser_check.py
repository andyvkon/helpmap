"""Browser proves same-origin shell assets load and inline script is blocked."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
import re
from playwright.sync_api import sync_playwright,expect
from mobile_layout_check import start_local_app
from app import db

PAGES=("resource","roadmap","impact","reviews","services","statistics","favorites","about")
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
                    assert resp.headers["permissions-policy"]=="geolocation=(), camera=(), microphone=()"
                    assert resp.headers["cache-control"]=="no-store"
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
                    elif name=="about":
                        expect(page.locator("h1")).to_have_text("About HelpMap")
                        expect(page.locator("#aboutTotal")).to_have_text(re.compile(r"^[0-9,]+$"))
                        expect(page.locator("#map")).to_have_count(0)
                    # Back links are consistently recognizable and keyboard-accessible.
                    expected_items=3 if name in ("reviews","about") else 4 if name in ("roadmap","impact") else 1
                    current_count=1 if name in ("roadmap","impact") else 0
                    expected_links=expected_items-current_count
                    # Consent buttons share the navigation card styling but perform
                    # local preference actions rather than navigating. Keep the
                    # exact navigation count and assert the extra controls separately.
                    consent_count=4 if name=="about" else 0
                    expect(page.locator(".hm-nav-link")).to_have_count(expected_items+consent_count)
                    all_nav=page.locator(".hm-nav-link:not(button)")
                    nav_links=page.locator("a.hm-nav-link")
                    expect(all_nav).to_have_count(expected_items)
                    expect(nav_links).to_have_count(expected_links)
                    expect(page.locator("button.hm-nav-link")).to_have_count(consent_count)
                    if name=="about":
                        privacy=page.locator("details#analytics-privacy")
                        summary=privacy.locator("summary#aboutPrivacyTitle")
                        controls=privacy.locator("button.hm-nav-link")
                        expect(privacy).not_to_have_attribute("open","")
                        expect(controls).to_have_count(4)
                        for cid,key in (("analytics-consent-yes","analyticsAllow"),
                                        ("analytics-consent-no","analyticsStop"),
                                        ("visit-consent-yes","visitMetricsAllow"),
                                        ("visit-consent-no","visitMetricsStop")):
                            control=privacy.locator("button.hm-nav-link#"+cid)
                            expect(control).to_have_count(1)
                            expect(control).to_have_attribute("type","button")
                            expect(control).to_have_attribute("data-i18n",key)
                            expect(control).to_be_hidden()
                        summary.focus()
                        page.keyboard.press("Enter")
                        expect(privacy).to_have_attribute("open","")
                        assert controls.evaluate_all("""buttons=>buttons.every(b=>{
                            const r=b.getBoundingClientRect();
                            return b.tagName==='BUTTON' && b.type==='button' &&
                              !b.hasAttribute('href') && b.textContent.trim() &&
                              r.width>=44 && r.height>=44;
                        })"""),"privacy controls must be native, labelled 44px targets"
                        summary.focus()
                        page.keyboard.press("Enter")
                        expect(privacy).not_to_have_attribute("open","")
                    # The current page is a noninteractive status card, not a
                    # link that navigates to itself and discards form state.
                    current=all_nav.filter(has=page.locator("small[data-i18n='navCurrentPage']"))
                    expect(current).to_have_count(current_count)
                    if current_count:
                        expect(current).to_have_attribute("aria-current","page")
                        expect(current.locator("small")).to_have_text("Current page")
                        assert current.evaluate("""el=>{
                          const r=el.getBoundingClientRect(),icon=el.querySelector('svg.hm-nav-icon');
                          return el.tagName==='SPAN' && !el.hasAttribute('href') && el.tabIndex===-1 &&
                            icon?.getAttribute('aria-hidden')==='true' && icon?.getAttribute('focusable')==='false' &&
                            r.width>=44 && r.height>=44 && getComputedStyle(el).cursor==='default';
                        }"""),(name,"current-page card must preserve noninteractive semantics and 44px visual target")
                    back=page.locator("a.hm-nav-back").first
                    expect(back).to_be_visible()
                    # Flex children are blockified even when declared inline-flex.
                    # About has one standard icon Back link plus two textual content
                    # actions (Statistics and settings). Check those separately,
                    # retaining the exact existing icon contract on other shells.
                    icon_links=nav_links
                    if name=="about":
                        icon_links=nav_links.filter(has=page.locator("svg.hm-nav-icon"))
                        expect(icon_links).to_have_count(1)
                        for action,href in ((page.locator("a.hm-nav-link[href='/statistics']"),"/statistics"),(page.locator("#aboutSettings"),"./index.html#mapSettings")):
                            expect(action).to_have_count(1);expect(action).to_have_attribute("href",href)
                            assert action.evaluate("""a=>{const r=a.getBoundingClientRect();return a.tagName==='A'&&a.textContent.trim()&&r.width>=44&&r.height>=44&&a.tabIndex>=0;}""")
                    assert icon_links.evaluate_all("""links=>links.every(a=>{
                        const icon=a.querySelector('svg.hm-nav-icon'),text=a.querySelector('span'),r=a.getBoundingClientRect(),style=getComputedStyle(a);
                        return a.href && icon && icon.getAttribute('aria-hidden')==='true' && icon.getAttribute('focusable')==='false' &&
                          text?.textContent.trim() && r.height>=44 && r.width>=44 && ['inline-flex','flex'].includes(style.display);
                    })"""),(name,"icon, visible text, keyboard-native link, or 44px target missing",nav_links.evaluate_all("links=>links.map(a=>({text:a.textContent.trim(),display:getComputedStyle(a).display,width:a.getBoundingClientRect().width,height:a.getBoundingClientRect().height,href:a.getAttribute('href')}))"))
                    assert back.evaluate("""a=>getComputedStyle(a).color==='rgb(220, 255, 237)' && getComputedStyle(a).backgroundColor==='rgb(23, 60, 49)'"""),(name,"back link green hierarchy missing")
                    assert back.get_attribute("href") in ("./index.html","index.html","/web/helpmap/index.html","/")
                    back.focus()
                    expect(back).to_be_focused()
                    assert back.evaluate("a=>a.matches(':focus-visible') && getComputedStyle(a).outlineStyle!=='none'")
                    page.evaluate("document.activeElement.blur()")
                    if name=="roadmap":
                        language=page.locator("#helpmapLanguage")
                        language.select_option("es")
                        expect(back.locator("span")).to_have_text("Mapa de recursos")
                        expect(all_nav.locator("svg.hm-nav-icon")).to_have_count(expected_items)
                        language.select_option("en")
                        expect(back.locator("span")).to_have_text("Resource map")
                    assets=page.evaluate("""()=>Array.from(document.querySelectorAll('script[src],link[rel="stylesheet"]'),e=>e.src||e.href)""")
                    assert assets and all(asset_status.get(u)==200 for u in assets),(name,[(u.rsplit("/",1)[-1],asset_status.get(u)) for u in assets])
                    assert not errors,(name,errors)
                    assert not outside,(name,outside)
                    assert page.evaluate("window.__qaViolations")==[],(name,page.evaluate("window.__qaViolations"))
                    page.evaluate("""()=>{const script=document.createElement('script');script.textContent='window.__qaInlineExecuted=true';document.body.append(script);}""")
                    page.wait_for_function("window.__qaViolations.some(v=>v.startsWith('script-src'))")
                    assert not page.evaluate("window.__qaInlineExecuted===true"),name
                    # Actual keyboard navigation on different standalone shells.
                    if name in ("favorites","resource","roadmap","about"):
                        back.focus()
                        page.keyboard.press("Enter")
                        page.wait_for_url(lambda u:urlparse(u).path in ("/","/web/helpmap/index.html"))
                    page.close()
                print("PASS eight actual public shells: headers, successful same-origin assets, no unexpected CSP violations, blocked inline marker")
            finally:browser.close()
        finally:server.should_exit=True;thread.join(10)
if __name__=="__main__":main()
