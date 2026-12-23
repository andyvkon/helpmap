"""Actual hosted Chromium dashboard acceptance; synthetic private analytics only."""
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import uvicorn
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db

def main():
    os.environ["ADMIN_TOKEN"]="synthetic-context-browser-owner"
    token="synthetic_context_scope_"+"C"*32
    os.environ["HELPMAP_CONTROL_CENTER_TOKEN"]=token
    os.environ["HELPMAP_REVIEW_MODERATOR_TOKEN"]=""
    with tempfile.TemporaryDirectory() as temp,sync_playwright() as pw:
        p=Path(temp);private=p/"private";private.mkdir(mode=0o700)
        os.environ["HELPMAP_ANALYTICS_DB"]=str(private/"aggregate-events.sqlite3")
        db.DB_PATH=p/"synthetic-resources.db"
        from main import app
        from app import aggregate_analytics
        sock=socket.socket();sock.bind(("127.0.0.1",0));root=f"http://127.0.0.1:{sock.getsockname()[1]}"
        aggregate_analytics.ALLOWED_ORIGINS={root}
        server=uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False))
        t=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True);t.start()
        try:
            for _ in range(200):
                if server.started:break
                time.sleep(.025)
            else:raise RuntimeError("Local analytics fixture unavailable")
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            try:
                page=browser.new_page(viewport={"width":390,"height":844},service_workers="block")
                page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(root+"/") else r.abort())
                errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                rows=[{"event":"map_view","category":"all","count":7},{"event":"viewport_view","category":"compact","count":5},
                      {"event":"arrival_view","category":"search","count":5},{"event":"state_select","category":"IL","count":5},
                      {"event":"state_select","category":"TX","count":2}]
                posted=page.request.post(root+"/api/v2/analytics/batch",data={"counts":rows},
                                          headers={"Origin":root,"Content-Type":"application/json"})
                assert posted.status==200,posted.text()
                assert page.request.get(root+"/api/v2/statistics").status==200
                page.goto(root+"/control-center")
                page.locator("#monitor-token").fill(token);page.locator("#monitor-load").click()
                expect(page.locator("#analytics-metrics")).to_be_visible()
                expect(page.locator("#map-read-metrics")).to_contain_text("National statistics")
                expect(page.locator("#map-read-metrics").locator("div").filter(has_text="National statistics")).to_contain_text("1 successful / 1 responses")
                expect(page.locator("#map-read-metrics")).to_contain_text("0 HTTP 429")
                expect(page.locator("#worker-health")).to_contain_text("Active Python threads")
                expect(page.locator("#worker-health")).to_contain_text("Data filesystem available")
                expect(page.locator("#worker-health-note")).to_contain_text("Not CloudWatch")
                expect(page.locator("#viewport-counts")).to_contain_text("compact")
                expect(page.locator("#arrival-counts")).to_contain_text("search")
                expect(page.locator("#selected-state-counts")).to_contain_text("IL")
                expect(page.locator("#selected-state-counts")).not_to_contain_text("TX")
                expect(page.locator("#analytics-suppressed")).to_contain_text("1 small context")
                expect(page.locator("#monitor-token")).to_have_value("")
                capture=os.getenv("HELPMAP_QA_SCREENSHOTS")
                if capture:
                    folder=Path(capture);folder.mkdir(parents=True,exist_ok=True)
                    page.screenshot(path=str(folder/"analytics-context-synthetic-fixture.png"),full_page=True)
                with page.expect_download() as info:page.locator("#analytics-export").click()
                csv=Path(info.value.path()).read_text()
                for expected in ('"viewport","compact","5"','"arrival","search","5"','"selected_state","IL","5"'):
                    assert expected in csv,csv
                assert '"selected_state","TX"' not in csv
                assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
                assert not errors,errors
                print("PASS actual Chromium aggregate context cards and CSV, suppressed state bucket absent, authorized scoped control center, no browser persistence.")
            finally:browser.close()
        finally:server.should_exit=True;t.join(5)
if __name__=="__main__":main()
