"""Offline browser fixture for actual map lazy loader + assistant; no API or live site."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parents[1]
index=(root/"web/helpmap/index.html").read_text()
# Extract only the actual assistant loader from the map, never other startup scripts.
# Both boundaries are mandatory: a moved/removed marker must fail the fixture.
start_marker="    // Local assistant: flag off by default. Staging-only preview, lazy assets."
end_marker='    document.addEventListener("helpmap:languagechange", () => { renderLifeScenario(); renderFilterCount(); drawCategoryBadges(); drawCoverage(); drawCategoryStates(); });'
assert index.count(start_marker)==index.count(end_marker)==1,"Assistant loader boundaries changed"
start=index.index(start_marker)+len(start_marker)
end=index.index(end_marker)
assert start<end,"Assistant loader boundary order changed"
loader=index[start:end]
assert loader.strip().endswith("});") and "</script>" not in loader,"Assistant loader contains unrelated script markup"
fixture='<!doctype html><html lang="en"><head><meta charset="utf-8"><link rel="icon" href="data:,"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><button id="helpmapAssistantOpen" hidden>Help assistant</button><script>const $=id=>document.getElementById(id);const CATEGORY_KEYS={jobs:"jobs",food:"food",benefits:"benefits"};let favoritesMapMode=false;function exitFavoritesMap(){};function setCategories(c){window.chosen=c;}'+loader+'</script></body></html>'
p=argparse.ArgumentParser();p.add_argument("--engine",choices=("chromium","webkit"),default="chromium");p.add_argument("--executable-path");p.add_argument("--screenshots",type=Path);args=p.parse_args()
with sync_playwright() as pw:
    opts={"executable_path":args.executable_path} if args.executable_path else {}
    browser=getattr(pw,args.engine).launch(**opts)
    context=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,service_workers="block")
    page=context.new_page();assets=[];unexpected=[];failures=[]
    page.on("pageerror",lambda e: failures.append(str(e)))
    def route(r):
        url=r.request.url
        if "/fixture" in url:r.fulfill(status=200,content_type="text/html; charset=utf-8",body=fixture)
        elif "/assistant.js?" in url:assets.append("js");r.fulfill(status=200,content_type="application/javascript; charset=utf-8",body=(root/"web/helpmap/assistant.js").read_text())
        elif "/assistant.css?" in url:assets.append("css");r.fulfill(status=200,content_type="text/css; charset=utf-8",body=(root/"web/helpmap/assistant.css").read_text())
        else:unexpected.append(url);r.abort()
    context.route("**/*",route)
    base="https://staging.myhelpmap.com/web/helpmap/fixture"
    page.goto("https://myhelpmap.com/web/helpmap/fixture?assistant-preview=1");expect(page.locator("#helpmapAssistantOpen")).to_be_hidden();assert not assets
    page.goto(base);expect(page.locator("#helpmapAssistantOpen")).to_be_hidden();assert not assets
    page.goto(base+"?assistant-preview=1");expect(page.locator("#helpmapAssistantOpen")).to_be_visible();assert not assets
    original_history=(page.url,page.evaluate("history.length"))
    dialog=page.get_by_role("dialog")
    page.locator("#helpmapAssistantOpen").click();expect(dialog).to_be_visible();assert sorted(assets)==["css","js"]
    expect(dialog.get_by_role("button",name="Close",exact=True)).to_be_focused()
    submit=dialog.get_by_role("button",name="Find help",exact=True)
    expect(submit).to_have_count(1)
    assert submit.evaluate("e=>e.classList.contains('hm-assistant-primary')")
    assert page.evaluate("document.querySelector('dialog').getBoundingClientRect().width<=innerWidth")
    page.locator("#hmAssistantInput").fill("suicide and job");submit.click();expect(dialog.get_by_role("alert")).to_contain_text("911")
    page.locator("#hmAssistantInput").fill("what does Pending Review mean? My name is Private Test");submit.click();expect(page.locator(".hm-assistant-faq")).to_contain_text("needs review");expect(page.locator("#hmAssistantInput")).to_have_value("")
    assert "Private Test" not in page.locator("body").inner_text()
    page.locator("#hmAssistantInput").fill("I lost my job");submit.click();expect(dialog.locator(".hm-assistant-results").get_by_role("button",name="Jobs",exact=True)).to_be_visible()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(args.screenshots/"assistant-mobile.png"))
    dialog.locator(".hm-assistant-results").get_by_role("button",name="Jobs",exact=True).click();expect(page.get_by_role("dialog")).to_have_count(0);assert page.evaluate("window.chosen")==["jobs"]
    expect(page.locator("#helpmapAssistantOpen")).to_be_focused()
    page.locator("#helpmapAssistantOpen").click();expect(dialog).to_be_visible()
    page.locator("#hmAssistantInput").fill("I need Social Security assistance");submit.click()
    action=dialog.locator(".hm-assistant-results").get_by_role("button",name="Public benefits / Social Security",exact=True)
    expect(action).to_be_visible();expect(page.locator("#hmAssistantInput")).to_have_value("")
    action.click();expect(dialog).to_have_count(0);assert page.evaluate("window.chosen")==["benefits"]
    expect(page.locator("#helpmapAssistantOpen")).to_be_focused()
    page.evaluate("document.documentElement.lang='es';document.dispatchEvent(new Event('helpmap:languagechange'));")
    page.locator("#helpmapAssistantOpen").click();expect(page.get_by_role("dialog")).to_contain_text("Asistente de ayuda")
    dialog.locator(".hm-assistant-chips").get_by_role("button",name="¿Necesito una cuenta?",exact=True).click();expect(page.locator(".hm-assistant-faq")).to_contain_text("sin cuenta")
    dialog.get_by_role("button",name="Cerrar",exact=True).click();expect(page.get_by_role("dialog")).to_have_count(0)
    assert (page.url,page.evaluate("history.length"))==original_history
    expect(page.locator("#helpmapAssistantOpen")).to_be_focused()
    assert sorted(assets)==["css","js"] and not unexpected,unexpected
    assert not failures,failures
    browser.close()
print("Assistant production-off/preview-off, mobile lazy load, local-only privacy, FAQ, crisis, focus, category and language fixture passed")
