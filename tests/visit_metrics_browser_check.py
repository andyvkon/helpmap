"""Synthetic offline Chromium/WebKit fixture, all network intercepted. No live requests."""
from pathlib import Path
import json,argparse
from playwright.sync_api import sync_playwright,expect
BASE="https://staging.myhelpmap.com"
SRC=Path(__file__).resolve().parents[1]/"web/helpmap/visit-metrics.js"
I18N=SRC.with_name("i18n.js")
HTML="""<!doctype html><html lang="en" data-hm-page="map"><head><meta charset="utf-8"></head><body><main><form id="resourceSearch"><input id="text" value="SECRET ZIP 12345"><button type="submit">Go</button></form><button data-service-cost="free">Free</button><script src="/web/helpmap/i18n.js"></script><script src="/web/helpmap/visit-metrics.js" defer></script><script>document.getElementById("resourceSearch").addEventListener("submit",e=>e.preventDefault());</script></main></body></html>"""
ABOUT=(SRC.with_name("about.html")).read_text()
parser=argparse.ArgumentParser()
parser.add_argument("--engine",choices=("chromium","webkit"),default="chromium")
args=parser.parse_args()
with sync_playwright() as pw:
    browser=getattr(pw,args.engine).launch()
    ctx=browser.new_context(service_workers="block")
    ctx.add_init_script("""Object.defineProperty(navigator,'webdriver',{get:()=>false});const original=window.setInterval;window.setInterval=(f,n)=>original(f,n===15000?100:n);""")
    page=ctx.new_page();settings=ctx.new_page();post=[];errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    settings.on("pageerror",lambda e:errors.append(str(e)))
    def intercept(route):
        req=route.request
        if req.url==BASE+"/web/helpmap/index.html":
            route.fulfill(body=HTML,content_type="text/html; charset=utf-8")
        elif req.url==BASE+"/web/helpmap/about.html":
            route.fulfill(body=ABOUT,content_type="text/html; charset=utf-8")
        elif req.url.startswith(BASE+"/web/helpmap/privacy-preferences.js"):
            route.fulfill(path=SRC.with_name("privacy-preferences.js"),content_type="application/javascript; charset=utf-8")
        elif req.url.startswith(BASE+"/web/helpmap/i18n.js"):
            route.fulfill(path=I18N,content_type="application/javascript; charset=utf-8")
        elif req.url==BASE+"/web/helpmap/visit-metrics.js":
            route.fulfill(path=SRC,content_type="application/javascript; charset=utf-8")
        elif req.url==BASE+"/api/v2/analytics/config":
            route.fulfill(json={"enabled":True})
        elif req.url==BASE+"/api/v2/visit-metrics/config":
            route.fulfill(json={"enabled":True})
        elif req.url.startswith(BASE+"/api/v2/visit-metrics/") and req.method=="POST":
            post.append((req.url,req.post_data_json));route.fulfill(status=204)
        else:route.abort()
    ctx.route("**/*",intercept)
    page.goto(BASE+"/web/helpmap/index.html")
    assert page.evaluate("document.characterSet")== "UTF-8"
    expect(page.locator("#visit-consent-yes")).to_have_count(0)
    settings.goto(BASE+"/web/helpmap/about.html")
    settings.locator("#analytics-privacy summary").click()
    opt=settings.get_by_role("button",name="Allow optional session counting")
    expect(opt).to_be_enabled()
    assert not post
    for lang,button in (("es","Permitir recuento opcional de sesiones"),("uk","Дозволити необов’язковий підрахунок сеансів"),("ru","Разрешить необязательный подсчёт сеансов")):
        settings.evaluate("lang=>HelpMapI18n.setLanguage(lang)",lang)
        expect(settings.get_by_role("button",name=button)).to_be_enabled()
        assert not post
    settings.evaluate("HelpMapI18n.setLanguage('en')")
    expect(opt).to_be_enabled()
    opt.click()
    page.bring_to_front()
    page.wait_for_function("sessionStorage.getItem('helpmap-visit-metrics-v1-tab') !== null")
    page.get_by_role("button",name="Free",exact=True).click()
    page.get_by_role("button",name="Go",exact=True).click()
    page.wait_for_timeout(500)
    pulses=[d for u,d in post if u.endswith("/pulse")]; batches=[d for u,d in post if u.endswith("/batch")]
    assert len(pulses)==1 and set(pulses[0])=={"token","active"},pulses
    assert len(pulses[0]["token"])==32
    rows=[x for d in batches for x in d["counts"]]
    assert any(r["event"]=="cost_filter" and r["bucket"]=="free" for r in rows),rows
    assert any(r["event"]=="form_interaction" and r["bucket"]=="search" for r in rows),rows
    assert any(r["event"]=="page_view" and r["bucket"]=="map" for r in rows),rows
    assert "SECRET" not in json.dumps(post) and "12345" not in json.dumps(post)
    assert all("token" not in d for d in batches)
    settings.bring_to_front()
    settings.get_by_role("button",name="Stop optional session counting").click()
    page.bring_to_front()
    page.wait_for_function("sessionStorage.getItem('helpmap-visit-metrics-v1-tab') === null")
    before=len(post);page.get_by_role("button",name="Free",exact=True).click();page.wait_for_timeout(400)
    assert len(post)==before and not errors,(post,errors)
    settings.bring_to_front()
    opt.click()
    page.bring_to_front()
    page.wait_for_function("sessionStorage.getItem('helpmap-visit-metrics-v1-tab') !== null")
    settings.evaluate("localStorage.clear()")
    page.wait_for_function("sessionStorage.getItem('helpmap-visit-metrics-v1-tab') === null")
    before=len(post);page.get_by_role("button",name="Free",exact=True).click();page.wait_for_timeout(400)
    assert len(post)==before and not errors,(post,errors)
    browser.close()
print("PASS offline browser: no pre-consent collection, separate session and action payloads, no form values, opt-out purges tab token and stops transmissions.")
