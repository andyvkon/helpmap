"""No network: exact favorites.js on isolated synthetic staging and public origins."""
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import expect, sync_playwright

ROOT=Path(__file__).resolve().parents[1]/"web/helpmap"
MAP="""<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="stylesheet" href="./favorites.css"><link rel="stylesheet" href="./detail-blocks.css"></head><body>
<a id="helpmapFavoritesShortcut" href="./favorites.html">Favorites</a>
<p id="favoriteListStatus" role="status"></p><ul id="resourceList"><li id="row" class="hm-resource-row"><button class="resource-item" id="label">Synthetic employment</button></li><li id="unsafe">Protected</li></ul>
<div id="detail"></div><div id="marker"></div><div id="snap-detail"></div><div id="snap-unsafe"></div>
<div id="nav-match"></div><div id="nav-mismatch"></div><div id="nav-protected"></div><div id="nav-ordinary"></div><div id="nav-proof"></div><div id="nav-stale"></div><div id="nav-confidential"></div><script src="./i18n.js"></script><script src="./favorites.js"></script><script src="./resource-link.js"></script></body></html>"""
KEY="helpmap.favorites.jobcorps.v1"

def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        ctx=browser.new_context(viewport={"width":390,"height":844},has_touch=True,reduced_motion="reduce")
        traffic=[];direction_calls=[]
        def intercept(route):
            url=urlparse(route.request.url)
            traffic.append(url.path)
            if url.netloc not in ("staging.myhelpmap.com","myhelpmap.com"):
                route.abort();return
            if url.path=="/api/v2/resources/staging-directions":
                direction_calls.append((url.netloc,route.request.method,route.request.post_data_json))
                if url.netloc=="staging.myhelpmap.com" and route.request.method=="POST" and route.request.post_data_json=={"resource_id":988}:
                    route.fulfill(json={"id":988,"status":"draft","category":"legal","title":"Public fixture legal office","address":"10 Fixture Rd","city":"Palatine","state":"IL","zip":"60074","source_name":"U.S. DOJ EOIR Recognized Organizations Roster","source_url":"https://www.justice.gov/eoir/media/1398081/dl?inline=","source_record_id":"eoir:"+"a"*24})
                else:route.fulfill(status=404,body="Unavailable")
                return
            filename=url.path.rsplit("/",1)[-1]
            if filename=="index.html":route.fulfill(body=MAP,content_type="text/html")
            elif filename in ("favorites.html","favorites.js","favorites.css","i18n.js","public-nav.css","resource-link.js","detail-blocks.css"):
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
              const snap={id:49,status:'draft',type:'snap',state:'IL',city:'Sample City',
                name:'Illinois DHS SNAP application office — Sample City (123 Fixture Rd)',address:'123 Fixture Rd',
                source:'Illinois Department of Human Services',sourceUrl:'https://www.dhs.state.il.us/page.aspx?item=42'};
              window.HelpMapFavorites.mountAction(document.getElementById('snap-detail'),snap,true);
              window.HelpMapFavorites.mountAction(document.getElementById('snap-unsafe'),{...snap,protected_address:true},true);
              const h={id:987,status:'draft',type:'affordable-housing',title:'Synthetic HUD property',state:'IL',city:'Palatine',zip:'60074',address:'10 Fixture Rd',source:'HUD Multifamily Properties - Assisted',sourceUrl:'https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0',source_record_id:'800001167'};
              const entry=['IL','60074','10FIXTURERD',1,'family',1,10,null], navMount=(id,r,e)=>HelpMapResourceLink.mountNavigation(document.getElementById(id),r,HelpMapI18n,e);
              const eoir={...h,id:988,category:'legal',type:'legal',title:'Public fixture legal office',
                source_name:'U.S. DOJ EOIR Recognized Organizations Roster',source_url:'https://www.justice.gov/eoir/media/1398081/dl?inline=',source_record_id:'eoir:'+ 'a'.repeat(24)};
              const proof=Object.fromEntries(['id','status','category','title','address','city','state','zip','source_name','source_url','source_record_id'].map(k=>[k,eoir[k]]));
              HelpMapResourceLink.draftNavigationProof(eoir).then(p=>HelpMapResourceLink.mountNavigation(document.getElementById('nav-proof'),eoir,HelpMapI18n,null,p));
              HelpMapResourceLink.mountNavigation(document.getElementById('nav-stale'),eoir,HelpMapI18n,null,{...proof,id:990});
              HelpMapResourceLink.mountNavigation(document.getElementById('nav-confidential'),{...eoir,protected_address:true},HelpMapI18n,null,proof);
              navMount('nav-match',h,entry);navMount('nav-mismatch',h,[...entry.slice(0,2),'OTHERADDRESS',...entry.slice(3)]);navMount('nav-protected',{...h,protected_address:true},entry);navMount('nav-ordinary',{...h,category:'jobs',type:'jobs'},entry);
            }""")
        stage="https://staging.myhelpmap.com"
        mount(stage)
        expect(page.locator("#nav-match .hm-map-actions a")).to_have_count(2)
        expect(page.locator("#nav-match .hm-address-text")).to_have_text("10 Fixture Rd, Palatine, IL 60074")
        assert page.locator("#nav-match .hm-map-actions a").evaluate_all("(links)=>links.every(a=>new URL(a.href).searchParams.get('destination')==='10 Fixture Rd, Palatine, IL 60074')")
        for width in (320,390,1024):
            page.set_viewport_size({"width":width,"height":844})
            expect(page.locator("#nav-proof .hm-map-actions a")).to_have_count(2)
            assert page.locator("#nav-proof .hm-map-actions a").evaluate_all("(links)=>links.every(a=>new URL(a.href).searchParams.get('destination')==='10 Fixture Rd, Palatine, IL 60074' && a.rel==='noopener noreferrer' && a.referrerPolicy==='no-referrer')")
        page.set_viewport_size({"width":320,"height":844})
        address=page.locator("#nav-proof button.hm-address-text")
        expect(address).to_have_attribute("aria-haspopup","dialog")
        address.tap()
        chooser=page.locator("#nav-proof dialog")
        expect(chooser).to_be_visible()
        expect(chooser.get_by_role("link",name="Google Maps")).to_be_focused()
        expect(chooser.get_by_role("link",name="Apple Maps")).to_be_visible()
        assert page.locator("#nav-proof").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        chooser.get_by_role("button",name="Cancel").tap()
        expect(chooser).to_be_hidden()
        expect(address).to_be_focused()
        page.set_viewport_size({"width":1024,"height":844})
        address.press("Enter");expect(chooser).to_be_visible()
        chooser.get_by_role("link",name="Google Maps").press("Escape")
        expect(chooser).to_be_hidden();expect(address).to_be_focused()
        page.set_viewport_size({"width":390,"height":844})
        for denied in ("nav-mismatch","nav-protected","nav-ordinary","nav-stale","nav-confidential"):expect(page.locator(f"#{denied} a")).to_have_count(0)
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
        snap=page.locator("#snap-detail .hm-detail-favorite-star")
        note=page.locator("#snap-detail .hm-detail-favorite-toast")
        expect(snap).to_have_text("☆")
        expect(page.locator("#snap-unsafe button[data-favorite-placeholder]")).to_be_disabled()
        expect(page.locator("#snap-unsafe [data-favorite-control]")).to_have_count(0)
        for language,added,removed in (
                ("en","Saved to favorites.","Removed from favorites."),
                ("es","Guardado en favoritos.","Eliminado de favoritos."),
                ("uk","Збережено в обраному.","Видалено з обраного."),
                ("ru","Сохранено в избранное.","Удалено из избранного.")):
            page.evaluate("(lang)=>HelpMapI18n.setLanguage(lang)",language)
            page.emulate_media(color_scheme="light" if language in ("en","uk") else "dark")
            snap.tap();expect(snap).to_have_text("★");expect(snap).to_have_attribute("aria-pressed","true")
            expect(note).to_have_text(added)
            expect(note).to_have_css("color","rgb(255, 227, 154)")
            expect(note).to_have_css("pointer-events","none")
            assert page.evaluate("k=>JSON.parse(localStorage.getItem(k))",KEY)==[{
                "id":49,"name":"Illinois DHS SNAP application office — Sample City","scope":"staging"}]
            if language=="en":
                expect(note).to_have_text("",timeout=3500)
                mount(stage);expect(snap).to_have_text("★")
                saved.reload()
                expect(saved.locator("#favoritesList")).to_contain_text("Illinois DHS SNAP application office — Sample City")
                expect(saved.locator("#favoritesList")).not_to_contain_text("123 Fixture Rd")
                expect(saved.locator("#favoritesList a")).to_have_count(0)
            snap.tap();expect(snap).to_have_text("☆")
            expect(snap).to_have_attribute("aria-pressed","false")
            expect(note).to_have_text(removed)
            expect(note).to_have_css("color","rgb(192, 200, 211)")
            assert page.evaluate("k=>localStorage.getItem(k)",KEY) is None
        expect(note).to_have_text("",timeout=3500)
        page.evaluate("HelpMapI18n.setLanguage('en')")
        # Exact owner screenshot title on a synthetic staging identity: no claim of actual DB proof.
        page.evaluate('''()=>{
            const host=document.createElement('div'), favorite=document.createElement('div');host.id='marysville-nav';favorite.id='marysville-fav';document.body.append(host,favorite);
            const r={id:989,status:'draft',type:'tax-preparation',category:'tax-preparation',name:'City of Marysville Income Tax Office - free municipal income tax return preparation (Marysville municipal individual return only; no schedules or K-1s)',address:'209 S Main St',city:'Marysville',state:'OH',zip:'43040',source:'Synthetic City office',sourceUrl:'https://marysvilleohio.org/tax',source_record_id:'synthetic-marysville'};
            if(r.name.length!==151)throw Error('wrong owner title length');
            const proof={...r,title:r.name,source_name:r.source,source_url:r.sourceUrl};
            window.qaMarysville={r,proof};
            HelpMapResourceLink.mountNavigation(host,r,HelpMapI18n,null,null,null,true);
            HelpMapFavorites.mountAction(favorite,r,true);
        }''')
        expect(page.locator('#marysville-nav .hm-map-actions button:disabled')).to_have_count(2)
        expect(page.locator('#marysville-nav a')).to_have_count(0)
        page.evaluate('''()=>{const {r,proof}=window.qaMarysville;HelpMapResourceLink.mountNavigation(document.querySelector('#marysville-nav'),r,HelpMapI18n,null,proof)}''')
        expect(page.locator('#marysville-nav .hm-map-actions a')).to_have_count(2)
        assert page.evaluate('''()=>{const {r,proof}=window.qaMarysville;return HelpMapResourceLink.publicUrl(r,location.origin)===null&&HelpMapResourceLink.draftProviderUrl(r,proof)==='https://marysvilleohio.org/tax'}''')
        mary_star=page.locator('#marysville-fav [data-favorite-control]')
        mary_star.tap();assert page.evaluate('''()=>HelpMapFavorites.readSaved().every(x=>x.id===989&&x.scope==='staging'&&x.name.length<=150) && HelpMapFavorites.readSaved().length===1''')
        mary_star.tap();assert page.evaluate('''()=>HelpMapFavorites.readSaved().length===0''')
        page.evaluate('''()=>{const {r,proof}=window.qaMarysville;HelpMapResourceLink.mountNavigation(document.querySelector('#marysville-nav'),{...r,protected_address:true},HelpMapI18n,null,proof)}''')
        expect(page.locator('#marysville-nav a')).to_have_count(0)
        expect(page.locator('#marysville-nav')).not_to_contain_text('209 S Main St')
        mount("https://myhelpmap.com")
        expect(page.locator("#nav-match a")).to_have_count(0)
        expect(page.locator("#nav-proof a")).to_have_count(0)
        assert not any("/maps/dir/" in path or path=="/directions" for path in traffic),traffic
        expect(page.locator("#snap-detail button[data-favorite-placeholder]")).to_be_disabled()
        expect(page.locator("#snap-detail [data-favorite-control]")).to_have_count(0)
        expect(page.locator("#row .hm-favorite-star")).to_have_count(0)
        expect(page.locator("#detail button")).to_have_count(0)
        assert direction_calls and all(x==("staging.myhelpmap.com","POST",{"resource_id":988}) for x in direction_calls),direction_calls
        assert not any(("/api/" in path and path!="/api/v2/resources/staging-directions") or "resource.html" in path for path in traffic),traffic
        ctx.close();browser.close()
        print("PASS synthetic staging-only draft star, reload, local ID/name/scope, locale, no public detail link, focus/clear cross-tab and public denial / no API calls.")
if __name__=="__main__":main()
