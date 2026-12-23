"""Run an isolated Chromium check of HelpMap's public PWA shell and offline boundaries."""
import argparse
import json
from pathlib import Path
import tempfile
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app

API = "/api/v2/resources/nearby?lat=42.115&lng=-88.016&radius=10&category=all&limit=4"
MAP = "/web/helpmap/index.html"
EXPECTED_CACHE = [
    "/web/helpmap/icons/helpmap-192.png", "/web/helpmap/icons/helpmap-512.png",
    "/web/helpmap/manifest.webmanifest", "/web/helpmap/offline.html",
]
HEAD = """  <meta name="theme-color" content="#0d1624">
  <link rel="manifest" href="./manifest.webmanifest">
  <link rel="apple-touch-icon" href="./icons/helpmap-192.png">
  <script src="./pwa-register.js" defer></script>
"""

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable")
    parser.add_argument("--leaflet-cache", required=True, type=Path)
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--with-test-head", action="store_true",
                        help="Attach the documented head tags to the local browser response only; use before integration.")
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(directory) / "pwa-fixture.db")
        try:
            launch = {"executable_path": opts.executable} if opts.executable else {}
            browser = pw.chromium.launch(**launch)
            config = {k: v for k, v in pw.devices["Pixel 7"].items() if k != "default_browser_type"}
            context = browser.new_context(**config, locale="en-US")
            if opts.with_test_head:
                # Fetch the real served HTML; inject only the pending head tags in this test context.
                def with_head(route):
                    res = route.fetch()
                    html = res.text()
                    assert "</head>" in html
                    route.fulfill(response=res,body=html.replace("</head>",HEAD+"</head>",1))
                # Subsequent navigations and the service worker's network requests are not injected.
                context.route(base + MAP, with_head, times=1)
            page = context.new_page()
            def cached_leaflet(route):
                filename = urlparse(route.request.url).path.rsplit("/", 1)[-1]
                path = opts.leaflet_cache / filename
                if path.is_file():
                    route.fulfill(path=path, content_type="text/css" if path.suffix == ".css" else "application/javascript", headers={"Access-Control-Allow-Origin":"*"})
                else:
                    route.abort()
            context.route("https://unpkg.com/**", cached_leaflet)
            context.route("https://tiles.stadiamaps.com/**", lambda route: route.abort())
            initial_response=page.goto(base + MAP)
            assert initial_response and "no-store" in initial_response.headers.get("cache-control",""), "Uncontrolled initial map must not enter browser cache"
            expect(page.locator("#stateInput")).to_be_visible()
            page.wait_for_function("Boolean(navigator.serviceWorker.controller)", timeout=15000)
            assert page.evaluate("""async()=>{const r=await fetch('./pwa-register.js',{cache:'no-store'});return r.ok && (r.headers.get('cache-control')||'').includes('no-store');}"""), "Controlled UI script response must not enter browser cache"
            cdp = context.new_cdp_session(page)
            parsed = cdp.send("Page.getAppManifest")
            assert parsed["url"].endswith("/web/helpmap/manifest.webmanifest"), parsed
            assert not [error for error in parsed["errors"] if error.get("critical")], parsed
            manifest = json.loads(parsed["data"])
            assert manifest["scope"] == "./" and manifest["start_url"] == "./index.html"
            assert manifest["display"] == "standalone"
            assert [i["sizes"] for i in manifest["icons"]] == ["192x192", "512x512"]
            assert page.evaluate("""async () => {
                const icon = await createImageBitmap(await (await fetch('./icons/helpmap-192.png')).blob());
                return icon.width === 192 && icon.height === 192;
            }""")
            assert page.evaluate("async path => (await fetch(path, {cache:'no-store'})).ok", API)
            assert page.evaluate("async path => (await fetch(path, {cache:'no-store'})).ok", MAP + "?zip=60074")
            def cached_paths():
                return page.evaluate("""async () => {
                    const names = (await caches.keys()).filter(key => key.startsWith('helpmap-public-offline-'));
                    const entries = await Promise.all(names.map(async name => (await caches.open(name)).keys()));
                    return entries.flat().map(req => new URL(req.url).pathname + new URL(req.url).search).sort();
                }""")
            assert cached_paths() == EXPECTED_CACHE
            context.set_offline(True)
            page.goto(base + MAP, wait_until="domcontentloaded")
            expect(page.get_by_role("heading",name="HelpMap is offline")).to_be_visible()
            expect(page.get_by_text("No current listings.")).to_be_visible()
            no_stale = """async (paths) => {
                for (const path of paths) {
                    try { await fetch(path, {cache:'no-store'}); return false; } catch {}
                }
                return true;
            }"""
            assert page.evaluate(no_stale,[API,MAP+"?zip=60074","/web/admin.html"])
            assert cached_paths() == EXPECTED_CACHE
            if opts.screenshot:
                opts.screenshot.parent.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=opts.screenshot,animations="disabled",scale="css")
            context.set_offline(False)
            page.get_by_role("link", name="Try the map again").click()
            expect(page.locator("#stateInput")).to_be_visible()
            context.close()
            browser.close()
            print("Chromium: manifest and icon valid; worker activated; exact four static cache entries; offline fallback shown; API, query-bearing and admin requests uncached; online retry restored map.")
        finally:
            server.should_exit = True
            thread.join(timeout=10)

if __name__ == "__main__":
    main()
