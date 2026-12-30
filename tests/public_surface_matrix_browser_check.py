"""Offline regression matrix. Actual templates, synthetic aggregate/provider data only.
No live traffic; no submit, telemetry, external navigation, or user records.
Run after hosted static assets have been checked out; optional focused screenshots.
"""
import argparse,json,mimetypes,re
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import expect,sync_playwright
ROOT=Path(__file__).resolve().parents[1]
BASE="https://helpmap-surface-fixture.invalid"
CSP="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'"
PAGES=("resource.html?id=123","favorites.html","services.html","statistics.html","reviews.html","partnership.html","impact.html","roadmap.html")
LOCALES=("en","es","uk","ru")
PROFILES={"iphone14":{"width":390,"height":844},"small":{"width":320,"height":568},"desktop":{"width":1440,"height":900}}
CATEGORIES={123:"jobs",124:"education",125:"legal",126:"medical",127:"benefits",128:"utility",129:"wic"}
def fixture(i):
 return {"id":i,"title":"Synthetic public office","category":CATEGORIES[i],"status":"published","address":"100 Fixture Road","city":"Fixture","state":"IL","zip":"60074","phone":"847-555-0100","lat":42.1,"lng":-88,"source_name":"Fixture","source_url":"https://example.invalid/source","source_record_id":"qa-fixture-"+str(i),"url":"https://example.invalid"}
def route_request(route):
 url=urlparse(route.request.url);path=url.path
 if url.scheme!="https" or url.netloc!=urlparse(BASE).netloc:return route.abort()
 if route.request.method!="GET":return route.abort()
 if path.startswith("/api/v2/resources/public-detail/"):
  key=path.rsplit("/",1)[-1]
  if key.isdigit() and int(key) in CATEGORIES:return route.fulfill(json=fixture(int(key)))
  if key=="130":return route.fulfill(json={**fixture(123),"id":130,"confidential":True})
  return route.fulfill(status=404,json={"detail":"not found"})
 if path=="/api/v2/statistics":return route.fulfill(json={"scope":"published","mapped_resources":2,"total_resources":2,"published_resources":2,"pending_resources":0,"states_and_dc_covered":1,"mapped_breakdown":{"state":[{"label":"IL","count":2}],"category":[{"label":"jobs","count":2}]},"breakdown":{"state":[{"label":"IL","count":2}],"category":[{"label":"jobs","count":2}],"source":[],"field":[]}})
 if path.endswith("/config"):return route.fulfill(json={"enabled":False})
 if path.startswith("/api/"):return route.fulfill(status=404,json={})
 alias={"/community-reviews":"reviews.html","/professional-reviews":"reviews.html","/statistics":"statistics.html","/services":"services.html","/partner":"partnership.html"}
 rel=alias.get(path,path.removeprefix("/web/helpmap/").lstrip("/"))
 directory=ROOT/"web/helpmap";file=(directory/rel).resolve()
 if directory.resolve() not in file.parents or not file.is_file():return route.fulfill(status=404,body="fixture asset unavailable")
 hdr={"Content-Security-Policy":CSP} if file.suffix==".html" else {}
 return route.fulfill(path=file,content_type=mimetypes.guess_type(file)[0] or "application/octet-stream",headers=hdr)
# Alpha-composite actual DOM background layers, not arbitrary CSS hex guesses.
PAINT="""e=>{
 const rgba=s=>{const m=s.match(/[\\d.]+/g);return m&&m.length>=3?[+m[0],+m[1],+m[2],m.length===4?+m[3]:1]:[0,0,0,0]};
 let n=e,layers=[],opacity=1;while(n){const s=getComputedStyle(n);opacity*=Number(s.opacity);const c=rgba(s.backgroundColor);if(c[3])layers.push(c);if(c[3]===1)break;n=n.parentElement}
 const over=(a,b)=>a.slice(0,3).map((v,i)=>v*a[3]+b[i]*(1-a[3]));let bg=[255,255,255];for(const c of layers.reverse())bg=over(c,bg);
 const fg=over(rgba(getComputedStyle(e).color),bg);
 const lum=rgb=>rgb.map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4).reduce((v,x,i)=>v+x*[.2126,.7152,.0722][i],0);
 const a=lum(fg),b=lum(bg);
 return {contrast:(Math.max(a,b)+.05)/(Math.min(a,b)+.05),opacity};
}"""
def check_header(page,profile,label):
 back=page.locator(".hm-nav-back").first
 expect(back).to_be_visible()
 assert back.evaluate("e=>{const u=new URL(e.href);return u.origin===location.origin&&['/','/web/helpmap/index.html'].includes(u.pathname)&&!u.search&&!u.hash}"),label
 assert back.locator("svg.hm-nav-icon").count()==1,label
 assert back.evaluate("e=>e.textContent.trim().length>0"),label
 language=page.locator("#helpmapLanguage")
 controls=[back]+([language] if language.count() else [])
 if language.count():
  expect(language).to_have_count(1)
  assert language.evaluate("e=>e.labels.length>0 || !!e.getAttribute('aria-label')"),label
 rects=[]
 for control in controls:
  control.scroll_into_view_if_needed()
  rect=control.bounding_box()
  assert rect and min(rect["width"],rect["height"])>=44,(label,rect)
  assert control.evaluate("""e=>{const r=e.getBoundingClientRect();const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!hit&&e.contains(hit)}"""),label
  paint=control.evaluate(PAINT);assert paint["contrast"]>=4.5 and paint["opacity"]==1,(label,paint)
  rects.append(rect)
 if len(rects)==2:
  a,b=rects
  gap=max(b["x"]-a["x"]-a["width"],a["x"]-b["x"]-b["width"],b["y"]-a["y"]-a["height"],a["y"]-b["y"]-b["height"])
  assert gap>=8 if profile!="desktop" else gap>=0,(label,gap)
 assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),(label,page.evaluate("""()=>({
    viewport:innerWidth,scrollWidth:document.documentElement.scrollWidth,
    offenders:[...document.querySelectorAll('body *')].map(e=>({e,r:e.getBoundingClientRect()}))
      .filter(({r})=>r.width>0&&(r.right>innerWidth+1||r.left<-1))
      .slice(0,12).map(({e,r})=>({tag:e.tagName,id:e.id||null,left:Math.round(r.left),right:Math.round(r.right),width:Math.round(r.width)})),
    intrinsic:[...document.querySelectorAll('body *')].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+1)
      .slice(0,12).map(e=>({tag:e.tagName,id:e.id||null,scroll:e.scrollWidth,client:e.clientWidth,overflow:getComputedStyle(e).overflowX,wrap:getComputedStyle(e).overflowWrap})),
    textOverflow:(()=>{const out=[],walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),range=document.createRange();
      while(walker.nextNode()&&out.length<12){const node=walker.currentNode;if(!node.textContent.trim())continue;
        range.selectNodeContents(node);for(const r of range.getClientRects())if(r.width>0&&(r.right>innerWidth+1||r.left<-1)){
          const e=node.parentElement;out.push({tag:e.tagName,id:e.id||null,left:Math.round(r.left),right:Math.round(r.right),width:Math.round(r.width)});break;}}
      return out})()
  })"""))
 # Keyboard mode and actual :focus-visible ring, no click/navigation.
 page.keyboard.press("Tab")
 back.focus()
 assert back.evaluate("""e=>{const s=getComputedStyle(e);return document.activeElement===e&&e.matches(':focus-visible')&&s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>=2}"""),label
 assert back.evaluate("e=>parseFloat(getComputedStyle(e).borderRadius)>=8"),label
def check_card(page,label):
 expect(page.locator("#resourcePage")).to_be_visible()
 expect(page.locator("#resourcePageTitle")).to_have_text("Synthetic public office")
 for selector in ("#resourceShare","#resourceFavoriteAction button","#resourceAddress .hm-map-actions .hm-map-google","#resourceAddress .hm-map-actions .hm-map-apple","#resourceCopy"):
  control=page.locator(selector);expect(control).to_have_count(1);expect(control).to_be_visible()
  control.scroll_into_view_if_needed();r=control.bounding_box()
  assert r and min(r["width"],r["height"])>=44,(label,selector,r)
  assert control.evaluate("""e=>{const r=e.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!hit&&e.contains(hit)}"""),(label,selector)
 for selector in ("#resourceShare","#resourceFavoriteAction button"):
  assert page.locator(selector).evaluate("e=>parseFloat(getComputedStyle(e).borderRadius)>=8"),(label,selector)
 expect(page.locator("#resourceAddress button.hm-address-text")).to_have_count(1)
 assert page.locator("#resourceOpeningHours").evaluate("e=>!e.textContent.trim() || !e.getClientRects().length || [...e.children].every(c=>c.hidden)"),label
 # Unknown hours stay hidden; exact public link carries only ID, never address.
 assert re.search(r"/web/helpmap/resource\.html\?id=\d+$",page.locator("#resourcePublicLink").input_value()),label
def run(args):
 pages=list(PAGES)
 about=(ROOT/"web/helpmap/about.html").exists()
 if args.require_about and not about:raise AssertionError("ABOUT_REQUIRED_MISSING")
 if about:pages.append("about.html")
 completed=0
 with sync_playwright() as pw:
  browser=getattr(pw,args.engine).launch()
  for profile in args.profiles:
   ctx=browser.new_context(viewport=PROFILES[profile],locale="en-US",reduced_motion="reduce",service_workers="block")
   ctx.route("**/*",route_request)
   page=ctx.new_page()
   page.add_init_script("""(()=>{window.__surfaceCsp=0;document.addEventListener('securitypolicyviolation',e=>{if(e.effectiveDirective.startsWith('script-src'))window.__surfaceCsp++;})})()""")
   page_errors=[];page.on("pageerror",lambda e:page_errors.append(type(e).__name__))
   for theme in ("dark","light"):
    for path in pages:
     url=BASE+"/web/helpmap/"+path+("&" if "?" in path else "?")+"mapStyle="+theme
     page.goto(url,wait_until="domcontentloaded")
     expect(page.locator("html")).to_have_attribute("data-hm-theme",theme)
     expect(page.locator("h1").first).to_be_visible()
     for locale in LOCALES:
      selector=page.locator("#helpmapLanguage")
      if selector.count():selector.select_option(locale)
      else:page.evaluate("l=>window.HelpMapI18n.setLanguage(l)",locale)
      expect(page.locator("html")).to_have_attribute("lang",locale)
      assert page.evaluate("window.__surfaceCsp===0"),(profile,theme,path,locale)
      label=(profile,theme,path,locale)
      if path=="services.html":
       category=page.locator("#directory-category")
       expected_categories=json.loads((ROOT/"web/helpmap/data/directories.json").read_text())["categories"]
       expect(category.locator("option")).to_have_count(len(expected_categories)+1)
       # A long translated choice must remain usable inside its actual panel.
       category.select_option("disability")
       expect(category).to_have_value("disability")
       if locale=="es":
        expect(category.locator("option:checked")).to_have_text("Servicios para personas con discapacidad")
       if profile!="desktop":
        category.scroll_into_view_if_needed()
        assert category.evaluate("""e=>{const a=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect(),hit=document.elementFromPoint(a.x+a.width/2,a.y+a.height/2);return a.width>=44&&a.height>=44&&a.left>=p.left-1&&a.right<=p.right+1&&!!hit&&e.contains(hit)}"""),(label,"directory picker out of bounds")
       category.select_option("")
       expect(category).to_have_value("")
      if path=="reviews.html":
       heading=page.locator("#reviewHeading")
       if locale=="es":expect(heading).to_have_text("Reseñas de la comunidad y de expertos independientes")
       # Verify actual rendered text, not just the H1 border box (which fits
       # even when the unbreakable Spanish word escapes the panel).
       assert heading.evaluate("""e=>{const box=e.getBoundingClientRect(),range=document.createRange();range.selectNodeContents(e);const rects=[...range.getClientRects()];return rects.length>0&&rects.every(r=>r.left>=box.left-1&&r.right<=box.right+1)}"""),(label,"review heading text out of bounds")
       if profile=="small" and locale=="es":
        assert heading.evaluate("""e=>{const old=e.style.overflowWrap;try{e.style.overflowWrap='normal';const box=e.getBoundingClientRect(),r=document.createRange();r.selectNodeContents(e);return [...r.getClientRects()].some(x=>x.right>box.right+1)}finally{e.style.overflowWrap=old}}"""),(label,"long-word mutation did not exercise former overflow")
      check_header(page,profile,label)
      if path.startswith("resource.html"):check_card(page,label)
      if path=="about.html":
       expect(page.locator("#aboutTotal")).to_have_text("2")
       expect(page.locator("#aboutSettings")).to_have_attribute("href","./index.html#mapSettings")
       expect(page.locator("#map")).to_have_count(0)
      completed+=1
     if args.screenshots and profile=="iphone14" and path in ("resource.html?id=123","statistics.html","about.html"):
      args.screenshots.mkdir(parents=True,exist_ok=True)
      page.screenshot(path=str(args.screenshots/f"{args.engine}-{theme}-{path.split('?')[0]}.png"))
    # Distinct synthetic safe cohorts exercise the actual standalone rendering
    # policy. No repetitive per-live-point calls; 7 different category fixtures.
    if profile=="iphone14":
     for key in list(CATEGORIES)[1:]:
      page.goto(BASE+f"/web/helpmap/resource.html?id={key}&mapStyle={theme}",wait_until="domcontentloaded")
      check_card(page,(profile,theme,CATEGORIES[key]))
      assert page.evaluate("window.__surfaceCsp===0"),(profile,theme,CATEGORIES[key],"CSP violation")
     with page.expect_response(lambda response:response.url==BASE+"/api/v2/resources/public-detail/130") as guarded:
      page.goto(BASE+f"/web/helpmap/resource.html?id=130&mapStyle={theme}",wait_until="domcontentloaded")
     assert guarded.value.status==200 and guarded.value.json().get("confidential") is True
     expect(page.locator("#resourcePageStatus")).to_have_text(page.evaluate("HelpMapI18n.t('shareUnavailable')"))
     expect(page.locator("#resourcePage")).to_be_hidden()
     expect(page.locator("#resourcePageStatus")).to_be_visible()
     expect(page.locator("#resourceFavoriteAction button")).to_have_count(0)
     expect(page.locator("#resourceAddress .hm-map-actions a")).to_have_count(0)
     assert page.evaluate("window.__surfaceCsp===0"),(profile,theme,"protected CSP violation")
   assert not page_errors,(profile,page_errors)
   # Final harmless offline mutation proves the monitor and the fixture policy
   # actually reject inline scripts. Never lower the earlier zero-violation gate.
   assert page.evaluate("window.__surfaceCsp===0"),(profile,"pre-probe violation")
   page.evaluate("""()=>{const marker=document.createElement('script');marker.textContent='window.__surfaceCspProbe=true';document.head.append(marker);marker.remove();}""")
   page.wait_for_function("window.__surfaceCsp>0",timeout=5000)
   assert page.evaluate("window.__surfaceCspProbe===undefined"),(profile,"inline script executed")
   ctx.close()
  browser.close()
 print(json.dumps({"engine":args.engine,"surface_locale_theme_checks":completed,"profiles":args.profiles,"about_included":about,"privacy":"synthetic only"},separators=(",",":")))
if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--engine",choices=["chromium","webkit"],default="chromium")
 parser.add_argument("--profiles",nargs="+",choices=list(PROFILES),default=["iphone14","small"])
 parser.add_argument("--require-about",action="store_true");parser.add_argument("--screenshots",type=Path)
 run(parser.parse_args())
