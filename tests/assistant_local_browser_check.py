"""Offline browser fixture for actual map lazy loader + assistant; no API or live site."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parents[1]
index=(root/"web/helpmap/index.html").read_text()
loader=index.split("    // Local assistant: flag off by default. Staging-only preview, lazy assets.",1)[1].split('    $("coverageAdminLink").hidden',1)[0]
fixture='<html lang="en"><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><button id="helpmapAssistantOpen" hidden>Help assistant</button><script>const $=id=>document.getElementById(id);const CATEGORY_KEYS={jobs:"jobs",food:"food"};let favoritesMapMode=false;function exitFavoritesMap(){};function setCategories(c){window.chosen=c;}'+loader+'</script></body></html>'
p=argparse.ArgumentParser();p.add_argument("--engine",choices=("chromium","webkit"),default="chromium");p.add_argument("--executable-path");p.add_argument("--screenshots",type=Path);args=p.parse_args()
with sync_playwright() as pw:
    opts={"executable_path":args.executable_path} if args.executable_path else {}
    browser=getattr(pw,args.engine).launch(**opts)
    context=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,service_workers="block")
    page=context.new_page();assets=[];unexpected=[];failures=[]
    page.on("pageerror",lambda e: failures.append(str(e)))
    def route(r):
        url=r.request.url
        if "/fixture" in url:r.fulfill(status=200,content_type="text/html",body=fixture)
        elif "/assistant.js?" in url:assets.append("js");r.fulfill(status=200,content_type="application/javascript",body=(root/"web/helpmap/assistant.js").read_text())
        elif "/assistant.css?" in url:assets.append("css");r.fulfill(status=200,content_type="text/css",body=(root/"web/helpmap/assistant.css").read_text())
        else:unexpected.append(url);r.abort()
    context.route("**/*",route)
    base="https://staging.myhelpmap.com/web/helpmap/fixture"
    page.goto("https://myhelpmap.com/web/helpmap/fixture?assistant-preview=1");expect(page.locator("#helpmapAssistantOpen")).to_be_hidden();assert not assets
    page.goto(base);expect(page.locator("#helpmapAssistantOpen")).to_be_hidden();assert not assets
    page.goto(base+"?assistant-preview=1");expect(page.locator("#helpmapAssistantOpen")).to_be_visible();assert not assets
    page.locator("#helpmapAssistantOpen").click();expect(page.get_by_role("dialog")).to_be_visible();assert sorted(assets)==["css","js"]
    expect(page.get_by_role("button",name="Close")).to_be_focused()
    assert page.evaluate("document.querySelector('dialog').getBoundingClientRect().width<=innerWidth")
    page.locator("#hmAssistantInput").fill("suicide and job");page.get_by_role("button",name="Find help").click();expect(page.get_by_role("alert")).to_contain_text("911")
    page.locator("#hmAssistantInput").fill("what does Pending Review mean? My name is Private Test");page.get_by_role("button",name="Find help").click();expect(page.locator(".hm-assistant-faq")).to_contain_text("needs review");expect(page.locator("#hmAssistantInput")).to_have_value("")
    assert "Private Test" not in page.locator("body").inner_text()
    page.locator("#hmAssistantInput").fill("I lost my job");page.get_by_role("button",name="Find help").click();expect(page.locator(".hm-assistant-results").get_by_role("button",name="Jobs")).to_be_visible()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(args.screenshots/"assistant-mobile.png"))
    page.locator(".hm-assistant-results").get_by_role("button",name="Jobs").click();expect(page.get_by_role("dialog")).to_have_count(0);assert page.evaluate("window.chosen")==["jobs"]
    expect(page.locator("#helpmapAssistantOpen")).to_be_focused()
    page.evaluate("document.documentElement.lang='es';document.dispatchEvent(new Event('helpmap:languagechange'));")
    page.locator("#helpmapAssistantOpen").click();expect(page.get_by_role("dialog")).to_contain_text("Asistente de ayuda")
    page.get_by_role("button",name="¿Necesito una cuenta?").click();expect(page.locator(".hm-assistant-faq")).to_contain_text("sin cuenta")
    page.get_by_role("button",name="Cerrar").click();expect(page.get_by_role("dialog")).to_have_count(0)
    assert sorted(assets)==["css","js"] and not unexpected,unexpected
    assert not failures,failures
    browser.close()
print("Assistant production-off/preview-off, mobile lazy load, local-only privacy, FAQ, crisis, focus, category and language fixture passed")
