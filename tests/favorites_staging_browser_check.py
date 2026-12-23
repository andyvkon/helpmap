"""No network: exact favorites.js on isolated synthetic staging and public origins."""
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import expect, sync_playwright

ROOT=Path(__file__).resolve().parents[1]/"web/helpmap"
MAP="""<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="stylesheet" href="./favorites.css"></head><body>
<a id="helpmapFavoritesShortcut" href="./favorites.html">Favorites</a>
<p id="favoriteListStatus" role="status"></p><ul id="resourceList"><li id="row" class="hm-resource-row"><button class="resource-item" id="label">Synthetic employment</button></li><li id="unsafe">Protected</li></ul>
<div id="detail"></div><div id="marker"></div>
<script src="./i18n.js"></script><script src="./favorites.js"></script></body></html>"""
KEY="helpmap.favorites.jobcorps.v1"

def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={"width":390,"height":844},has_touch=True,reduced_motion="reduce")
        traffic=[]
        def intercept(route):
            url=urlparse(route.request.url)
            traffic.append(url.path)
            if url.netloc not in ("staging.myhelpmap.com","myhelpmap.com"):
                route.abort();return
            filename=url.path.rsplit("/",1)[-1]
            if filename=="index.html":route.fulfill(body=MAP,content_type="text/html")
            elif filename in ("favorites.html","favorites.js","favorites.css","i18n.js","public-nav.css"):
                route.fulfill(path=ROOT/filename,content_type={"html":"text/html","js":"application/javascript","css":"text/css"}[filename.rsplit(".",1)[-1]])
            else:route.abort()
        ctx.route("**/*",intercept)
        page=ctx.new_page()
        def mount(origin):
            page.goto(origin+"/web/helpmap/index.html")
            page.evaluate("""()=>{
              const r={id:47,name:'Synthetic employment office',type:'jobs',status:'draft',phone:'5555550100',address:'123 Private Way',lat:42.1,lng:-88.031234};
              window.HelpMapFavorites.mountListAction(document.getElementById('row'),r,'label');
              window.HelpMapFavorites.mountAction(document.getElementById('detail'),r);
              window.HelpMapFavorites.decorate(document.getElementById('marker'),r);
              window.HelpMapFavorites.mountListAction(document.getElementById('unsafe'),{...r,id:48,type:'domestic-violence',protected_address:true});
            }""")
        stage="https://staging.myhelpmap.com"
        mount(stage)
        star=page.locator("#row .hm-favorite-star")
        expect(star).to_have_text("☆")
        expect(page.locator("#unsafe button")).to_have_count(0)
        assert page.evaluate("localStorage.length===0")
        star.focus();page.keyboard.press("Enter")
        expect(star).to_have_text("★")
        expect(page.locator("#detail button")).to_have_attribute("aria-pressed","true")
        expect(page.locator("#marker")).to_have_class("hm-is-favorite")
        expect(page.locator("#helpmapFavoritesShortcut")).to_have_text("★ Favorites (1)")
        assert page.evaluate("k=>JSON.parse(localStorage.getItem(k))",KEY)==[{"id":47,"name":"Synthetic employment office","scope":"staging"}]
        # Locale change should not cause a write or a new resource fetch.
        page.evaluate("window.HelpMapI18n.setLanguage('es')")
        expect(star).to_have_attribute("aria-label","Guardado · Quitar")
        page.evaluate("window.HelpMapI18n.setLanguage('en')")
        mount(stage)
        expect(star).to_have_text("★")
        saved=ctx.new_page();saved.goto(stage+"/web/helpmap/favorites.html")
        expect(saved.locator("#favoritesList")).to_contain_text("Synthetic employment office")
        expect(saved.locator("#favoritesList a")).to_have_count(0)
        expect(saved.locator("#favoritesList")).to_contain_text("Pending review · Staging only")
        expect(saved.locator("#favoritesStagingNote")).to_be_visible()
        expect(saved.locator("#favoritesList button")).to_have_text("★ Remove")
        saved.reload()
        expect(saved.locator("#favoritesList a")).to_have_count(0)
        saved.locator("#clearFavorites").focus();saved.keyboard.press("Enter")
        expect(saved.locator("#favoritesHeading")).to_be_focused()
        expect(star).to_have_text("☆")
        assert page.evaluate("k=>localStorage.getItem(k)",KEY) is None
        mount("https://myhelpmap.com")
        expect(page.locator("#row .hm-favorite-star")).to_have_count(0)
        expect(page.locator("#detail button")).to_have_count(0)
        assert not any("/api/" in path or "resource.html" in path for path in traffic),traffic
        ctx.close();browser.close()
        print("PASS synthetic staging-only draft star, reload, local ID/name/scope, locale, no public detail link, focus/clear cross-tab and public denial / no API calls.")
if __name__=="__main__":main()
