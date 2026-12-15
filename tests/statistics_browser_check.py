"""Browser smoke test against real staged aggregate counts, in a disposable database."""
import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import sys
from tempfile import TemporaryDirectory
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import db
from app.helpmap_ingest.core import import_records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("map_candidates", type=Path)
    p.add_argument("--chromium", type=Path, required=True)
    p.add_argument("--evidence", type=Path, required=True)
    args = p.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp:
        token = secrets.token_urlsafe(32)
        os.environ["ADMIN_TOKEN"] = token
        db.DB_PATH = Path(temp) / "test.sqlite"
        from main import app
        records = json.loads(args.map_candidates.read_text(encoding="utf-8"))
        examined = import_records(records).to_dict()
        assert not examined["errors"]
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(250):
                if server.started:
                    break
                time.sleep(.02)
            else:
                raise RuntimeError("Stat dashboard server did not start")
            with sync_playwright() as browser:
                chromium = browser.chromium.launch(executable_path=str(args.chromium))
                for name, width, height in (("desktop",1440,1000),("mobile",390,844)):
                    page = chromium.new_page(viewport={"width":width,"height":height})
                    page.goto(f"http://127.0.0.1:{sock.getsockname()[1]}/statistics")
                    expect(page.locator("#status")).to_have_text("Public view: published records only.")
                    expect(page.locator("#metrics dd").first).to_have_text("0")
                    page.get_by_text("Review statistics (administrator)",exact=True).click()
                    page.get_by_label("Admin token").fill(token)
                    page.get_by_role("button", name="Show draft intake totals").click()
                    expect(page.locator("#status")).to_contain_text("includes drafts")
                    expect(page.locator("#metrics dd").first).to_have_text(f"{examined['inserted']:,}")
                    page.get_by_role("button",name="Illinois:",exact=False).click()
                    expect(page.locator("#selected-state")).to_contain_text("Illinois:")
                    page.get_by_label("Show breakdown").select_option("category")
                    expect(page.locator("#table-title")).to_have_text("Counts by category")
                    page.locator("details").evaluate("(element)=>{element.open=false}")
                    assert page.locator("body").evaluate("element => element.scrollWidth <= innerWidth")
                    page.screenshot(path=args.evidence / f"statistics-{name}-actual-drafts.png", full_page=True)
                    page.get_by_role("button",name="Back to published coverage").click()
                    expect(page.locator("#metrics dd").first).to_have_text("0")
                    print(f"{name}: public/draft scope, state tile, category breakdown, no horizontal overflow: PASS")
                    page.close()
                chromium.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
