"""Run against HelpMap's FastAPI entry point and an isolated SQLite database.

From root: pip install playwright; python -m playwright install chromium webkit
Then: python tests/mobile_layout_check.py --engine webkit --screenshots /tmp/helpmap-qa
For offline CI, use --offline --leaflet-cache DIR (the four pinned Leaflet files).
For an accessibility scan, additionally pass --axe-core PATH to a pinned axe.min.js.
"""
import argparse
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import uvicorn
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import db

CATEGORIES = ("food", "emergency-shelter", "medical", "legal", "jobs", "clothing", "wic")
VIEWPORTS = {
    "iphone-se": (375, 667, "iPhone SE"),
    "iphone-14-portrait": (390, 844, "iPhone 14"),
    "iphone-14-pro-max": (430, 932, "iPhone 14 Pro Max"),
    "android": (360, 800, "Pixel 7"),
    "android-large": (412, 915, "Pixel 7"),
    "ipad": (768, 1024, "iPad Mini"),
    "tablet": (1024, 1366, "iPad Mini"),
    "laptop": (1366, 768, None),
    "desktop": (1920, 1080, None),
    "large-desktop": (2560, 1440, None),
    "iphone-se-landscape": (667, 375, "iPhone SE"),
    "iphone-14-landscape": (844, 390, "iPhone 14"),
    "android-landscape": (800, 360, "Pixel 7"),
    "ipad-landscape": (1024, 768, "iPad Mini"),
    "iphone-14-pro-max-landscape": (932, 430, "iPhone 14 Pro Max"),
    "android-large-landscape": (915, 412, "Pixel 7"),
    "tablet-landscape": (1366, 1024, "iPad Mini"),
    "laptop-portrait": (768, 1366, None),
    "desktop-portrait": (1080, 1920, None),
    "large-desktop-portrait": (1440, 2560, None),
}


def assert_noninteractive_title_focus(page, selector):
    """Preserve a real programmatic focus target without drawing a button box."""
    title=page.locator(selector)
    expect(title).to_be_focused()
    assert title.evaluate("""e=>{const s=getComputedStyle(e);return /^H[1-6]$/.test(e.tagName) &&
        e.tabIndex===-1 && !e.hasAttribute('role') && !e.hasAttribute('href') &&
        (s.outlineStyle==='none'||parseFloat(s.outlineWidth)===0) && s.cursor!=='pointer'}"""), "noninteractive detail heading must keep focus but not an action outline"

def assert_qualification_decoration(page, cta):
    expect(cta).to_be_visible()
    assert cta.evaluate(r"""e=>{
      const before=getComputedStyle(e,'::before'),after=getComputedStyle(e,'::after'),r=e.getBoundingClientRect();
      return e.tagName==='A' && e.href.startsWith('https://') && e.target==='_blank' &&
        e.rel.split(/\s+/).includes('noopener') && e.rel.split(/\s+/).includes('noreferrer') &&
        e.referrerPolicy==='no-referrer' && r.height>=44 && e.scrollWidth<=e.clientWidth+1 &&
        !Array.from(e.querySelectorAll('.hm-question')).some(q=>getComputedStyle(q).display!=='none') &&
        !before.content.includes('?') && !after.content.includes('?') &&
        after.content!=='none' && after.content!=='normal' &&
        parseFloat(after.borderTopWidth)>=1 && parseFloat(after.borderRightWidth)>=1 &&
        after.transform!=='none';
    }"""),"qualification CTA retains only decorative chevron and real link"
    # Keyboard focus remains visually apparent on actual interactive elements.
    page.keyboard.press("Tab")
    cta.focus()
    expect(cta).to_be_focused()
    assert cta.evaluate("""e=>{const s=getComputedStyle(e);return e.matches(':focus-visible') &&
      s.outlineStyle!=='none' && parseFloat(s.outlineWidth)>=2}"""),"interactive qualification link lost keyboard focus ring"

def assert_map_style_toggle(page, activate):
    """Exact offline fixture: state, layer identity and request contract."""
    about=page.locator("#mapSettings")
    if about.get_attribute("open") is None:activate(about.locator("summary").first)
    choose=page.locator("#mapBasemap")
    expect(choose).to_be_visible();expect(choose).to_have_value("dark")
    assert choose.evaluate("e=>Boolean(e.labels?.length||e.getAttribute('aria-label'))")
    expect(choose.locator('option[value="dark"]')).to_have_text("Dark")
    expect(choose.locator('option[value="light"]')).to_have_text("Light")
    expect(page.locator("#map")).to_have_attribute("data-basemap","dark")
    assert page.evaluate("localStorage.getItem('helpmap-basemap-v1')===null")
    page.evaluate("""()=>{let layers=[];map.eachLayer(l=>{if(l instanceof L.TileLayer)layers.push(l)});
        if(layers.length!==1)throw Error('exactly one initial base layer required');window.__fixtureBaseTile=layers[0];}""")
    def state():
        return page.evaluate("""()=>{
            const c=map.getCenter(),tiles=[];map.eachLayer(l=>{if(l instanceof L.TileLayer)tiles.push(l)});
            const colors=[];searchFootprint?.eachLayer(l=>colors.push(l.options.color));
            return {lat:c.lat,lng:c.lng,zoom:map.getZoom(),state:selectedState,categories:[...selectedCategories],
              costs:[...selectedServiceCosts],mode:searchMode,count:document.getElementById('count').textContent,
              markers:clusters.getLayers().length,layerCount:tiles.length,sameLayer:tiles[0]===window.__fixtureBaseTile,
              url:tiles[0]?._url,colors:colors.sort(),attribution:map.attributionControl.getContainer().textContent};
        }""")
    dark=state()
    assert dark["layerCount"]==1 and dark["sameLayer"]
    assert dark["url"]=="https://tiles.stadiamaps.com/tiles/alidade_smooth_dark/{z}/{x}/{y}{r}.png"
    assert dark["colors"]==sorted(["#b4d8ff","#e3f0ff"]),dark
    assert all(x in dark["attribution"] for x in ("Stadia Maps","OpenMapTiles","OpenStreetMap"))
    calls=[]
    def observe(req):
        path=urlparse(req.url).path
        if path.startswith("/api/v2/resources/") or path=="/api/v2/statistics":calls.append(path)
    page.on("request",observe)
    try:
        for style,url,colors in (("light","https://tiles.stadiamaps.com/tiles/alidade_bright/{z}/{x}/{y}{r}.png",["#1e579e","#123e79"]),
                                 ("dark",dark["url"],dark["colors"])):
            choose.select_option(style)
            expect(page.locator("#map")).to_have_attribute("data-basemap",style)
            expect(choose).to_have_value(style)
            assert page.evaluate("localStorage.getItem('helpmap-basemap-v1')")==style
            now=state()
            assert now["url"]==url and now["colors"]==sorted(colors) and now["sameLayer"] and now["layerCount"]==1,now
            for key in ("lat","lng","zoom","state","categories","costs","mode","count","markers","attribution"):
                assert now[key]==dark[key],(style,key,dark[key],now[key])
        page.wait_for_timeout(150)
        assert not calls,("style-only toggle must not issue resource/statistics requests",calls)
    finally:
        page.remove_listener("request",observe)
        if about.get_attribute("open") is not None:activate(about.locator("summary").first)
    print("PASS map style toggle: one existing tile layer, exact dark/bright URL, radius colors, unchanged view/search/markers/attribution, no resource API",flush=True)


def touch_scroll(context, page, panel):
    """Send browser-level touch input; do not set scrollTop to simulate a swipe."""
    cdp = context.new_cdp_session(page)
    bounds = panel.bounding_box()
    point = panel.evaluate("""e => {
        const b=e.getBoundingClientRect();
        // Desktop/tablet width retains an independently scrolling category
        // grid; an outer-scroll gesture must not start inside that surface.
        for (const f of [.78,.66,.54,.42,.30,.18]) {
            for (const xf of [.04,.96,.10,.90,.25,.50,.75]) {
                const x=b.left+b.width*xf,y=b.top+b.height*f;
                const hit=document.elementFromPoint(x,y);
                if (hit && e.contains(hit) && !hit.closest('select,input,button,.geo-options') &&
                    ![...document.querySelectorAll('.categories')].some(g=>g.contains(hit) && g.scrollHeight>g.clientHeight+1 && ['auto','scroll'].includes(getComputedStyle(g).overflowY))) return [x,y];
            }
        }
        return null;
    }""")
    # Start away from form controls; compact categories flow into this same scroll surface.
    if point:
        x,y = map(round,point)
    else:
        raise AssertionError("No unobstructed outer-scroll gesture start: "+str(bounds))
    distance = max(30,min(144,round(y-bounds["y"]-5)))
    cdp.send("Input.dispatchTouchEvent", {
        "type": "touchStart", "touchPoints": [{"x": x, "y": y}]
    })
    for step in range(1,7):
        offset = round(distance*step/6)
        cdp.send("Input.dispatchTouchEvent", {
            "type": "touchMove", "touchPoints": [{"x": x, "y": y - offset}]
        })
        page.wait_for_timeout(28)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    cdp.detach()


def audit_accessibility(page, path, viewport, stage):
    if not path:
        return
    if not page.evaluate("Boolean(window.axe)"):
        page.add_script_tag(path=path)
    outcome = page.evaluate("""async () => await axe.run(document, {
        runOnly: {type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}
    })""")
    violations = [{k: rule[k] for k in ("id", "impact", "helpUrl")} | {
        "nodes": [{"target": node["target"], "failureSummary": node.get("failureSummary")}
                  for node in rule["nodes"]]
    } for rule in outcome["violations"]]
    print(json.dumps({"viewport": viewport, "stage": "axe-" + stage,
                      "violations": violations, "passedRules": len(outcome["passes"]),
                      "manualReviewRules": [
                          {"id": rule["id"], "targets": [node["target"] for node in rule["nodes"]]}
                          for rule in outcome["incomplete"]
                      ]}))
    assert not violations, (viewport, stage, violations)


def start_local_app(path):
    db.DB_PATH = path
    os.environ.setdefault("ADMIN_TOKEN", "isolated-ui-test")
    from main import app
    with db.get_conn() as cx:
        for i, category in enumerate(CATEGORIES):
            cx.execute(
                "INSERT INTO grants (title, summary, status, lat, lng, category, "
                "city, state, zip, source_name, source_url, verification_date) "
                "VALUES (?, ?, 'published', ?, ?, ?, 'Palatine', 'IL', '60074', "
                "'QA fixture only', 'https://example.com/source', '2026-12-14')",
                (f"{category.title()} QA Fixture", "Synthetic record used only in layout tests.",
                 42.104-i*.008, -88.034+i*.006, category),
            )
        cx.execute(
            "INSERT INTO grants (title, summary, status, lat, lng, category, zip) "
            "VALUES ('Unpublished fixture', 'Do not display', 'draft', 42.11, -88.0, 'wic', '60074')"
        )
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    for _ in range(250):
        if server.started:
            return server, thread, f"http://127.0.0.1:{sock.getsockname()[1]}"
        time.sleep(.02)
    raise RuntimeError("Local HelpMap did not start")

def assert_control_boundary(control, surround, *, label, include_fill=True):
    """Measure the actual computed opaque border and expected adjacent surfaces.

    The selected controls have explicit opaque borders and opaque outer surfaces.
    A transparent control fill is composed onto its surrounding surface; for a
    native select of unspecified fill, assert the declared outer boundary only.
    This is a targeted non-text contrast spot check, not a WCAG audit.
    """
    expect(control).to_be_visible()
    def rgba(value):
        match = re.fullmatch(r"rgba?\(([^)]+)\)", value.strip())
        assert match, value
        parts = [float(v.strip()) for v in match.group(1).split(",")]
        assert len(parts) in (3, 4), value
        return parts if len(parts) == 4 else parts + [1.0]

    def lum(rgb):
        values = [x / 255 for x in rgb]
        linear = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in values]
        return sum(w * v for w, v in zip((.2126, .7152, .0722), linear))

    def ratio(a, b):
        lo, hi = sorted((lum(a), lum(b)))
        return (hi + .05) / (lo + .05)

    edge = control.evaluate("""e => {
        const s = getComputedStyle(e);
        return {border:s.borderTopColor, width:parseFloat(s.borderTopWidth),
                style:s.borderTopStyle, fill:s.backgroundColor};
    }""")
    background = surround.evaluate("e => getComputedStyle(e).backgroundColor")
    border = rgba(edge["border"])
    outer = rgba(background)
    fill = rgba(edge["fill"])
    assert edge["width"] >= 1 and edge["style"] not in ("none", "hidden"), edge
    assert border[3] == 1 and outer[3] == 1, (edge, background)
    measured = {"outer":ratio(border[:3], outer[:3])}
    if include_fill:
        composed = [a * fill[3] + b * (1 - fill[3]) for a, b in zip(fill[:3], outer[:3])]
        measured["inner"] = ratio(border[:3], composed)
    print(json.dumps({"spot_check":label,"computed_border":edge["border"],
                      "computed_fill":edge["fill"],"computed_surround":background,
                      "ratios":measured}), flush=True)
    assert min(measured.values()) >= 3, (label, edge, background, measured)


def capture(page, directory, name):
    if directory:
        page.screenshot(path=directory / f"{name}.png", animations="disabled",
                        scale="css", timeout=10000)

def measure(panel):
    return panel.evaluate("""e => {
        const last = e.querySelector('.category-btn:last-child');
        const ebox = e.getBoundingClientRect(), lastBox = last.getBoundingClientRect();
        const inner = e.querySelector('#sidebarContent');
        const scroller = inner && getComputedStyle(inner).overflowY === 'auto' ? inner : e;
        return {clientHeight: scroller.clientHeight, scrollHeight: scroller.scrollHeight,
                scrollTop: scroller.scrollTop, overflow: getComputedStyle(scroller).overflowY,
                panelBottom: Math.round(ebox.bottom), lastCategoryBottom: Math.round(lastBox.bottom),
                panelWidth: Math.round(ebox.width), windowWidth: innerWidth};
    }""")

def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--engine", default="chromium", choices=("chromium", "webkit"))
    arg.add_argument("--chromium-executable")
    arg.add_argument("--screenshots", type=Path)
    arg.add_argument("--leaflet-cache", type=Path)
    arg.add_argument("--before", action="store_true", help="Verify clipped baseline on iPhone 14.")
    arg.add_argument("--offline", action="store_true", help="Block external requests; requires cached assets.")
    arg.add_argument("--axe-core", type=Path, help="Optional path to axe.min.js.")
    arg.add_argument("--view", action="append", choices=VIEWPORTS, help="Limit to a named viewport; repeatable.")
    opts = arg.parse_args()
    if opts.offline and not opts.leaflet_cache:
        arg.error("--offline requires --leaflet-cache")
    if opts.screenshots:
        opts.screenshots.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(tmp) / "fixture.db")
        try:
            from app.resource_feedback import ALLOWED_ORIGINS
            ALLOWED_ORIGINS.add(base)
            engine = getattr(pw, opts.engine)
            launch = {"executable_path": opts.chromium_executable} if opts.chromium_executable else {}
            browser = engine.launch(**launch)
            try:
                for name, (width, height, profile) in VIEWPORTS.items():
                    if opts.before and name != "iphone-14-portrait" or opts.view and name not in opts.view:
                        continue
                    mobile = profile is not None
                    device = {
                        k:v for k,v in pw.devices[profile].items()
                        if k not in ("default_browser_type", "viewport", "screen")
                    } if mobile else {}
                    context = browser.new_context(**device, viewport={"width": width, "height": height},
                                                  reduced_motion="reduce", service_workers="block")
                    try:
                        if opts.offline:
                            def block_external(route):
                                if route.request.url.startswith(base + "/"):
                                    route.continue_()
                                else:
                                    route.abort()
                            context.route("**/*", block_external)
                        page = context.new_page()
                        startup_errors=[]
                        def observe_js_error(exc):
                            startup_errors.append(str(exc))
                            print("Browser JS error:", exc, flush=True)
                        page.on("pageerror",observe_js_error)
                        nearby_calls, legacy_calls, zip_calls = [], [], []

                        def track_resources(request):
                            path = urlparse(request.url).path
                            if path == "/api/v2/resources/nearby":
                                nearby_calls.append(request.url)
                            if path == "/api/v2/grants/":
                                legacy_calls.append(request.url)

                        def geocode_fixture(route):
                            zipcode = route.request.url.rsplit("/", 1)[-1]
                            zip_calls.append(zipcode)
                            points = {"60074": (42.115, -88.016), "99615": (57.790, -152.407)}
                            headers = {"Access-Control-Allow-Origin": "*"}
                            if zipcode not in points:
                                route.fulfill(status=404, headers=headers, json={})
                            else:
                                lat, lng = points[zipcode]
                                route.fulfill(headers=headers, json={"places": [
                                    {"latitude": str(lat), "longitude": str(lng)}
                                ]})

                        page.on("request", track_resources)
                        page.route("https://api.zippopotam.us/us/*", geocode_fixture)
                        if opts.leaflet_cache:
                            def fulfill_leaflet(route):
                                filename = urlparse(route.request.url).path.rsplit("/",1)[-1]
                                asset = opts.leaflet_cache / filename
                                if asset.is_file():
                                    route.fulfill(path=asset, content_type="text/css" if asset.suffix==".css"
                                                  else "application/javascript", headers={"Access-Control-Allow-Origin":"*"})
                                elif opts.offline:
                                    route.abort()
                                else:
                                    route.continue_()
                            page.route("https://unpkg.com/**", fulfill_leaflet)
                        page.goto(base, wait_until="domcontentloaded")
                        if opts.before:
                            expect(page.locator("#mapStatus")).to_have_text("Loaded 7 resources", timeout=12000)
                        else:
                            expect(page.locator("#resourceList")).to_contain_text("Choose a state", timeout=12000)
                            expect(page.locator("#citySearchToggle")).to_have_attribute("aria-pressed","true")
                            expect(page.locator("#stateInput")).to_be_visible()
                            expect(page.locator("#search")).to_be_hidden()
                            assert not (nearby_calls or legacy_calls or zip_calls), "Network fetch on map startup"
                            # Aggregate API readiness is a startup invariant: a
                            # detached DOM binding must not silently abort it.
                            expect(page.locator('.category-btn[data-type="jobs"] .hm-category-count')).to_have_text("1")
                            assert page.evaluate("Boolean(coverageSnapshot)&&coverageSnapshot.mapped_resources>0")
                            assert not startup_errors,("Map startup JavaScript errors",startup_errors)
                        sidebar = page.locator(".sidebar")
                        compact = width <= 820 or (width <= 950 and height <= 500 and width > height)
                        side_drawer = width <= 950 and height <= 500 and width > height
                        scroll_surface = page.locator("#sidebarContent") if not opts.before else sidebar
                        initial = measure(sidebar)
                        if not opts.before:
                            if compact:
                                # Staging history is normally hidden on localhost. Exercise
                                # its real CSS at every compact portrait/landscape size.
                                zoom = page.locator(".leaflet-control-zoom")
                                expect(zoom).to_be_visible()
                                for history_id in ("stagingHistoryBadge", "stagingToast"):
                                    history = page.locator("#" + history_id)
                                    history.evaluate("e => e.hidden = false")
                                    expect(history).to_be_visible()
                                    a, b = zoom.bounding_box(), history.bounding_box()
                                    assert b["y"] >= a["y"] + a["height"], (name, history_id, a, b)
                                    history.evaluate("e => e.hidden = true")
                            footer = page.locator("#helpmapFooter")
                            expect(footer).to_be_visible()
                            action_row=page.locator("#drawerSearchActions")
                            expect(action_row).to_be_in_viewport(ratio=1)
                            assert page.evaluate("""()=>{
                                const row=document.querySelector('#drawerSearchActions'),footer=document.querySelector('#helpmapFooter');
                                const scroll=document.querySelector('#sidebarContent');
                                const r=row.getBoundingClientRect(),f=footer.getBoundingClientRect(),s=scroll.getBoundingClientRect();
                                return s.bottom<=r.top+1 && r.bottom<=f.top+1 && s.height>0 &&
                                    ['#findResources','#resetFilters'].every(id=>{const e=document.querySelector(id),q=e.getBoundingClientRect();
                                        return q.height>=44 && e.contains(document.elementFromPoint(q.x+q.width/2,q.y+q.height/2));});
                            }"""), "Action row must reserve space and remain reachable, including desktop and compact landscape"
                            expect(page.locator("#footerStatistics")).to_be_visible()
                            expect(page.locator(".hm-coverage")).to_be_hidden()
                            footer_y = footer.bounding_box()["y"]
                            scroll_surface.evaluate("e => e.scrollTop = e.scrollHeight")
                            assert abs(footer.bounding_box()["y"] - footer_y) <= 1
                            scroll_surface.evaluate("e => e.scrollTop = 0")
                        if opts.before:
                            assert initial["overflow"] == "hidden", initial
                            assert initial["lastCategoryBottom"] > initial["panelBottom"], initial
                            if opts.engine == "chromium":
                                page.mouse.move(width/2, height-60)
                                page.mouse.wheel(0, 300)
                                page.wait_for_timeout(250)
                                assert measure(sidebar)["scrollTop"] == 0
                            capture(page, opts.screenshots, f"{opts.engine}-{name}-before")
                            print(json.dumps({"viewport":name,"stage":"before","dimensions":initial,
                                              "scrollTop":0}))
                            continue

                        assert initial["panelWidth"] <= width, initial
                        assert initial["panelBottom"] <= height, initial
                        assert page.locator("#map").evaluate("e => e.clientHeight") == height
                        scroll_width = page.evaluate("document.documentElement.scrollWidth")
                        assert scroll_width <= width, (name, scroll_width, initial)
                        assert initial["overflow"] == "auto", initial
                        assert page.get_by_role("main", name="Community resource finder").count() == 1
                        expect(page.get_by_role("combobox",name=re.compile("State or territory",re.IGNORECASE))).to_have_count(1)

                        page.keyboard.press("Tab")
                        skip = page.get_by_role("link", name="Skip to search results")
                        expect(skip).to_be_focused()
                        assert skip.evaluate("e => e.matches(':focus-visible') && getComputedStyle(e).outlineStyle !== 'none'")
                        if name == "iphone-14-portrait":
                            capture(page, opts.screenshots, f"{opts.engine}-{name}-keyboard-focus")
                        page.keyboard.press("Enter")
                        expect(page.get_by_role("heading", name="Search results")).to_be_focused()
                        scroll_surface.evaluate("e => {document.activeElement.blur(); e.scrollTop = 0;}")

                        # Portrait phones keep approximately half of the viewport
                        # available to the map. The toggle is outside the
                        # scrollable content and preserves user input / scroll position.
                        page.locator("#zipSearchToggle").click()
                        expect(page.locator("#search")).to_be_visible()
                        scroll_surface.evaluate("e => {document.activeElement.blur(); e.scrollTop=0;}")
                        toggle = page.locator("#sidebarToggle")
                        if compact:
                            expect(toggle).to_be_visible()
                            expect(toggle).to_have_attribute("aria-expanded", "true")
                            if not side_drawer:
                                assert height * .68 <= sidebar.bounding_box()["height"] <= height * .70 + 2, initial
                                assert page.evaluate("""() =>
                                    Boolean(document.elementFromPoint(innerWidth/2, innerHeight*.20)?.closest('#map'))
                                """), "Map is obstructed above the compact drawer"
                            assert toggle.bounding_box()["height"] >= 44
                            page.evaluate("""() => {
                                window.drawerEvents=[];
                                for(const type of ['pointerdown','pointerup','touchstart','touchend','click'])
                                    document.addEventListener(type,e=>{
                                        if(window.drawerEvents.length<100) window.drawerEvents.push([type,e.target.id,e.target.tagName]);
                                    },true);
                            }""")
                            toggle.tap() if mobile else toggle.click()
                            print("Drawer initial activation", name, page.evaluate("""() => ({
                                events: window.drawerEvents,
                                expanded: document.querySelector('#sidebarToggle').getAttribute('aria-expanded'),
                                hidden: document.querySelector('#sidebarContent').hidden,
                                compact: matchMedia('(max-width: 820px), (max-width: 950px) and (max-height: 500px) and (orientation: landscape)').matches
                            })"""), flush=True)
                            expect(toggle).to_have_attribute("aria-expanded", "false")
                            toggle.tap() if mobile else toggle.click()
                            expect(toggle).to_have_attribute("aria-expanded", "true")
                            expect(sidebar).to_have_attribute("data-drawer-position","full")
                            # A title tap opens a collapsed card exactly once,
                            # like the green button; ordinary expanded title taps
                            # must not collapse it. Blank title padding is also
                            # actionable without a map click passing underneath.
                            title=page.locator(".sidebar > .title-row h1")
                            header=page.locator(".sidebar > .title-row")
                            page.evaluate("""()=>{window.peekMapClicks=0;document.querySelector('#map').addEventListener('click',()=>window.peekMapClicks++);map.on('click',()=>window.peekMapClicks++);}""")
                            title.tap() if mobile else title.click()
                            expect(sidebar).to_have_attribute("data-drawer-position","full")
                            toggle.tap() if mobile else toggle.click()
                            expect(sidebar).to_have_attribute("data-drawer-position","peek")
                            title.tap() if mobile else title.click()
                            expect(sidebar).to_have_attribute("data-drawer-position","full")
                            expect(toggle).to_have_attribute("aria-expanded","true")
                            page.wait_for_timeout(120)
                            assert page.evaluate("window.peekMapClicks")==0
                            expect(sidebar).to_have_attribute("data-drawer-position","full")
                            toggle.tap() if mobile else toggle.click()
                            expect(sidebar).to_have_attribute("data-drawer-position","peek")
                            assert header.evaluate("""e=>{const r=e.getBoundingClientRect();return document.elementFromPoint(r.left+5,r.top+20)===e;}"""), "Blank padding must belong to title card"
                            if mobile: header.tap(position={"x":5,"y":20})
                            else: header.click(position={"x":5,"y":20})
                            expect(sidebar).to_have_attribute("data-drawer-position","full")
                            page.wait_for_timeout(120)
                            assert page.evaluate("window.peekMapClicks")==0
                            expect(sidebar).to_have_attribute("data-drawer-position","full")
                            grip=page.locator("#drawerGrip")
                            toggle.tap() if mobile else toggle.click()
                            expect(sidebar).to_have_attribute("data-drawer-position","peek")
                            grip.tap() if mobile else grip.click()
                            expect(sidebar).to_have_attribute("data-drawer-position","full")
                            if not side_drawer:
                                toggle.tap() if mobile else toggle.click()
                                expect(sidebar).to_have_attribute("data-drawer-position","peek")
                                page.wait_for_function("()=>document.querySelector('.sidebar').getBoundingClientRect().height<=120")
                                card=sidebar.bounding_box()
                                point={"x":card["width"]/2,"y":card["height"]-4}
                                assert sidebar.evaluate("""(e,p)=>{const r=e.getBoundingClientRect();return document.elementFromPoint(r.left+p.x,r.top+p.y)===e;}""",point), "Blank lower card background should be hit-testable"
                                if mobile: sidebar.tap(position=point)
                                else: sidebar.click(position=point)
                                expect(sidebar).to_have_attribute("data-drawer-position","full")
                            assert page.evaluate("window.peekMapClicks")==0
                            grip.focus()
                            page.keyboard.press("ArrowDown")
                            expect(sidebar).to_have_attribute("data-drawer-position","half")
                            if name == "iphone-14-portrait" and opts.engine == "chromium":
                                grip=page.locator("#drawerGrip")
                                expect(grip).to_be_visible()
                                expect(sidebar).to_have_attribute("data-drawer-position","half")
                                # CSS reduced-motion still uses a 10ms transition for all elements.
                                # Wait for the intended half sheet height, not the prior full frame.
                                page.wait_for_function("()=>Math.abs(document.querySelector('.sidebar').getBoundingClientRect().height-innerHeight*.70)<2")
                                half_height=sidebar.bounding_box()["height"]
                                half_grid_height=page.locator(".categories").bounding_box()["height"]
                                grid=page.locator(".categories")
                                def assert_single_scroll():
                                    assert grid.evaluate("""e=>{const c=getComputedStyle(e);return c.overflowY==='visible' && c.maxHeight==='none' && !e.style.height && !e.style.maxHeight && e.scrollHeight<=e.clientHeight+1 && e.scrollTop===0;}"""), "Compact category grid must flow without its own scrolling"
                                    # Nationwide view has no redundant return-to-overview action.
                                    expect(page.locator("#helpmapFooter #nationalOverview")).to_have_count(1)
                                    expect(page.locator("#helpmapFooter #nationalOverview")).to_be_hidden()
                                    expect(page.locator("#categoryNationalOverview")).to_be_hidden()
                                    assert page.evaluate("""()=>['#drawerGrip','#sidebarToggle','#findResources','#resetFilters','#helpmapFooter #aboutHelpMap','#helpmapFooter #footerStatistics'].every(sel=>{const e=document.querySelector(sel),r=e.getBoundingClientRect();return !!document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest(sel);})"""), "Grip, green toggle, persistent actions and footer must remain usable"
                                cdp=context.new_cdp_session(page)
                                def category_swipe(index,dy):
                                    # Setup aligns the chosen card; the scrolling assertion uses real touch input only.
                                    button=grid.locator(".category-btn").nth(index)
                                    button.evaluate("""e=>{const s=document.querySelector('#sidebarContent'),r=e.getBoundingClientRect(),p=s.getBoundingClientRect();s.scrollTop+=r.y+r.height/2-(p.y+p.height/2);}""")
                                    page.wait_for_timeout(120)
                                    point=button.evaluate("""e=>{const r=e.getBoundingClientRect(),s=document.querySelector('#sidebarContent').getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return {x:Math.round(x),y:Math.round(y),hit:e.contains(document.elementFromPoint(x,y)),up:y-s.top,down:s.bottom-y};}""")
                                    assert point["hit"], (index, point, dy)
                                    distance=min(abs(dy),int(point["up" if dy<0 else "down"])-5)
                                    assert distance>=30, (index, point, dy)
                                    dy=distance if dy>0 else -distance
                                    x,y=point["x"],point["y"]
                                    outer_before=scroll_surface.evaluate("e=>e.scrollTop")
                                    cdp.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y}]})
                                    for n in range(1,7):
                                        cdp.send("Input.dispatchTouchEvent",{"type":"touchMove","touchPoints":[{"x":x,"y":y+round(dy*n/6)}]})
                                        page.wait_for_timeout(28)
                                    cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
                                    page.wait_for_function("([before,dy])=>(document.querySelector('#sidebarContent').scrollTop-before)*Math.sign(dy)<-15",arg=[outer_before,dy])
                                    assert_single_scroll()
                                    page.wait_for_timeout(250)
                                assert_single_scroll()
                                category_swipe(0,-65)
                                scroll_surface.evaluate("e=>e.scrollTop=0")
                                def drag_grip(dy,target=grip):
                                    box=target.bounding_box()
                                    x=round(box["x"]+box["width"]/2)
                                    y=round(box["y"]+box["height"]/2)
                                    start_height=sidebar.bounding_box()["height"]
                                    cdp.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y}]})
                                    for f in range(1,7):
                                        cdp.send("Input.dispatchTouchEvent",{"type":"touchMove","touchPoints":[{"x":x,"y":y+round(dy*f/6)}]})
                                        page.wait_for_timeout(28)
                                        if f==3:
                                            moved=sidebar.bounding_box()["height"]-start_height
                                            assert moved*dy < 0 and abs(moved)>18, ("sheet must track finger before release",moved,dy)
                                    cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
                                drag_grip(-75)
                                expect(sidebar).to_have_attribute("data-drawer-position","full")
                                page.wait_for_function("h => document.querySelector('.sidebar').getBoundingClientRect().height>h+70",arg=half_height)
                                # Full sheet must paint above Leaflet's high-z zoom controls,
                                # not clip the title or intercept grip touches.
                                assert page.evaluate("""() => {
                                    const r=document.querySelector('.sidebar > .title-row').getBoundingClientRect();
                                    return !!document.elementFromPoint(r.left+14,r.top+Math.min(22,r.height/2))?.closest('#resourceSidebar');
                                }"""), "Map zoom controls overlap expanded sheet title"
                                capture(page,opts.screenshots,f"{opts.engine}-{name}-drawer-full-fixture")
                                assert_single_scroll()
                                assert abs(grid.bounding_box()["height"]-half_grid_height)<3, "Drawer expansion must not restore a nested grid clamp"
                                # Finger begins on category tiles themselves: enter the list, traverse
                                # its middle, and escape from the final tile back toward the search.
                                category_swipe(0,-70)
                                category_swipe(grid.locator(".category-btn").count()//2,-70)
                                category_swipe(grid.locator(".category-btn").count()-1,70)
                                capture(page,opts.screenshots,f"{opts.engine}-{name}-drawer-single-scroll-fixture")
                                scroll_surface.evaluate("e=>e.scrollTop=0")
                                drag_grip(75)
                                expect(sidebar).to_have_attribute("data-drawer-position","half")
                                page.wait_for_function("h => document.querySelector('.sidebar').getBoundingClientRect().height<h+5",arg=half_height)
                                drag_grip(75)
                                expect(sidebar).to_have_attribute("data-drawer-position","peek")
                                expect(page.locator("#sidebarContent")).to_be_hidden()
                                assert page.evaluate("""() => {
                                    const z=document.querySelector('.leaflet-control-zoom-in');if(!z)return false;
                                    const r=z.getBoundingClientRect();return !!document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('.leaflet-control-zoom-in');
                                }"""), "Map zoom control inaccessible in peek"
                                capture(page,opts.screenshots,f"{opts.engine}-{name}-drawer-peek-fixture")
                                # A true swipe on the same peek title tracks the
                                # finger to half, never activates a second tap.
                                drag_grip(-75,page.locator(".sidebar > .title-row h1"))
                                expect(sidebar).to_have_attribute("data-drawer-position","half")
                                page.wait_for_timeout(120)
                                assert page.evaluate("window.peekMapClicks")==0
                                expect(page.locator("#sidebarContent")).to_be_visible()
                                page.wait_for_function("h=>Math.abs(document.querySelector('.sidebar').getBoundingClientRect().height-h)<3",arg=half_height)
                                # Swipe the title itself and the green button. A true swipe must
                                # track the finger, while a plain green-button tap stays binary.
                                drag_grip(-75,page.locator(".sidebar > .title-row h1"))
                                expect(sidebar).to_have_attribute("data-drawer-position","full")
                                page.wait_for_function("h=>document.querySelector('.sidebar').getBoundingClientRect().height>h+70",arg=half_height)
                                drag_grip(75,toggle)
                                expect(sidebar).to_have_attribute("data-drawer-position","half")
                                page.wait_for_function("h=>Math.abs(document.querySelector('.sidebar').getBoundingClientRect().height-h)<3",arg=half_height)
                                toggle.tap()
                                expect(sidebar).to_have_attribute("data-drawer-position","peek")
                                toggle.tap()
                                expect(sidebar).to_have_attribute("data-drawer-position","full")
                                grip.focus();page.keyboard.press("ArrowDown")
                                expect(sidebar).to_have_attribute("data-drawer-position","half")
                                cdp.detach()
                                page.wait_for_timeout(300)
                            page.locator("#search").fill("60074")
                            scroll_surface.evaluate("e => { document.activeElement.blur(); e.scrollTop = Math.min(220, e.scrollHeight - e.clientHeight); }")
                            page.wait_for_timeout(150)
                            scroll = measure(sidebar)["scrollTop"]
                            assert scroll > 0
                            # A stationary, scroll-independent toggle must actually be hit-testable.
                            assert toggle.evaluate("""e => {
                                const r=e.getBoundingClientRect();
                                return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('#sidebarToggle')===e;
                            }""")
                            toggle.tap() if mobile else toggle.click()
                            print("Drawer scrolled activation", name, page.evaluate("window.drawerEvents"), flush=True)
                            expect(toggle).to_have_attribute("aria-expanded", "false")
                            expect(page.locator("#sidebarContent")).to_be_hidden()
                            expect(footer).to_be_hidden()
                            expect(page.locator("#search")).to_be_hidden()
                            assert sidebar.bounding_box()["height"] <= max(100,min(height*.15,120)), sidebar.bounding_box()
                            assert page.evaluate("""landscape =>
                                Boolean(document.elementFromPoint(innerWidth * (landscape ? .25 : .5), innerHeight*.75)?.closest('#map'))
                            """, side_drawer), "Map still obstructed with the drawer collapsed"
                            capture(page, opts.screenshots, f"{opts.engine}-{name}-collapsed-menu")
                            toggle.tap() if mobile else toggle.click()
                            expect(toggle).to_have_attribute("aria-expanded", "true")
                            expect(sidebar).to_have_attribute("data-drawer-position","full")
                            grip.focus()
                            page.keyboard.press("ArrowDown")
                            expect(sidebar).to_have_attribute("data-drawer-position","half")
                            expect(page.locator("#search")).to_have_value("60074")
                            assert abs(measure(sidebar)["scrollTop"] - scroll) <= 3
                            page.locator("#search").fill("")
                            scroll_surface.evaluate("e => {document.activeElement.blur(); e.scrollTop = 0;}")
                            # Skip navigation also works from a collapsed state.
                            toggle.tap() if mobile else toggle.click()
                            page.locator("#skipToResults").focus()
                            page.keyboard.press("Enter")
                            expect(toggle).to_have_attribute("aria-expanded", "true")
                            expect(page.locator("#resultsHeading")).to_be_focused()
                            scroll_surface.evaluate("e => {document.activeElement.blur(); e.scrollTop = 0;}")
                        else:
                            expect(toggle).to_be_visible()
                            page.locator("#search").fill("60074")
                            scroll_surface.evaluate("e => {document.activeElement.blur(); e.scrollTop = Math.min(160, e.scrollHeight - e.clientHeight);}")
                            scroll_before = measure(sidebar)["scrollTop"]
                            toggle.click()
                            expect(page.locator("#sidebarReopen")).to_be_visible()
                            expect(page.locator("#sidebarReopen")).to_be_focused()
                            page.wait_for_function("getComputedStyle(document.querySelector('.sidebar')).visibility === 'hidden'")
                            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                            assert page.evaluate("""() => Boolean(document.elementFromPoint(innerWidth - 100, innerHeight * .50)?.closest('#map'))"""), "Collapsed desktop menu still obstructs map"
                            assert sidebar.evaluate("e => e.inert")
                            page.locator("#sidebarReopen").click()
                            page.wait_for_function("() => document.querySelector('.sidebar').getBoundingClientRect().right <= innerWidth + 1")
                            expect(toggle).to_have_attribute("aria-expanded", "true")
                            # Desktop is a side panel, not a three-stop portrait sheet.
                            expect(sidebar).to_have_attribute("data-drawer-position","half")
                            expect(page.locator("#drawerGrip")).to_be_hidden()
                            expect(page.locator("#search")).to_have_value("60074")
                            assert not sidebar.evaluate("e => e.inert")
                            assert abs(measure(sidebar)["scrollTop"] - scroll_before) <= 3, (name, scroll_before, measure(sidebar))
                            page.locator("#search").fill("")
                            scroll_surface.evaluate("e => {document.activeElement.blur(); e.scrollTop = 0;}")
                        assert page.evaluate("map.getMinZoom() >= 3")
                        page.evaluate("map.setZoom(0)")
                        assert page.evaluate("map.getZoom() >= map.getMinZoom()")
                        assert page.locator("#helpmapLanguage").evaluate("e => e.compareDocumentPosition(document.querySelector('.hm-coverage')) & Node.DOCUMENT_POSITION_FOLLOWING")
                        expect(page.locator(".hm-coverage a[href='/statistics']")).to_have_count(0)


                        scroll_mode = "not needed at initial fit"
                        scroll_dimensions = measure(sidebar)
                        if scroll_dimensions["scrollHeight"] > scroll_dimensions["clientHeight"] + 1:
                            if opts.engine == "chromium" and mobile:
                                touch_scroll(context, page, scroll_surface)
                                scroll_mode = "browser touch swipe"
                            elif opts.engine == "webkit" and mobile:
                                # Playwright WebKit does not implement mouse-wheel input in touch mode.
                                sidebar.focus()
                                page.keyboard.press("End")
                                scroll_mode = "keyboard End (WebKit touch swipe unavailable)"
                            else:
                                scroll_mode = "mouse wheel"
                                box = scroll_surface.bounding_box()
                                # Desktop retains an independent list. Wheel over search/header
                                # for the outer drawer check on all layouts.
                                point = scroll_surface.evaluate("""e => {
                                    const b=e.getBoundingClientRect();
                                    for (const f of [.12,.22,.32,.42,.52,.62,.72,.82]) {
                                        const x=b.left+b.width*.10,y=b.top+b.height*f;
                                        const at=document.elementFromPoint(x,y);
                                        if (at && e.contains(at) && !at.closest('.categories,select')) return [x,y];
                                    }
                                    return null;
                                }""")
                                assert point, (name, box)
                                page.mouse.move(*point)
                                page.mouse.wheel(0, 280)
                            page.wait_for_function("selector => document.querySelector(selector).scrollTop > 0", arg="#sidebarContent", timeout=3000)
                            if name == "iphone-14-portrait":
                                capture(page, opts.screenshots, f"{opts.engine}-{name}-scrolled-menu")
                            scroll_surface.evaluate("e => {e.scrollTop = 0; document.activeElement.blur();}")
                        locate = page.locator("#locateBtn")
                        assert locate.evaluate("""e => {
                            const r=e.getBoundingClientRect();
                            return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
                        }""")
                        capture(page, opts.screenshots, f"{opts.engine}-{name}-after")
                        audit_accessibility(page, opts.axe_core, name, "initial")

                        def activate(locator):
                            is_find=locator.get_attribute("id")=="findResources"
                            locator.tap() if mobile else locator.click()
                            if is_find and mobile and compact:
                                page.wait_for_function("['ready','empty','error'].includes(searchState)")
                                if page.evaluate("searchState==='ready'"):
                                    expect(sidebar).to_have_attribute("data-drawer-position","peek")
                                    expect(page.locator("#sidebarContent")).to_be_hidden()
                                    toggle.tap()
                                    expect(sidebar).to_have_attribute("data-drawer-position","full")
                                    page.locator("#drawerGrip").focus();page.keyboard.press("ArrowDown")
                                    expect(sidebar).to_have_attribute("data-drawer-position","half")

                        assert page.locator(".category-btn").count() == 25
                        expect(page.locator('.category-btn[data-type="jobs"] .hm-category-count')).to_have_text("1")
                        assert page.locator(".category-btn").evaluate_all("nodes => nodes.slice(0,3).map(n => n.dataset.type)") == ["all","jobs","legal"]
                        assert page.locator(".category-btn").evaluate_all("""nodes => {
                            const flags = nodes.slice(1).map(n => n.querySelector(".hm-category-count").classList.contains("is-empty"));
                            return flags.every((empty,i) => !i || !flags[i-1] || empty);
                        }"""), "Zero-count categories must appear last"
                        grid=page.locator(".categories")
                        last_category = page.locator('.category-btn[data-type="benefits"]')
                        if compact:
                            assert grid.evaluate("e=>getComputedStyle(e).overflowY==='visible' && getComputedStyle(e).maxHeight==='none' && e.scrollHeight <= e.clientHeight+1")
                            scroll_surface.evaluate("e=>e.scrollTop=0")
                            last_category.scroll_into_view_if_needed()
                            assert scroll_surface.evaluate("e=>e.scrollTop>0")
                            assert grid.evaluate("e=>e.scrollTop===0")
                            expect(last_category).to_be_in_viewport()
                            scroll_surface.evaluate("e=>e.scrollTop=0")
                        else:
                            assert grid.evaluate("e=>e.scrollHeight > e.clientHeight")
                            last_category.scroll_into_view_if_needed()
                            assert grid.evaluate("e=>e.scrollTop>0")
                            expect(last_category).to_be_in_viewport()
                            grid.evaluate("e=>e.scrollTop = 0")
                        expect(page.locator("#categoryContext")).to_be_hidden()
                        page.locator("#search").fill("60074")
                        activate(page.locator("#findResources"))
                        expect(page.locator("#count")).to_have_text("7")
                        for category in CATEGORIES:
                            button = page.locator(f'.category-btn[data-type="{category}"]')
                            if category == "wic":
                                button.focus()
                                page.keyboard.press("Space")
                            else:
                                activate(button)
                            expect(button).to_have_attribute("aria-pressed", "true")
                            if category == "emergency-shelter":
                                expect(page.locator("#housingSubcategories")).to_be_visible()
                                expect(page.locator("#housingCategoryNote")).to_contain_text("homelessness")
                            else:
                                expect(page.locator("#housingSubcategories")).to_be_hidden()
                            if category == "medical":
                                expect(page.locator("#medicalSubcategories")).to_be_visible()
                                expect(page.locator('[data-medical="medical"]')).to_have_attribute("aria-pressed","true")
                            elif category != "emergency-shelter":
                                expect(page.locator("#medicalSubcategories")).to_be_hidden()
                            expect(page.locator("#categoryContext")).to_be_visible()
                            expect(page.locator("#categoryContext #categoryNationalOverview")).to_be_visible()
                            expect(page.locator("#count")).to_have_text("1")
                            result = page.locator(".resource-item")
                            expect(result).to_contain_text(f"{category.title()} QA Fixture")
                        if name=="iphone-14-portrait":
                            assert_map_style_toggle(page,activate)
                        expected_result = page.locator(".resource-item")
                        detail_profiles = ("iphone-se", "iphone-se-landscape", "iphone-14-portrait", "iphone-14-landscape")
                        check_compact_detail = compact and name in detail_profiles
                        if check_compact_detail:
                            expected_result.scroll_into_view_if_needed()
                            before_detail_snap = sidebar.get_attribute("data-drawer-position")
                            # Playwright may scroll a partly visible tap target before dispatch.
                            # Measure the actual open event, not the pre-action automation position.
                            expected_result.evaluate("""e=>e.addEventListener('click',()=>{
                                window.qaDetailOpeningScroll={
                                    content:document.getElementById('sidebarContent').scrollTop,
                                    outer:document.getElementById('resourceSidebar').scrollTop
                                };
                            },{once:true,capture:true})""")
                        activate(expected_result)
                        expect(page.locator("#detailCard.active h2")).to_have_text("Wic QA Fixture")
                        expect(page.get_by_role("region", name="Wic QA Fixture")).to_be_visible()
                        expect(page.locator("#resourceDetailTitle")).to_be_focused()
                        assert_noninteractive_title_focus(page,"#resourceDetailTitle")
                        expect(page.locator("#detailCard .detail-row a[href='https://example.com/source']")).to_have_text("QA fixture only")
                        expect(page.locator("#detailCard")).to_contain_text("2026-12-14")
                        expect(page.locator(".hm-review-info summary")).to_contain_text("Published")
                        assert page.locator(".hm-review-info .is-verified").count() == 0
                        if check_compact_detail:
                            detail = page.locator("#detailCard")
                            expect(sidebar).to_have_attribute("inert", "")
                            expect(page.locator("#map")).to_have_attribute("inert", "")
                            expect(page.locator("#locateBtn")).to_have_attribute("inert", "")
                            expect(page.locator("#themeToggle")).to_have_attribute("inert", "")
                            expect(page.locator(".hm-map-quick-controls")).to_have_attribute("inert", "")
                            expect(page.locator("#skipToResults")).to_have_attribute("inert", "")
                            expect(page.locator("#resourceDetailTitle")).to_be_focused()
                            page.wait_for_function("getComputedStyle(document.getElementById('detailCard')).opacity==='1'")
                            opening_scroll = page.evaluate("window.qaDetailOpeningScroll")
                            assert isinstance(opening_scroll,dict), opening_scroll
                            dimensions = detail.evaluate("""e=>{
                                const a=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect();
                                const style=getComputedStyle(e), header=e.querySelector('.detail-toolbar');
                                const back=header.querySelector('.detail-back'), favorite=header.querySelector('.hm-detail-favorite-star');
                                const b=back.getBoundingClientRect(),star=favorite.getBoundingClientRect();
                                const surfaceHits=[.15,.5,.85].map(f=>document.elementFromPoint(a.left+a.width/2,a.top+a.height*f));
                                const centerHit=(element,rect)=>{const hit=document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2);return !!hit&&element.contains(hit);};
                                const rgb=style.backgroundColor.match(/[0-9.]+/g).map(Number);
                                // Scrollport now has zero padding; the sticky toolbar
                                // owns the real safe-area inset. Account for WebKit's
                                // classic scrollbar, not the border-box width.
                                const h=header.getBoundingClientRect();
                                const rightPadding=parseFloat(getComputedStyle(header).paddingRight);
                                const viewport=Math.min(innerHeight,window.visualViewport?.height||innerHeight);
                                const checks={
                                  fullPage:Math.abs(a.top-p.top)<=1 && Math.abs(a.bottom-p.bottom)<=1 &&
                                    Math.abs(a.left-p.left)<=1 && Math.abs(a.right-p.right)<=1 && a.height>=viewport-2,
                                  opaque:rgb[0]===16 && rgb[1]===21 && rgb[2]===34 && (rgb.length===3||rgb[3]===1),
                                  nativeScroll:style.overflowY==='auto' && e.scrollWidth<=e.clientWidth+1,
                                  surfaceHits:surfaceHits.every(hit=>!!hit&&e.contains(hit)),
                                  touchSize:b.height>=44 && b.width>=44 && star.height>=44 && star.width>=44,
                                  sameRow:b.right<=star.left && Math.abs(b.top-star.top)<=2,
                                  rightAligned:rightPadding>=18 &&
                                    Math.abs(h.right-(a.left+e.clientWidth))<=2 &&
                                    Math.abs(star.right-(h.right-rightPadding))<=2,
                                  realHitTargets:centerHit(back,b)&&centerHit(favorite,star)
                                };
                                return {checks,detail:a.toJSON(),parent:p.toJSON(),back:b.toJSON(),star:star.toJSON(),
                                  background:style.backgroundColor,overflow:style.overflowY,scrollWidth:e.scrollWidth,
                                  clientWidth:e.clientWidth,rightPadding,toolbar:h.toJSON(),viewport,surfaceHits:surfaceHits.map(hit=>hit?.id||hit?.className||hit?.tagName||null)};
                            }""")
                            print(json.dumps({"profile":name,"stage":"detail-geometry","metrics":dimensions,
                                              "openingScroll":opening_scroll}), flush=True)
                            assert all(dimensions["checks"].values()), (name,dimensions)
                            expect(detail.locator("#favoriteAction button")).to_have_count(1)
                            expect(detail.locator("#favoriteAction button")).to_have_text("☆")
                            # Repeated sequential tabbing must not enter controls hidden behind the detail.
                            for _ in range(12):
                                page.keyboard.press("Tab")
                                assert page.evaluate("document.querySelector('#detailCard').contains(document.activeElement) || document.activeElement===document.body")
                            page.locator("#resourceDetailTitle").focus()
                            expect(page.locator("#resourceDetailTitle")).to_be_focused()
                            capture(page, opts.screenshots, f"{opts.engine}-{name}-drawer-detail-full-fixture")
                        elif not compact:
                            # Desktop layout retains the ordinary side-by-side card and operable drawer.
                            assert not sidebar.evaluate("e=>e.inert")
                            assert not page.locator("#map").evaluate("e=>e.inert")
                        if name == "iphone-14-portrait":
                            capture(page, opts.screenshots, f"{opts.engine}-{name}-wic-details-fixture")
                        if name in ("iphone-14-portrait", "desktop"):
                            audit_accessibility(page, opts.axe_core, name, "detail")
                        if name in ("iphone-14-portrait", "desktop"):
                            feedback = page.locator(".hm-feedback")
                            expect(feedback.get_by_role("heading")).to_have_text("Is this information accurate?")
                            assert_control_boundary(feedback.get_by_role("button", name="No"), feedback,
                                                    label=f"{opts.engine}/{name}/feedback-no")
                            if name == "iphone-14-portrait":
                                activate(feedback.get_by_role("button", name="No"))
                                expect(feedback.get_by_role("group")).to_be_visible()
                                assert_control_boundary(feedback.get_by_label("Additional details (optional)"),
                                                        feedback, label=f"{opts.engine}/{name}/feedback-textarea")
                                feedback.get_by_label("Opening hours").check()
                                feedback.get_by_label("Additional details (optional)").fill("QA fixture: test correction")
                                capture(page, opts.screenshots, f"{opts.engine}-{name}-accuracy-correction-fixture")
                                activate(feedback.get_by_role("button", name="Send correction"))
                            else:
                                activate(feedback.get_by_role("button", name="Yes"))
                            expect(feedback.get_by_role("status")).to_have_text("Thank you for your feedback!")
                            expect(feedback.locator("h3")).to_be_hidden()
                            expect(feedback.locator(".hm-feedback-choices")).to_be_hidden()
                            expect(feedback.locator("form")).to_be_hidden()
                            expect(feedback).to_have_class("hm-feedback hm-feedback-complete")
                            with db.get_conn() as conn:
                                vote = conn.execute("SELECT accurate,reasons FROM resource_feedback ORDER BY id DESC LIMIT 1").fetchone()
                                assert vote and vote["accurate"] == int(name == "desktop")
                                assert json.loads(vote["reasons"]) == ([] if name == "desktop" else ["hours"])
                            capture(page, opts.screenshots, f"{opts.engine}-{name}-accuracy-saved-fixture")
                        page.keyboard.press("Escape")
                        expect(page.locator("#detailCard.active")).to_have_count(0)
                        expect(expected_result).to_be_focused()
                        expect(page.locator("#detailCard")).to_have_attribute("inert", "")
                        if check_compact_detail:
                            assert not sidebar.evaluate("e=>e.inert")
                            assert not page.locator("#map").evaluate("e=>e.inert")
                            assert not page.locator("#locateBtn").evaluate("e=>e.inert")
                            assert not page.locator("#themeToggle").evaluate("e=>e.inert")
                            assert not page.locator(".hm-map-quick-controls").evaluate("e=>e.inert")
                            expect(sidebar).to_have_attribute("data-drawer-position",before_detail_snap)
                            page.wait_for_function("""expected=>{
                              const content=document.getElementById('sidebarContent'),outer=document.getElementById('resourceSidebar');
                              return Math.abs(content.scrollTop-expected.content)<=3 && Math.abs(outer.scrollTop-expected.outer)<=3;
                            }""",arg=opening_scroll,timeout=2500)
                            restored_scroll=page.evaluate("""()=>({content:document.getElementById('sidebarContent').scrollTop,
                              outer:document.getElementById('resourceSidebar').scrollTop})""")
                            print(json.dumps({"profile":name,"stage":"detail-restore","before":opening_scroll,
                                              "after":restored_scroll}),flush=True)
                            assert all(abs(restored_scroll[k]-opening_scroll[k])<=3 for k in ("content","outer")), (name,opening_scroll,restored_scroll)
                        if check_compact_detail:
                            expected_result.evaluate("""e=>e.addEventListener('click',()=>{
                                window.qaDetailOpeningScroll={content:document.getElementById('sidebarContent').scrollTop,
                                  outer:document.getElementById('resourceSidebar').scrollTop};
                            },{once:true,capture:true})""")
                        activate(expected_result)
                        expect(page.locator("#detailCard.active h2")).to_be_visible()
                        if check_compact_detail:
                            second_opening_scroll=page.evaluate("window.qaDetailOpeningScroll")
                            # Render deliberately long synthetic notes through the real detail renderer
                            # (no database changes). Test native touch / keyboard scrolling.
                            page.evaluate("""()=>{
                                const r=results.find(row=>row.name==='Wic QA Fixture');
                                if(!r)throw Error('WIC fixture not loaded');
                                showDetail({...r,notes:'Synthetic long note for scroll testing. '.repeat(100)},
                                           document.querySelector('.resource-item'));
                            }""")
                            detail=page.locator("#detailCard")
                            assert detail.evaluate("e=>e.scrollHeight>e.clientHeight+150")
                            if opts.engine=="chromium" and mobile:
                                touch_scroll(context,page,detail)
                            else:
                                detail.focus();page.keyboard.press("End")
                            page.wait_for_function("document.querySelector('#detailCard').scrollTop>0")
                            # Sticky header and actual hit-testing stay accessible deep in the scrollport.
                            # This fixture intentionally has city/state/ZIP but no street
                            # address; never offer external navigation for it. Scroll the
                            # bottom feedback control instead of the removed buried link.
                            expect(detail.locator("#detailAddress .hm-map-actions a")).to_have_count(0)
                            expect(detail.locator("#detailAddress .hm-map-actions button:disabled")).to_have_count(2)
                            detail.locator("#feedbackAction").scroll_into_view_if_needed()
                            assert detail.evaluate("e=>e.scrollTop>0")
                            assert detail.evaluate("""e=>{
                                const r=e.getBoundingClientRect();
                                return [...e.querySelectorAll('.detail-toolbar button')].every(button=>{
                                  const b=button.getBoundingClientRect();
                                  const hit=document.elementFromPoint(b.x+b.width/2,b.y+b.height/2);
                                  return b.top>=r.top && b.bottom<=r.top+110 && hit && button.contains(hit);
                                });
                            }""")
                            capture(page, opts.screenshots, f"{opts.engine}-{name}-drawer-detail-scrolled-fixture")
                            # User-reported bleed: the real compact toolbar must
                            # begin at scrollport top and cover both inset gutters
                            # before and after scrolling. Check both themes, then
                            # restore the original dark, positioning and state.
                            old_detail_scroll=detail.evaluate("e=>e.scrollTop")
                            def sticky_surface(theme,simulated):
                                page.evaluate("t=>applyTheme(t,{persist:false})",theme)
                                expect(page.locator("html")).to_have_attribute("data-hm-theme",theme)
                                expected_surface="rgb(16, 21, 34)" if theme=="dark" else "rgb(237, 243, 245)"
                                for position in (0,0.5):
                                    detail.evaluate("""(e,f)=>e.scrollTop=Math.round((e.scrollHeight-e.clientHeight)*f)""",position)
                                    # The reduced-motion fixture gives otherwise unanimated elements a
                                    # 10ms default-property transition. Measure after two real frames,
                                    # not before the first sticky scrollport/theme paint. No color polling.
                                    page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
                                    metrics=detail.evaluate("""e=>{
                                      const h=e.querySelector('.detail-toolbar'),r=e.getBoundingClientRect(),b=h.getBoundingClientRect();
                                      const hc=getComputedStyle(h),ec=getComputedStyle(e),t=e.querySelector('#resourceDetailTitle').getBoundingClientRect();
                                      const body=e.querySelector('.hm-detail-body'),bc=getComputedStyle(body);
                                      const x=[b.left+4,b.left+b.width/2,b.right-4],y=b.top+3;
                                      const controls=[...h.querySelectorAll('button')].filter(n=>n.getClientRects().length).map(n=>{
                                        const a=n.getBoundingClientRect(),hit=document.elementFromPoint(a.x+a.width/2,a.y+a.height/2);
                                        return a.width>=44&&a.height>=44&&a.top>=b.top+parseFloat(hc.paddingTop)-1&&
                                          a.bottom<=b.bottom&&!!hit&&n.contains(hit)&&parseFloat(getComputedStyle(n).borderRadius)>=12;
                                      });
                                      return {scroll:e.scrollTop,t:b.top,r:r.top,l:b.left,rl:r.left,w:b.width,cw:e.clientWidth,
                                        position:hc.position,background:hc.backgroundColor,surface:ec.backgroundColor,padding:parseFloat(hc.paddingTop),
                                        title:t.top,headerBottom:b.bottom,cover:x.every(x=>{const hit=document.elementFromPoint(x,y);return !!hit&&h.contains(hit);}),
                                        controls,overflow:e.scrollWidth>e.clientWidth+1,scrollWidth:e.scrollWidth,
                                        bodyPadding:[parseFloat(bc.paddingLeft),parseFloat(bc.paddingRight)],
                                        headerPadding:[parseFloat(hc.paddingLeft),parseFloat(hc.paddingRight)]};
                                    }""")
                                    capture(page,opts.screenshots,f"{opts.engine}-{name}-{theme}-sticky-{simulated}-{position}-fixture")
                                    assert abs(metrics["t"]-metrics["r"])<=1 and abs(metrics["l"]-metrics["rl"])<=1,(theme,simulated,metrics)
                                    if metrics["overflow"]:
                                        print("STICKY OVERFLOW DIAGNOSTIC",json.dumps(detail.evaluate("""e=>{
                                          const r=e.getBoundingClientRect();return {cw:e.clientWidth,sw:e.scrollWidth,children:[...e.querySelectorAll('*')].filter(n=>n.getClientRects().length).map(n=>{
                                            const b=n.getBoundingClientRect();return {tag:n.tagName,id:n.id,cls:String(n.className?.baseVal||n.className||''),l:b.left,r:b.right,cw:n.clientWidth,sw:n.scrollWidth};
                                          }).filter(n=>n.r>r.left+e.clientWidth+1||n.l<r.left-1||n.sw>n.cw+1).slice(0,40)}}""")),flush=True)
                                    assert abs(metrics["w"]-metrics["cw"])<=2 and metrics["position"]=="sticky" and metrics["cover"] and not metrics["overflow"],metrics
                                    if simulated:assert metrics["bodyPadding"]==metrics["headerPadding"]==[28,30],metrics
                                    if metrics["background"]!=expected_surface or metrics["surface"]!=expected_surface:
                                        diagnostic=detail.evaluate("""e=>{
                                          const h=e.querySelector('.detail-toolbar'),root=document.documentElement;
                                          function paint(n){
                                            const c=getComputedStyle(n);
                                            return {bg:c.backgroundColor,transition:c.transitionProperty,animation:c.animationName,
                                              surface:c.getPropertyValue('--hm-surface'),inline:n.getAttribute('style'),
                                              animations:n.getAnimations().map(a=>({state:a.playState,property:a.transitionProperty}))};
                                          }
                                          const matches=[];
                                          function collect(rules,source,context=[]){
                                            for(const rule of rules){
                                              if(rule.selectorText && rule.style){
                                                for(const [label,n] of [['card',e],['toolbar',h]]){
                                                  let hit=false;try{hit=n.matches(rule.selectorText)}catch{}
                                                  if(hit && (rule.style.background||rule.style.backgroundColor||rule.style.transition||rule.style.animation)){
                                                    matches.push({label,source,context,selector:rule.selectorText,
                                                      bg:rule.style.background,color:rule.style.backgroundColor,
                                                      important:rule.style.getPropertyPriority('background-color'),
                                                      transition:rule.style.transition,animation:rule.style.animation});
                                                  }
                                                }
                                              } else if(rule.cssRules){
                                                let active=true;
                                                if(rule instanceof CSSMediaRule)active=matchMedia(rule.conditionText).matches;
                                                else if(rule instanceof CSSSupportsRule)active=CSS.supports(rule.conditionText);
                                                if(active)collect(rule.cssRules,source,[...context,rule.conditionText||rule.name||'group']);
                                              }
                                            }
                                          }
                                          for(const sheet of document.styleSheets){
                                            try{collect(sheet.cssRules,sheet.href||'inline')}catch(err){matches.push({sheet:sheet.href,error:String(err)})}
                                          }
                                          return {theme:root.dataset.hmTheme,parent:h.parentElement.id,
                                            direct:h.parentElement===e,card:paint(e),toolbar:paint(h),matches};
                                        }""")
                                        print("STICKY CSSOM DIAGNOSTIC",json.dumps(diagnostic),flush=True)
                                    assert metrics["background"]==metrics["surface"]==expected_surface,(theme,simulated,metrics)
                                    assert metrics["padding"]>=(54 if simulated else 18) and metrics["controls"] and all(metrics["controls"]),metrics
                                    if position==0:assert metrics["scroll"]==0 and metrics["title"]>=metrics["headerBottom"]-1,metrics
                                    else:assert metrics["scroll"]>0,metrics
                            try:
                                for current_theme in ("dark","light"):
                                    sticky_surface(current_theme,False)
                                # Native emulators expose zero safe-area insets;
                                # exercise the same CSS custom properties with a
                                # synthetic 54px top and unequal side insets.
                                if name=="iphone-14-portrait":
                                    detail.evaluate("""e=>{e.style.setProperty('--hm-detail-safe-top','54px');
                                        e.style.setProperty('--hm-detail-safe-left','28px');e.style.setProperty('--hm-detail-safe-right','30px');}""")
                                    for current_theme in ("dark","light"):
                                        sticky_surface(current_theme,True)
                            finally:
                                detail.evaluate("""e=>{for(const x of ['top','left','right'])e.style.removeProperty('--hm-detail-safe-'+x);}""")
                                page.evaluate("()=>applyTheme('dark',{persist:false})")
                                detail.evaluate("(e,v)=>e.scrollTop=v",old_detail_scroll)

                        activate(page.get_by_role("button", name="Back to map"))
                        expect(page.locator("#detailCard.active")).to_have_count(0)
                        if check_compact_detail:
                            expect(expected_result).to_be_focused()
                            expect(sidebar).to_have_attribute("data-drawer-position",before_detail_snap)
                            page.wait_for_function("""expected=>Math.abs(document.getElementById('sidebarContent').scrollTop-expected.content)<=3 &&
                              Math.abs(document.getElementById('resourceSidebar').scrollTop-expected.outer)<=3""",
                              arg=second_opening_scroll,timeout=2500)
                            assert not sidebar.evaluate("e=>e.inert") and not page.locator("#map").evaluate("e=>e.inert")
                            expect(page.locator("#count")).to_have_text("1")
                            expect(page.locator('.category-btn[data-type="wic"]')).to_have_attribute("aria-pressed","true")
                        activate(page.locator('.category-btn[data-type="all"]'))
                        expect(page.locator("#count")).to_have_text("7")
                        assert len(nearby_calls) == 9, nearby_calls
                        assert not legacy_calls, legacy_calls
                        assert zip_calls == ["60074"], zip_calls
                        if name in ("iphone-14-portrait", "desktop"):
                            # Restore nationwide scope before synthetic national statistics.
                            activate(page.locator("#resetFilters"))
                            expect(page.locator("#citySearchToggle")).to_have_attribute("aria-pressed","true")
                            expect(page.locator("#categoryScopeLabel")).to_contain_text("nationwide")
                            # Synthetic nationwide category breakdown; not real listings.
                            expect(page.locator('.category-btn[data-type="emergency-shelter"] .hm-category-count')).to_have_text("1")
                            saved_coverage = page.evaluate("""() => {
                                const saved = coverageSnapshot;
                                coverageSnapshot = {...saved, mapped_resources: 10240,
                                    mapped_breakdown: {...saved.mapped_breakdown, category: [
                                        {label:"affordable-housing",count:10202},
                                        {label:"emergency-shelter",count:22}, {label:"rental-assistance",count:16}
                                    ]}};
                                drawCoverage();
                                return saved;
                            }""")
                            expect(page.locator('.category-btn[data-type="emergency-shelter"] .hm-category-count')).to_have_text("22")
                            expect(page.locator('[data-type="affordable-housing"] .hm-category-count')).to_have_text("10,202")
                            expect(page.locator('[data-type="rental-assistance"] .hm-category-count')).to_have_text("16")
                            assert page.locator('[data-type="shelter"]').count() == 0
                            page.evaluate("(saved) => { coverageSnapshot = saved; drawCoverage(); }", saved_coverage)
                            activate(page.locator("#resetFilters"))
                            expect(page.locator("#search")).to_have_value("")
                            expect(page.locator("#searchRadius")).to_have_value("10")
                            expect(page.locator('[data-type="all"]')).to_have_attribute("aria-pressed", "true")
                            expect(page.locator("#count")).to_have_text("7")
                            expect(page.locator("#areaLabel")).to_have_text("Nationwide")
                            expect(page.locator("#resultsLink")).to_contain_text("7 resources (Nationwide)")
                            assert page.locator("#categoryScopeLabel").evaluate("el=>el.classList.contains('visually-hidden')")
                            expect(page.locator("#searchHint")).to_have_text("")
                            assert len(nearby_calls) == 9
                            page.evaluate("""() => showDetail(normalizeResource({title:"Pending QA fixture", status:"draft", category:"affordable-housing", source_name:"QA registry", source_url:"https://example.com/registry", lat:42.1,lng:-88},0),null)""")
                            expect(page.locator(".hm-review-info summary")).to_contain_text("Pending review")
                            page.locator(".hm-review-info").evaluate("e=>e.open=true")
                            expect(page.locator(".hm-review-explanation a")).to_have_attribute("href","https://example.com/registry")
                            expect(page.locator(".hm-review-explanation")).to_contain_text("individual review is pending")
                            expect(page.locator("#housingProgramCard")).to_contain_text("Affordable housing")
                            expect(page.locator("#costGuidance summary")).to_contain_text("Cost unknown")
                            expect(page.locator("#costGuidance .hm-cost-popover-panel a")).to_have_text("Confirm with provider")
                            expect(page.locator("#housingProgramCard [data-i18n=programCost]")).to_have_count(0)
                            assert "hm-pending-marker" not in page.evaluate("createMarkerIcon('affordable-housing').options.html")
                            # Official pinned source metadata, not a live listing or vacancy.
                            page.evaluate("""() => showDetail(normalizeResource({
                                title:"Housing program QA fixture",status:"draft",category:"affordable-housing",
                                address:"205 Canyon View Rd",state:"CA",city:"Colfax",zip:"95713",lat:39.1,lng:-120.9,
                                source_name:"HUD Multifamily Properties - Assisted",
                                source_url:"https://hudgis-hud.opendata.arcgis.com/datasets/f4721da932a94b218bdb5a861fd7429e_0",
                                source_record_id:"800001167"
                            },0),null)""")
                            program = page.locator("#housingProgramCard")
                            expect(program).to_contain_text("Section 8 (project-based)")
                            expect(page.locator("#costGuidance")).to_contain_text("Subsidized rent; not guaranteed free")
                            expect(program.locator("[data-i18n=programCost]")).to_have_count(0)
                            expect(program).to_contain_text("Older adults")
                            expect(program.locator("a[href='tel:+15303468115']")).to_be_visible()
                            program.locator(":scope > details > summary").evaluate("e => e.parentElement.open = true")
                            expect(program).to_contain_text("not vacancies")
                            expect(program).to_contain_text("67")
                            if name == "iphone-14-portrait":
                                capture(page, opts.screenshots, f"{opts.engine}-{name}-housing-program-fixture")
                            close = page.get_by_role("button", name="Back to map")
                            activate(close)

                        if name in ("iphone-14-portrait", "desktop"):
                            activate(page.locator("#zipSearchToggle"))
                            page.locator("#search").fill("99615")
                            activate(page.locator("#findResources"))
                            expect(page.locator("#searchHint")).to_contain_text("No listed matches")
                            expect(page.locator("#count")).to_have_text("0")
                            expect(page.locator("#categoryScopeLabel")).to_contain_text("selected area")
                            expect(page.locator('[data-type="all"] .hm-category-count')).to_have_text("0")
                            expect(page.locator('[data-type="wic"] .hm-category-count')).to_have_text("0")
                            activate(page.locator('.category-btn[data-type="wic"]'))
                            expect(page.get_by_role("link", name="Find WIC contacts through USDA")).to_have_attribute(
                                "href", "https://www.fns.usda.gov/wic/program-contacts"
                            )
                            expect(page.get_by_role("link", name="Find local help through 211")).to_be_attached()
                            assert not legacy_calls
                            activate(page.locator("#resultsLink"))
                            expect(page.locator("#resultsHeading")).to_be_focused()
                            if name == "iphone-14-portrait":
                                capture(page, opts.screenshots, f"{opts.engine}-{name}-referrals-no-fixture-matches")
                                audit_accessibility(page, opts.axe_core, name, "no-results")

                        if name == "desktop":
                            page.route("**/api/v2/resources/nearby?*", lambda r: r.fulfill(status=500))
                            page.locator("#search").fill("60074")
                            page.locator("#findResources").click()
                            expect(page.locator("#searchHint")).to_contain_text("temporarily unavailable")
                            assert not legacy_calls
                            page.unroute("**/api/v2/resources/nearby?*")
                            page.route("**/api/v2/resources/nearby?*", lambda r: r.fulfill(status=404))
                            page.locator("#findResources").click()
                            expect(page.locator("#count")).to_have_text("1")
                            assert len(legacy_calls) == 1, legacy_calls
                            page.locator('.category-btn[data-type="all"]').click()
                            expect(page.locator("#count")).to_have_text("7")
                            assert len(legacy_calls) == 1, "Compatibility dataset should be fetched once"

                            # Approximate 200% browser zoom by testing the equivalent CSS
                            # viewport. This does not exercise physical-device pinch or keyboard.
                            page.set_viewport_size({"width": 960, "height": 540})
                            page.add_style_tag(content="""button, label, select, input, .subtitle,
                                .stats, #searchHint, .detail-value { font-size: 20px !important; }""")
                            assert page.evaluate("document.documentElement.scrollWidth") <= 960
                            page.locator("#findResources").scroll_into_view_if_needed()
                            expect(page.locator("#findResources")).to_be_in_viewport(ratio=1)
                            page.locator('.category-btn[data-type="wic"]').scroll_into_view_if_needed()
                            expect(page.locator('.category-btn[data-type="wic"]')).to_be_in_viewport(ratio=1)
                            capture(page, opts.screenshots, f"{opts.engine}-desktop-reflow-960x540-large-text")

                        if name in ("iphone-se","iphone-14-portrait"):
                            # Persistent actions: use real taps after reaching the
                            # bottom of the full category list, never force clicks.
                            action_row=page.locator("#drawerSearchActions")
                            find=page.locator("#findResources")
                            clear=page.locator("#resetFilters")
                            def assert_actions_visible():
                                expect(action_row).to_be_in_viewport(ratio=1)
                                assert page.evaluate("""()=>{
                                    const row=document.querySelector('#drawerSearchActions'),f=document.querySelector('#findResources'),c=document.querySelector('#resetFilters'),footer=document.querySelector('#helpmapFooter');
                                    const r=row.getBoundingClientRect(),a=f.getBoundingClientRect(),b=c.getBoundingClientRect(),z=footer.getBoundingClientRect();
                                    return f.form?.id==='resourceSearch' && document.querySelectorAll('#findResources').length===1 &&
                                      document.querySelectorAll('#resetFilters').length===1 && a.height>=44 && b.height>=44 &&
                                      Math.abs(a.top-b.top)<1 && a.width>b.width && r.bottom<=z.top+1 &&
                                      [f,c].every(e=>{const q=e.getBoundingClientRect();return e.contains(document.elementFromPoint(q.x+q.width/2,q.y+q.height/2));});
                                }"""), "Persistent action row must be visible, accessible and above footer"
                            clear.tap()
                            page.locator("#zipSearchToggle").tap()
                            expect(page.locator("#searchHint")).to_have_text("")
                            expect(page.locator("#searchModeNote")).to_have_text("")
                            assert_actions_visible()
                            # Empty geography now intentionally searches nationwide.
                            # Keep the invalid-input regression by entering a nonempty,
                            # malformed ZIP before using the visible sticky Find action.
                            page.locator("#search").fill("6007")
                            before_requests=len(nearby_calls)
                            grid.locator(".category-btn").nth(grid.locator(".category-btn").count()//2).scroll_into_view_if_needed()
                            assert scroll_surface.evaluate("e=>e.scrollTop>0")
                            assert_actions_visible()
                            grid.locator(".category-btn").last.scroll_into_view_if_needed()
                            assert_actions_visible()
                            find.tap()
                            expect(page.locator("#searchHint")).to_have_text("Please enter a valid 5-digit U.S. ZIP code.")
                            expect(page.locator("#searchHint")).to_be_in_viewport(ratio=1)
                            assert len(nearby_calls)==before_requests
                            page.locator("#search").fill("60074")
                            expect(page.locator("#searchHint")).to_have_text("")
                            page.locator("#multiCategories").tap()
                            page.locator('.category-btn[data-type="food"]').tap()
                            page.locator('.category-btn[data-type="wic"]').tap()
                            expect(page.locator('.category-btn[data-type="food"]')).to_have_attribute("aria-pressed","true")
                            expect(page.locator('.category-btn[data-type="wic"]')).to_have_attribute("aria-pressed","true")
                            grid.locator(".category-btn").last.scroll_into_view_if_needed()
                            assert_actions_visible()
                            assert len(nearby_calls)==before_requests
                            capture(page,opts.screenshots,f"{opts.engine}-{name}-sticky-actions-fixture")
                            find.tap()
                            expect(sidebar).to_have_attribute("data-drawer-position","peek")
                            expect(action_row).to_be_hidden()
                            assert len(nearby_calls)==before_requests+1, nearby_calls
                            assert sorted(parse_qs(urlparse(nearby_calls[-1]).query)["categories"])==["food","wic"]
                            toggle.tap()
                            expect(sidebar).to_have_attribute("data-drawer-position","full")
                            expect(page.locator("#count")).to_have_text("2")
                            grid.locator(".category-btn").last.scroll_into_view_if_needed()
                            assert_actions_visible()
                            clear.tap()
                            expect(page.locator("#search")).to_have_value("")
                            expect(page.locator('[data-type="all"]')).to_have_attribute("aria-pressed","true")
                            expect(page.locator("#multiCategories")).to_have_attribute("aria-pressed","false")
                            assert len(nearby_calls)==before_requests+1
                            assert_actions_visible()
                            print("Sticky actions regression PASS",name,flush=True)

                        if name=="iphone-14-portrait":
                            # Both Chromium and WebKit: same card DOM, no extra
                            # question inside CTA, preserve review help and hours.
                            page.evaluate("""r=>showDetail(normalizeResource(r,0),drawerToggle)""",{
                                "id":999999,"status":"draft","category":"benefits","title":"SSA qualification layout fixture",
                                "address":"6745 NETWORK PL","city":"Indianapolis","state":"IN","zip":"46278",
                                "source_name":"Social Security Administration","source_url":"https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html",
                                "source_record_id":"ssa-layout-fixture",
                                "operating_hours":{"basis":"source-confirmed","timezone":"America/Indiana/Indianapolis",
                                    "valid_from":"2020-01-01","valid_through":"2099-12-31",
                                    "exceptions_confirmed_from":"2020-01-01","exceptions_confirmed_through":"2099-12-31",
                                    "weekly":[[[540,960]] for _ in range(5)]+[[],[]],"exceptions":{}},
                                "working_hours":"Mon–Fri 9 am–4 pm","lat":39.87,"lng":-86.28})
                            cta=page.locator("#housingProgramCard .hm-qualification a")
                            expect(cta).to_have_text("See if you qualify")
                            expect(cta).to_have_attribute("href","https://www.ssa.gov/prepare/check-eligibility-for-benefits")
                            expect(cta.locator(".hm-question")).to_have_count(0)
                            expect(page.locator(".hm-review-info .hm-question")).to_have_count(1)
                            expect(page.locator("#detailAddress + #detailOpeningHours .hm-hours-text")).to_have_text("Mon–Fri 9 am–4 pm")
                            assert cta.evaluate("e=>e.getBoundingClientRect().height>=44 && e.scrollWidth<=e.clientWidth+1")
                            for lang,label in (("es","Consulta si cumples los requisitos"),("uk","Перевірте, чи відповідаєте вимогам"),("ru","Проверьте, подходите ли вы"),("en","See if you qualify")):
                                page.evaluate("lang=>HelpMapI18n.setLanguage(lang)",lang)
                                expect(cta).to_have_text(label)
                                expect(cta).to_have_attribute("href","https://www.ssa.gov/prepare/check-eligibility-for-benefits")
                            assert_qualification_decoration(page,cta)
                            capture(page,opts.screenshots,f"{opts.engine}-{name}-ssa-qualification-fixture")
                            activate(page.locator(".detail-back"))

                        if name=="iphone-14-portrait":
                            # Isolate this final fixture in a new document. A
                            # mocked VisualViewport drives the real keyboard
                            # docking sensors in either engine; not a claim of
                            # a physical iOS keyboard or Safari chrome test.
                            page.add_init_script("""(()=>{
                                const native=window.visualViewport;
                                if(!native)return;
                                const v=new EventTarget();
                                let simulated=null;
                                for(const key of ['width','height','scale','offsetTop','offsetLeft','pageTop','pageLeft'])
                                    Object.defineProperty(v,key,{get:()=>simulated&&key in simulated?simulated[key]:native[key]});
                                Object.defineProperty(window,'visualViewport',{configurable:true,value:v});
                                window.fixtureKeyboard=(height,scale=1)=>{
                                    simulated={height,scale,offsetTop:0,offsetLeft:0};
                                    v.dispatchEvent(new Event('resize'));
                                };
                            })();""")
                            page.goto(base,wait_until="domcontentloaded")
                            expect(page.locator("#resourceList")).to_contain_text("Choose a state",timeout=12000)
                            state=page.locator("#stateInput");city=page.locator("#searchCity")
                            state.focus()
                            expect(state).to_have_attribute("aria-expanded","true")
                            expect(sidebar).not_to_have_class(re.compile("hm-keyboard-picker"))
                            def simulated_height(height, minimum, field, list_id):
                                page.evaluate("height=>window.fixtureKeyboard(height)",height)
                                expect(sidebar).to_have_class(re.compile("hm-keyboard-picker"))
                                expect(page.locator("#drawerSearchActions")).to_be_hidden()
                                page.wait_for_function("""h=>Math.abs(document.querySelector('.sidebar').getBoundingClientRect().height-(h-10))<2""",arg=height)
                                metrics=page.evaluate("""([fieldId,listId])=>{
                                  const input=document.getElementById(fieldId),list=document.getElementById(listId),
                                    surface=document.getElementById('sidebarContent'),pane=surface.getBoundingClientRect(),
                                    field=input.getBoundingClientRect(),css=getComputedStyle(list);
                                  const visible=[...list.querySelectorAll('[role=option]')].filter(e=>{
                                    const r=e.getBoundingClientRect();
                                    return r.top>=Math.max(field.bottom,pane.top)-1 && r.bottom<=pane.bottom+1 &&
                                      e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
                                  }).length;
                                  return {visible,fieldTop:field.top,fieldBottom:field.bottom,paneTop:pane.top,paneBottom:pane.bottom,
                                    listMax:css.maxHeight,listOverflow:css.overflowY,scroll:getComputedStyle(surface).overflowY};
                                }""",[field,list_id])
                                assert metrics["visible"]>=minimum,metrics
                                assert metrics["fieldTop"]>=metrics["paneTop"]-1 and metrics["fieldBottom"]<=metrics["paneBottom"]+1,metrics
                                assert metrics["listMax"]=="none" and metrics["listOverflow"]=="visible" and metrics["scroll"]=="auto",metrics
                                return metrics
                            for h,n in ((620,5),(352,3),(240,2)):
                                print("Keyboard picker fixture",opts.engine,h,simulated_height(h,n,"stateInput","stateChoices"),flush=True)
                            # Native Chromium touch input; WebKit's portable
                            # Playwright API has no touch-move gesture, so its
                            # fixture exercises real tap and keyboard traversal.
                            if opts.engine=="chromium":
                                touch=context.new_cdp_session(page)
                                surface=page.locator("#sidebarContent")
                                box=surface.bounding_box()
                                x=box["x"]+box["width"]/2; start_y=box["y"]+box["height"]-25
                                touch.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":start_y}]})
                                for dy in range(15,106,15):
                                    touch.send("Input.dispatchTouchEvent",{"type":"touchMove","touchPoints":[{"x":x,"y":start_y-dy}]})
                                    page.wait_for_timeout(25)
                                touch.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
                                page.wait_for_function("()=>document.querySelector('#sidebarContent').scrollTop>0")
                                assert page.locator("#stateChoices").evaluate("e=>e.scrollTop===0")
                                touch.detach()
                            # Arrow navigation must use the same scroll surface,
                            # not a trapped nested list; field remains sticky.
                            for _ in range(12): state.press("ArrowDown")
                            assert page.locator("#sidebarContent").evaluate("e=>e.scrollTop>0")
                            assert page.locator("#stateChoices").evaluate("e=>e.scrollTop===0")
                            expect(state).to_be_focused()
                            state.fill("Illin")
                            # Partial text must not select the hidden canonical
                            # state until a real tap activates the exact option.
                            expect(page.locator("#searchState")).to_have_value("")
                            option=page.get_by_role("option",name="Illinois",exact=True)
                            expect(option).to_be_visible()
                            page.wait_for_function("""()=>document.querySelector('#sidebarContent').scrollTop===0""")
                            option.tap()
                            expect(state).to_have_value("Illinois")
                            expect(page.locator("#searchState")).to_have_value("IL")
                            expect(state).to_have_attribute("aria-expanded","false")
                            expect(sidebar).not_to_have_class(re.compile("hm-keyboard-picker"))
                            expect(page.locator("#drawerSearchActions")).to_be_visible()
                            city.focus()
                            expect(city).to_have_attribute("aria-expanded","true")
                            expect(page.locator("#cityChoicesList")).to_contain_text("Palatine",timeout=12000)
                            assert simulated_height(352,3,"searchCity","cityChoicesList")["visible"]>=3
                            city.fill("Palat")
                            # Census place names carry a legal designation in
                            # the real fixture data. Assert the exact selected
                            # option, not the typed display-name prefix.
                            option=page.get_by_role("option",name="Palatine village",exact=True)
                            expect(option).to_be_visible()
                            option.tap()
                            expect(city).to_have_value("Palatine village")
                            expect(city).to_have_attribute("aria-expanded","false")
                            expect(sidebar).not_to_have_class(re.compile("hm-keyboard-picker"))
                            # Pinch and keyboard closing are independent, and
                            # normal controls must reappear without page reload.
                            state.focus()
                            expect(sidebar).to_have_class(re.compile("hm-keyboard-picker"))
                            page.evaluate("window.fixtureKeyboard(352,1.3)")
                            expect(sidebar).not_to_have_class(re.compile("hm-keyboard-docked"))
                            expect(sidebar).not_to_have_class(re.compile("hm-keyboard-picker"))
                            state.blur()
                            page.evaluate("window.fixtureKeyboard(844,1)")
                            expect(sidebar).not_to_have_class(re.compile("hm-keyboard-docked"))
                            expect(page.locator("#drawerSearchActions")).to_be_visible()
                            print("Keyboard picker state/city selection and restore PASS",opts.engine,flush=True)

                        print(json.dumps({"viewport":name,"stage":"after","dimensions":initial,
                                          "testedCategories":list(CATEGORIES), "scrollInput":scroll_mode,
                                          "touchTap":mobile, "keyboardChecks":"skip, filter, detail focus, Escape"}))
                    finally:
                        context.close()
            finally:
                browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)

if __name__ == "__main__":
    main()

