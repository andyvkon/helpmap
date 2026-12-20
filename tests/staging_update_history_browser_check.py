"""Exercise real release-history markup, CSS and script with offline staging fixtures."""
from pathlib import Path
import re
import shutil
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "web/helpmap/index.html").read_text(encoding="utf-8")
styles = re.search(r"<style>(.*?)</style>", source, re.S).group(1)
sidebar = re.search(r'<section class="staging-updates".*?</section>', source, re.S).group(0)
widget = source[source.index('  <button type="button" class="staging-history-toggle"'):source.index("</body>")]
fixture = "<!doctype html><html><head><meta name='viewport' content='width=device-width, initial-scale=1'><style>" + styles + "</style></head><body>" + sidebar + widget + "</body></html>"
releases = [
    {"deployed_at": f"2026-12-{19-i:02d}T20:00:00Z", "commit": str(i),
     "changes": [f"Release {i} — a confirmed update", "<b>not HTML</b>"],
     "mapped_resources": 2011-i, "published_resources": 514, "pending_resources": 1497-i}
    for i in range(12)
]

def main():
    with sync_playwright() as p:
        # CI installs its pinned browser; system fallback for offline local QA.
        executable = p.chromium.executable_path
        fallback = shutil.which("chromium") if not Path(executable).is_file() else None
        browser = p.chromium.launch(headless=True, **({"executable_path": fallback} if fallback else {}))
        state = {"feed": list(releases)}
        requests = []
        def intercept(route):
            url = route.request.url
            if "staging-release.json" in url:
                requests.append(url)
                route.fulfill(json={"releases": state["feed"]})
            else:
                route.fulfill(content_type="text/html", body=fixture)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.route("**/*", intercept)
        context.add_init_script("window.setInterval = (fn) => { window.__releasePoll = fn; return 1; };")
        page = context.new_page()
        page.goto("https://staging.myhelpmap.com/web/helpmap/")
        toast = page.locator("#stagingToast")
        toggle = page.locator("#stagingHistoryToggle")
        history = page.locator("#stagingToastHistory")
        expect(toast).to_be_visible()
        expect(history.locator("article")).to_have_count(12)
        expect(history.locator("article").first).to_contain_text("2,011 mapped resources at update")
        expect(history.locator("article").last).to_contain_text("Release 11")
        expect(history.locator("b")).to_have_count(0)
        assert history.evaluate("(el) => el.scrollHeight > el.clientHeight")
        history.evaluate("(el) => el.scrollTop = el.scrollHeight")
        assert history.evaluate("(el) => el.scrollTop > 0")
        expect(page.locator("#stagingToastClose")).to_be_in_viewport()
        page.locator("#stagingToastClose").click()
        expect(toast).to_be_hidden()
        expect(toggle).to_be_visible()
        expect(toggle).to_be_focused()
        state["feed"] = [{"deployed_at": "2026-12-20T20:00:00Z", "commit": "next",
                          "changes": ["New update"], "mapped_resources": 2012,
                          "pending_resources": 1498, "published_resources": 514}, *releases]
        page.evaluate("window.__releasePoll()")
        expect(toggle).to_contain_text("13")
        expect(toast).to_be_hidden()
        toggle.click()
        expect(toast).to_be_visible()
        expect(history.locator("article")).to_have_count(13)
        expect(history.locator("article").first).to_contain_text("+1 mapped since previous update")
        page.keyboard.press("Escape")
        expect(toggle).to_be_visible()
        page.reload()
        expect(toggle).to_be_visible()
        expect(toast).to_be_hidden()
        page.locator("#stagingToastReopen").evaluate("(el) => el.click()")
        expect(toast).to_be_visible()
        context.close()
        # Mobile starts compact; both close button and independent scrolling are accessible.
        mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mobile.route("**/*", intercept)
        page = mobile.new_page()
        page.goto("https://staging.myhelpmap.com/web/helpmap/")
        expect(page.locator("#stagingHistoryToggle")).to_be_visible()
        expect(page.locator("#stagingToast")).to_be_hidden()
        page.locator("#stagingHistoryToggle").tap()
        expect(page.locator("#stagingToastClose")).to_be_in_viewport()
        assert page.locator("#stagingToastHistory").evaluate("(el) => el.scrollHeight > el.clientHeight")
        page.locator("#stagingToastClose").tap()
        expect(page.locator("#stagingHistoryToggle")).to_be_visible()
        mobile.close()
        public = browser.new_context()
        public.route("**/*", intercept)
        before = len(requests)
        page = public.new_page()
        page.goto("https://myhelpmap.com/web/helpmap/")
        expect(page.locator("#stagingHistoryToggle")).to_be_hidden()
        expect(page.locator("#stagingToast")).to_be_hidden()
        assert len(requests) == before
        public.close()
        browser.close()
    print("Staging history: scroll, all 12+ entries, collapse/reopen, refresh, mobile, public isolation passed")

if __name__ == "__main__":
    main()
