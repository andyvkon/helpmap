"""Axe-core AA automated checks on actual isolated HelpMap non-map pages."""
import argparse,json,os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright,expect
from mobile_layout_check import start_local_app, assert_control_boundary
from app import db

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--axe-core",type=Path,required=True);args=parser.parse_args()
    os.environ.setdefault("ADMIN_TOKEN","synthetic-accessibility-only")
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        server,thread,base=start_local_app(Path(temp)/"isolated.sqlite")
        try:
            with db.get_conn() as c:
                rid=c.execute("""INSERT INTO grants(title,category,status,address,city,state,zip,lat,lng,source_name,source_url)
                     VALUES ('Synthetic accessible office','jobs','published','Synthetic public office','Palatine','IL','60074',42.11,-88.01,'Synthetic official source','https://example.com/fixture')""").lastrowid
            browser=pw.chromium.launch();results=[]
            try:
                for profile,viewport,scheme in (("mobile-dark",{"width":390,"height":844},"dark"),("desktop-light",{"width":1440,"height":900},"light")):
                    for name in ("roadmap","impact","resource","services","statistics","favorites","reviews","professional","control-center"):
                        page=browser.new_page(viewport=viewport,locale="en-US",color_scheme=scheme,service_workers="block")
                        try:
                            def route_request(route):
                                u=urlparse(route.request.url)
                                if u.netloc==urlparse(base).netloc and u.path=="/__qa-pinned-axe.js":
                                    route.fulfill(path=args.axe_core,content_type="application/javascript")
                                elif u.netloc==urlparse(base).netloc:route.continue_()
                                else:route.abort()
                            page.route("**/*",route_request)
                            path="/control-center" if name=="control-center" else "/web/helpmap/reviews.html?kind=expert" if name=="professional" else "/web/helpmap/"+name+".html"
                            if name=="resource":path+=f"?id={rid}"
                            page.goto(base+path)
                            if name=="resource":expect(page.locator("#resourcePage")).to_be_visible()
                            if name=="professional":expect(page.locator("#expertFields")).to_be_visible()
                            if name=="control-center":
                                page.locator("#monitor-token").fill(os.environ["ADMIN_TOKEN"]);page.locator("#monitor-load").click();expect(page.locator("#metrics")).to_be_visible()
                            # Explicit page readiness, not a generic idle signal.
                            if name=="roadmap":expect(page.locator("#roadmapCount")).to_contain_text("Showing")
                            if name=="impact":expect(page.locator("#outcome-summary")).to_contain_text("No approved anonymous outcome reports")
                            if name=="services":expect(page.locator("#directory-status")).to_contain_text("public directory links")
                            if name=="statistics":
                                expect(page.locator("#status")).to_contain_text("Public view: published records only")
                                # State coverage tiles are a named group of native buttons,
                                # not a nameless generic div or a keyboard-managed ARIA grid.
                                state_tiles = page.get_by_role("group", name="US states and DC coverage tiles")
                                expect(state_tiles).to_be_visible()
                                expect(state_tiles.get_by_role("button")).to_have_count(51)
                                illinois = state_tiles.get_by_role("button", name="Illinois:", exact=False)
                                expect(illinois).to_have_attribute("aria-pressed", "false")
                                illinois.focus()
                                page.keyboard.press("Enter")
                                expect(illinois).to_be_focused()
                                expect(illinois).to_have_attribute("aria-pressed", "true")
                                expect(page.locator("#selected-state")).to_contain_text("Illinois:")
                                table = page.get_by_role("table", name="Nationwide counts by category")
                                expect(table).to_be_visible()
                                page.get_by_label("Show breakdown").select_option("state")
                                expect(page.get_by_role("table", name="Nationwide counts by state or territory")
                                       .get_by_role("rowheader", name="Illinois", exact=True)).to_be_visible()
                                page.get_by_label("Show breakdown").select_option("category")
                                expect(table).to_be_visible()
                            if name=="reviews" or name=="professional":expect(page.locator("#results")).to_contain_text("No reviews have been published yet")
                            if name=="favorites":expect(page.locator("#favoritesEmpty")).to_contain_text("No favorites saved yet")
                            if name in ("roadmap", "impact"):
                                paper = page.locator("html")
                                assert_control_boundary(page.locator("header select"), paper,
                                                        label=f"{profile}/{name}/language-select")
                                if name == "roadmap":
                                    unselected = page.locator(".timeline-toolbar button[aria-pressed=false]")
                                    expect(unselected).to_have_count(3)
                                    for i, control in enumerate(unselected.all()):
                                        assert_control_boundary(control, paper,
                                                                label=f"{profile}/roadmap/unselected-{i}")
                                else:
                                    selects = page.locator("#outcome-form select")
                                    expect(selects).to_have_count(3)
                                    for i, control in enumerate(selects.all()):
                                        # Native select fill can vary by UA; outer paper is explicit.
                                        assert_control_boundary(control, paper, include_fill=False,
                                                                label=f"{profile}/impact/outcome-select-{i}")
                            page.add_script_tag(url=base+"/__qa-pinned-axe.js")
                            result=page.evaluate("""async()=>axe.run(document,{runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]}})""")
                            violations=[{"id":v["id"],"impact":v["impact"],"nodes":[{"target":n["target"],"failure":n.get("failureSummary")} for n in v["nodes"]]} for v in result["violations"]]
                            if name == "statistics":
                                prohibited = [node["target"] for rule in result["violations"] + result["incomplete"]
                                              if rule["id"] == "aria-prohibited-attr" for node in rule["nodes"]]
                                assert not [t for t in prohibited if "#state-tiles" in str(t)], prohibited
                            row={"profile":profile,"page":name,"passed_rules":len(result["passes"]),"manual_review_rules":[v["id"] for v in result["incomplete"]],"violations":violations,"horizontal_overflow":page.evaluate("document.documentElement.scrollWidth>innerWidth+1")}
                            results.append(row);print(json.dumps(row,ensure_ascii=False))
                        finally:page.close()
            finally:browser.close()
            bad=[r for r in results if r["violations"] or r["horizontal_overflow"]]
            print(f"Public-page accessibility automated scans {len(results)}, failed contexts {len(bad)}. Manual review still required.")
            assert not bad,[(r["profile"],r["page"],[v["id"] for v in r["violations"]],r["horizontal_overflow"]) for r in bad]
        finally:server.should_exit=True;thread.join(10)
if __name__=="__main__":main()
