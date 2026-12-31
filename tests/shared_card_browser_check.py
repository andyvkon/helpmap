"""Offline staging origin. Mock every request, including proof, tiles and analytics."""
import argparse
import hashlib
import mimetypes
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, expect
from national_overview_cost_cache_browser_check import PINNED, ROOT

BASE = "https://staging.myhelpmap.com/web/helpmap/"
WEB = ROOT / "web/helpmap"
PUBLIC = dict(id=27, title="Synthetic learning office", category="education", status="published",
              address="123 Example Rd", city="Chicago", state="IL", zip="60601", lat=41.88, lng=-87.63)
CMS = dict(PUBLIC, id=28, title="Synthetic CMHC", category="mental-health", status="draft",
           subtype="certified_cmhc", source_name="CMS iQIES Community Mental Health Centers",
           source_url="https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/"
                      "provider-of-services-file-internet-quality-improvement-and-evaluation-system",
           source_record_id="fixture-cmhc")
FREE = dict(PUBLIC, id=29, category="utility", title="HEAP application office",
            address="123 Example Ave", city="Boston", state="MA", zip="02108",
            source_name="Massachusetts", source_record_id="synthetic-heap",
            source_url="https://www.mass.gov/info-details/learn-about-home-energy-assistance-heap")
LEGAL = dict(PUBLIC, id=30, category="legal", title="Synthetic legal services", working_hours="Mon-Fri 9am-5pm")
PRIVATE = dict(PUBLIC, id=31, protected_address=True, address="789 Withheld Lane")
RECORDS = {r["id"]: r for r in (PUBLIC, CMS, FREE, LEGAL, PRIVATE)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--leaflet-cache", type=Path, required=True)
    parser.add_argument("--executable")
    args = parser.parse_args()
    for name, digest in PINNED.items():
        assert hashlib.sha256((args.leaflet_cache/name).read_bytes()).hexdigest() == digest
    proof_requests = []

    def intercept(route):
        url = urlparse(route.request.url)
        name = url.path.rsplit("/", 1)[-1]
        if url.hostname == "unpkg.com" and name in PINNED:
            return route.fulfill(path=args.leaflet_cache/name, headers={"Access-Control-Allow-Origin":"*"})
        if url.hostname != "staging.myhelpmap.com":
            return route.abort()
        if url.path.startswith("/api/v2/resources/public-detail/"):
            return route.fulfill(json=RECORDS[int(name)])
        if url.path.endswith("/staging-directions"):
            proof_requests.append(route.request.post_data)
        if url.path.startswith("/web/helpmap/") and (WEB/name).is_file():
            return route.fulfill(path=WEB/name, content_type=mimetypes.guess_type(name)[0])
        return route.fulfill(status=404, json={})

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.executable)
        page = browser.new_page(viewport={"width":1819,"height":1014}, service_workers="block")
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("**/*", intercept)
        for lang in ("en", "ru"):
            page.goto(BASE+"index.html?mapStyle=light", wait_until="domcontentloaded")
            page.evaluate("lang=>HelpMapI18n.setLanguage(lang)", lang)
            for row in RECORDS.values():
                page.evaluate("r=>showDetail(normalizeResource(r,0),document.getElementById('findResources'))", row)
                if row is PRIVATE:
                    expect(page.locator("#detailShare, #detailShareManual, #favoriteAction button, #detailAddress a, #detailAddress button")).to_have_count(0)
                    expect(page.locator("#detailAddress")).to_be_empty()
                    assert row["address"] not in page.locator("#detailCard").inner_text()
                    page.locator(".detail-back").click()
                    continue
                enabled = row is not CMS
                for selector in ("#detailShare", "#favoriteAction button", ".hm-map-actions .hm-map-google",
                                 ".hm-map-actions .hm-map-apple"):
                    action = page.locator("#detailCard "+selector)
                    expect(action).to_be_visible()
                    expect(action).to_be_enabled(enabled=enabled)
                    assert action.get_attribute("aria-label")
                if not enabled:
                    expect(page.locator("#detailShareStatus")).to_have_text(
                        "Поделиться невозможно" if lang=="ru" else "Sharing unavailable")
                    expect(page.locator("#detailAddress a")).to_have_count(0)
                    expect(page.locator("#detailAddress .hm-map-action-note")).to_be_visible()
                    expect(page.locator("#detailActionMessages [data-favorite-placeholder-note]")).to_be_visible()
                if row is FREE:
                    assert page.evaluate("r=>HelpMapCostGuidance.serviceProfile(normalizeResource(r,0)).free", row)
                expect(page.locator("#detailOpeningHours")).to_be_empty()
                expect(page.locator("#detailOpeningHours")).to_be_hidden()
                page.locator(".detail-back").click()
            for row in RECORDS.values():
                page.goto(BASE+f"resource.html?id={row['id']}", wait_until="domcontentloaded")
                page.evaluate("lang=>HelpMapI18n.setLanguage(lang)", lang)
                if row in (CMS, PRIVATE):
                    page.wait_for_function("document.getElementById('resourcePageStatus').dataset.i18n==='shareUnavailable'")
                    expect(page.locator("#resourcePage")).to_be_hidden()
                    continue
                expect(page.locator("#resourcePageTitle")).to_have_text(row["title"])
                expect(page.locator("#resourceOpeningHours")).to_be_empty()
                expect(page.locator("#resourceOpeningHours")).to_be_hidden()
                for selector in ("#resourceShare", "#resourceFavoriteAction button",
                                 ".hm-map-actions .hm-map-google", ".hm-map-actions .hm-map-apple"):
                    expect(page.locator(selector)).to_be_visible()
                    expect(page.locator(selector)).to_be_enabled()
            assert not errors, errors
            assert not proof_requests, proof_requests
            print("PASS", lang, "map and public route, eligible, Free, legal, CMS draft and protected")
        browser.close()


if __name__=="__main__":
    main()
