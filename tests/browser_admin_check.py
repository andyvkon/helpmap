"""Local Chromium-only admin smoke test; no provider calls or production records."""
import argparse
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
                page.goto(root + "/web/admin.html", wait_until="domcontentloaded")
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
