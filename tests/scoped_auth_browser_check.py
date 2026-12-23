"""Actual local Chromium: scoped UI permissions and credential handling."""
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from uuid import uuid4

import uvicorn
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db

CONTROL="scoped_control_browser_fixture_"+"A"*32
MODERATOR="scoped_review_browser_fixture_"+"B"*32

def main():
    os.environ["ADMIN_TOKEN"]="browser_admin_fixture_only"
    os.environ["HELPMAP_CONTROL_CENTER_TOKEN"]=CONTROL
    os.environ["HELPMAP_REVIEW_MODERATOR_TOKEN"]=MODERATOR
    os.environ["HELPMAP_REVIEW_QUARANTINE_DIR"]=""
    os.environ["HELPMAP_ANALYTICS_DB"]=""
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        db.DB_PATH=Path(tmp)/"fixture.db"
        from main import app
        from app import community_reviews
        sock=socket.socket();sock.bind(("127.0.0.1",0));root=f"http://127.0.0.1:{sock.getsockname()[1]}"
        community_reviews.ALLOWED_ORIGINS={root}
        server=uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False))
        t=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True);t.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.025)
            else:raise RuntimeError("Fixture server unavailable")
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            try:
                page=browser.new_page(viewport={"width":390,"height":844},service_workers="block")
                page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(root+"/") else route.abort())
                errors=[]; page.on("pageerror",lambda err:errors.append(str(err)))
                p={"kind":"community","submission_id":str(uuid4()),"public_consent":True,
                   "text":"Synthetic browser review fixture only, not a real testimonial."}
                posted=page.request.post(root+"/api/v2/reviews",data=p,headers={"Origin":root,"Content-Type":"application/json"})
                assert posted.status==201,posted.text()
                page.goto(root+"/control-center")
                page.locator("#monitor-token").fill(MODERATOR);page.locator("#monitor-load").click()
                expect(page.locator("#monitor-status")).to_contain_text("Authorization failed")
                expect(page.locator("#metrics")).to_be_hidden()
                page.locator("#monitor-token").fill(CONTROL);page.locator("#monitor-load").click()
                expect(page.locator("#metrics")).to_be_visible()
                expect(page.locator("#monitor-token")).to_have_value("")
                assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
                page.goto(root+"/web/review-moderation.html")
                page.locator("#token").fill(CONTROL);page.locator("#load").click()
                expect(page.locator("#status")).to_contain_text("401")
                page.locator("#token").fill(MODERATOR);page.locator("#load").click()
                expect(page.locator("#items")).to_contain_text("Synthetic browser review fixture")
                page.get_by_role("button",name="Save decision").click()
                expect(page.locator("#items article")).to_have_count(0)
                assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
                # Leaving the moderation page clears the token/queue in the pagehide handler.
                page.evaluate("window.dispatchEvent(new Event('pagehide'))")
                expect(page.locator("#token")).to_have_value("")
                page.goto(root+"/reviews")
                expect(page.locator("#results")).to_contain_text("Synthetic browser review fixture")
                page.goto(root+"/control-center")
                page.locator("#monitor-token").fill(os.environ["ADMIN_TOKEN"]); page.locator("#monitor-load").click()
                expect(page.locator("#metrics")).to_be_visible()
                assert not errors,errors
                print("PASS local Chromium: wrong-scope denied, scoped control read, scoped review moderation, admin fallback, transient credential fields and no persistent storage.")
            finally:browser.close()
        finally:server.should_exit=True;t.join(5)

if __name__=="__main__":main()
