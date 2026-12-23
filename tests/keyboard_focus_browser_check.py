"""Offline regression for keyboard focus when reopening a drawer and entering a map marker."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app


def focused_target(page):
    """Nine-point viewport hit test of the actual focused element."""
    return page.evaluate("""() => {
        const e = document.activeElement, r = e.getBoundingClientRect();
        let hits = 0;
        for (const a of [.2,.5,.8]) for (const b of [.2,.5,.8]) {
            const hit = document.elementFromPoint(r.left+r.width*a, r.top+r.height*b);
            if (hit && (e === hit || e.contains(hit))) hits++;
        }
        return {id:e.id, tag:e.tagName, marker:e.matches('.hm-state-bubble'),
                focusVisible:e.matches(':focus-visible'), hits};
    }""")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--leaflet-cache", required=True, type=Path)
    parser.add_argument("--executable")
    args = parser.parse_args()
    failures = []
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(tmp) / "fixture.db")
        try:
            browser = pw.chromium.launch(**({"executable_path":args.executable} if args.executable else {}))
            try:
                for motion in ("reduce", "no-preference"):
                    for profile in ("desktop", "iphone14"):
                        device = ({"viewport":{"width":1440,"height":900}} if profile == "desktop"
                                  else {k:v for k,v in pw.devices["iPhone 14"].items() if k != "default_browser_type"})
                        context = browser.new_context(**device, locale="en-US", reduced_motion=motion, service_workers="block")
                        try:
                            page = context.new_page()
                            errors = []
                            page.on("pageerror", lambda exc: errors.append(str(exc)))

                            def route_request(route):
                                u = urlparse(route.request.url)
                                if u.netloc == urlparse(base).netloc:
                                    route.continue_()
                                elif u.netloc == "unpkg.com":
                                    asset = args.leaflet_cache / u.path.rsplit("/",1)[-1]
                                    if asset.is_file():
                                        route.fulfill(path=asset, content_type="text/css" if asset.suffix == ".css" else "application/javascript",
                                                      headers={"Access-Control-Allow-Origin":"*"})
                                    else:
                                        route.abort()
                                else:
                                    route.abort()
                            page.route("**/*", route_request)
                            page.goto(base)
                            page.wait_for_function("coverageSnapshot !== null")
                            page.locator(".hm-state-bubble").first.wait_for(state="attached")
                            toggle = page.locator("#sidebarToggle")
                            expect(toggle).to_have_attribute("aria-expanded","true")
                            if profile == "desktop":
                                # Reproduce the original keyboard history before re-opening.
                                for _ in range(45):
                                    page.keyboard.press("Tab")
                                    if focused_target(page)["marker"]:
                                        page.wait_for_timeout(400)
                                if toggle.get_attribute("aria-expanded") == "false":
                                    toggle.focus()
                                    page.keyboard.press("Enter")
                                    page.wait_for_timeout(400)
                                toggle.focus()
                                page.keyboard.press("Enter")
                                expect(toggle).to_have_attribute("aria-expanded","false")
                                page.wait_for_timeout(400)
                                page.locator("#sidebarReopen").focus()
                                page.keyboard.press("Enter")
                                expect(toggle).to_have_attribute("aria-expanded","true")
                                # Allow the guarded native-keyboard focus fallback and drawer transition.
                                page.wait_for_timeout(400)
                                focus = focused_target(page)
                                ok = focus["id"] == "sidebarToggle" and focus["hits"] > 0 and focus["focusVisible"]
                                scenario = "reopen-restores-visible-focus"
                            else:
                                # Sequential, browser-native keyboard navigation; never focus a marker programmatically.
                                for _ in range(100):
                                    page.keyboard.press("Tab")
                                    if focused_target(page)["marker"]:
                                        break
                                page.wait_for_timeout(400)
                                focus = focused_target(page)
                                ok = focus["marker"] and focus["hits"] > 0 and focus["focusVisible"]
                                scenario = "mobile-marker-keyboard-focus-visible"
                            print(json.dumps({"profile":profile,"motion":motion,"scenario":scenario,
                                              "focus":focus,"pageErrors":errors,"pass":ok and not errors}), flush=True)
                            if not ok or errors:
                                failures.append(f"{profile}/{motion}/{scenario}: {focus}; errors={errors}")
                        finally:
                            context.close()
            finally:
                browser.close()
        finally:
            server.should_exit = True
            thread.join(5)
    assert not failures, "\n".join(failures)
    print("PASS: 4 keyboard accessibility regression profiles", flush=True)


if __name__ == "__main__":
    main()
