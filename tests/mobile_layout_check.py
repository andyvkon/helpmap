"""Run against HelpMap's FastAPI entry point and an isolated SQLite database.

From root: pip install playwright; python -m playwright install chromium webkit
Then: python tests/mobile_layout_check.py --engine webkit --screenshots /tmp/helpmap-qa
Optionally point --leaflet-cache to locally cached copies of the four pinned CDN files.
"""
import argparse
import json
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import uvicorn
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import db

CATEGORIES = ("food", "shelter", "medical", "legal", "jobs", "clothing", "wic")
VIEWPORTS = {
    "iphone-14-portrait": (390, 844),
    "iphone-14-landscape": (844, 390),
    "small-phone": (320, 568),
    "tablet": (768, 1024),
    "small-laptop": (1024, 600),
    "desktop": (1440, 900),
}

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

def capture(page, directory, name):
    if directory:
        page.screenshot(path=directory / f"{name}.png", animations="disabled",
                        scale="css", timeout=10000)

def measure(panel):
    return panel.evaluate("""e => {
        const last = e.querySelector('.category-btn:last-child');
        const ebox = e.getBoundingClientRect(), lastBox = last.getBoundingClientRect();
        return {clientHeight: e.clientHeight, scrollHeight: e.scrollHeight,
                scrollTop: e.scrollTop, overflow: getComputedStyle(e).overflowY,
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
    opts = arg.parse_args()
    if opts.screenshots:
        opts.screenshots.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(tmp) / "fixture.db")
        try:
            engine = getattr(pw, opts.engine)
            launch = {"executable_path": opts.chromium_executable} if opts.chromium_executable else {}
            browser = engine.launch(**launch)
            try:
                for name, (width,height) in VIEWPORTS.items():
                    if opts.before and name != "iphone-14-portrait":
                        continue
                    mobile = name.startswith(("iphone", "small-phone", "tablet"))
                    profile = "iPad Mini" if name == "tablet" else "iPhone 14"
                    device = {
                        k:v for k,v in pw.devices[profile].items()
                        if k not in ("default_browser_type", "viewport", "screen")
                    } if mobile else {}
                    context = browser.new_context(**device, viewport={"width":width,"height":height})
                    try:
                        page = context.new_page()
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
                                                  else "application/javascript")
                                else:
                                    route.continue_()
                            page.route("https://unpkg.com/**", fulfill_leaflet)
                        page.goto(base, wait_until="domcontentloaded")
                        if opts.before:
                            expect(page.locator("#mapStatus")).to_have_text("Loaded 7 resources", timeout=12000)
                        else:
                            expect(page.locator("#resourceList")).to_contain_text("Enter a ZIP code", timeout=12000)
                            assert not (nearby_calls or legacy_calls or zip_calls), "Network fetch on map startup"
                        sidebar = page.locator(".sidebar")
                        initial = measure(sidebar)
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
                        if initial["scrollHeight"] > initial["clientHeight"]:
                            if opts.engine == "webkit" and mobile:
                                # Playwright WebKit does not implement mouse-wheel input in touch mode.
                                sidebar.focus()
                                page.keyboard.press("End")
                            else:
                                box = sidebar.bounding_box()
                                page.mouse.move(box["x"] + box["width"]*.6, box["y"]+box["height"]*.6)
                                page.mouse.wheel(0, 280)
                            page.wait_for_function("document.querySelector('.sidebar').scrollTop > 0", timeout=3000)
                            sidebar.evaluate("e => {e.scrollTop = 0; e.blur();}")
                        locate = page.locator("#locateBtn")
                        assert locate.evaluate("""e => {
                            const r=e.getBoundingClientRect();
                            return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===e;
                        }""")
                        capture(page, opts.screenshots, f"{opts.engine}-{name}-after")
                        page.locator("#search").fill("60074")
                        page.locator("#findResources").click()
                        expect(page.locator("#count")).to_have_text("7")
                        for category in CATEGORIES:
                            button = page.locator(f'.category-btn[data-type="{category}"]')
                            button.click()
                            expect(button).to_have_attribute("aria-pressed", "true")
                            expect(page.locator("#count")).to_have_text("1")
                            result = page.locator(".resource-item")
                            expect(result).to_contain_text(f"{category.title()} QA Fixture")
                        expected_result = page.locator(".resource-item")
                        if mobile:
                            expected_result.tap()
                        else:
                            expected_result.click()
                        expect(page.locator("#detailCard.active h2")).to_have_text("Wic QA Fixture")
                        expect(page.locator("#detailCard a[href='https://example.com/source']")).to_have_text("QA fixture only")
                        expect(page.locator("#detailCard")).to_contain_text("2026-12-14")
                        if name == "iphone-14-portrait":
                            capture(page, opts.screenshots, f"{opts.engine}-{name}-wic-details-fixture")
                        page.get_by_role("button", name="Back to map").click()
                        expect(page.locator("#detailCard.active")).to_have_count(0)
                        page.locator('.category-btn[data-type="all"]').click()
                        expect(page.locator("#count")).to_have_text("7")
                        assert len(nearby_calls) == 9, nearby_calls
                        assert not legacy_calls, legacy_calls
                        assert zip_calls == ["60074"], zip_calls

                        if name in ("iphone-14-portrait", "desktop"):
                            page.locator("#search").fill("99615")
                            page.locator("#findResources").click()
                            expect(page.locator("#searchHint")).to_contain_text("No listed matches")
                            page.locator('.category-btn[data-type="wic"]').click()
                            expect(page.get_by_role("link", name="Find WIC contacts through USDA")).to_have_attribute(
                                "href", "https://www.fns.usda.gov/wic/program-contacts"
                            )
                            expect(page.get_by_role("link", name="Find local help through 211")).to_be_attached()
                            assert not legacy_calls
                            page.locator("#resultsLink").click()
                            expect(page.locator("#resultsHeading")).to_be_focused()
                            if name == "iphone-14-portrait":
                                capture(page, opts.screenshots, f"{opts.engine}-{name}-referrals-no-fixture-matches")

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

                        print(json.dumps({"viewport":name,"stage":"after","dimensions":initial,
                                          "testedCategories":list(CATEGORIES)}))
                    finally:
                        context.close()
            finally:
                browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)

if __name__ == "__main__":
    main()
