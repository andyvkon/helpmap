"""Exercise real release-history markup, CSS and script with offline staging fixtures."""
from pathlib import Path
import os
import re
import shutil
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "web/helpmap/index.html").read_text(encoding="utf-8")
styles = re.search(r"<style>(.*?)</style>", source, re.S).group(1)
assert 'id="stagingUpdates"' not in source
# Extract only the badge, panel and their script. The badge now lives beside
# Nearby Help, while the fixture supplies its own hit-test target for the map.
badge_markup = re.search(r'<div class="staging-history-badge"[^>]*>.*?</div>', source, re.S).group()
widget = badge_markup + source[source.index('  <aside class="staging-toast"'):source.index("</body>")]
fixture = "<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'><style>" + styles + "</style></head><body>" + widget + "</body></html>"
drawer_markup = """<main class="map-page"><button id="mapControl" style="position:absolute;top:10px;right:10px;z-index:900">Near Me</button><section class="sidebar is-collapsed" id="resourceSidebar" data-drawer-position="peek"><div class="title-row"><h1>HelpMap</h1><button type="button" class="sidebar-toggle" id="sidebarToggle" aria-label="Expand menu">▲</button></div></section></main>"""
drawer_fixture = fixture.replace("<body>","<body>"+drawer_markup,1)
releases = [
    {"deployed_at": f"2026-12-{19-i:02d}T20:00:00Z", "commit": str(i),
     "changes": [f"Release {i} — a confirmed update", "<b>not HTML</b>"],
     "mapped_resources": 2011-i, "published_resources": 514, "pending_resources": 1497-i}
    for i in range(12)
]

def main():
    capture=Path(os.environ["RUNNER_TEMP"])/"helpmap-mobile-fixtures" if os.getenv("RUNNER_TEMP") else None
    if capture:capture.mkdir(parents=True,exist_ok=True)
    def screenshot(page,name):
        if capture:page.screenshot(path=str(capture/("updates-drawer-"+name+"-after.png")))
    with sync_playwright() as p:
        # CI installs its pinned browser; system fallback for offline local QA.
        executable = p.chromium.executable_path
        fallback = shutil.which("chromium") if not Path(executable).is_file() else None
        browser = p.chromium.launch(headless=True, **({"executable_path": fallback} if fallback else {}))
        state = {"feed": list(releases), "drawer": False}
        requests = []
        def intercept(route):
            url = route.request.url
            if "staging-release.json" in url:
                requests.append(url)
                route.fulfill(json={"releases": state["feed"]})
            else:
                route.fulfill(content_type="text/html", body=drawer_fixture if state["drawer"] else fixture)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.route("**/*", intercept)
        context.add_init_script("window.setInterval = (fn) => { window.__releasePoll = fn; return 1; };")
        page = context.new_page()
        page.goto("https://staging.myhelpmap.com/web/helpmap/")
        toast = page.locator("#stagingToast")
        toggle = page.locator("#stagingHistoryToggle")
        history = page.locator("#stagingToastHistory")
        expect(toggle).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded","false")
        expect(toast).to_be_hidden()
        initial_badge=toggle.bounding_box()
        toggle.click()
        expect(toast).to_be_visible()
        expect(toggle).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded","true")
        expect(toggle).to_be_focused()
        assert toggle.bounding_box()==initial_badge
        # Desktop panel extends above the same unchanged pill; no overlap.
        page.wait_for_function("""()=>document.getElementById('stagingToast').getBoundingClientRect().bottom<=
          document.getElementById('stagingHistoryBadge').getBoundingClientRect().top""")
        expect(history.locator("article")).to_have_count(12)
        expect(history.locator("article").first).to_contain_text("2,011 mapped resources at update")
        expect(history.locator("article").last).to_contain_text("Release 11")
        expect(history.locator("b")).to_have_count(0)
        assert history.evaluate("(el) => el.scrollHeight > el.clientHeight")
        history.evaluate("(el) => el.scrollTop = el.scrollHeight")
        saved_scroll=history.evaluate("(el) => el.scrollTop")
        assert saved_scroll > 0
        expect(page.locator("#stagingToastClose")).to_be_in_viewport()
        # Repeated activation of the same pill collapses, never dismisses.
        toggle.click()
        expect(toast).to_be_hidden()
        expect(toggle).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded","false")
        expect(toggle).to_be_focused()
        assert toggle.bounding_box()==initial_badge
        toggle.click()
        expect(toast).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded","true")
        assert abs(history.evaluate("(el)=>el.scrollTop")-saved_scroll)<=2
        # The entire internal header (not X or scroll body) is a separate
        # native disclosure button. It preserves scroll and restores focus.
        header=page.locator("#stagingToastCollapse")
        expect(header).to_have_attribute("aria-expanded","true")
        expect(header).to_have_attribute("aria-controls","stagingToast")
        expect(header).to_have_accessible_name(re.compile(r"HelpMap updated.*Collapse updates"))
        assert header.evaluate("""el=>{const r=el.getBoundingClientRect(),x=document.querySelector('#stagingToastClose');
          return el.tagName==='BUTTON' && r.width>=44 && r.height>=44 && !el.contains(x) &&
            Math.abs(r.right-x.getBoundingClientRect().left)>=0 && r.right<=x.getBoundingClientRect().left}""")
        for lang, label in [("es","Contraer actualizaciones"),("uk","Згорнути оновлення"),("ru","Свернуть обновления"),("en","Collapse updates")]:
            page.evaluate("(lang)=>{document.documentElement.lang=lang; document.dispatchEvent(new Event('helpmap:languagechange'));}",lang)
            expect(header).to_have_accessible_name(re.compile(re.escape(label)))
        history.click()
        expect(toast).to_be_visible()
        history.evaluate("(el,top)=>el.scrollTop=top",saved_scroll)
        for key in ("Enter","Space"):
            header.focus()
            page.keyboard.press(key)
            expect(toast).to_be_hidden()
            expect(toggle).to_be_focused()
            expect(header).to_have_attribute("aria-expanded","false")
            expect(toggle).to_have_attribute("aria-expanded","false")
            toggle.click()
            expect(header).to_have_attribute("aria-expanded","true")
            assert abs(history.evaluate("(el)=>el.scrollTop")-saved_scroll)<=2
        # Escape from the still-focused pill also collapses without dismissing.
        page.keyboard.press("Escape")
        expect(toggle).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded","false")
        expect(toggle).to_be_focused()
        state["feed"] = [{"deployed_at": "2026-12-20T20:00:00Z", "commit": "next",
                          "changes": ["New update"], "mapped_resources": 2012,
                          "pending_resources": 1498, "published_resources": 514}, *releases]
        page.evaluate("window.__releasePoll()")
        expect(toggle).to_contain_text("13")
        expect(toast).to_be_hidden()
        toggle.click()
        expect(history.locator("article")).to_have_count(13)
        expect(history.locator("article").first).to_contain_text("+1 mapped since previous update")
        page.locator("#stagingToastClose").click()
        expect(toast).to_be_hidden()
        expect(toggle).to_be_hidden()
        page.evaluate("window.__releasePoll()")
        expect(toggle).to_be_hidden()
        page.reload()
        expect(toggle).to_be_visible()
        expect(toast).to_be_hidden()
        page.locator("#stagingHistoryDismiss").click()
        expect(toggle).to_be_hidden()
        page.reload()
        expect(toggle).to_be_visible()
        context.close()
        state["drawer"]=True
        mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mobile.route("**/*", intercept)
        mobile.add_init_script("window.setInterval = (fn) => { window.__releasePoll = fn; return 1; };")
        page = mobile.new_page()
        page.goto("https://staging.myhelpmap.com/web/helpmap/")
        toggle=page.locator("#stagingHistoryToggle")
        badge=page.locator("#stagingHistoryBadge")
        dismiss=page.locator("#stagingHistoryDismiss")
        toast=page.locator("#stagingToast")
        expect(toggle).to_be_visible()
        expect(toast).to_be_hidden()
        # One shared pill surface, with two distinct accessible interactive
        # areas. The unobtrusive X still has a 44-by-44 CSS-pixel target.
        assert badge.evaluate("""el=>{
            const [open,close]=el.children, outer=getComputedStyle(el), a=getComputedStyle(open), b=getComputedStyle(close);
            const r=open.getBoundingClientRect(), x=close.getBoundingClientRect();
            return el.children.length===2 && open.tagName==='BUTTON' && close.tagName==='BUTTON' &&
                outer.borderTopWidth==='1px' && outer.backgroundColor!=='rgba(0, 0, 0, 0)' &&
                a.borderTopWidth==='0px' && b.borderTopWidth==='0px' &&
                a.backgroundColor==='rgba(0, 0, 0, 0)' && b.backgroundColor==='rgba(0, 0, 0, 0)' &&
                parseFloat(b.fontSize)<=16 && x.width>=44 && x.height>=44 &&
                Math.abs(r.right-x.left)<1 && el.getBoundingClientRect().width<180;
        }"""), "Updates and small X must share one compact pill with independent full-size touch targets"
        screenshot(page,"peek")
        initial=toggle.bounding_box()
        def drag_to(top):
            page.evaluate("""(top)=>{const d=document.querySelector('#resourceSidebar');d.className='sidebar is-dragging';const h=d.getBoundingClientRect().bottom-top;d.style.height=h+'px';d.style.maxHeight=h+'px';}""",top)
        def hit(x,y):
            return page.evaluate("""([x,y])=>{const el=document.elementFromPoint(x,y);return el.closest('#stagingHistoryToggle')?'badge':el.closest('#resourceSidebar')?'drawer':el.id;}""",[x,y])
        x=initial["x"]+initial["width"]/2
        y=initial["y"]
        h=initial["height"]
        toggle.focus()
        # Sweeping actual sheet geometry through the badge: lower pixels
        # are hit-tested on the drawer while still-uncovered pixels remain
        # identifiable on the same badge, with no visibility jump.
        for fraction in [1.25,.95,.75,.5,.25,.05,-.25]:
            top=y+h*fraction
            drag_to(top)
            expect(badge).to_be_visible()
            assert toggle.bounding_box()==initial
            for relative in [.1,.5,.9]:
                if abs(relative-fraction)<.01: continue
                expected="drawer" if relative>fraction else "badge"
                assert hit(x,y+h*relative)==expected,(relative,fraction,expected,hit(x,y+h*relative))
            if fraction<1: expect(page.locator("#sidebarToggle")).to_be_focused()
        assert toggle.get_attribute("tabindex")=="-1"
        assert dismiss.get_attribute("tabindex")=="-1"
        screenshot(page,"full")
        drag_to(y+h*.5)
        screenshot(page,"drag-half")
        drag_to(700)
        expect(toggle).to_have_attribute("tabindex","0")
        expect(dismiss).to_have_attribute("tabindex","0")
        toggle.tap()
        expect(toast).to_be_visible()
        expect(toggle).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded","true")
        assert toggle.bounding_box()==initial
        page.wait_for_function("""()=>document.getElementById('stagingToast').getBoundingClientRect().top>=
          document.getElementById('stagingHistoryBadge').getBoundingClientRect().bottom""")
        expect(page.locator("#stagingToastClose")).to_be_in_viewport()
        assert page.locator("#stagingToastHistory").evaluate("(el) => el.scrollHeight > el.clientHeight")
        screenshot(page,"expanded-toggle")
        header=page.locator("#stagingToastCollapse")
        expect(header).to_have_attribute("aria-expanded","true")
        assert header.evaluate("el=>{const r=el.getBoundingClientRect();return r.width>=44&&r.height>=44&&!!el.querySelector('.staging-toast-chevron')}")
        header.locator(".staging-toast-icon").tap()
        expect(toast).to_be_hidden()
        expect(toggle).to_be_visible()
        expect(toggle).to_be_focused()
        expect(toggle).to_have_attribute("aria-expanded","false")
        assert toggle.bounding_box()==initial
        toggle.tap()
        expect(header).to_have_attribute("aria-expanded","true")
        toggle.tap()
        expect(toast).to_be_hidden()
        expect(toggle).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded","false")
        assert toggle.bounding_box()==initial
        toggle.tap()
        expect(toast).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded","true")
        page.locator("#mapControl").evaluate("(el)=>el.onclick=()=>window.__mapWhileOpen=true")
        page.locator("#mapControl").tap()
        assert page.evaluate("window.__mapWhileOpen")
        expect(toast).to_be_visible()
        toggle.focus()
        # Partial overlap with expanded panel closes it without dismissal.
        panel=toast.bounding_box()
        drag_to(panel["y"]+panel["height"]-12)
        expect(toast).to_be_hidden()
        expect(toggle).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded","false")
        expect(page.locator("#sidebarToggle")).to_be_focused()
        drag_to(700)
        toggle.tap()
        expect(toast).to_be_visible()
        page.locator("#stagingToastClose").tap()
        expect(toggle).to_be_hidden()
        expect(toast).to_be_hidden()
        expect(page.locator("#sidebarToggle")).to_be_focused()
        drag_to(y+h*.5)
        drag_to(700)
        page.evaluate("window.__releasePoll()")
        expect(badge).to_be_hidden()
        page.locator("#mapControl").evaluate("(el) => el.onclick=()=>window.__mapWorked=true")
        page.locator("#mapControl").tap()
        assert page.evaluate("window.__mapWorked")
        page.reload()
        expect(toggle).to_be_visible()
        dismiss.focus()
        page.keyboard.press("Enter")
        expect(toggle).to_be_hidden()
        expect(dismiss).to_be_hidden()
        mobile.close()
        public = browser.new_context()
        public.route("**/*", intercept)
        before = len(requests)
        page = public.new_page()
        page.goto("https://myhelpmap.com/web/helpmap/")
        expect(page.locator("#stagingHistoryToggle")).to_be_hidden()
        expect(page.locator("#stagingToast")).to_be_hidden()
        assert len(requests) == before
        public.close()
        browser.close()
    print("Staging history: scroll, all 12+ entries, natural drawer sweep/hit-test, dismissal until reload, keyboard and map interaction, public isolation passed")

if __name__ == "__main__":
    main()

