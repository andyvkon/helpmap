"""Hosted Chromium: public deep link, privacy, print and unavailable records."""
import tempfile
import os
from pathlib import Path
from playwright.sync_api import expect,sync_playwright
from mobile_layout_check import start_local_app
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
            browser=pw.chromium.launch()
            try:
                context=browser.new_context(viewport={"width":390,"height":844},service_workers="block")
                page=context.new_page();errors=[];calls=[]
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
                expect(page.locator("#resourcePageTitle img")).to_have_count(0)
                expect(page.locator("#resourcePage")).not_to_contain_text("PRIVATE_NOT_PROJECTED")
                expect(page.locator("#resourceFields a[href^='javascript:']")).to_have_count(0)
                expect(page.locator("#resourceLinks a[href^='javascript:']")).to_have_count(0)
                expect(page.locator("#resourceAddress .hm-map-actions a")).to_have_count(0)
                expect(page.locator("#resourceLinks a[href='https://example.invalid/source']")).to_have_count(1)
                expect(page.locator("#resourceFields a[href='tel:+18475550100']")).to_have_count(1)
                expect(page.locator("#resourcePublicLink")).to_have_value(base+f"/web/helpmap/resource.html?id={public}")
                assert [u for u in calls if "/api/" in u]==[base+f"/api/v2/resources/public-detail/{public}"]
                expect(page.locator("#resourceCostLabel")).to_have_text("Cost not confirmed")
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
                for rid in (draft,shelter,999999999):
                    page.goto(base+f"/web/helpmap/resource.html?id={rid}")
                    expect(page.locator("#resourcePage")).to_be_hidden()
                    expect(page.locator("#resourcePageStatus")).to_contain_text("no está disponible")
                    expect(page.locator("body")).not_to_contain_text("PRIVATE_SYNTHETIC")
                assert not errors,errors
                print("PASS public resource link, ID-only share, explicit copy/print, safe DOM/link, four-language shared interface and protected/draft unavailable.")
            finally:browser.close()
        finally:server.should_exit=True;thread.join(10)
if __name__=="__main__":main()
