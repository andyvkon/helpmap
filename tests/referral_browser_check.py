"""Exercise official links shown when selected services have no public map result."""
import argparse
from pathlib import Path
import tempfile
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app

HUD = "https://www.hud.gov/findshelter"
ENERGY = "https://www.usa.gov/help-with-energy-bills"
DOJ = "https://www.justice.gov/ovw/resources-victims-and-survivors"
NATIONAL = "https://211.org/"
TAX_AIDE = "https://taxaide.aarpfoundation.org/"
IRS = "https://freetaxassistance.for.irs.gov/s/sitelocator"

def run(args):
    args.evidence.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(tmp) / "referrals.db")
        try:
            browser = pw.chromium.launch(executable_path=str(args.browser))
            device = dict(pw.devices["iPhone 14"])
            device.pop("default_browser_type", None)
            page = browser.new_page(**device, locale="en-US", reduced_motion="reduce")
            rejected = []
            page.on("pageerror", lambda error: rejected.append(str(error)))

            def leaflet(route):
                leaf = args.leaflet / urlparse(route.request.url).path.rsplit("/", 1)[-1]
                if leaf.exists():
                    route.fulfill(path=leaf, content_type="text/css" if leaf.suffix == ".css"
                                  else "application/javascript", headers={"Access-Control-Allow-Origin":"*"})
                else:
                    route.abort()

            page.route("https://unpkg.com/**", leaflet)
            page.route("https://tiles.stadiamaps.com/**", lambda route: route.abort())
            page.route("https://api.zippopotam.us/us/**", lambda route: route.fulfill(
                json={"places":[{"latitude":"42.115","longitude":"-88.016"}]},
                headers={"Access-Control-Allow-Origin":"*"}))
            page.goto(base + "/")
            links = page.locator("#resourceList .empty-results a")
            expect(links).to_have_count(0)
            page.locator("#advancedCategories summary").click()
            for value in ("emergency-shelter", "utility", "domestic-violence") + (() if args.before else ("tax-preparation",)):
                page.locator(f'#advancedCategories input[value="{value}"]').check()
            page.locator("#applyCategories").click()
            page.locator("#search").fill("60074")
            page.locator("#findResources").click()
            expected = [NATIONAL] if args.before else [HUD, ENERGY, DOJ, IRS, TAX_AIDE, NATIONAL]
            expect(links).to_have_count(len(expected))
            marks = links.evaluate_all("(nodes) => nodes.map(node => [node.href, node.rel])")
            assert {it[0] for it in marks} == set(expected), marks
            if not args.before:
                assert all("noreferrer" in it[1] and "noopener" in it[1] for it in marks)
                for language, phrase in (("es", "energía"), ("uk", "комунальних"), ("ru", "коммунальных"), ("en", "energy")):
                    page.evaluate("(lang) => HelpMapI18n.setLanguage(lang)", language)
                    expect(links.locator(f'xpath=self::a[@href="{ENERGY}"]')).to_contain_text(phrase)
                    tax_text = {"en":"tax preparation","es":"impuestos","uk":"податкову","ru":"декларацией"}[language]
                    expect(links.locator(f'xpath=self::a[@href="{IRS}"]')).to_contain_text(tax_text)
                    aide_text = "tributaria" if language == "es" else tax_text if language != "en" else "free tax help"
                    expect(links.locator(f'xpath=self::a[@href="{TAX_AIDE}"]')).to_contain_text(aide_text)
            page.locator("#resourceList .empty-results").scroll_into_view_if_needed()
            page.screenshot(path=args.evidence / ("01_before.png" if args.before else "02_after.png"), scale="css")
            if not args.before:
                page.route("**/api/v2/resources/nearby?**", lambda route: route.fulfill(status=503, json={}))
                page.locator("#findResources").click()
                expect(page.locator("#resourceList .empty-results")).to_contain_text("While HelpMap search is unavailable")
                expect(links).to_have_count(len(expected))
                page.locator("#resourceList .empty-results").scroll_into_view_if_needed()
                page.screenshot(path=args.evidence / "03_backend_unavailable.png", scale="css")
            assert not rejected, rejected
            print("Before: only 211" if args.before else "After: all 6 distinct referrals including IRS and AARP, 4 languages, privacy, and outage fallback")
        finally:
            server.should_exit = True
            thread.join(timeout=10)

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--browser",type=Path,required=True)
    p.add_argument("--leaflet",type=Path,required=True)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--before",action="store_true")
    run(p.parse_args())
