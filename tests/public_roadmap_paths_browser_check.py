"""Hosted Chromium on isolated synthetic DB: public timeline + eight life-situation links."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from playwright.sync_api import expect,sync_playwright
from mobile_layout_check import start_local_app
from app import db

CASES={"job-loss":["jobs","benefits"],"food":["food"],"rent":["rental-assistance"],"english":["education"],"profession":["jobs","education"],"legal":["legal"],"utility":["utility"],"business":["jobs","benefits"]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--leaflet-cache",required=True,type=Path);p.add_argument("--screenshots",type=Path);args=p.parse_args()
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        server,thread,base=start_local_app(Path(tmp)/"synthetic.sqlite")
        try:
            with db.get_conn() as c:
                c.execute("INSERT INTO grants(title,category,status,city,state,zip,lat,lng,address) VALUES('Synthetic job office','jobs','published','Palatine','IL','60074',42.1,-88,'Synthetic address')")
            browser=pw.chromium.launch()
            try:
                for profile,viewport in (("desktop",{"width":1440,"height":900}),("mobile",{"width":390,"height":844})):
                    context=browser.new_context(viewport=viewport,locale="en-US",reduced_motion="reduce",has_touch=profile=="mobile",service_workers="block")
                    page=context.new_page();errors=[];traffic=[]
                    page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda req:traffic.append(req.url))
                    def route_request(route):
                        uri=urlparse(route.request.url)
                        if uri.netloc==urlparse(base).netloc:route.continue_()
                        elif uri.netloc=="unpkg.com":
                            f=args.leaflet_cache/uri.path.rsplit("/",1)[-1]
                            if f.is_file():route.fulfill(path=f,content_type="text/css" if f.suffix==".css" else "application/javascript",headers={"Access-Control-Allow-Origin":"*"})
                            else:route.abort()
                        else:route.abort() # No external providers, map tiles or ZIP/geolocation calls.
                    page.route("**/*",route_request)
                    page.goto(base+"/web/helpmap/roadmap.html")
                    lis=page.locator("#developmentMilestones>li");total=lis.count();assert total>=9
                    expect(page.locator("#roadmapCount")).to_contain_text(str(total))
                    completed=page.locator('#developmentMilestones>li[data-phase="completed"]').count()
                    completebtn=page.locator('[data-phase-filter="completed"]');completebtn.focus();page.keyboard.press("Enter")
                    expect(completebtn).to_have_attribute("aria-pressed","true")
                    assert page.locator("#developmentMilestones>li:visible").count()==completed
                    expect(page.locator('#developmentMilestones>li[data-phase="planned"]').first).to_be_hidden()
                    page.locator('[data-phase-filter="progress"]').click()
                    expect(page.locator('#developmentMilestones>li[data-phase="completed"]').first).to_be_hidden()
                    page.locator('[data-phase-filter="planned"]').click()
                    assert page.locator("#developmentMilestones>li:visible").count()==page.locator('#developmentMilestones>li[data-phase="planned"]').count()
                    page.locator('[data-phase-filter="all"]').click()
                    assert page.locator("#developmentMilestones>li:visible").count()==total
                    summary=lis.last.locator("summary");summary.focus();page.keyboard.press("Enter")
                    expect(lis.last.locator("details")).to_have_attribute("open","")
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                    page.locator("#helpmapLanguage").select_option("es");expect(page.locator('[data-phase-filter="all"]')).to_have_text("Todos")
                    page.locator("#helpmapLanguage").select_option("en")
                    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(args.screenshots/f"roadmap-{profile}-fixture.png"),full_page=True)
                    page.goto(base+"/web/helpmap/impact.html")
                    expect(page.locator("a[href*='?scenario=']")).to_have_count(0)
                    for language, phrase in (("en","not automatic search links"),("es","no enlaces de búsqueda automática"),("uk","не автоматичні посилання"),("ru","не автоматические ссылки")):
                        page.locator("#helpmapLanguage").select_option(language)
                        expect(page.locator("[data-i18n=impactScenarioExamples]")).to_contain_text(phrase)
                        expect(page.locator("a[href*='?scenario=']")).to_have_count(0)
                    page.locator("#helpmapLanguage").select_option("en")
                    examples=page.locator("[data-scenario-example]")
                    expect(examples).to_have_count(8)
                    assert set(examples.evaluate_all("els=>els.map(e=>e.dataset.scenarioExample)"))==set(CASES)
                    # Old URLs remain compatible without a separate Life Situation
                    # panel or an automatic location request. Mapping is preserved
                    # for a later guided assistant, not advertised as current UI.
                    for key,cats in (CASES.items() if profile=="desktop" else (("job-loss",CASES["job-loss"]),("rent",CASES["rent"]))):
                        traffic.clear()
                        page.goto(base+"/web/helpmap/index.html?scenario="+key)
                        page.wait_for_function("key=>typeof activeLifeScenario!=='undefined'&&activeLifeScenario===key",arg=key)
                        expect(page.locator("#lifeScenarios")).to_be_hidden()
                        assert page.evaluate("selectedCategories")==cats
                        page.wait_for_function("coverageSnapshot!==null && categoryStateCounts!==null")
                        assert not any("/resources/nearby?" in u or "zippopotam" in u for u in traffic)
                        assert page.evaluate("searchCenter===null && !searchActivated")
                    page.locator("#resetFilters").click()
                    assert page.evaluate("activeLifeScenario===null && selectedCategories.length===0")
                    assert "scenario=" not in page.url
                    page.goto(base+"/web/helpmap/index.html?scenario=food&scenario=job-loss")
                    page.wait_for_function("typeof coverageSnapshot!=='undefined' && coverageSnapshot!==null");assert page.evaluate("selectedCategories.length===0")
                    assert not errors,errors
                    print(f"PASS {profile}: dated roadmap filters, accessible disclosure, viewport reflow, eight static mission examples, hidden Life Situation UI, compatible deep links without location request, reset/invalid link.")
                    context.close()
            finally:browser.close()
        finally:server.should_exit=True;thread.join(10)
if __name__=="__main__":main()
