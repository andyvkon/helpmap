"""Offline full map entry + public pages theme smoke in Chromium/WebKit.
Only local static repository assets + pinned Leaflet + synthetic responses.
No live site, credentials, real resource or telemetry access."""
import argparse,hashlib,mimetypes,re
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
# CSS background alpha composited over extreme/representative map tiles (not
# assumed opaque). Disabled UI remains legible rather than relying on opacity.
def rgba(value):
    import re
    nums=[float(v) for v in re.findall(r'[0-9]+(?:\.[0-9]+)?',value)]
    assert len(nums) in (3,4),(value,nums)
    return (*nums[:3],nums[3] if len(nums)==4 else 1.)
def rgb_css(values):return "rgb("+",".join(str(round(v)) for v in values)+")"
def over(top,bottom):
    return tuple(top[i]*top[3]+bottom[i]*(1-top[3]) for i in range(3))
TILE_COLORS=((0,0,0),(255,255,255),(197,218,193),(178,209,228),(112,116,126))
def settle_paint(page):
    # The existing reduced-motion CSS sets transition-duration:.01s on all
    # elements, including controls whose transition-property defaults to all.
    # Force actual control style once, then allow two rendering frames. Never
    # retry until a desired color happens to appear; assert the exact paint below.
    page.evaluate("""async()=>{
      const selectors='#themeToggle,#locateBtn,#stagingHistoryBadge,#stagingHistoryToggle,#stagingHistoryDismiss,.leaflet-control-zoom a,#findResources,#searchCity,.category-btn';
      for(const node of document.querySelectorAll(selectors))void getComputedStyle(node).backgroundColor;
      await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
    }""")
def check_visual_pair(page,sel):
    data=page.locator(sel).first.evaluate("""node=>{
      const fg=getComputedStyle(node);let n=node;const layers=[];let opacity=1;
      while(n){const s=getComputedStyle(n);opacity*=Number(s.opacity);
      if(layers.length===0||rgbaNonzero(s.backgroundColor))layers.push(s.backgroundColor);
      if(s.backgroundColor.startsWith('rgb('))break;n=n.parentElement;}
      function rgbaNonzero(x){return x!=='rgba(0, 0, 0, 0)'&&x!=='transparent';}
      return {fg:fg.color,layers,opacity,stroke:fg.borderColor};
    }""")
    assert data["opacity"]==1,(sel,data)
    ratios=[]
    for tile in TILE_COLORS:
        bg=tile
        for layer in reversed(data["layers"]):bg=over(rgba(layer),bg)
        fg=over(rgba(data["fg"]),bg)
        ratios.append(contrast(rgb_css(fg),rgb_css(bg)))
    assert min(ratios)>=4.5,(sel,ratios,data)
    return min(ratios)
def check_map_refinement(page):
    # Real initial state: city input/arrow are disabled until a state is chosen.
    expect(page.locator("#searchCity")).to_be_disabled()
    expect(page.locator("#cityDrop")).to_be_disabled()
    for sel in ("#stateFieldLabel","#cityFieldLabel","#cityFieldLabel span:last-child",
                "#stateDrop","#cityDrop","#searchCity","#findResources",
                ".category-btn:not(.active) .category-label",".category-btn.active .category-label"):
        check_visual_pair(page,sel)
    # The arrow is positioned over its sibling input; use the real painted
    # input fill, not its transparent button's parent background.
    for arrow,field in (("#stateDrop","#stateInput"),("#cityDrop","#searchCity")):
        pair=page.locator(arrow).evaluate("""(e,field)=>[getComputedStyle(e).color,
            getComputedStyle(document.querySelector(field)).backgroundColor]""",field)
        assert contrast(*pair)>=4.5,(arrow,pair)
    # Actual rendered count and icon paint, not just the category text.
    expect(page.locator(".category-btn[data-type='jobs'] .hm-category-count")).to_have_text("2")
    check_visual_pair(page,".category-btn[data-type='jobs'] .hm-category-count")
    check_visual_pair(page,".category-btn[data-type='food'] .hm-category-count")
    for sel in (".category-btn.active",".category-btn:not(.active)"):
        icon=page.locator(sel).first.evaluate("""e=>[getComputedStyle(e.querySelector('.cat-icon svg path')).fill,
          getComputedStyle(e.querySelector('.cat-icon')).backgroundColor]""")
        assert contrast(*icon)>=3,(sel,icon)
    selected=page.locator(".category-btn.active").first
    ordinary=page.locator(".category-btn:not(.active)").first
    expect(selected).to_have_attribute("aria-pressed","true")
    expect(ordinary).to_have_attribute("aria-pressed","false")
    # A 3px extra inset stroke marks selection, independent of fill color.
    assert selected.evaluate("e=>getComputedStyle(e).boxShadow.split('inset').length===3")
    assert ordinary.evaluate("e=>getComputedStyle(e).boxShadow.split('inset').length===2")
    # Native disabled input placeholder has its own actual computed paint.
    placeholder=page.locator("#searchCity").evaluate("""e=>[getComputedStyle(e,'::placeholder').color,
        getComputedStyle(e,'::placeholder').opacity,getComputedStyle(e).backgroundColor]""")
    assert float(placeholder[1])==1 and contrast(placeholder[0],placeholder[2])>=4.5,placeholder
    assert page.locator("#searchCity").evaluate("""e=>getComputedStyle(e).webkitTextFillColor===getComputedStyle(e).color""")
    button=page.locator("#findResources")
    enabled=button.is_enabled()
    try:
        button.evaluate("e=>e.disabled=true")
        settle_paint(page)
        check_visual_pair(page,"#findResources")
    finally:
        button.evaluate("(e,enabled)=>e.disabled=!enabled",enabled)
        settle_paint(page)
    # Borders are intentional inset strokes (do not resize the tile grid).
    for sel in (".category-btn:not(.active)",".category-btn.active","#findResources"):
        paint=page.locator(sel).first.evaluate("""e=>[getComputedStyle(e).boxShadow,getComputedStyle(e).backgroundColor]""")
        import re
        match=re.search(r'rgba?\([^)]*\)',paint[0])
        assert "inset" in paint[0] and match and contrast(match.group(),paint[1])>=3,(sel,paint)
def check_map_overlay_refinement(page):
    # Standalone overlays are translucent; explicitly compose only their own
    # painted layers over five underlying tile colors, not document paper.
    for sel,owner in (("#themeToggle","#themeToggle"),("#locateBtn","#locateBtn"),
                      ("#stagingHistoryToggle","#stagingHistoryBadge"),("#stagingHistoryDismiss","#stagingHistoryBadge"),
                      (".leaflet-control-zoom-in",".leaflet-control-zoom-in"),(".leaflet-control-zoom-out",".leaflet-control-zoom-out")):
        data=page.locator(sel).first.evaluate("""(e,owner)=>({fg:getComputedStyle(e).color,
          bg:getComputedStyle(document.querySelector(owner)).backgroundColor,
          opacity:Number(getComputedStyle(e).opacity)})""",owner)
        if sel=="#themeToggle":
            assert rgba(data["fg"])==(38.,62.,80.,1.) and rgba(data["bg"])==(230.,238.,242.,.96),(sel,data)
        assert data["opacity"]==1 and .9<=rgba(data["bg"])[3]<1,(sel,data)
        ratios=[]
        for tile in TILE_COLORS:
            bg=over(rgba(data["bg"]),tile)
            ratios.append(contrast(rgb_css(over(rgba(data["fg"]),bg)),rgb_css(bg)))
        assert min(ratios)>=4.5,(sel,ratios,data)
    nearby=page.locator("#locateBtn")
    enabled=nearby.is_enabled()
    try:
        nearby.evaluate("e=>e.disabled=true")
        settle_paint(page)
        data=nearby.evaluate("""e=>[getComputedStyle(e).color,getComputedStyle(e).backgroundColor,Number(getComputedStyle(e).opacity)]""")
        assert data[2]==1 and min(contrast(data[0],rgb_css(over(rgba(data[1]),tile))) for tile in TILE_COLORS)>=4.5,data
    finally:
        nearby.evaluate("(e,enabled)=>e.disabled=!enabled",enabled)
        settle_paint(page)
    zoom=page.locator(".leaflet-control-zoom-in")
    was_disabled=zoom.evaluate("e=>e.classList.contains('leaflet-disabled')")
    try:
        zoom.evaluate("e=>e.classList.add('leaflet-disabled')")
        settle_paint(page)
        data=zoom.evaluate("""e=>[getComputedStyle(e).color,getComputedStyle(e).backgroundColor,Number(getComputedStyle(e).opacity)]""")
        assert data[2]==1 and min(contrast(data[0],rgb_css(over(rgba(data[1]),tile))) for tile in TILE_COLORS)>=4.5,data
    finally:
        zoom.evaluate("(e,v)=>e.classList.toggle('leaflet-disabled',v)",was_disabled)
        settle_paint(page)
DARK_PALETTE_SELECTORS=("#stateFieldLabel","#cityFieldLabel","#stateDrop","#cityDrop","#stateInput","#searchCity",
    "#findResources",".category-btn.active",".category-btn:not(.active)",".cat-icon","#themeToggle","#locateBtn",
    "#stagingHistoryBadge","#stagingHistoryToggle",".leaflet-control-zoom-in")
def dark_palette(page):
    # Compare actual computed styles in the original theme, including disabled
    # input and selected tile, across a real light→dark reload. Ignore geometry
    # or dynamic counts; every listed paint value should be unchanged.
    return page.evaluate("""selectors=>Object.fromEntries(selectors.map(sel=>{
      const n=document.querySelector(sel);if(!n)throw Error('Missing palette control '+sel);
      const s=getComputedStyle(n);return [sel,[s.color,s.backgroundColor,s.backgroundImage,s.borderColor,s.boxShadow,s.opacity,s.fontWeight,s.webkitTextFillColor]];
    }))""",DARK_PALETTE_SELECTORS)
def check_theme(page,kind):
    expect(page.locator("html")).to_have_attribute("data-hm-theme",kind)
    assert page.evaluate("getComputedStyle(document.documentElement).colorScheme")==kind
    settle_paint(page)
def check_public_nav_spacing(page,profile,name):
    if profile!="iphone14":return
    result=page.evaluate("""()=>{
      const page=document.documentElement.dataset.hmPage;
      const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height}};
      const controls=[...document.querySelectorAll('.hm-nav-back,#helpmapLanguage')].filter(e=>e.getClientRects().length).map(rect);
      const b=document.querySelector('.hm-nav-back'),s=document.getElementById('helpmapLanguage');
      const br=b&&rect(b),sr=s&&rect(s);
      const row=(page==='statistics'||page==='services')&&b.nextElementSibling;
      const adjacent=row?row.getBoundingClientRect().top-br.bottom:null;
      const navs=[...document.querySelectorAll('header nav,main > nav')].map(n=>[...n.children].filter(x=>x.matches('.hm-nav-link,#helpmapLanguage,label[for=helpmapLanguage]')).map(rect));
      const gap=(a,b)=>Math.max(b.x-a.right,a.x-b.right,b.y-a.bottom,a.y-b.bottom);
      const pair=br&&sr?gap(br,sr):null;
      return {page,controls,adjacent,pair,navs:navs.map(group=>group.slice(1).map((r,i)=>gap(group[i],r))),overflow:document.documentElement.scrollWidth>innerWidth+1};
    }""")
    assert result["controls"] and all(r["height"]>=44 and r["width"]>=44 for r in result["controls"]),(name,result)
    assert not result["overflow"],(name,result)
    if result["adjacent"] is not None:assert 8<=result["adjacent"]<=12,(name,result)
    if result["pair"] is not None:assert result["pair"]>=8,(name,result)
    assert all(g>=8 for row in result["navs"] for g in row),(name,result)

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
            aliases={"/community-reviews":"reviews.html","/professional-reviews":"reviews.html","/statistics":"statistics.html","/partner":"partnership.html"}
            f=ROOT/"web/helpmap"/aliases.get(u.path,u.path.removeprefix("/web/helpmap/").lstrip("/"))
            headers={"Content-Security-Policy":STRICT_CSP} if f.suffix==".html" and f.name!="index.html" else {}
            return r.fulfill(path=f,content_type=mimetypes.guess_type(f)[0] or "application/octet-stream",headers=headers) if f.is_file() else r.fulfill(status=404,body="fixture asset unavailable")
        ctx.route("**/*",route)
        page.goto(MAP_ENTRY,wait_until="domcontentloaded")
        check_theme(page,"dark")
        expect(page.locator("#themeToggle")).to_have_accessible_name("Switch to light theme")
        page.wait_for_function("baseTiles._url.includes('alidade_smooth_dark')")
        expect(page.locator(".category-btn[data-type='jobs'] .hm-category-count")).to_have_text("2")
        page.mouse.move(1,1)
        original_dark=dark_palette(page)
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
        # A staging-only badge is normally hidden on the synthetic origin;
        # show its existing UI for this fixture capture, then restore its state.
        badge=page.locator("#stagingHistoryBadge")
        badge_hidden=badge.evaluate("e=>e.hidden")
        badge.evaluate("e=>e.hidden=false")
        if a.screenshots:
            a.screenshots.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=str(a.screenshots/f"{a.engine}-{profile}-map-controls.png"))
        badge.evaluate("(e,v)=>e.hidden=v",badge_hidden)
        if page.locator("#resourceSidebar").get_attribute("data-drawer-position")=="peek":page.locator("#sidebarToggle").click()
        if a.screenshots:
            page.screenshot(path=str(a.screenshots/f"{a.engine}-{profile}-search-refinement.png"))
        # Both captures precede the added acceptance assertions so the exact
        # unpatched baseline can be captured, then fail as expected.
        settle_paint(page)
        check_map_overlay_refinement(page)
        check_map_refinement(page)
        # Actual native disclosures; no additional map locations.
        prior_selection=page.evaluate("[...selectedCategories]")
        for category,panel_id,key_count,link_count in (
            ("legal","legalReferralLinks",8,3),
            ("financial","financialReferralLinks",21,9),
            ("jobs","employmentReferralLinks",14,6)):
            referral=page.locator("#"+panel_id)
            page.evaluate("setCategories([], {deferCoverage:true})")
            expect(referral).to_be_hidden()
            page.evaluate("category=>setCategories([category], {deferCoverage:true})",category)
            expect(referral).to_be_visible()
            assert not referral.evaluate("e=>e.open")
            summary=referral.locator("summary")
            summary.click()
            expect(referral).to_have_attribute("open","")
            assert referral.locator("a").count()==link_count
            if category=="jobs":
                # Browser-level scope check; synthetic local state, no network or search.
                calendar=referral.locator("#employmentIllinoisCalendar")
                scope=page.evaluate("({searchMode,selectedState,searchCenter})")
                try:
                    for mode,state,center,visible in (
                        ("state","IL",None,True),("state","IN",None,False),
                        ("zip",None,{"state":"IL"},True),("zip",None,None,False),
                        ("city",None,{"state":"IL"},True),("near-me","IL",{"state":"IL"},False),
                        ("overview",None,None,False)):
                        page.evaluate("s=>{searchMode=s[0];selectedState=s[1];searchCenter=s[2];renderMedicalEligibilityReferrals()}",[mode,state,center])
                        assert calendar.is_visible()==visible,(mode,state,center)
                    assert calendar.locator("a").get_attribute("href")=="https://apps.illinoisworknet.com/Calendar/Home/Index/1?lwia=0"
                finally:
                    page.evaluate("s=>{searchMode=s.searchMode;selectedState=s.selectedState;searchCenter=s.searchCenter;renderMedicalEligibilityReferrals()}",scope)
            if category=="financial":
                expect(referral.locator(".hm-financial-notice")).to_be_visible()
            localized={}
            for locale in ("en","es","uk","ru"):
                page.evaluate("loc=>HelpMapI18n.setLanguage(loc)",locale)
                expect(referral).to_have_attribute("open","")
                localized[locale]=referral.locator("[data-i18n]").all_text_contents()
                assert len(localized[locale])==key_count and all(x.strip() for x in localized[locale]),(category,locale)
                assert referral.locator("[data-i18n]").evaluate_all("es=>es.every(e=>e.textContent.trim()===HelpMapI18n.t(e.dataset.i18n))")
                assert referral.evaluate("e=>e.scrollWidth<=e.clientWidth+2"),(category,locale)
            assert len({tuple(strings) for strings in localized.values()})==4
            assert referral.locator("a").evaluate_all("links=>links.every(a=>a.target==='_blank' && a.rel.includes('noopener') && a.rel.includes('noreferrer') && a.referrerPolicy==='no-referrer')")
            assert page.evaluate("[...selectedCategories]")==[category]
            summary.click()
            assert not referral.evaluate("e=>e.open")
            summary.click()
            expect(referral).to_have_attribute("open","")
            page.evaluate("setCategories([], {deferCoverage:true})")
            expect(referral).to_be_hidden()
            assert not referral.evaluate("e=>e.open")
            page.evaluate("category=>setCategories([category], {deferCoverage:true})",category)
            expect(referral).to_be_visible()
            assert not referral.evaluate("e=>e.open")
        page.evaluate("HelpMapI18n.setLanguage('en')")
        page.evaluate("sel=>setCategories(sel,{deferCoverage:true})",prior_selection)
        print(f"REFERRAL_BROWSER {a.engine} {profile}: 43 localized keys, 18 links, native selection and collapse passed")
        for sel in ("#themeToggle","#locateBtn","#findResources","#resetFilters",".category-btn","#stateInput","#aboutHelpMap"):
            check_pair(page,sel)
        expect(page.locator("#mapSettings,#mapBasemap")).to_have_count(0)
        expect(page.locator("#themeToggle")).to_have_count(1)
        # Verify real mode-driven button visibility and occupied footer width.
        def check_footer():
            previous=page.evaluate("""()=>({mode:searchMode,categories:[...selectedCategories],costs:[...selectedServiceCosts]})""")
            try:
                for mode,cats,costs,footer_national in (("overview",[],[],False),("browse",[],[],True),("browse",["jobs"],[],False),("browse",[],["free"],False)):
                    page.evaluate("""([mode,cats,costs])=>{searchMode=mode;selectedCategories.splice(0,selectedCategories.length,...cats);selectedServiceCosts.splice(0,selectedServiceCosts.length,...costs);updateAreaLabel()}""",[mode,cats,costs])
                    assert page.locator("#nationalOverview").evaluate("e=>!e.hidden")==footer_national
                    assert page.locator("#categoryNationalOverview").evaluate("e=>!e.hidden")==bool(mode=="browse" and (cats or costs))
                    rows=page.locator("#helpmapFooter").evaluate("""e=>{
                        const box=e.getBoundingClientRect(),s=getComputedStyle(e);
                        return [...e.querySelectorAll(':scope > .hm-footer-row')].map(row=>{
                            const visible=[...row.children].filter(n=>!n.hidden),rects=visible.map(n=>n.getBoundingClientRect());
                            return {ids:visible.map(n=>n.id),left:rects[0].left-box.left-parseFloat(s.paddingLeft),right:box.right-rects.at(-1).right-parseFloat(s.paddingRight),widths:rects.map(r=>r.width),heights:rects.map(r=>r.height),top:Math.min(...rects.map(r=>r.top)),bottom:Math.max(...rects.map(r=>r.bottom))};
                        })
                    }""")
                    assert len(rows)==2,rows
                    assert rows[0]["ids"]==["aboutHelpMap","footerStatistics"]+(["nationalOverview"] if footer_national else []),rows
                    assert rows[1]["ids"]==["footerSupport","footerPartner"],rows
                    assert rows[1]["top"]>=rows[0]["bottom"]+2,rows
                    for data in rows:
                        assert abs(data["left"])<=2 and abs(data["right"])<=2 and max(data["widths"])-min(data["widths"])<=2 and min(data["heights"])>=44,data
                    for sel in ("#footerSupport","#footerPartner"):
                        check_pair(page,sel)
            finally:
                page.evaluate("""v=>{searchMode=v.mode;selectedCategories.splice(0,selectedCategories.length,...v.categories);selectedServiceCosts.splice(0,selectedServiceCosts.length,...v.costs);updateAreaLabel()}""",previous)
        check_footer()
        if profile=="iphone14":page.evaluate("setDrawerCollapsed(true)")
        page.locator("#themeToggle").click();check_theme(page,"dark")
        if profile=="iphone14":page.evaluate("setDrawerCollapsed(false)")
        check_footer()
        if profile=="iphone14":page.evaluate("setDrawerCollapsed(true)")
        page.locator("#themeToggle").click();check_theme(page,"light")
        if profile=="iphone14":page.evaluate("setDrawerCollapsed(false)")
        # Actual standalone link, no in-drawer overlay or unnecessary map boot.
        page.evaluate("""()=>{window.__aboutBefore={view:[map.getCenter().lat,map.getCenter().lng,map.getZoom()],mode:searchMode,
          state:selectedState,categories:[...selectedCategories],costs:[...selectedServiceCosts],count:document.getElementById('count').textContent};}""")
        about_calls=[]
        def observe_about(req):about_calls.append(urlparse(req.url).path)
        page.on("request",observe_about)
        page.locator("#aboutHelpMap").click()
        expect(page).to_have_url(re.compile(r"/web/helpmap/about\.html$"))
        check_theme(page,"light")
        expect(page.locator("h1")).to_have_text("About HelpMap")
        expect(page.locator("#aboutTotal")).to_have_text("2")
        expect(page.locator("#aboutSettings")).to_have_attribute("href","./index.html#mapSettings")
        expect(page.locator("#map")).to_have_count(0)
        assert not any("leaflet" in x or x.startswith("/api/v2/resources/") for x in about_calls),about_calls
        assert about_calls.count("/api/v2/statistics")==1,about_calls
        page.remove_listener("request",observe_about)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        check_pair(page,"#aboutPrivacyTitle")
        for locale,label in (("es","Acerca de HelpMap"),("uk","Про HelpMap"),("ru","О HelpMap"),("en","About HelpMap")):
            page.locator("#helpmapLanguage").select_option(locale)
            expect(page.locator("h1")).to_have_text(label)
            expect(page.locator("html")).to_have_attribute("lang",locale)
            expect(page.locator("#aboutTotal")).to_have_text("2")
        page.locator("#aboutBack").click()
        expect(page).to_have_url(re.compile(r"/web/helpmap/index\.html(?:#mapSettings)?$"))
        check_theme(page,"light")
        # Browser back preserves the live map when BFCache is available; the safe
        # no-referrer/evicted-page fallback loads a fresh map, no saved search data.
        assert page.evaluate("""()=>{if(!window.__aboutBefore)return true;
          const b=window.__aboutBefore,c=map.getCenter();
          return JSON.stringify(b.view)===JSON.stringify([c.lat,c.lng,map.getZoom()])&&b.mode===searchMode&&b.state===selectedState&&JSON.stringify(b.categories)===JSON.stringify(selectedCategories)&&JSON.stringify(b.costs)===JSON.stringify(selectedServiceCosts)&&b.count===document.getElementById('count').textContent;}""")
        page.locator("#aboutHelpMap").click()
        page.locator("#aboutSettings").click()
        expect(page.locator("#mapSettings,#mapBasemap")).to_have_count(0)
        expect(page.locator("#themeToggle")).to_be_focused()
        expect(page.locator("#themeToggle")).to_have_accessible_name("Switch to dark theme")
        expect(page.locator("#analytics-privacy")).to_have_count(0)
        # Actual pointer click (not a programmatic theme call) catches interception.
        page.locator("#themeToggle").click();check_theme(page,"dark")
        page.locator("#themeToggle").click();check_theme(page,"light")
        page.evaluate("setDrawerCollapsed(false)")
        page.locator("#aboutHelpMap").click()
        page.locator("#analytics-privacy summary").click()
        expect(page.locator("#analytics-privacy")).to_have_attribute("open","")
        expect(page.locator("#analytics-consent-yes")).to_be_visible()
        expect(page.locator("#analytics-consent-no")).to_be_visible()
        expect(page.locator("#analytics-consent-status")).to_be_visible()
        expect(page.locator("nav a[href='/community-reviews']").last).to_be_visible()
        page.locator("nav a[href='/community-reviews']").last.click()
        check_theme(page,"light");check_pair(page,"header h1")
        assert page.url.endswith("/community-reviews")
        page.go_back();check_theme(page,"light")
        expect(page.locator("#aboutBack")).to_be_visible()
        page.locator("#aboutBack").click()
        expect(page).to_have_url(re.compile(r"/web/helpmap/index\.html(?:#mapSettings)?$"))
        page.reload();check_theme(page,"light")
        # Support and partnership are real local navigation, not overlays.
        page.evaluate("setDrawerCollapsed(false)")
        page.locator("#footerSupport").click()
        expect(page).to_have_url(re.compile(r"/web/helpmap/about\.html#support-helpmap$"))
        expect(page.locator("#supportHeading")).to_have_text("Support the Project")
        expect(page.locator("#support-helpmap [data-i18n='supportDonationTitle']")).to_have_text("Donations")
        expect(page.locator("#support-helpmap [data-i18n='supportSponsorshipTitle']")).to_have_text("Sponsorship")
        assert page.locator("#support-helpmap").evaluate("e=>e.getBoundingClientRect().top<innerHeight && e.getBoundingClientRect().bottom>0")
        labels=[]
        for loc in ("es","uk","ru","en"):
            page.locator("#helpmapLanguage").select_option(loc)
            labels.append(page.locator("#supportHeading").inner_text())
            assert page.locator("#support-helpmap [data-i18n]").evaluate_all("es=>es.every(e=>e.textContent.trim()===HelpMapI18n.t(e.dataset.i18n))")
        assert len(set(labels))==4,labels
        page.go_back()
        expect(page).to_have_url(re.compile(r"/web/helpmap/index\.html(?:#mapSettings)?$"))
        page.evaluate("setDrawerCollapsed(false)")
        page.locator("#footerPartner").click()
        expect(page).to_have_url(re.compile(r"/partner$"))
        expect(page.locator("#partnerWays")).to_have_text("How we can collaborate")
        expect(page.locator(".hm-nav-back")).to_have_attribute("href","/web/helpmap/index.html")
        partner_labels=[]
        for loc in ("es","uk","ru","en"):
            page.locator("#helpmapLanguage").select_option(loc)
            partner_labels.append(page.locator("#partnerWays").inner_text())
        assert len(set(partner_labels))==4,partner_labels
        page.locator(".hm-nav-back").click()
        expect(page).to_have_url(re.compile(r"/web/helpmap/index\.html$"))
        check_theme(page,"light")
        # Existing map entry with exact detail renderer; synthetic listing only.
        page.evaluate("""()=>showDetail({id:123,name:"Synthetic office",type:"jobs",category:"jobs",status:"published",address:"100 Fixture Road",city:"Fixture",state:"IL",zip:"60074",lat:42.1,lng:-88,phone:"847-555-0100",website:"https://example.invalid",source:"Fixture",sourceUrl:"https://example.invalid/source"})""")
        expect(page.locator("#resourceDetailTitle")).to_have_text("Synthetic office")
        check_pair(page,"#resourceDetailTitle")
        check_pair(page,"#detailCard .hm-address-text")
        page.locator("#detailCard .detail-back").click()
        if a.screenshots:
            a.screenshots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(a.screenshots/f"{a.engine}-{profile}-light-map.png"))
        public=("about.html","resource.html?id=123","favorites.html","services.html","statistics.html","reviews.html","partnership.html","impact.html","roadmap.html")
        for f in public:
            page.goto(BASE+"/web/helpmap/"+f,wait_until="domcontentloaded");check_theme(page,"light")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(profile,f)
            assert page.evaluate("window.__themeScriptCspErrors===0"),(profile,f,"CSP script error")
            if f.startswith("resource.html"):
                expect(page.locator("#resourcePageTitle")).to_have_text("Synthetic office")
                check_pair(page,"#resourcePageTitle")
                check_pair(page,"#resourceAddress .hm-address-text")
            check_public_nav_spacing(page,profile,f+" light")
            if profile=="iphone14":
                try:
                    page.evaluate("document.documentElement.dataset.hmTheme='dark'")
                    check_theme(page,"dark")
                    check_public_nav_spacing(page,profile,f+" dark")
                finally:
                    page.evaluate("document.documentElement.dataset.hmTheme='light'")
                    check_theme(page,"light")
        page.goto(MAP_ENTRY,wait_until="domcontentloaded");check_theme(page,"light")
        page.locator("#themeToggle").click();check_theme(page,"dark")
        page.reload();check_theme(page,"dark")
        expect(page.locator(".category-btn[data-type='jobs'] .hm-category-count")).to_have_text("2")
        page.mouse.move(1,1)
        roundtrip_dark=dark_palette(page)
        assert roundtrip_dark==original_dark,(profile,original_dark,roundtrip_dark)
        assert not errors,errors
        ctx.close()
        print("PASS",a.engine,profile,"map entry, theme geometry, contrast, About click, navigation, eight public pages, map detail and persistence")
    browser.close()
