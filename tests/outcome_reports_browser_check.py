"""Actual local Chromium anonymous outcome form and independent moderation."""
import os,socket,sys,tempfile,threading,time
from pathlib import Path
import uvicorn
from playwright.sync_api import sync_playwright,expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db

def main():
    os.environ["ADMIN_TOKEN"]="outcome_browser_fixture"
    os.environ["HELPMAP_REVIEW_MODERATOR_TOKEN"]="moderation_browser_fixture_"+"M"*32
    os.environ["HELPMAP_CONTROL_CENTER_TOKEN"]=""
    os.environ["HELPMAP_REVIEW_QUARANTINE_DIR"]=""
    os.environ["HELPMAP_ANALYTICS_DB"]=""
    with tempfile.TemporaryDirectory() as d,sync_playwright() as pw:
        db.DB_PATH=Path(d)/"fixture.db"
        from main import app
        from app import community_reviews
        sock=socket.socket();sock.bind(("127.0.0.1",0));root=f"http://127.0.0.1:{sock.getsockname()[1]}"
        community_reviews.ALLOWED_ORIGINS={root}
        server=uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False))
        thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True);thread.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.03)
            else:raise RuntimeError("Fixture server unavailable")
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            page=browser.new_page(viewport={"width":390,"height":844},service_workers="block")
            page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(root+"/") else route.abort())
            errors=[];page.on("pageerror",lambda err:errors.append(str(err)))
            page.goto(root+"/web/helpmap/impact.html")
            expect(page.locator("#outcome-summary")).to_have_text("No approved anonymous outcome reports yet.")
            expect(page.locator("#outcome-consent")).not_to_be_checked()
            page.locator("#outcome-help").select_option("true")
            page.locator("#outcome-training").select_option("true")
            page.locator("#outcome-employment").select_option("false")
            page.locator("#outcome-consent").check()
            page.locator("#outcome-submit").click()
            expect(page.locator("#outcome-status")).to_contain_text("awaiting moderation")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert page.evaluate("sessionStorage.length===0 && localStorage.length===0")
            page.goto(root+"/web/review-moderation.html")
            page.locator("#token").fill("wrong");page.locator("#outcome-load").click()
            expect(page.locator("#outcome-admin-status")).to_contain_text("401")
            page.locator("#token").fill(os.environ["HELPMAP_REVIEW_MODERATOR_TOKEN"])
            page.locator("#outcome-load").click()
            expect(page.locator("#outcome-items")).to_contain_text("Training found: Yes")
            expect(page.locator("#outcome-items")).to_contain_text("Employment obtained: No")
            page.locator("#outcome-items select").select_option("approved")
            page.get_by_role("button",name="Save outcome decision").click()
            expect(page.locator("#outcome-admin-status")).to_contain_text("not verification")
            page.goto(root+"/web/helpmap/impact.html")
            expect(page.locator("#outcome-summary")).to_contain_text("not enough reports to display")
            expect(page.locator("#outcome-summary")).to_contain_text("not unique users")
            assert not errors,errors
            print("PASS Chromium mobile: empty state, opt-in anonymous report pending, unauthorized queue denied, scoped moderator approval, small-count privacy, no persistent storage, no overflow or page exceptions.")
            browser.close()
        finally:server.should_exit=True;thread.join(5)
if __name__=="__main__":main()
