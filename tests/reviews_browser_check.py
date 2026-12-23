"""Actual local Chromium review form -> moderation -> public list, isolated DB only."""
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright,expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db

def main():
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        db.DB_PATH=Path(tmp)/"reviews.db"
        test_token=os.environ.setdefault("ADMIN_TOKEN","isolated-review-browser-test")
        from main import app
        from app import community_reviews
        sock=socket.socket();sock.bind(("127.0.0.1",0));root=f"http://127.0.0.1:{sock.getsockname()[1]}"
        community_reviews.ALLOWED_ORIGINS={root}
        server=uvicorn.Server(uvicorn.Config(app,log_level="warning"))
        th=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True);th.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.02)
            else:raise RuntimeError("Local server not started")
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            try:
                page=browser.new_page(viewport={"width":390,"height":844})
                blocked=[];errors=[]
                def restrict(route):
                    if route.request.url.startswith(root+"/"):route.continue_()
                    else:blocked.append(route.request.url);route.abort()
                page.route("**/*",restrict)
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(root+"/reviews")
                expect(page.locator("#results")).to_have_text("No reviews have been published yet.")
                page.locator("#text").fill("The local test search was confusing; I could not find help.")
                page.locator("#rating").select_option("1")
                page.locator("#publicConsent").check()
                page.get_by_role("button",name="Submit for moderation").click()
                expect(page.locator("#submitStatus")).to_contain_text("not published yet")
                page.reload();expect(page.locator("#results")).to_have_text("No reviews have been published yet.")
                page.goto(root+"/web/review-moderation.html")
                page.locator("#token").fill("wrong-token");page.locator("#load").click()
                expect(page.locator("#status")).to_contain_text("401")
                page.locator("#token").fill(test_token);page.locator("#load").click()
                expect(page.locator("#items")).to_contain_text("local test search")
                page.get_by_role("button",name="Save decision").click()
                expect(page.locator("#items article")).to_have_count(0)
                page.goto(root+"/reviews");expect(page.locator("#results")).to_contain_text("local test search")
                expect(page.locator("#results")).to_contain_text("Not verified")
                page.locator("#kind").select_option("expert")
                expect(page.locator("#expertFields")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                assert not errors,errors
                assert not blocked,blocked
                page.screenshot(path=str(Path(__file__).resolve().parents[2]/"reviews-mobile-fixture.png"),full_page=True)
                print("PASS Chromium 390x844: empty state, submission remains pending, unauthorized moderation denied, approved negative review visible, expert form, no horizontal overflow or external requests")
            finally:browser.close()
        finally:server.should_exit=True;th.join(timeout=5)

if __name__=="__main__":main()
