"""No live traffic: real public and private scripts, synthetic API transport only."""
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright,expect

WEB=Path(__file__).resolve().parents[1]/"web"

def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        context=browser.new_context(viewport={"width":390,"height":844},has_touch=True)
        posts=[];reads=[];attempt=[];errors=[];availability=[];enabled=False
        def route_request(route):
            request=route.request;u=urlparse(request.url)
            if u.netloc!="staging.myhelpmap.com":route.abort();return
            if u.path=="/api/v2/partnerships/status":
                availability.append(request.method)
                route.fulfill(status=200 if enabled else 503,json={"available":True} if enabled else {"detail":"Unavailable"});return
            if u.path=="/api/v2/partnerships":
                posts.append(request.post_data_json);route.fulfill(status=503 if len(posts)==1 else 201,json={"ok":True});return
            if u.path=="/api/v2/admin/partnerships":
                reads.append(request.headers.get("x-admin-token"))
                if reads[-1]!="fixture-owner":route.fulfill(status=401,json={"detail":"Denied"})
                else:route.fulfill(json={"items":[{"id":1,"organization":"Fixture <b>Org</b>","name":"Liaison","email":"fixture@example.org","proposal":"<img src=x onerror=alert(1)>","consent_version":"fixture","created_at":1760000000,"reviewed_at":None}],"next_before":None})
                return
            file=(WEB/u.path.removeprefix("/web/"))
            if file.is_file() and file.suffix in (".js",".css",".html"):
                route.fulfill(path=file,content_type={".js":"application/javascript",".css":"text/css",".html":"text/html"}[file.suffix]);return
            if u.path!="/favicon.ico":attempt.append(u.path)
            route.abort()
        context.route("**/*",route_request)
        page=context.new_page();page.on("pageerror",lambda e:errors.append(str(e)))
        base="https://staging.myhelpmap.com/web/"
        page.goto(base+"helpmap/partnership.html")
        expect(page.locator("h1")).to_have_count(1)
        expect(page.locator("h1")).to_have_text("Partner with HelpMap")
        back=page.get_by_role("link",name="Back to HelpMap")
        expect(back).to_have_class("hm-nav-link hm-nav-back")
        expect(back).to_have_attribute("href","/web/helpmap/index.html")
        expect(back.locator("svg")).to_have_attribute("aria-hidden","true")
        expect(back).to_have_css("background-color","rgb(23, 60, 49)")
        assert back.bounding_box()["height"]>=44
        assert page.locator("form#partnershipForm").count()==1
        expect(page.locator("#partnershipForm")).to_be_hidden()
        expect(page.locator("#partner-retry")).to_be_visible()
        expect(page.locator("#partner-availability")).to_contain_text("temporarily unavailable")
        assert availability==["GET"] and not posts
        # Changing locale when inactive never sends a proposal or repeats readiness.
        page.locator("#helpmapLanguage").select_option("es")
        expect(page.locator("#partner-availability")).to_contain_text("no está disponible")
        expect(page.locator("#partner-retry")).to_have_text("Comprobar de nuevo")
        expect(page.locator("#partnershipForm")).to_be_hidden()
        assert availability==["GET"] and not posts
        page.locator("#helpmapLanguage").select_option("en")
        enabled=True
        page.locator("#partner-retry").click()
        expect(page.locator("#partnershipForm")).to_be_visible()
        expect(page.locator("#partner-retry")).to_be_hidden()
        expect(page.locator("#partner-heading")).to_be_focused()
        assert availability==["GET","GET"] and not posts
        for name in ("Your name","Organization","Business contact email","Brief partnership proposal (20–1000 characters)"):
            expect(page.get_by_label(name,exact=True)).to_be_visible()
        assert not posts and not reads and page.evaluate("Object.keys(localStorage).every(k=>k==='helpmap.language') && sessionStorage.length===0")
        page.locator("#partner-name").fill("Synthetic Liaison")
        page.locator("#partner-org").fill("Fixture Organization")
        page.locator("#partner-email").fill("fixture@example.org")
        page.locator("#partner-proposal").fill("We would like to coordinate employment referrals.")
        consent=page.locator("[name=consent]")
        expect(consent).not_to_be_checked()
        page.locator("#partnershipForm button").click();assert not posts
        page.locator("#helpmapLanguage").select_option("es")
        expect(page.locator("h1")).to_have_text("Colabora con HelpMap")
        expect(page.get_by_role("link",name="Volver a HelpMap").locator("svg")).to_have_count(1)
        expect(page.get_by_label("Tu nombre",exact=True)).to_have_value("Synthetic Liaison")
        expect(page.get_by_label("Correo electrónico profesional",exact=True)).to_have_value("fixture@example.org")
        expect(page.locator("#partner-name")).to_have_value("Synthetic Liaison")
        page.locator("#helpmapLanguage").select_option("uk")
        expect(page.locator("h1")).to_have_text("Партнерство з HelpMap")
        expect(page.get_by_label("Ваше ім’я",exact=True)).to_have_value("Synthetic Liaison")
        page.locator("#helpmapLanguage").select_option("ru")
        expect(page.locator("h1")).to_have_text("Партнёрство с HelpMap")
        expect(page.get_by_label("Ваше имя",exact=True)).to_have_value("Synthetic Liaison")
        expect(page.locator("h1")).to_have_count(1)
        page.locator("#helpmapLanguage").select_option("en")
        expect(consent).not_to_be_checked();consent.check()
        page.locator("#partnershipForm button").click()
        expect(page.locator("#partner-status")).to_contain_text("temporarily unavailable")
        page.locator("#partnershipForm button").click()
        expect(page.locator("#partner-status")).to_contain_text("received privately")
        assert len(posts)==2 and posts[0]==posts[1] and posts[0]["consent"] is True
        assert set(posts[0])=={"name","organization","email","proposal","consent","website","submission_id"}
        expect(page.locator("#partner-name")).to_have_value("")
        assert page.evaluate("Object.keys(localStorage).every(k=>k==='helpmap.language') && sessionStorage.length===0")
        page.goto(base+"partnership-inbox.html")
        expect(page.locator("#inbox-items article")).to_have_count(0);assert not reads
        page.locator("#inbox-token").fill("wrong")
        page.locator("#inbox-form button").click();expect(page.locator("#inbox-status")).to_have_text("Authorization failed.")
        page.locator("#inbox-token").fill("fixture-owner")
        page.locator("#inbox-form button").click()
        expect(page.locator("#inbox-items")).to_contain_text("Fixture <b>Org</b>")
        expect(page.locator("#inbox-items b, #inbox-items img")).to_have_count(0)
        expect(page.locator("#inbox-token")).to_have_value("")
        page.locator("#inbox-lock").click();expect(page.locator("#inbox-items article")).to_have_count(0)
        assert page.evaluate("Object.keys(localStorage).every(k=>k==='helpmap.language') && sessionStorage.length===0")
        assert not errors and not attempt,(errors,attempt)
        context.close();browser.close()
        print("PASS synthetic form locale/consent/retry/clear, owner-only memory credential, text rendering and lock.")
if __name__=="__main__":main()
