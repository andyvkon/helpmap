"""Offline full map entry + public pages theme smoke in Chromium/WebKit.
Only local static repository assets + pinned Leaflet + synthetic responses.
No live site, credentials, real resource or telemetry access."""
import argparse,hashlib,mimetypes
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import expect,sync_playwright
ROOT=Path(__file__).resolve().parents[1]
BASE="https://helpmap-browser-fixture.invalid"
# Playwright intercepts only the first request of a fulfilled redirect.
# Start at the final map document rather than following a synthetic 302 to
# this deliberately non-resolving fixture host.
MAP_ENTRY=BASE+"/web/helpmap/index.html"
STRICT_CSP="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'"
PINNED={
"leaflet.css":"a7837102824184820dfa198d1ebcd109ff6d0ff9a2672a074b9a1b4d147d04c6",
"leaflet.js":"db49d009c841f5ca34a888c96511ae936fd9f5533e90d8b2c4d57596f4e5641a",
"MarkerCluster.css":"614dea0a98ff3f4ead74f04918f6b1d1b9ba435c25b5fc23b21a394d1e3e4d87",
"leaflet.markercluster.js":"1e4e1d22972a3926f48598e0caf14e3fe7049835d428a344fed4f9e3665b3508"}
p=argparse.ArgumentParser()
p.add_argument("--engine",choices=["chromium","webkit"],default="chromium")
p.add_argument("--leaflet-cache",type=Path,required=True)
p.add_argument("--screenshots",type=Path)
a=p.parse_args()
for name,digest in PINNED.items():assert hashlib.sha256((a.leaflet_cache/name).read_bytes()).hexdigest()==digest
def contrast(fg,bg):
    def lin(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
    def lum(s):
        import re
        rgb=[int(x)/255 for x in re.findall(r'\d+',s)[:3]]
        return sum(x*w for x,w in zip(map(lin,rgb),(.2126,.7152,.0722)))
    l1,l2=sorted([lum(fg),lum(bg)])
    return (l2+.05)/(l1+.05)
def check_pair(page,sel,min_ratio=4.5):
    data=page.locator(sel).first.evaluate("""node=>{let el=node,bg;while(el){bg=getComputedStyle(el).backgroundColor;if(bg!=='rgba(0, 0, 0, 0)'&&bg!=='transparent')break;el=el.parentElement;}return [getComputedStyle(node).color,bg]}""")
    ratio=contrast(*data)
    assert ratio>=min_ratio,(sel,data,ratio)
    return ratio
def check_theme(page,kind):
    expect(page.locator("html")).to_have_attribute("data-hm-theme",kind)
    assert page.evaluate("getComputedStyle(document.documentElement).colorScheme")==kind
with sync_playwright() as pw:
    browser=getattr(pw,a.engine).launch()
    for profile in ("desktop","iphone14"):
        opts={"viewport":{"width":1440,"height":900}} if profile=="desktop" else {k:v for k,v in pw.devices["iPhone 14"].items() if k!="default_browser_type"}
        ctx=browser.new_context(**opts,reduced_motion="reduce",service_workers="block")
        errors=[]; tiles=[]
        page=ctx.new_page()
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.add_init_script("""(()=>{window.__themeScriptCspErrors=0;document.addEventListener('securitypolicyviolation',e=>{if(e.effectiveDirective.startsWith('script-src'))window.__themeScriptCspErrors++;});})();""")
        def route(r):
            u=urlparse(r.request.url);name=u.path.rsplit("/",1)[-1]
            if u.netloc=="unpkg.com" and name in PINNED:
                return r.fulfill(path=a.leaflet_cache/name,content_type="text/css" if name.endswith(".css") else "application/javascript",headers={"Access-Control-Allow-Origin":"*"})
            if u.netloc=="tiles.stadiamaps.com":tiles.append(u.path);return r.abort()
            if u.netloc!=urlparse(BASE).netloc:return r.abort()
            if u.path=="/api/v2/statistics":
                return r.fulfill(json={"mapped_resources":2,"total_resources":2,"published_resources":2,"pending_resources":0,
                    "states_and_dc_covered":1,"mapped_breakdown":{"category":[{"label":"jobs","count":2}],"state":[{"label":"IL","count":2}]}})
            if u.path=="/api/v2/resources/state-coverage":
                return r.fulfill(json={"states":[{"state":"IL","count":2}],"cost_counts":{"all":2,"free":0,"paid":0,"copay":0,"unknown":2}})
            if u.path.endswith("/analytics/config"):return r.fulfill(json={"enabled":False})
            if u.path=="/api/v2/resources/public-detail/123":
                return r.fulfill(json={"id":123,"title":"Synthetic office","category":"jobs","status":"published","address":"100 Fixture Road","city":"Fixture","state":"IL","zip":"60074","phone":"847-555-0100","lat":42.1,"lng":-88,"source_name":"Fixture","source_url":"https://example.invalid/source","source_record_id":"qa-fixture","url":"https://example.invalid"})
            if u.path.startswith("/api/"):return r.fulfill(status=404,body="not required by this fixture")
            aliases={"/community-reviews":"reviews.html","/professional-reviews":"reviews.html","/statistics":"statistics.html"}
            f=ROOT/"web/helpmap"/aliases.get(u.path,u.path.removeprefix("/web/helpmap/").lstrip("/"))
            headers={"Content-Security-Policy":STRICT_CSP} if f.suffix==".html" and f.name!="index.html" else {}
            return r.fulfill(path=f,content_type=mimetypes.guess_type(f)[0] or "application/octet-stream",headers=headers) if f.is_file() else r.fulfill(status=404,body="fixture asset unavailable")
        ctx.route("**/*",route)
        page.goto(MAP_ENTRY,wait_until="domcontentloaded")
        check_theme(page,"dark")
        expect(page.locator("#themeToggle")).to_have_accessible_name("Switch to light theme")
        page.wait_for_function("baseTiles._url.includes('alidade_smooth_dark')")
        # Both controls reachable, relative order, no overlap with Nearby.
        near=page.locator("#locateBtn").bounding_box();theme=page.locator("#themeToggle").bounding_box()
        assert theme and near and theme["y"]>=near["y"]+near["height"] and theme["height"]>=44,(near,theme)
        if profile=="iphone14":assert abs(near["x"]+near["width"]-theme["x"]-theme["width"])<=2
        fav_key="helpmap.favorites.jobcorps.v1"
        before=page.evaluate("(k)=>localStorage.getItem(k)",fav_key)
        page.locator("#themeToggle").click();check_theme(page,"light")
        expect(page.locator("#themeToggle")).to_have_text("Dark");expect(page.locator("#map")).to_have_attribute("data-basemap","light")
        assert page.evaluate("localStorage.getItem('helpmap-basemap-v1')")=="light"
        assert page.evaluate("(k)=>localStorage.getItem(k)",fav_key)==before
        page.wait_for_function("baseTiles._url.includes('alidade_bright')")
        if page.locator("#resourceSidebar").get_attribute("data-drawer-position")=="peek":page.locator("#sidebarToggle").click()
        for sel in ("#themeToggle","#locateBtn","#findResources","#resetFilters",".category-btn","#stateInput","#aboutHelpMap > summary"):
            check_pair(page,sel)
        page.locator("#aboutHelpMap > summary").click()
        expect(page.locator("#aboutHelpMap")).to_have_attribute("open","")
        check_pair(page,".hm-footer-panel p")
        expect(page.locator("#mapBasemap")).to_have_value("light")
        page.locator("#mapBasemap").select_option("dark");check_theme(page,"dark")
        expect(page.locator("#aboutHelpMap")).to_have_attribute("open","")
        page.locator("#mapBasemap").select_option("light");check_theme(page,"light")
        # Real outside click in the main drawer should dismiss without cancelling it.
        (page.locator(".title-row h1").tap() if profile=="iphone14" else page.locator(".title-row h1").click())
        expect(page.locator("#aboutHelpMap")).not_to_have_attribute("open","")
        if page.locator("#resourceSidebar").get_attribute("data-drawer-position")=="peek":page.locator("#sidebarToggle").click()
        page.locator("#aboutHelpMap > summary").click()
        expect(page.locator("#aboutHelpMap a[href='/community-reviews']")).to_be_visible()
        page.locator("#aboutHelpMap a[href='/community-reviews']").click()
        check_theme(page,"light");check_pair(page,"header h1")
        assert page.url.endswith("/community-reviews")
        page.go_back();check_theme(page,"light")
        page.reload();check_theme(page,"light")
        # Existing map entry with exact detail renderer; synthetic listing only.
        page.evaluate("""()=>showDetail({id:123,name:"Synthetic office",type:"jobs",category:"jobs",status:"published",address:"100 Fixture Road",city:"Fixture",state:"IL",zip:"60074",lat:42.1,lng:-88,phone:"847-555-0100",website:"https://example.invalid",source:"Fixture",sourceUrl:"https://example.invalid/source"})""")
        expect(page.locator("#resourceDetailTitle")).to_have_text("Synthetic office")
        check_pair(page,"#resourceDetailTitle")
        check_pair(page,"#detailCard .hm-address-text")
        page.locator("#detailCard .detail-back").click()
        if a.screenshots:
            a.screenshots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(a.screenshots/f"{a.engine}-{profile}-light-map.png"))
        public=("resource.html?id=123","favorites.html","services.html","statistics.html","reviews.html","partnership.html","impact.html","roadmap.html")
        for f in public:
            page.goto(BASE+"/web/helpmap/"+f,wait_until="domcontentloaded");check_theme(page,"light")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(profile,f)
            assert page.evaluate("window.__themeScriptCspErrors===0"),(profile,f,"CSP script error")
            if f.startswith("resource.html"):
                expect(page.locator("#resourcePageTitle")).to_have_text("Synthetic office")
                check_pair(page,"#resourcePageTitle")
                check_pair(page,"#resourceAddress .hm-address-text")
        page.goto(MAP_ENTRY,wait_until="domcontentloaded");check_theme(page,"light")
        page.locator("#themeToggle").click();check_theme(page,"dark")
        page.reload();check_theme(page,"dark")
        assert not errors,errors
        ctx.close()
        print("PASS",a.engine,profile,"map entry, theme geometry, contrast, About click, navigation, eight public pages, map detail and persistence")
    browser.close()
