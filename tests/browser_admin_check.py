"""Local Chromium-only admin smoke test; no provider calls or production records."""
import argparse
import hashlib
from pathlib import Path
import os
import socket
import sys
import tempfile
import threading
import time

from playwright.sync_api import expect, sync_playwright
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import db


def main(executable):
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
        db.DB_PATH = Path(tmp) / "admin-browser-qa.db"
        test_token = os.environ.setdefault("ADMIN_TOKEN", "offline-admin-browser-test")
        from main import app
        with db.get_conn() as conn:
            conn.execute("INSERT INTO grants(title,category,status) VALUES ('Local QA fixture','legal','draft')")
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        root = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(250):
                if server.started:
                    break
                time.sleep(.02)
            else:
                raise RuntimeError("local app did not start")
            browser = playwright.chromium.launch(executable_path=executable)
            try:
                page = browser.new_page()
                blocked = []
                def local_only(route):
                    if route.request.url.startswith(root + "/"):
                        route.continue_()
                    else:
                        blocked.append(route.request.url)
                        route.abort()
                page.route("**/*", local_only)
                page.add_init_script("window.__adminCsp = []; document.addEventListener('securitypolicyviolation', e => window.__adminCsp.push(e.violatedDirective));")
                page.goto(root + "/web/admin.html", wait_until="domcontentloaded")
                expect(page.locator('link[href="/web/vendor/tabler-1.2.0/helpmap-admin-subset.css"]')).to_have_count(1)
                assert page.locator("#token").evaluate("(el) => getComputedStyle(el).borderRadius !== '0px'")
                assert page.locator("#loadResources").evaluate("(el) => getComputedStyle(el).backgroundColor !== 'rgba(0, 0, 0, 0)'")
                assert page.locator("#reviewImport").is_hidden(), "production/local import guard must remain hidden"
                page.locator("#loadResources").click()
                expect(page.locator("#status")).to_contain_text("Введите")
                page.locator("#token").fill("wrong-token")
                page.locator("#loadResources").click()
                expect(page.locator("#status")).to_contain_text("401")
                page.locator("#token").fill(test_token)
                page.locator("#loadResources").click()
                expect(page.locator("#list")).to_contain_text("Local QA fixture")
                page.get_by_role("button", name="Опубликовать").click()
                expect(page.locator("#list")).not_to_contain_text("Local QA fixture")
                page.locator("#filter").select_option("published")
                expect(page.locator("#list")).to_contain_text("Local QA fixture")
                page.get_by_role("button", name="В черновик").click()
                expect(page.locator("#list")).not_to_contain_text("Local QA fixture")
                with db.get_conn() as conn:
                    conn.executemany("INSERT INTO grants(title,category,status) VALUES (?,'legal','draft')",
                                     [(f"Pagination fixture {n:03d}",) for n in range(120)])
                page.locator("#filter").select_option("draft")
                expect(page.locator("#status")).to_contain_text("121")
                expect(page.locator("#list li.list-group-item")).to_have_count(50)
                page.locator("#nextResources").focus()
                page.keyboard.press("Enter")
                expect(page.locator("#status")).to_contain_text("Страница: 2")
                expect(page.locator("#list li")).to_have_count(50)
                expect(page.locator("#status")).to_be_focused()
                page.locator("#nextResources").click()
                expect(page.locator("#list li")).to_have_count(21)
                expect(page.locator("#nextResources")).to_be_disabled()
                page.locator("#prevResources").click()
                expect(page.locator("#status")).to_contain_text("Страница: 2")
                page.get_by_role("button", name="Опубликовать").first.click()
                expect(page.locator("#status")).to_contain_text("120")
                expect(page.locator("#status")).to_contain_text("Страница: 2")
                page.locator("#resourceSearch").fill("Pagination fixture 119")
                page.locator("#resourceSearch").press("Enter")
                expect(page.locator("#list li")).to_have_count(1)
                expect(page.locator("#status")).to_contain_text("Всего записей: 1")
                page.set_viewport_size({"width": 320, "height": 700})
                assert page.locator("html").evaluate("(el) => el.scrollWidth <= innerWidth"), "mobile admin overflow"
                assert page.evaluate("window.__adminCsp") == [], "admin CSP violations"
                page.locator("#token").fill("")
                expect(page.locator("#list li")).to_have_count(0)
                # Read-only owner dashboard is disabled until independently
                # provisioned. The fixture below enables only this local test
                # session; never use a real owner password or admin token.
                page.goto(root + "/owner-dashboard", wait_until="domcontentloaded")
                expect(page.locator("#notice")).to_contain_text("не настроен")
                expect(page.locator("#login-card")).to_be_hidden()
                from app import owner_dashboard
                old_origin = owner_dashboard.ORIGIN
                old_sessions = app.state.owner_sessions
                try:
                    owner_dashboard.ORIGIN = root
                    fixture_password = "local-browser-owner-fixture-password"
                    salt = bytes.fromhex("11"*16)
                    verifier = hashlib.pbkdf2_hmac("sha256", fixture_password.encode(), salt, owner_dashboard.HASH_ROUNDS)
                    app.state.owner_sessions = owner_dashboard.OwnerSessions((salt, verifier))
                    page.reload(wait_until="domcontentloaded")
                    expect(page.locator("#login-card")).to_be_visible()
                    page.locator("#password").fill("bad-password")
                    page.locator("#login-button").click()
                    expect(page.locator("#notice")).to_contain_text("Неверный пароль")
                    page.locator("#password").fill(fixture_password)
                    page.locator("#login-button").click()
                    expect(page.locator("#overview")).to_be_visible()
                    expect(page.locator("#overview")).to_contain_text("Не настроено")
                    expect(page.locator("#overview")).to_contain_text("Уникальные посетители")
                    assert page.locator("html").evaluate("(el) => el.scrollWidth <= innerWidth"), "mobile dashboard overflow"
                    assert page.evaluate("window.__adminCsp") == [], "owner dashboard CSP violations"
                    assert page.locator('input[id="token"]').count()==0
                    page.locator("#refresh").click()
                    expect(page.locator("#notice")).to_contain_text("Последний успешный запрос")
                    page.locator("#logout").click()
                    expect(page.locator("#login-card")).to_be_visible()
                    expect(page.locator("#report")).to_be_hidden()
                finally:
                    owner_dashboard.ORIGIN = old_origin
                    app.state.owner_sessions = old_sessions
                assert not blocked, f"admin page requested external assets: {blocked}"
                print("Chromium admin smoke: missing and invalid tokens denied, authorized draft review, publish/unpublish passed; no external requests")
            finally:
                browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium-executable")
    main(parser.parse_args().chromium_executable)
