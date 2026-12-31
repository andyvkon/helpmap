"""Chromium QA fixture: explicit local save, refresh, remove, clear and protected/browse exclusions."""
import argparse
import os
import json
from pathlib import Path
import sys
from unittest.mock import patch
import tempfile
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright
from mobile_layout_check import start_local_app

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import db, staging_preview as preview, staging_review_import as intake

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
            # Non-numeric fixture ID is program-level reference only, not exact
            # fee evidence. The list must stay Unknown; program guidance in the
            # detail below is still independently tested.
            expect(page.locator("#resourceList").get_by_role("button",name=ITEM)).to_contain_text("Cost not confirmed")
            expect(page.locator("#resourceList").get_by_role("button",name=ITEM).locator(".hm-cost-badge")).not_to_have_class("hm-cost-badge is-free")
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
            expect(page.locator("#detailAddress")).to_be_empty()
            expect(page.locator("#detailShareManual")).to_have_count(0)
            expect(page.locator("#detailShare")).to_have_count(0)
            page.keyboard.press("Escape")
            # The actual detail renderer must hide Share even if a synthetic
            # pending public-looking resource is supplied directly.
            page.evaluate("""()=>showDetail(normalizeResource({id:9999,title:'Synthetic draft office',
                status:'draft',category:'jobs',address:'1 Synthetic Address',city:'Fixture',
                lat:42.1,lng:-88},0),null)""")
            expect(page.locator("#detailCard.active")).to_be_visible()
            expect(page.locator("#detailShare")).to_have_count(0)
            expect(page.locator("#detailShareManual")).to_have_count(0)
            page.keyboard.press("Escape")
            page.locator("#resourceList").get_by_role("button",name=ITEM).click()
            share=page.locator("#detailShare")
            expect(share).to_be_visible()
            expect(share).to_have_attribute("aria-label","Share link")
            # A real user click, with isolated spies instead of any OS share or clipboard.
            page.evaluate("""()=>{
                window.qaShare=[],window.qaCopy=[];window.qaShareMode='success';
                Object.defineProperty(navigator,'share',{configurable:true,value:async payload=>{
                  qaShare.push(payload);if(qaShareMode==='cancel')throw new DOMException('Canceled','AbortError');
                  if(qaShareMode==='fallback'||qaShareMode==='manual')throw Error('Unsupported');
                }});
                Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async value=>{
                  if(qaShareMode==='manual')throw Error('Denied');qaCopy.push(value);
                }}});
            }""")
            expected_url=page.evaluate("""()=>new URL(document.querySelector('#detailCard a[data-i18n=shareOpenPage]').getAttribute('href'),location.href).href""")
            assert expected_url.startswith(base+"/web/helpmap/resource.html?id=") and expected_url[len(base+"/web/helpmap/resource.html?id="):].isdigit()
            for viewport in ({"width":375,"height":667},{"width":390,"height":844}):
                page.set_viewport_size(viewport)
                assert page.locator(".detail-toolbar").evaluate("""e=>{
                  const targets=[e.querySelector('.detail-back'),e.querySelector('#detailShare'),e.querySelector('.hm-detail-favorite-star')];
                  const [b,s,f]=targets.map(button=>button.getBoundingClientRect());
                  return targets.every((button,i)=>{const r=button.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
                    return r.width>=44&&r.height>=44&&hit&&button.contains(hit);}) &&
                    Math.abs(b.top-s.top)<=2 && Math.abs(s.top-f.top)<=2 && b.right<=s.left && s.right<=f.left &&
                    f.right<=innerWidth && b.left>=0 && document.getElementById('detailCard').scrollWidth<=document.getElementById('detailCard').clientWidth+1;
                }""")
            for lang,label in (("es","Compartir enlace"),("uk","Поділитися посиланням"),("ru","Поделиться ссылкой"),("en","Share link")):
                page.evaluate("(lang)=>HelpMapI18n.setLanguage(lang)",lang)
                expect(share).to_have_attribute("aria-label",label)
                expect(share).to_have_attribute("title",label)
            assert page.evaluate("qaShare.length===0&&qaCopy.length===0")
            share.click();expect(page.locator("#detailShareStatus")).to_have_text("Link handed to the share menu.")
            assert page.evaluate("qaShare")==[{"url":expected_url}]
            assert page.evaluate("qaCopy")==[]
            page.evaluate("qaShareMode='cancel'")
            share.click();expect(page.locator("#detailShareStatus")).to_have_text("Share canceled.")
            assert page.evaluate("qaCopy")==[]
            page.evaluate("qaShareMode='fallback'")
            share.click();expect(page.locator("#detailShareStatus")).to_have_text("Public link copied.")
            assert page.evaluate("qaCopy")==[expected_url]
            page.evaluate("qaShareMode='manual'")
            share.click();expect(page.locator("#detailShareManual")).to_be_visible()
            expect(page.locator("#detailShareInput")).to_have_value(expected_url)
            expect(page.locator("#detailShareInput")).to_be_focused()
            assert page.evaluate("qaCopy")==[expected_url]
            # Successful fallback closes the manual field, never changes map data.
            page.evaluate("qaShareMode='fallback'")
            share.click();expect(page.locator("#detailShareManual")).to_be_hidden()
            expect(page.locator("#detailShareStatus")).to_have_text("Public link copied.")
            assert page.evaluate("qaCopy")==[expected_url,expected_url]
            page.locator("#detailCard").evaluate("e=>{e.scrollTop=0}")
            assert page.evaluate("""() => {
              const s=document.querySelector('#detailShareStatus').getBoundingClientRect(),
                    t=document.querySelector('#resourceDetailTitle').getBoundingClientRect(),
                    toolbar=document.querySelector('.detail-toolbar').getBoundingClientRect();
              return s.height>0 && s.bottom<=t.top+1 && s.bottom<=toolbar.bottom+1;
            }"""), "Share feedback must not overlay resource title"
            if os.getenv("HELPMAP_QA_SCREENSHOTS"):
                dest=Path(os.environ["HELPMAP_QA_SCREENSHOTS"]);dest.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(dest/"chromium-iphone14-drawer-detail-share-fixture.png"),scale="css")

            cost=page.locator("#costGuidance")
            expect(cost).to_contain_text("Job Corps: no-cost program if eligible")
            expect(page.locator("#detailCard [data-i18n=programCost]")).to_have_count(0)
            expect(cost.locator("xpath=..")).to_have_attribute("id", "detailCostSummary")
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
            favorite_status=page.locator("#detailActionMessages .hm-detail-favorite-toast")
            expect(favorite_status).to_have_text("Saved to favorites.")
            page.locator("#detailCard").evaluate("e=>{e.scrollTop=0}")
            assert page.evaluate("""() => {
              const s=document.querySelector('#detailActionMessages .hm-detail-favorite-toast').getBoundingClientRect(),
                    t=document.querySelector('#resourceDetailTitle').getBoundingClientRect(),
                    toolbar=document.querySelector('.detail-toolbar').getBoundingClientRect();
              return s.height>0 && s.bottom<=t.top+1 && s.bottom<=toolbar.bottom+1;
            }"""), "Favorite feedback must not overlay resource title"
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
            expect(unknown.locator("summary")).to_contain_text("Cost unknown")
            expect(unknown).to_have_js_property("tagName","DETAILS")
            expect(unknown.locator("summary")).to_have_count(1)
            expect(page.locator("#detailCard [data-i18n=programCost]")).to_have_count(0)
            assert unknown.evaluate("(el)=>el.scrollWidth<=el.clientWidth+1"), "Unknown cost row must fit mobile card"
            assert unknown.evaluate("(el)=>el.getBoundingClientRect().height<55"), "Unknown cost should not be an empty 44px disclosure with frame"
            title=page.locator("#resourceDetailTitle")
            before=page.locator("#detailAddress").bounding_box()["y"]
            unknown.locator("summary").click()
            expect(unknown.locator(".hm-cost-popover-panel")).to_be_visible()
            expect(unknown.locator(".hm-cost-popover-panel")).to_contain_text("Confirm with provider")
            after=page.locator("#detailAddress").bounding_box()["y"]
            assert abs(before-after)<1, "Cost disclosure must not shift the address"
            unknown.locator("summary").click()
            for selector in (".hm-review-popover",".hm-program-popover"):
                popover=page.locator(selector)
                if not popover.count() or not popover.is_visible():
                    continue
                address=page.locator("#detailAddress")
                fixed_y=address.bounding_box()["y"]
                popover.locator("summary").click()
                expect(popover.locator(".hm-cost-popover-panel")).to_be_visible()
                assert abs(address.bounding_box()["y"]-fixed_y)<1, f"{selector} shifted the card"
                assert page.locator("#detailCard details.hm-detail-popover[open]").count()==1
                popover.locator("summary").click()
                expect(popover.locator(".hm-cost-popover-panel")).to_be_hidden()
            expect(page.locator("#detailOpeningHours")).to_be_hidden()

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
            # Explicit saved-only map: cross-state IDs and absent IDs, no passive
            # lookup, no redirect, same detail renderer, bounded chunks, and
            # restoration of prior search/drawer/map after removal.
            page.keyboard.press("Escape")
            with db.get_conn() as cx:
                inserted=cx.execute("INSERT INTO grants(title,status,category,lat,lng,address,city,state,zip) VALUES('Remote public food fixture','published','food',33.4,-112.1,'2 Fixture Rd','Phoenix','AZ','85001')")
                remote_id=inserted.lastrowid
                first_id=cx.execute("SELECT id FROM grants WHERE title=?",(GENERIC,)).fetchone()[0]
            # On this origin the staging-only row cannot be fetched.
            items=[{"id":first_id,"name":GENERIC},{"id":remote_id,"name":"Remote public food fixture"}]+[
                {"id":90000+n,"name":"Unavailable synthetic "+str(n)} for n in range(39)]
            items.append({"id":9999999,"name":"Staging-only synthetic","scope":"staging"})
            page.evaluate("args=>localStorage.setItem(args[0],JSON.stringify(args[1]))",[KEY,items])
            page.reload()
            calls=[]
            page.on("request",lambda request:calls.append(request.post_data_json) if request.url.endswith("/api/v2/resources/favorites-map") else None)
            page.locator("#zipSearchToggle").click()
            page.locator("#search").fill("60074")
            page.locator("#findResources").click()
            expect(page.locator("#resourceList")).to_contain_text(GENERIC)
            if page.locator("#sidebarContent").is_hidden():
                page.locator("#sidebarToggle").click()
            original=page.evaluate("()=>({view:[map.getCenter().lat,map.getCenter().lng,map.getZoom()],snap:drawerSnap,scope:searchMode,zip:searchEl.value,ids:results.map(r=>r.id)})")
            assert calls==[]
            page.locator("#helpmapFavoritesShortcut").click()
            expect(page.locator("#favoritesMapSavedCount")).to_have_text("41 saved")
            expect(page.locator("#favoritesMapCount")).to_have_text("Show 2 on map")
            expect(page.locator("#favoritesMapList")).to_contain_text("Remote public food fixture")
            assert page.locator("#resourceSearch").is_hidden()
            expect(page.locator("#sidebarContent > .sidebar-header")).to_be_hidden()
            expect(page.locator("#helpmapFavoritesShortcut")).to_be_hidden()
            expect(page.locator("#languagePicker")).to_be_hidden()
            expect(page.locator("#sidebarToggle")).to_be_visible()
            expect(page.locator("#favoritesMapHeading")).to_be_focused()
            expect(page.locator("#favoritesMapList")).not_to_contain_text("Staging-only synthetic")
            assert [len(c["ids"])+len(c["pending_ids"]) for c in calls]==[40,1]
            assert all(not c["pending_ids"] for c in calls)
            assert page.evaluate("()=>favoritesMapMode.layer.getLayers().length")==2
            assert page.evaluate("()=>!map.hasLayer(clusters)&&!map.hasLayer(stateLayer)")
            assert page.url==base+"/web/helpmap/index.html"
            expect(page.locator("#favoritesMapCategories")).to_contain_text("2")
            expect(page.locator("#favoritesMapList .resource-item.hm-is-favorite")).to_have_count(2)
            page.locator("#favoritesMapList button.resource-item").filter(has_text="Remote public food fixture").click()
            expect(page.locator("#detailCard")).to_contain_text("Remote public food fixture")
            page.locator("#favoriteAction button").click()
            expect(page.locator("#favoritesMapSavedCount")).to_have_text("40 saved")
            expect(page.locator("#favoritesMapCount")).to_have_text("Show 1 on map")
            assert page.evaluate("()=>favoritesMapMode.layer.getLayers().length")==1
            page.keyboard.press("Escape")
            retained=page.locator("#favoritesMapList li").filter(has_text="Remote public food fixture")
            expect(retained).to_have_class("hm-resource-row hm-favorite-card-retained")
            expect(retained.locator("[data-favorite-control]")).to_have_text("☆")
            expect(retained.locator("[data-favorite-map-pin]")).to_be_disabled()
            assert all(row["id"]!=remote_id for row in local())
            retained.locator("[data-favorite-control]").click()
            expect(page.locator("#favoritesMapSavedCount")).to_have_text("41 saved")
            expect(page.locator("#favoritesMapCount")).to_have_text("Show 2 on map")
            assert page.evaluate("()=>favoritesMapMode.layer.getLayers().length")==2
            assert any(row["id"]==remote_id for row in local())
            retained.locator("[data-favorite-control]").click()
            expect(page.locator("#favoritesMapSavedCount")).to_have_text("40 saved")
            expect(retained.locator("[data-favorite-control]")).to_have_text("☆")
            assert len(calls)==2
            page.locator("#favoritesMapBack").click()
            actual=page.evaluate("()=>({view:[map.getCenter().lat,map.getCenter().lng,map.getZoom()],snap:drawerSnap,scope:searchMode,zip:searchEl.value,ids:results.map(r=>r.id)})")
            assert actual==original,(original,actual)
            assert page.evaluate("()=>map.hasLayer(clusters)&&!favoritesMapMode")
            assert len(calls)==2
            expect(page.locator("#helpmapFavoritesShortcut")).to_be_focused()
            expect(page.locator("#sidebarContent > .sidebar-header")).to_be_visible()
            expect(page.locator("#languagePicker")).to_be_visible()
            # Clean up only synthetic browser profile state, not database rows.
            page.evaluate("key=>localStorage.removeItem(key)",KEY)
            page.close()
            favorites.reload()
            expect(favorites.locator("#favoritesEmpty")).to_be_visible()
            context.close()

            # Authorized staging origin simulated against SAME synthetic local
            # server, not the deployed hostname. Every request is intercepted.
            # Existing staging fingerprint/ledger visibility is real, with a
            # withdrawn record and protected category intentionally included.
            stage_dir=Path(tmp)/"staging-approvals";stage_dir.mkdir()
            approved=stage_dir/"approved_draft_fingerprints.txt"
            withdrawn=stage_dir/"withdrawn_draft_fingerprints.txt"
            stage_rows=[]
            with db.get_conn() as cx:
                for name,category,lat,lng,state in [
                    ("Stage utility fixture","utility",42.1,-88.1,"IL"),
                    ("Stage housing fixture","affordable-housing",33.4,-112.1,"AZ"),
                    ("Stage protected fixture","domestic-violence",42.2,-88.2,"IL"),
                    ("Stage withdrawn fixture","clothing",42.3,-88.3,"IL")]:
                    record_id=cx.execute("INSERT INTO grants(title,category,status,lat,lng,state,city,address,zip,source_name,source_record_id,source_url) VALUES(?,?,'draft',?,?,?,'Synthetic','1 Public Fixture Rd','60074','QA fixture',?,'https://example.invalid')",
                        (name,category,lat,lng,state,name)).lastrowid
                    row=cx.execute("SELECT * FROM grants WHERE id=?",(record_id,)).fetchone()
                    stage_rows.append((record_id,name,preview.identity(row)))
            approved.write_text("\n".join(row[2] for row in stage_rows)+"\n")
            withdrawn.write_text(stage_rows[-1][2]+"\n")
            with patch.object(preview,"DATA",stage_dir),patch.object(intake,"STAGING_DB",db.DB_PATH):
                stage_context=browser.new_context(**config,locale="en-US",reduced_motion="reduce",service_workers="block")
                stage_origin="https://staging.myhelpmap.com"
                def stage_route(route):
                    url=urlparse(route.request.url)
                    if url.netloc=="staging.myhelpmap.com":
                        target=base+url.path+("?" + url.query if url.query else "")
                        return route.fulfill(response=route.fetch(url=target))
                    if url.netloc=="unpkg.com":
                        return cached_leaflet(route)
                    if (url.netloc=="www.google.com" and url.path=="/maps/dir/") or (url.netloc=="maps.apple.com" and url.path=="/directions"):
                        return route.fulfill(status=200,content_type="text/html",body="<html><title>Offline map navigation</title><body>External map fixture</body></html>")
                    return route.abort()
                stage_context.route("**/*",stage_route)
                stage_page=stage_context.new_page()
                stage_page.goto(stage_origin+"/web/helpmap/index.html")
                saved_stage=[{"id":row[0],"name":row[1],"scope":"staging"} for row in stage_rows]
                stage_page.evaluate("args=>localStorage.setItem(args[0],JSON.stringify(args[1]))",[KEY,saved_stage])
                stage_page.reload()
                stage_calls=[]
                stage_page.on("request",lambda req:stage_calls.append(req.post_data_json) if req.url.endswith("/api/v2/resources/favorites-map") else None)
                expect(stage_page.locator("#helpmapFavoritesShortcut")).to_contain_text("(4)")
                assert stage_calls==[]
                stage_page.locator("#helpmapFavoritesShortcut").click()
                expect(stage_page.locator("#favoritesMapSavedCount")).to_have_text("4 saved")
                expect(stage_page.locator("#favoritesMapCount")).to_have_text("Show 2 on map")
                assert len(stage_calls)==1 and stage_calls[0]=={"ids":[],"pending_ids":[r[0] for r in stage_rows]}
                assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length")==2
                expect(stage_page.locator("#favoritesMapList .resource-item.hm-is-favorite")).to_have_count(2)
                # Compact Favorites layout: one visible card for sibling
                # detail/star controls, horizontal header with non-overlapping
                # title and Back, centered counts and separated status/cost.
                # Both mobile widths and every existing locale must fit.
                for width,height in ((375,667),(390,844)):
                    stage_page.set_viewport_size({"width":width,"height":height})
                    for lang in ("en","es","uk","ru"):
                        stage_page.evaluate("lang=>HelpMapI18n.setLanguage(lang)",lang)
                        expect(stage_page.locator("#favoritesMapBack")).to_be_visible()
                        expect(stage_page.locator("#favoritesMapHeading")).to_be_visible()
                        expect(stage_page.locator("#sidebarContent > .sidebar-header")).to_be_hidden()
                        expect(stage_page.locator("#sidebarToggle")).to_be_visible()
                        geometry=stage_page.evaluate("""()=>{
                          const rect=e=>e.getBoundingClientRect(), by=id=>document.getElementById(id);
                          const panel=by('favoritesMapPanel'), back=by('favoritesMapBack'), heading=by('favoritesMapHeading'),
                                summary=by('favoritesMapCount'), saved=by('favoritesMapSavedCount'), cats=by('favoritesMapCategories'), list=by('favoritesMapList');
                          const [p,b,h]=[panel,back,heading].map(rect);
                          const rows=[...list.querySelectorAll('.hm-resource-row')];
                          const ready=rows.filter(row=>row.querySelector('button.resource-item'));
                          const badgeGap=row=>{
                            const review=row.querySelector('.hm-review-label'),cost=row.querySelector('.hm-cost-badge');
                            if(!review||!cost)return false;
                            const r=rect(review),c=rect(cost);
                            return c.left>=r.right+6||c.top>=r.bottom+2;
                          };
                          return {header:b.right<=h.left+1&&b.height>=44&&Math.abs((b.top+b.bottom)-(h.top+h.bottom))<6,
                            inside:b.left>=p.left+10&&h.right<=p.right-10,
                            counts:getComputedStyle(summary).textAlign==='center'&&getComputedStyle(cats).justifyContent==='center'&&rect(saved).right<=rect(summary).left+1,
                            noOverflow:[panel,list,cats,summary,saved].every(e=>e.scrollWidth<=e.clientWidth+1),
                            oneCard:ready.every(row=>{
                              const label=row.querySelector('button.resource-item'),pin=row.querySelector('[data-favorite-map-pin]'),
                                    star=row.querySelector('.hm-favorite-star'),rr=rect(row),lr=rect(label),pr=rect(pin),sr=rect(star);
                              return getComputedStyle(row).borderTopWidth==='1px'&&row.querySelectorAll('button').length===3&&
                                !label.contains(star)&&!label.contains(pin)&&lr.right<=pr.left+1&&pr.right<=sr.left+1&&
                                pr.width>=44&&pr.height>=44&&sr.width>=44&&sr.height>=44&&sr.right<=rr.right-1&&
                                pin.getAttribute('aria-label')===pin.title&&!!pin.title&&
                                getComputedStyle(star).borderTopColor==='rgba(0, 0, 0, 0)';
                            }),
                            gaps:rows.slice(1).every((row,i)=>rect(row).top-rect(rows[i]).bottom>=7),
                            badges:ready.every(badgeGap)};
                        }""")
                        assert all(geometry.values()),(width,lang,geometry)
                        label={
                          "en":"Show Stage housing fixture on map",
                          "es":"Mostrar Stage housing fixture en el mapa",
                          "uk":"Показати Stage housing fixture на карті",
                          "ru":"Показать Stage housing fixture на карте",
                        }[lang]
                        expect(stage_page.locator("#favoritesMapList li").filter(has_text="Stage housing fixture").locator("[data-favorite-map-pin]")).to_have_attribute("aria-label",label)
                        action_label={"en":"Show 2 on map","es":"Ver 2 en el mapa","uk":"Показати 2 на карті","ru":"Показать 2 на карте"}[lang]
                        expect(stage_page.locator("#favoritesMapCount")).to_have_attribute("aria-label",action_label)
                        assert stage_page.locator("#favoritesMapCount").evaluate("(e)=>e.getBoundingClientRect().height>=44")
                        assert stage_page.locator("#favoritesMapBack").evaluate("(e)=>getComputedStyle(e).borderTopWidth==='1px'")
                        assert stage_page.locator("#favoritesMapList button.resource-item").count()==2
                        assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length")==2
                        assert len(stage_calls)==1, "Language/layout must not refetch saved records"
                    stage_page.evaluate("()=>HelpMapI18n.setLanguage('en')")
                    if os.getenv("HELPMAP_QA_SCREENSHOTS"):
                        dest=Path(os.environ["HELPMAP_QA_SCREENSHOTS"]);dest.mkdir(parents=True,exist_ok=True)
                        stage_page.screenshot(path=str(dest/f"favorites-map-layout-{width}-synthetic-fixture.png"),scale="css")
                for name in ("Stage protected fixture","Stage withdrawn fixture"):
                    row=stage_page.locator("#favoritesMapList li").filter(has_text=name)
                    expect(row).to_contain_text("Current location unavailable")
                    expect(row.locator("button.resource-item")).to_have_count(0)
                    expect(row.locator("[data-favorite-map-pin]")).to_have_count(0)
                pin_requests=[]
                stage_page.on("request",lambda req:pin_requests.append(req.url)
                    if any(path in req.url for path in ("/api/v2/resources/nearby","/api/v2/resources/viewport","/api/v2/resources/favorites-map")) else None)
                housing_row=stage_page.locator("#favoritesMapList li").filter(has_text="Stage housing fixture")
                pin=housing_row.get_by_role("button",name="Show Stage housing fixture on map")
                expect(pin).to_have_attribute("title","Show Stage housing fixture on map")
                pin.click()
                stage_page.wait_for_function("""()=>{
                  const center=map.getCenter(),p=map.latLngToContainerPoint([33.4,-112.1]);
                  return drawerSnap==='peek'&&favoritesMapMode&&Math.abs(center.lat-33.4)<0.001&&
                    Math.abs(center.lng+112.1)<0.001&&map.getZoom()===14&&p.y<document.getElementById('resourceSidebar').getBoundingClientRect().top;
                }""")
                assert stage_page.evaluate("()=>!detailCardEl.classList.contains('active')")
                expect(stage_page.locator("#sidebarToggle")).to_be_focused()
                assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length")==2
                assert pin_requests==[]
                stage_page.locator("#sidebarToggle").click()
                expect(stage_page.locator("#favoritesMapList")).to_be_visible()
                # The count action fits all available saved points, not only the
                # location selected by the preceding individual pin.
                expect(stage_page.locator("#favoritesMapCount")).to_be_enabled()
                stage_page.locator("#favoritesMapCount").click()
                stage_page.wait_for_function("""()=>{
                  const top=document.getElementById('resourceSidebar').getBoundingClientRect().top,size=map.getSize();
                  const coords=favoritesMapMode?.layer.getLayers().map(marker=>marker.getLatLng())||[];
                  return drawerSnap==='peek'&&coords.length===2&&map.getZoom()<14&&
                    coords.every(c=>{const p=map.latLngToContainerPoint(c);return p.x>=0&&p.x<=size.x&&p.y>=0&&p.y<top;});
                }""")
                assert stage_page.evaluate("()=>!detailCardEl.classList.contains('active')")
                expect(stage_page.locator("#sidebarToggle")).to_be_focused()
                assert pin_requests==[]
                # Favorites uses individual actual resource markers, retaining
                # their existing saved appearance but without a grouped count
                # badge. Ordinary search keeps its own clustering.
                assert stage_page.evaluate("""()=>{
                  const group=favoritesMapMode.layer;
                  return group instanceof L.LayerGroup&&!(group instanceof L.MarkerClusterGroup)&&
                    group.getLayers().every(marker=>{
                      const icon=marker.getElement()?.querySelector('.apple-marker');
                      return marker instanceof L.Marker&&icon&&marker.getElement().classList.contains('hm-is-favorite');
                    })&&!document.querySelector('.hm-favorite-cluster');
                }""")
                stage_page.locator("#sidebarToggle").click()
                expect(stage_page.locator("#favoritesMapList")).to_be_visible()
                stage_page.locator("#favoritesMapList button.resource-item").filter(has_text="Stage housing fixture").click()
                expect(stage_page.locator("#detailCard")).to_contain_text("Pending review")
                expect(stage_page.locator("#detailShare")).to_be_hidden()
                stage_page.locator("#favoriteAction button").click()
                expect(stage_page.locator("#favoritesMapSavedCount")).to_have_text("3 saved")
                expect(stage_page.locator("#favoritesMapCount")).to_have_text("Show 1 on map")
                assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length")==1
                stage_page.keyboard.press("Escape")
                retained=stage_page.locator("#favoritesMapList li").filter(has_text="Stage housing fixture")
                expect(retained).to_have_class("hm-resource-row hm-favorite-card-retained")
                expect(retained.locator("[data-favorite-control]")).to_have_attribute("aria-pressed","false")
                expect(retained.locator("[data-favorite-control]")).to_have_text("☆")
                expect(retained.locator("[data-favorite-map-pin]")).to_be_disabled()
                expect(retained.locator("button.resource-item")).to_have_count(0)
                assert stage_page.evaluate("args=>!JSON.parse(localStorage.getItem(args[0])).some(item=>item.id===args[1])",[KEY,stage_rows[1][0]])
                retained.locator("[data-favorite-control]").click()
                expect(stage_page.locator("#favoritesMapSavedCount")).to_have_text("4 saved")
                expect(stage_page.locator("#favoritesMapCount")).to_have_text("Show 2 on map")
                expect(retained.locator("[data-favorite-control]")).to_have_text("★")
                expect(retained.locator("[data-favorite-map-pin]")).to_be_enabled()
                assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length")==2
                retained.locator("[data-favorite-control]").click()
                expect(stage_page.locator("#favoritesMapSavedCount")).to_have_text("3 saved")
                expect(stage_page.locator("#favoritesMapCount")).to_have_text("Show 1 on map")
                assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length")==1
                assert pin_requests==[]
                stage_page.evaluate("()=>HelpMapI18n.setLanguage('ru')")
                stage_page.locator("#favoritesMapBack").click()
                assert stage_page.evaluate("()=>map.hasLayer(clusters)&&!favoritesMapMode&&HelpMapI18n.language==='ru'")
                expect(stage_page.locator("#languagePicker")).to_be_visible()
                expect(stage_page.locator("#helpmapFavoritesShortcut")).to_be_focused()
                stage_page.reload()
                expect(stage_page.locator("#helpmapFavoritesShortcut")).to_contain_text("(3)")
                assert len(stage_calls)==1, "Reload must not automatically refetch favorites"
                stage_page.locator("#helpmapFavoritesShortcut").click()
                expect(stage_page.locator("#favoritesMapList")).not_to_contain_text("Stage housing fixture")
                stage_page.wait_for_function("()=>favoritesMapMode.layer.getLayers().length===1")
                assert len(stage_calls)==2
                stage_page.locator("#favoritesMapBack").click()
                # Synthetic local storage cohort: all available, then no
                # available locations. No staged DB record is added or removed.
                stage_page.evaluate("args=>localStorage.setItem(args[0],JSON.stringify(args[1]))",[KEY,saved_stage[:2]])
                stage_page.reload()
                stage_page.evaluate("()=>HelpMapI18n.setLanguage('en')")
                stage_page.locator("#helpmapFavoritesShortcut").click()
                expect(stage_page.locator("#favoritesMapSavedCount")).to_have_text("2 saved")
                expect(stage_page.locator("#favoritesMapCount")).to_have_text("Show all 2 on map")
                expect(stage_page.locator("#favoritesMapCount")).to_be_enabled()
                # A separate tab can clear real local favorites. The open map
                # retains only already-loaded safe rows as undo controls, not
                # as active saves or markers.
                peer=stage_context.new_page()
                peer.goto(stage_origin+"/web/helpmap/favorites.html")
                expect(peer.locator("#favoritesList")).to_contain_text("Stage utility fixture")
                before_clear_calls=len(stage_calls)
                peer.locator("#clearFavorites").click()
                expect(stage_page.locator("#favoritesMapSavedCount")).to_have_text("0 saved")
                expect(stage_page.locator("#favoritesMapCount")).to_have_text("No saved places on map")
                expect(stage_page.locator("#favoritesMapCount")).to_be_disabled()
                expect(stage_page.locator("#favoritesMapList .hm-favorite-card-retained")).to_have_count(2)
                expect(stage_page.locator("#favoritesMapList button[data-favorite-control][aria-pressed=false]")).to_have_count(2)
                assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length===0")
                retained=stage_page.locator("#favoritesMapList li").filter(has_text="Stage housing fixture")
                retained.locator("[data-favorite-control]").click()
                expect(stage_page.locator("#favoritesMapSavedCount")).to_have_text("1 saved")
                expect(stage_page.locator("#favoritesMapCount")).to_have_text("Show all 1 on map")
                assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length===1")
                expect(peer.locator("#favoritesList")).to_contain_text("Stage housing fixture")
                assert len(stage_calls)==before_clear_calls
                peer.close()
                stage_page.locator("#favoritesMapBack").click()
                stage_page.evaluate("args=>localStorage.setItem(args[0],JSON.stringify(args[1]))",[KEY,saved_stage[2:]])
                stage_page.reload()
                stage_page.locator("#helpmapFavoritesShortcut").click()
                expect(stage_page.locator("#favoritesMapSavedCount")).to_have_text("2 saved")
                expect(stage_page.locator("#favoritesMapCount")).to_have_text("No saved places on map")
                expect(stage_page.locator("#favoritesMapCount")).to_be_disabled()
                assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length===0")
                unavailable=stage_page.locator("#favoritesMapList li").filter(has_text="Stage withdrawn fixture")
                unavailable.locator(".hm-fav-unavailable-remove").click()
                expect(stage_page.locator("#favoritesMapList")).not_to_contain_text("Stage withdrawn fixture")
                expect(stage_page.locator("#favoritesMapList .hm-favorite-card-retained")).to_have_count(0)
                # Proven official EOIR public organization roster exception.
                # These are synthetic IDs/addresses, guarded in the local test
                # database, not the owner's real organization or live data.
                stage_page.locator("#favoritesMapBack").click()
                base_url="https://www.justice.gov/eoir/media/1398081/dl?inline"
                titles=("Synthetic EOIR legacy office","Synthetic EOIR guarded office")
                with db.get_conn() as cx:
                    legal_ids=[]
                    for i,(title,prefix,source,url) in enumerate([
                        (titles[0],"eoir","U.S. DOJ Executive Office for Immigration Review",base_url+"#page=63"),
                        (titles[1],"office","U.S. DOJ EOIR Recognized Organizations Roster",base_url+"="),
                    ]):
                        source_id=prefix+":"+format(i+1,"024x")
                        rid=cx.execute("INSERT INTO grants(title,category,status,lat,lng,state,city,address,zip,source_name,source_record_id,source_url) VALUES(?,'legal','draft',?,?,'IL','Synthetic','1 Public Test Rd','60000',?,?,?)",
                            (title,39.8+i*.5,-89.6+i*.5,source,source_id,url)).lastrowid
                        legal_ids.append(rid)
                        if prefix=="office":
                            cx.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",
                                (rid,source,source_id,'{"preview_review":"REVIEW_ONLY_RELEASE_PENDING","location_kind":"public_nonprofit_immigration_legal_office_pending_renewal"}'))
                        else:
                            row=cx.execute("SELECT * FROM grants WHERE id=?",(rid,)).fetchone()
                            approved.write_text(approved.read_text()+preview.identity(row)+"\n")
                # A real normal-map marker click opens the standard detail
                # card, whose favorite action is now eligible for this source.
                stage_page.evaluate("()=>openStateResults('IL')")
                stage_page.evaluate("()=>{setDrawerSnap('peek'); map.setView([39.8,-89.6],14,{animate:false});}")
                stage_page.locator(".leaflet-marker-icon[title='Synthetic EOIR legacy office · Pending review']").click()
                expect(stage_page.locator("#detailCard")).to_contain_text(titles[0])
                expect(stage_page.locator("#detailShare")).to_be_visible()
                expect(stage_page.locator("#detailShare")).to_have_attribute("aria-label","Share official provider website")
                expect(stage_page.locator("#detailAddress .hm-map-actions a")).to_have_count(2)
                expect(stage_page.locator("#detailCostSummary summary")).to_have_css("border-top-width","0px")
                expect(stage_page.locator("#favoriteAction button")).to_have_text("☆")
                stage_page.locator("#favoriteAction button").click()
                expect(stage_page.locator("#favoriteAction button")).to_have_text("★")
                assert stage_page.evaluate("args=>JSON.parse(localStorage.getItem(args[0])).some(item=>item.id===args[1]&&item.scope==='staging')",[KEY,legal_ids[0]])
                stage_page.keyboard.press("Escape")
                if stage_page.locator("#sidebarContent").is_hidden():
                    stage_page.locator("#sidebarToggle").click()
                stage_page.locator("#helpmapFavoritesShortcut").click()
                expect(stage_page.locator("#favoritesMapList button.resource-item")).to_contain_text(titles[0])
                assert stage_page.evaluate("()=>favoritesMapMode.layer.getLayers().length===1")
                # Navigate to the exact resource from favorites, intercept
                # the external OS handoff and simulate Safari reloading.
                stage_page.locator("#favoritesMapList button.resource-item").click()
                expect(stage_page.locator("#detailCard")).to_contain_text(titles[0])
                for selector in (".hm-map-google", ".hm-map-apple"):
                    nav=stage_page.locator("#detailAddress .hm-map-actions "+selector)
                    expect(nav).to_be_visible()
                    nav.evaluate("e=>e.addEventListener('click',ev=>ev.preventDefault(),{once:true})")
                    nav.click()
                    assert stage_page.evaluate("()=>JSON.parse(sessionStorage.getItem('helpmap:direction-return:v1')).id")==legal_ids[0]
                    stage_page.reload()
                    expect(stage_page.locator("#resourceDetailTitle")).to_have_text(titles[0])
                    expect(stage_page.locator("#detailCard.active")).to_be_visible()
                    assert stage_page.evaluate("()=>sessionStorage.getItem('helpmap:direction-return:v1')") is None
                    nav=stage_page.locator("#detailAddress .hm-map-actions "+selector)
                    expect(nav).to_have_attribute("target","_self")
                    nav.click()
                    stage_page.wait_for_url("https://www.google.com/maps/dir/**" if selector==".hm-map-google" else "https://maps.apple.com/directions?**")
                    stage_page.go_back()
                    expect(stage_page.locator("#resourceDetailTitle")).to_have_text(titles[0])
                    expect(stage_page.locator("#detailCard.active")).to_be_visible()
                stage_page.locator(".detail-back").click()
                stage_page.reload()
                expect(stage_page.locator("#detailCard.active")).to_have_count(0)
                # Regression: the same standard card must expose all four
                # actions for a qualifying school-based Head Start site.
                # Synthetic location, exact trusted source tuple and ledger.
                with db.get_conn() as cx:
                    title="Head Start — Synthetic Elementary"
                    source="HHS Office of Head Start — Service Location Dataset"
                    source_url="https://headstart.gov/about-us/article/head-start-service-location-datasets"
                    sid="ohs-school-browser-fixture"
                    rid=cx.execute("INSERT INTO grants(title,category,status,lat,lng,state,city,address,zip,source_name,source_record_id,source_url) VALUES(?,'childcare','draft',40.1,-88.9,'IL','Synthetic','10 Public Test Rd','60000',?,?,?)",(title,source,sid,source_url)).lastrowid
                    row=dict(cx.execute("SELECT * FROM grants WHERE id=?",(rid,)).fetchone())
                    raw={**row,"location_kind":"public_school_head_start_service_location","preview_review":"REVIEW_ONLY_RELEASE_PENDING"}
                    cx.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(rid,source,sid,json.dumps(raw)))
                stage_page.evaluate("()=>openStateResults('IL')")
                stage_page.evaluate("()=>{setDrawerSnap('peek');map.setView([40.1,-88.9],14,{animate:false});}")
                stage_page.locator(".leaflet-marker-icon[title='Head Start — Synthetic Elementary · Pending review']").click()
                expect(stage_page.locator("#detailCard.active")).to_contain_text(title)
                expect(stage_page.locator("#detailShare")).to_be_visible()
                expect(stage_page.locator("#favoriteAction button")).to_have_text("☆")
                expect(stage_page.locator("#detailAddress .hm-map-actions a")).to_have_count(2)
                stage_page.locator("#favoriteAction button").click()
                expect(stage_page.locator("#favoriteAction button")).to_have_text("★")
                stage_page.locator(".detail-back").click()
                if stage_page.locator("#sidebarContent").is_hidden():
                    stage_page.locator("#sidebarToggle").click()
                stage_page.locator("#helpmapFavoritesShortcut").click()
                expect(stage_page.locator("#favoritesMapList button.resource-item").filter(has_text=title)).to_be_visible()
                # Operator-disclosed public intake: exact PADS record, not a
                # general shelter bypass. All controls and durable return.
                with db.get_conn() as cx:
                    title="PADS of Elgin Overnight Shelter"
                    source="PADS of Elgin"
                    source_url="https://padsofelgin.org/pads-of-elgin-services/"
                    sid="s52-il-pads-elgin"
                    rid=cx.execute("INSERT INTO grants(title,category,status,lat,lng,state,city,address,zip,source_name,source_record_id,source_url,phone) VALUES(?,'emergency-shelter','draft',42.02270468458,-88.319536028448,'IL','Elgin','1730 Berkley St','60123',?,?,?,'+18476089744')",(title,source,sid,source_url)).lastrowid
                    row=dict(cx.execute("SELECT * FROM grants WHERE id=?",(rid,)).fetchone())
                    raw={**row,"location_kind":"public_shelter_intake","preview_review":"REVIEW_ONLY_RELEASE_PENDING"}
                    cx.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(rid,source,sid,json.dumps(raw)))
                stage_page.evaluate("r=>showDetail(normalizeResource(r,0),drawerToggle)",row)
                expect(stage_page.locator("#detailCard.active")).to_contain_text(title)
                expect(stage_page.locator("#housingProgramCard .hm-program-apply a")).to_have_attribute("href",source_url)
                expect(stage_page.locator("#detailShare")).to_be_visible()
                expect(stage_page.locator("#favoriteAction button")).to_have_text("☆")
                expect(stage_page.locator("#detailAddress .hm-map-actions a")).to_have_count(2)
                stage_page.locator("#favoriteAction button").click()
                expect(stage_page.locator("#favoriteAction button")).to_have_text("★")
                nav=stage_page.locator("#detailAddress .hm-map-actions .hm-map-google")
                nav.evaluate("e=>e.addEventListener('click',ev=>ev.preventDefault(),{once:true})")
                nav.click()
                stage_page.evaluate("()=>sessionStorage.removeItem('helpmap:direction-return:v1')")
                stage_page.reload()
                expect(stage_page.locator("#resourceDetailTitle")).to_have_text(title)
                expect(stage_page.locator("#detailShare")).to_be_visible()
                stage_page.locator("#detailAddress .hm-map-actions .hm-map-apple").click()
                stage_page.wait_for_url("https://maps.apple.com/directions?**")
                stage_page.go_back()
                expect(stage_page.locator("#resourceDetailTitle")).to_have_text(title)
                stage_page.locator(".detail-back").click()
                assert "hm-resource" not in stage_page.url
                # Owner-reported CareerForce Little Falls regression. Exact
                # historical public office identity in an isolated fixture DB.
                # Use the normal map marker/details path, not showDetail().
                historical=json.loads((Path(__file__).parent/"fixtures"/"historical_public_intake_directions.json").read_text())
                record=next(r for r in historical if r["source_record_id"]=="mn-deed-careerforce-little-falls")
                fields=tuple(k for k in record if k not in ("location_kind","preview_review"))
                with db.get_conn() as cx:
                    rid=cx.execute("INSERT INTO grants(status,"+",".join(fields)+") VALUES('draft',"+",".join("?" for _ in fields)+")",tuple(record[k] for k in fields)).lastrowid
                    raw={**record,"id":rid}
                    cx.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(rid,record["source_name"],record["source_record_id"],json.dumps(raw)))
                stage_page.evaluate("()=>openStateResults('MN')")
                stage_page.evaluate("()=>{setDrawerSnap('peek');map.setView([45.990499392419,-94.349033859042],14,{animate:false});}")
                stage_page.locator(".leaflet-marker-icon[title='CareerForce - Little Falls · Pending review']").click()
                expect(stage_page.locator("#resourceDetailTitle")).to_have_text(record["title"])
                expect(stage_page.locator("#detailShare")).to_be_visible()
                expect(stage_page.locator("#favoriteAction button")).to_have_text("☆")
                expect(stage_page.locator("#detailAddress button.hm-address-text")).to_be_visible()
                expect(stage_page.locator("#detailAddress .hm-map-actions a")).to_have_count(2)
                stage_page.evaluate("()=>{window.qaProviderShares=[];Object.defineProperty(navigator,'share',{configurable:true,value:async payload=>qaProviderShares.push(payload)});}")
                stage_page.locator("#detailShare").click()
                stage_page.wait_for_function("()=>qaProviderShares.length===1")
                assert stage_page.evaluate("qaProviderShares")==[{"url":record["source_url"]}]
                for selector,pattern in ((".hm-map-google","https://www.google.com/maps/dir/**"),(".hm-map-apple","https://maps.apple.com/directions?**")):
                    nav=stage_page.locator("#detailAddress .hm-map-actions "+selector)
                    expect(nav).to_be_visible()
                    nav.click()
                    stage_page.wait_for_url(pattern)
                    stage_page.go_back()
                    expect(stage_page.locator("#resourceDetailTitle")).to_have_text(record["title"])
                    expect(stage_page.locator("#detailShare")).to_be_visible()
                stage_page.locator(".detail-back").click()
                # Owner-reported public legal clinic: exact signed source identity
                # in an isolated fixture DB; actual standard map marker path.
                kokomo=json.loads((Path(__file__).parent/"fixtures/public_legal_kokomo.json").read_text())
                fields=tuple(k for k in kokomo if k not in ("location_kind","preview_review"))
                with db.get_conn() as cx:
                    rid=cx.execute("INSERT INTO grants(status,"+",".join(fields)+") VALUES('draft',"+",".join("?" for _ in fields)+")",tuple(kokomo[k] for k in fields)).lastrowid
                    row=dict(cx.execute("SELECT * FROM grants WHERE id=?",(rid,)).fetchone())
                    raw={**row,"location_kind":kokomo["location_kind"],"preview_review":kokomo["preview_review"]}
                    cx.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(rid,kokomo["source_name"],kokomo["source_record_id"],json.dumps(raw)))
                stage_page.evaluate("()=>openStateResults('IN')")
                stage_page.evaluate("()=>{setDrawerSnap('peek');map.setView([40.487647087157,-86.129923414251],14,{animate:false});}")
                stage_page.locator(".leaflet-marker-icon[title='"+kokomo["title"]+" · Pending review']").click()
                expect(stage_page.locator("#resourceDetailTitle")).to_have_text(kokomo["title"])
                expect(stage_page.locator("#detailShare")).to_be_visible()
                expect(stage_page.locator("#favoriteAction button")).to_have_text("☆")
                expect(stage_page.locator("#detailAddress button.hm-address-text")).to_be_visible()
                expect(stage_page.locator("#detailAddress .hm-map-actions a")).to_have_count(2)
                expect(stage_page.locator("#detailOpeningHours")).to_be_hidden()
                assert stage_page.locator("#detailAddress + #detailOpeningHours").count()==1
                stage_page.locator("#favoriteAction button").click()
                expect(stage_page.locator("#favoriteAction button")).to_have_text("★")
                assert stage_page.evaluate("args=>JSON.parse(localStorage.getItem(args[0])).some(item=>item.id===args[1]&&item.scope==='staging')",[KEY,rid])
                if os.getenv("HELPMAP_QA_SCREENSHOTS"):
                    dest=Path(os.environ["HELPMAP_QA_SCREENSHOTS"]);dest.mkdir(parents=True,exist_ok=True)
                    stage_page.screenshot(path=str(dest/"kokomo-public-legal-card-fixture.png"),animations="disabled",scale="css")
                stage_page.locator(".detail-back").click()
                if stage_page.locator("#sidebarContent").is_hidden():
                    stage_page.locator("#sidebarToggle").click()
                stage_page.locator("#helpmapFavoritesShortcut").click()
                expect(stage_page.locator("#favoritesMapList button.resource-item").filter(has_text=kokomo["title"])).to_be_visible()
                stage_page.locator("#favoritesMapList button.resource-item").filter(has_text=kokomo["title"]).click()
                expect(stage_page.locator("#resourceDetailTitle")).to_have_text(kokomo["title"])
                expect(stage_page.locator("#favoriteAction button")).to_have_text("★")
                stage_page.locator("#favoriteAction button").click()
                expect(stage_page.locator("#favoriteAction button")).to_have_text("☆")
                stage_page.locator(".detail-back").click()
                # SSA CTA removes only its question glyph, not review/cost help.
                stage_page.evaluate("""r=>showDetail(normalizeResource(r,0),drawerToggle)""",{
                    "id":999999,"status":"draft","category":"benefits","title":"Social Security field office fixture",
                    "address":"6745 NETWORK PL","city":"Indianapolis","state":"IN","zip":"46278",
                    "source_name":"Social Security Administration","source_url":"https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html",
                    "source_record_id":"ssa-fixture",
                    "operating_hours":{"basis":"source-confirmed","timezone":"America/Indiana/Indianapolis",
                        "valid_from":"2020-01-01","valid_through":"2099-12-31",
                        "exceptions_confirmed_from":"2020-01-01","exceptions_confirmed_through":"2099-12-31",
                        "weekly":[[[540,960]] for _ in range(5)]+[[],[]],"exceptions":{}},
                    "working_hours":"Mon–Fri 9 am–4 pm","lat":39.87,"lng":-86.28})
                qualify=stage_page.locator("#housingProgramCard .hm-qualification a")
                expect(qualify).to_have_text("See if you qualify")
                expect(qualify).to_have_attribute("href","https://www.ssa.gov/prepare/check-eligibility-for-benefits")
                expect(qualify.locator(".hm-question")).to_have_count(0)
                expect(stage_page.locator(".hm-review-info .hm-question")).to_have_count(1)
                expect(stage_page.locator("#detailOpeningHours .hm-hours-text")).to_have_text("Mon–Fri 9 am–4 pm")
                assert stage_page.locator("#detailAddress + #detailOpeningHours").count()==1
                if os.getenv("HELPMAP_QA_SCREENSHOTS"):
                    dest=Path(os.environ["HELPMAP_QA_SCREENSHOTS"]);dest.mkdir(parents=True,exist_ok=True)
                    stage_page.screenshot(path=str(dest/"ssa-qualification-card-fixture.png"),animations="disabled",scale="css")
                stage_page.locator(".detail-back").click()
                stage_context.close()

            browser.close()
            print("Chromium: no browse write, draft and shelter exclusions, ID/name only and non-Job Corps save, list highlighting, reload persistence, remove, clear all and cross-tab update passed.")
        finally:
            server.should_exit=True
            thread.join(timeout=10)

if __name__=="__main__":
    main()
