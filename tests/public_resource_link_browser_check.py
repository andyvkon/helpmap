"""Hosted Chromium: public deep link, privacy, print and unavailable records."""
from datetime import datetime, timezone
import tempfile
import json
import os
from pathlib import Path
from playwright.sync_api import expect,sync_playwright
from mobile_layout_check import start_local_app,assert_noninteractive_title_focus,assert_qualification_decoration
from app import db
def main():
    with tempfile.TemporaryDirectory() as t,sync_playwright() as pw:
        server,thread,base=start_local_app(Path(t)/"fixture.db")
        try:
            with db.get_conn() as c:
                title="Public workforce <img src=x onerror=alert(1)> · synthetic fixture"
                public=c.execute("""INSERT INTO grants(title,summary,status,category,lat,lng,address,city,state,zip,phone,url,source_name,source_url,source_record_id)
                                    VALUES(?,'PRIVATE_NOT_PROJECTED','published','jobs',42.1,-88,'Synthetic office','Fixture','IL','60074','847-555-0100','javascript:alert(1)','Synthetic registry','https://example.invalid/source','test-source')""",(title,)).lastrowid
                draft=c.execute("""INSERT INTO grants(title,status,category,lat,lng,address,city,state,zip)
                                    VALUES('PRIVATE_SYNTHETIC_DRAFT','draft','jobs',42.1,-88,'Private synthetic address','Fixture','IL','60074')""").lastrowid
                shelter=c.execute("""INSERT INTO grants(title,status,category,lat,lng,address,city,state,zip)
                                    VALUES('PRIVATE_SYNTHETIC_SHELTER','published','emergency-shelter',42.1,-88,'Private synthetic shelter','Fixture','IL','60074')""").lastrowid
                fixtures_dir=Path(__file__).resolve().parent
                food_row=json.loads((fixtures_dir/"service_cost_food_10.json").read_text())[0][:6]
                wioa_row=json.loads((fixtures_dir/"wioa_guidance_52.json").read_text())[0]
                def seed_exact(row):
                    category,name,state,source,source_url,source_id=row
                    # Synthetic public status/address only within temporary QA DB.
                    return c.execute("""INSERT INTO grants(title,status,category,lat,lng,address,city,state,zip,source_name,source_url,source_record_id)
                                       VALUES(?,'published',?,42.1,-88,'100 Fixture Rd','Fixture',?,'00001',?,?,?)""",
                                     (name,category,state,source,source_url,source_id)).lastrowid
                food=seed_exact(food_row)
                wioa=seed_exact(wioa_row)
                ssa=seed_exact(("benefits","SSA qualification layout fixture","IN","Social Security Administration",
                    "https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html","ssa-layout-fixture"))
                c.execute("UPDATE grants SET working_hours=? WHERE id=?", ("Mon–Fri 9 am–5 pm; confirm holiday hours", food))

            browser=pw.chromium.launch()
            try:
                context=browser.new_context(viewport={"width":390,"height":844},service_workers="block")
                page=context.new_page();errors=[];calls=[];allowed_external=set()
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("request",lambda req:calls.append(req.url))
                page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base+"/") else r.abort())
                # Install a print spy in the main document before app scripts
                # run, then assert an actual user click invokes it. Do not open
                # the host's real print dialog in unattended Chromium.
                page.add_init_script("""(() => {
                    window.fixturePrintCalled=0;
                    Object.defineProperty(window,"print",{configurable:true,writable:true,value:()=>{window.fixturePrintCalled++;}});
                })();""")
                page.goto(base+f"/web/helpmap/resource.html?id={public}&zip=PRIVATE_SYNTHETIC_QUERY#private")
                expect(page.locator("#resourcePage")).to_be_visible()
                expect(page.locator("#resourcePageTitle")).to_have_text(title)
                page.locator("#resourcePageTitle").focus()
                assert_noninteractive_title_focus(page,"#resourcePageTitle")
                expect(page.locator("#resourcePageTitle img")).to_have_count(0)
                expect(page.locator("#resourceFavoriteAction button[data-favorite-placeholder]")).to_have_count(1)
                expect(page.locator("#resourceFavoriteAction button[data-favorite-placeholder]")).to_be_disabled()
                expect(page.locator("#resourceFavoriteAction [data-favorite-control]")).to_have_count(0)
                expect(page.locator("#resourcePage")).not_to_contain_text("PRIVATE_NOT_PROJECTED")
                expect(page.locator("#resourceFields a[href^='javascript:']")).to_have_count(0)
                expect(page.locator("#resourceLinks a[href^='javascript:']")).to_have_count(0)
                expect(page.locator("#resourceAddress .hm-map-actions a")).to_have_count(0)
                expect(page.locator("#resourceAddress .hm-map-actions button:disabled")).to_have_count(2)
                expect(page.locator("#resourceLinks a[href='https://example.invalid/source']")).to_have_count(1)
                expect(page.locator(".hm-contact-block #resourceContactFields a[href='tel:+18475550100']")).to_have_count(1)
                expect(page.locator(".hm-status-summary .hm-public-published")).to_have_text("Published")
                expect(page.locator(".hm-contact-block #resourceOpeningHours")).to_have_count(1)
                expect(page.locator("#resourceAddress + #resourceOpeningHours")).to_have_count(1)
                expect(page.locator("#resourcePublicLink")).to_have_value(base+f"/web/helpmap/resource.html?id={public}")
                assert [u for u in calls if "/api/" in u]==[base+f"/api/v2/resources/public-detail/{public}"]
                expect(page.locator("#resourceCost")).to_be_hidden()
                expect(page.locator("#resourceOpeningHours")).to_be_hidden()
                expect(page.locator("#publicServiceStatus summary")).to_contain_text("Cost unknown")
                page.locator("#publicServiceStatus summary").focus()
                page.locator("#publicServiceStatus summary").press("Enter")
                expect(page.locator("#publicServiceStatus .hm-cost-popover-panel")).to_be_visible()
                expect(page.locator("#publicServiceStatus .hm-cost-popover-panel a")).to_have_attribute("href","https://example.invalid/source")
                expect(page.locator("#publicServiceStatus .hm-cost-popover-panel a")).to_have_text("Confirm with provider")
                page.locator("#publicServiceStatus .hm-popover-close").click()
                assert page.evaluate("window.fixturePrintCalled===0"), "Print spy must initialize before scripts"
                page.locator("#resourcePrint").click()
                page.wait_for_function("window.fixturePrintCalled===1",timeout=3000)
                page.emulate_media(media="print")
                expect(page.locator(".actions")).to_be_hidden()
                expect(page.locator("#resourcePageTitle")).to_be_visible()
                page.emulate_media(media="screen")
                page.locator("#resourceCopy").click()
                expect(page.locator("#resourceActionStatus")).to_contain_text("public link",ignore_case=True)
                if os.getenv("HELPMAP_QA_SCREENSHOTS"):
                    dest=Path(os.environ["HELPMAP_QA_SCREENSHOTS"]);dest.mkdir(parents=True,exist_ok=True)
                    page.screenshot(path=str(dest/"public-resource-synthetic-fixture.png"),full_page=True)
                for lang,label in (("uk","Копіювати посилання"),("ru","Копировать ссылку"),("es","Copiar enlace")):
                    page.locator("#helpmapLanguage").select_option(lang)
                    expect(page.locator("#resourceCopy")).to_have_text(label)
                    expect(page.locator("#resourcePageTitle")).to_have_text(title)
                # Standalone public detail uses the same title/qualification decoration contract.
                page.goto(base+f"/web/helpmap/resource.html?id={ssa}")
                expect(page.locator("#resourcePageTitle")).to_have_text("SSA qualification layout fixture")
                page.locator("#resourcePageTitle").focus()
                assert_noninteractive_title_focus(page,"#resourcePageTitle")
                public_cta=page.locator("[data-public-qualification] a")
                for lang,label in (("es","Consulta si cumples los requisitos"),("uk","Перевірте, чи відповідаєте вимогам"),("ru","Проверьте, подходите ли вы"),("en","See if you qualify")):
                    page.locator("#helpmapLanguage").select_option(lang)
                    expect(public_cta).to_have_text(label)
                    expect(public_cta).to_have_attribute("href","https://www.ssa.gov/prepare/check-eligibility-for-benefits")
                assert_qualification_decoration(page,public_cta)
                # Exercise actual public detail rendering, not just program-profile functions.
                for rid,row,is_food in ((food,food_row,True),(wioa,wioa_row,False)):
                    page.goto(base+f"/web/helpmap/resource.html?id={rid}")
                    expect(page.locator("#resourcePage")).to_be_visible()
                    expect(page.locator("#resourcePageTitle")).to_have_text(row[1])
                    page.locator("#helpmapLanguage").select_option("en")
                    if is_food:
                        expect(page.locator("#resourceAddress .hm-map-actions a")).to_have_count(2)
                        links=page.locator("#resourceAddress .hm-map-actions a")
                        assert links.evaluate_all("(links)=>links.every(a=>new URL(a.href).searchParams.get('destination').startsWith('100 Fixture Rd, Fixture, ') && a.rel==='noopener noreferrer' && a.referrerPolicy==='no-referrer')")
                        star=page.locator('#resourceFavoriteAction button[data-favorite-control]')
                        expect(star).to_have_count(1)
                        expect(star).to_have_attribute('aria-pressed','false')
                        star.click();expect(star).to_have_attribute('aria-pressed','true')
                        assert page.evaluate("JSON.parse(localStorage.getItem('helpmap.favorites.jobcorps.v1'))")==[{'id':food,'name':row[1]}]
                        page.reload();expect(star).to_have_attribute('aria-pressed','true')
                        for lang in ('es','uk','ru','en'):
                            page.locator('#helpmapLanguage').select_option(lang)
                            expect(star).to_have_count(1)
                            expect(star).to_have_attribute('aria-pressed','true')
                        map_page=context.new_page()
                        try:
                            map_page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort())
                            map_page.goto(base+'/web/helpmap/index.html')
                            expect(map_page.locator('#helpmapFavoritesShortcut')).to_contain_text('(1)')
                        finally: map_page.close()
                        # Keep this exact resource saved while exercising external
                        # directions and browser Back; the old test removed it first.
                        for kind in ('google','apple'):
                            link=page.locator('#resourceAddress .hm-map-actions .hm-map-'+kind)
                            target=link.get_attribute('href');assert target
                            allowed_external.add(target)
                            pattern=lambda url, target=target:url==target
                            handler=lambda route:route.fulfill(status=200,content_type='text/html',body='<title>Navigation fixture</title>')
                            page.route(pattern,handler)
                            origin=page.url
                            try:
                                link.click();expect(page).to_have_url(target)
                                page.go_back(wait_until='domcontentloaded');expect(page).to_have_url(origin)
                                expect(page.locator('#resourcePageTitle')).to_have_text(row[1])
                                expect(page.locator('#resourceAddress .hm-map-actions a')).to_have_count(2)
                                expect(page.locator('#resourcePublicLink')).to_have_value(origin)
                                expect(star).to_have_attribute('aria-pressed','true')
                                assert page.evaluate("JSON.parse(localStorage.getItem('helpmap.favorites.jobcorps.v1'))")==[{'id':food,'name':row[1]}]
                            finally: page.unroute(pattern,handler)
                        # Returning via either real anchor's mocked destination must
                        # preserve share-copy identity and the independently stored favorite.
                        page.reload();expect(star).to_have_attribute('aria-pressed','true')
                        star.click();expect(star).to_have_attribute('aria-pressed','false')
                        page.reload();expect(star).to_have_attribute('aria-pressed','false')
                        assert page.evaluate("JSON.parse(localStorage.getItem('helpmap.favorites.jobcorps.v1') || '[]')")==[]
                        expect(page.locator("#resourceOpeningHours")).to_have_count(1)
                        expect(page.locator("#resourceOpeningHours")).to_be_hidden()
                        expect(page.locator("#resourceOpeningHours")).to_be_empty()
                        expect(page.locator("#publicServiceStatus")).to_contain_text("Free")
                        expect(page.locator("#resourceServiceCost")).to_be_visible()
                        expect(page.locator("#resourceServiceCost")).to_contain_text("Food from this program is free.")
                        expect(page.locator("#resourceCost")).to_be_hidden()
                        expect(page.locator("#resourceServiceCostEvidence")).to_have_attribute("href", "https://www.chicagosfoodbank.org/find-food-2/" if row[5]!="irs-eobmf:300422310" else "https://www.stmartindeporres217.org/service")
                        note=page.locator("#resourceServiceCost p")
                        key="serviceFoodNote"
                    else:
                        expect(page.locator("#publicServiceStatus summary")).to_contain_text("Training funding may be available")
                        expect(page.locator("#resourceCost")).to_be_hidden()
                        expect(page.locator("#publicServiceStatus .hm-cost-popover-panel p").first).to_contain_text("before enrolling or paying")
                        expect(page.locator("#resourceServiceCost")).to_be_hidden()
                        expect(page.locator("#publicServiceStatus .hm-cost-popover-panel a").first).to_have_attribute("href","https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/14-19-ch3-twc.pdf#page=2")
                        expect(page.locator("#publicServiceStatus .hm-cost-popover-panel a").nth(1)).to_have_text("Find a Workforce Solutions office")
                        expect(page.locator("#publicServiceStatus .hm-cost-popover-panel a").nth(1)).to_have_attribute("href","https://www.twc.texas.gov/find-locations")
                        expect(page.locator("#publicServiceStatus .hm-cost-popover-panel a").nth(1)).to_have_attribute("rel","noopener noreferrer")
                        note=page.locator("#publicServiceStatus .hm-cost-popover-panel p").first
                        key="costWioaFundingNote"
                    for lang in ("es","uk","ru","en"):
                        page.locator("#helpmapLanguage").select_option(lang)
                        expect(note).to_have_attribute("data-i18n",key)
                        assert note.inner_text()!=key
                        expect(page.locator("#publicServiceStatus .hm-cost-popover-panel a[href='https://www.twc.texas.gov/find-locations']")).to_have_count(0 if is_food else 1)
                        # Full-width resource title independent of fee/eligibility badge;
                        # native disclosure remains accessible in narrow viewports.
                        for width in (320,390,768):
                            page.set_viewport_size({"width":width,"height":844})
                            assert page.evaluate("""() => {
                              const title=document.querySelector('#resourcePageTitle').getBoundingClientRect(),
                                    meta=document.querySelector('.resource-meta-status').getBoundingClientRect(),
                                    summary=document.querySelector('.hm-status-summary').getBoundingClientRect(),
                                    badge=document.querySelector('#publicServiceStatus').getBoundingClientRect();
                              return document.documentElement.scrollWidth<=innerWidth &&
                                Math.abs(title.width-summary.width)<2 && summary.top>=title.bottom-1 &&
                                badge.right<=meta.right+1 && badge.left>=meta.left-1;
                            }"""), (lang,width,is_food)
                    page.set_viewport_size({"width":390,"height":844})
                    if not is_food:
                        disclosure=page.locator("#publicServiceStatus details")
                        summary=disclosure.locator("summary")
                        expect(summary).to_be_visible()
                        summary.focus();summary.press("Enter")
                        expect(disclosure).to_have_attribute("open","")
                        for width in (320,390,768):
                            page.set_viewport_size({"width":width,"height":844})
                            assert page.evaluate("""() => {
                                const panel=document.querySelector('#publicServiceStatus .hm-cost-popover-panel').getBoundingClientRect();
                                return panel.left>=0 && panel.right<=innerWidth+1;
                            }"""), width
                        page.set_viewport_size({"width":390,"height":844})
                        page.locator("#helpmapLanguage").select_option("es")
                        expect(page.locator("#publicServiceStatus details")).to_have_attribute("open","")
                        page.locator("#helpmapLanguage").select_option("en")
                        page.locator("#publicServiceStatus .hm-popover-close").click()
                        expect(page.locator("#publicServiceStatus details")).not_to_have_attribute("open","")
                    if os.getenv("HELPMAP_QA_SCREENSHOTS"):
                        dest=Path(os.environ["HELPMAP_QA_SCREENSHOTS"])
                        page.screenshot(path=str(dest/("food-free-synthetic-public-detail.png" if is_food else "wioa-funding-synthetic-public-detail.png")),full_page=True)
                    page.locator("#helpmapLanguage").select_option("es")
                # The public API currently returns raw hours only. Extend the
                # real fixture response to exercise confirmed schedule rendering.
                page.clock.set_fixed_time(datetime(2026, 1, 5, 16, tzinfo=timezone.utc))
                hours_endpoint=base+f"/api/v2/resources/public-detail/{food}"
                def confirmed_hours(route):
                    response=route.fetch()
                    assert response.ok
                    record=response.json()
                    assert record["working_hours"]=="Mon–Fri 9 am–5 pm; confirm holiday hours"
                    assert "operating_hours" not in record
                    record["operating_hours"]={
                        "basis":"source-confirmed","timezone":"America/Chicago",
                        "valid_from":"2026-01-01","valid_through":"2026-01-31",
                        "exceptions_confirmed_from":"2026-01-01","exceptions_confirmed_through":"2026-01-31",
                        "weekly":[[[540,1020]] for _ in range(5)]+[[],[]],"exceptions":{},
                    }
                    route.fulfill(response=response,json=record)

                page.route(hours_endpoint,confirmed_hours)
                try:
                    page.goto(base+f"/web/helpmap/resource.html?id={food}")
                    page.locator("#helpmapLanguage").select_option("en")
                    hours=page.locator("#resourceAddress + #resourceOpeningHours")
                    expect(hours).to_be_visible()
                    expect(hours.locator(".hm-hours-status")).to_have_text("Open by schedule")
                    expect(hours.locator(".hm-hours-text")).to_have_text("Mon–Fri 9 am–5 pm; confirm holiday hours")
                    page.locator("#helpmapLanguage").select_option("es")
                    expect(hours.locator(".hm-hours-status")).to_have_text("Abierto según horario")
                finally:
                    page.unroute(hours_endpoint,confirmed_hours)
                assert all(u.startswith(base+"/") or u in allowed_external for u in calls),calls
                for rid in (draft,shelter,999999999):
                    page.goto(base+f"/web/helpmap/resource.html?id={rid}")
                    expect(page.locator("#resourcePage")).to_be_hidden()
                    expect(page.locator("#resourceFavoriteAction button")).to_have_count(0)
                    expect(page.locator("#resourcePageStatus")).to_contain_text("no está disponible")
                    expect(page.locator("body")).not_to_contain_text("PRIVATE_SYNTHETIC")
                assert not errors,errors
                print("PASS public resource link, ID-only share, explicit copy/print, safe DOM/link, four-language shared interface and protected/draft unavailable.")
            finally:browser.close()
        finally:server.should_exit=True;thread.join(10)
if __name__=="__main__":main()

