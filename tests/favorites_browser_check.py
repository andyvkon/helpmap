"""Chromium QA fixture: explicit local save, refresh, remove, clear and protected/browse exclusions."""
import argparse
import os
from pathlib import Path
import tempfile
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app
from app import db

KEY = "helpmap.favorites.jobcorps.v1"
SOURCE = "U.S. Department of Labor / Job Corps"
SOURCE_URL = "https://www.jobcorps.gov/api/location-search?query_type=get_all"
ITEM = "Sample Job Corps Center · QA fixture"
GENERIC = "Public Food Pantry · QA fixture"
URL = "https://sample-fixture.jobcorps.gov/"

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--executable")
    ap.add_argument("--leaflet-cache", type=Path, required=True)
    ap.add_argument("--screenshot", type=Path)
    opts = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server, thread, base = start_local_app(Path(tmp)/"favorite-fixture.db")
        try:
            with db.get_conn() as cx:
                cx.executemany(
                    "INSERT INTO grants (title, summary, status, lat, lng, category, address, city, state, zip, phone, source_name, source_url, url) VALUES (?, 'QA fixture only', ?, 42.11, -88.02, ?, '1 Synthetic Address', 'Palatine', 'IL', '60074', '555-555-0100', ?, ?, ?)",
                    [(ITEM,"published","jobs",SOURCE,SOURCE_URL,URL+"?private_query=discard"),
                     (GENERIC,"published","food","Public food directory","https://example.org","https://example.org"),
                     ("Draft Job Corps Center · QA fixture","draft","jobs",SOURCE,SOURCE_URL,"https://draft-fixture.jobcorps.gov/"),
                     ("Protected shelter · QA fixture","published","shelter",SOURCE,SOURCE_URL,"https://protected-fixture.jobcorps.gov/")],
                )
                cx.execute("UPDATE grants SET lat=?, lng=? WHERE title=?",(42.18,-88.08,GENERIC))
                cx.execute("UPDATE grants SET source_record_id=? WHERE title=?",("synthetic-jobcorps-123",ITEM))
            opts_browser = {"executable_path": opts.executable} if opts.executable else {}
            browser = pw.chromium.launch(**opts_browser)
            config={k:v for k,v in pw.devices["iPhone 14"].items() if k!="default_browser_type"}
            context=browser.new_context(**config,locale="en-US",reduced_motion="reduce")
            page=context.new_page()
            def cached_leaflet(route):
                leaf=opts.leaflet_cache/urlparse(route.request.url).path.rsplit("/",1)[-1]
                if leaf.is_file():
                    route.fulfill(path=leaf,content_type="text/css" if leaf.suffix==".css" else "application/javascript", headers={"Access-Control-Allow-Origin":"*"})
                else:
                    route.abort()
            context.route("https://unpkg.com/**", cached_leaflet)
            context.route("https://tiles.stadiamaps.com/**", lambda route: route.abort())
            context.route("https://api.zippopotam.us/us/**",lambda route: route.fulfill(
                json={"places":[{"latitude":"42.115","longitude":"-88.016"}]},
                headers={"Access-Control-Allow-Origin":"*"}))
            context.route("https://*.jobcorps.gov/**", lambda route: route.abort())  # Never contact providers/fake host.
            page.goto(base+"/web/helpmap/index.html")
            page.locator("#zipSearchToggle").click()
            page.locator("#search").fill("60074")
            page.locator("#findResources").click()
            expect(page.locator("#resourceList")).to_contain_text(ITEM)
            expect(page.locator("#resourceList")).not_to_contain_text("Draft Job Corps Center")
            expect(page.locator("#resourceList")).to_contain_text(GENERIC)
            expect(page.locator("#resourceList").get_by_role("button",name=ITEM)).to_contain_text("Job Corps: no-cost program if eligible")
            expect(page.locator("#resourceList").get_by_role("button",name=GENERIC)).to_contain_text("Cost not confirmed")
            local=lambda:page.evaluate("key => JSON.parse(localStorage.getItem(key))",KEY)
            assert local() is None, "Browsing/searching must not store favorites"
            protected_row=page.locator("#resourceList li").filter(has_text="Protected shelter · QA fixture")
            expect(protected_row.locator("button.hm-favorite-star")).to_have_count(0)
            row=page.locator("#resourceList li").filter(has_text=ITEM)
            star=row.locator("button.hm-favorite-star")
            expect(star).to_have_text("☆")
            expect(star).to_have_attribute("aria-pressed","false")
            expect(star).to_have_attribute("aria-describedby",row.locator(".resource-name").get_attribute("id"))
            assert row.locator("button button").count()==0
            star.focus();page.keyboard.press("Enter")
            expect(star).to_have_text("★")
            expect(star).to_have_attribute("aria-pressed","true")
            expect(row.locator("button.resource-item")).to_have_class("resource-item hm-is-favorite")
            expect(page.locator("#helpmapFavoritesShortcut")).to_contain_text("(1)")
            expect(page.locator("#detailCard")).not_to_have_class("detail-card active")
            page.keyboard.press("Space")
            expect(star).to_have_text("☆")
            assert local() is None
            page.locator("#resourceList").get_by_role("button",name="Protected shelter · QA fixture").click()
            expect(page.locator("#detailCard")).to_contain_text("Protected shelter")
            expect(page.locator("#favoriteAction button")).to_have_count(0)
            page.keyboard.press("Escape")
            page.locator("#resourceList").get_by_role("button",name=ITEM).click()
            cost=page.locator("#costGuidance")
            expect(cost).to_contain_text("Job Corps: no-cost program if eligible")
            expect(page.locator("#detailCard [data-i18n=programCost]")).to_have_count(1)
            expect(cost.locator("xpath=..")).to_have_js_property("tagName", "DD")
            assert cost.evaluate("(el)=>el.scrollWidth<=el.clientWidth+1"), "Documented cost must fit mobile card"

            cost.locator("summary").click()
            expect(cost).to_have_attribute("open","")
            expect(cost.get_by_role("link",name="Official program policy")).to_have_attribute("href","https://www.jobcorps.gov/faqs/")
            expect(cost).to_contain_text("does not verify an individual price")
            if os.getenv("HELPMAP_QA_SCREENSHOTS"):
                dest=Path(os.environ["HELPMAP_QA_SCREENSHOTS"]);dest.mkdir(parents=True,exist_ok=True)
                cost.scroll_into_view_if_needed()
                page.screenshot(path=str(dest/"cost-guidance-synthetic-fixture.png"),scale="css")
            cost.locator("summary").click()
            save=page.locator("#favoriteAction button")
            expect(save).to_have_attribute("aria-pressed","false")
            assert local() is None, "Opening details does not save"
            save.click()
            expect(save).to_have_attribute("aria-pressed","true")
            expect(star).to_have_text("★")
            expect(star).to_have_attribute("aria-pressed","true")
            saved=local(); assert len(saved)==1 and saved[0]["name"]==ITEM and set(saved[0])=={"id","name"}, "Save only public stable ID and name"
            expect(page.locator("#resourceList button.hm-is-favorite")).to_contain_text(ITEM)
            favorites=context.new_page()
            favorites.goto(base+"/web/helpmap/favorites.html")
            expect(favorites.locator("#favoritesList")).to_contain_text(ITEM)
            favorites.reload()
            expect(favorites.locator("#favoritesList").get_by_text(ITEM,exact=True)).to_be_visible()
            if opts.screenshot:
                opts.screenshot.parent.mkdir(parents=True,exist_ok=True)
                favorites.screenshot(path=opts.screenshot,animations="disabled",scale="css")
            favorites.get_by_role("button",name=f"Remove {ITEM} from favorites").click()
            expect(favorites.locator("#favoritesEmpty")).to_be_visible()
            expect(save).to_have_attribute("aria-pressed","false")
            expect(star).to_have_text("☆")
            assert local() is None
            save.click()
            expect(favorites.locator("#favoritesList").get_by_text(ITEM,exact=True)).to_be_visible()
            favorites.get_by_role("button",name="Clear all favorites").click()
            expect(favorites.locator("#favoritesEmpty")).to_be_visible()
            expect(save).to_have_attribute("aria-pressed","false")
            assert local() is None
            page.keyboard.press("Escape")
            page.locator("#resourceList").get_by_role("button",name=GENERIC).click()
            unknown=page.locator("#costGuidance")
            expect(unknown).to_be_visible()
            expect(unknown).to_contain_text("Not listed; confirm with provider")
            expect(unknown).to_have_js_property("tagName","DIV")
            expect(unknown.locator("summary")).to_have_count(0)
            expect(page.locator("#detailCard [data-i18n=programCost]")).to_have_count(1)
            assert unknown.evaluate("(el)=>el.scrollWidth<=el.clientWidth+1"), "Unknown cost row must fit mobile card"
            assert unknown.evaluate("(el)=>el.getBoundingClientRect().height<55"), "Unknown cost should not be an empty 44px disclosure with frame"
            assert unknown.evaluate("(el)=>getComputedStyle(el).borderTopWidth")=="0px"
            if os.getenv("HELPMAP_QA_SCREENSHOTS"):
                dest=Path(os.environ["HELPMAP_QA_SCREENSHOTS"]);dest.mkdir(parents=True,exist_ok=True)
                unknown.scroll_into_view_if_needed()
                page.screenshot(path=str(dest/"cost-unknown-synthetic-fixture.png"),scale="css")
            page.locator("#favoriteAction button").click()
            expect(page.locator("#resourceList button.hm-is-favorite")).to_contain_text(GENERIC)
            expect(page.locator("#helpmapFavoritesShortcut")).to_contain_text("(1)")
            expect(page.locator(".leaflet-marker-icon.hm-is-favorite")).to_have_count(1)
            expect(favorites.locator("#favoritesList")).to_contain_text(GENERIC)
            assert local()[0]["name"]==GENERIC
            assert set(local()[0])=={"id","name"}
            favorites.get_by_role("button",name="Clear all favorites").click()
            expect(page.locator("#resourceList button.hm-is-favorite")).to_have_count(0)
            expect(page.locator("#helpmapFavoritesShortcut")).to_contain_text("(0)")
            page.close()
            favorites.reload()
            expect(favorites.locator("#favoritesEmpty")).to_be_visible()
            context.close()
            browser.close()
            print("Chromium: no browse write, draft and shelter exclusions, ID/name only and non-Job Corps save, list highlighting, reload persistence, remove, clear all and cross-tab update passed.")
        finally:
            server.should_exit=True
            thread.join(timeout=10)

if __name__=="__main__":
    main()
