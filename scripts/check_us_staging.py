"""Exercise draft intake against a disposable database, never the deployed service."""
import argparse
from collections import Counter
import json
import os
import secrets
from pathlib import Path
import tempfile
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db
from app.helpmap_ingest.core import import_records


def run(records):
    with (
        tempfile.TemporaryDirectory() as sandbox,
        patch.object(db, "DB_PATH", Path(sandbox) / "preview.db"),
        patch.dict(os.environ, {"ADMIN_TOKEN": secrets.token_urlsafe(24)}),
    ):
        # Mount the actual app only after selecting the isolated database.
        from main import app
        dry_run = import_records(records, dry_run=True).to_dict()
        with db.get_conn() as conn:
            before = conn.execute("SELECT COUNT(*) FROM grants").fetchone()[0]
        first = import_records(records).to_dict()
        rerun = import_records(records).to_dict()
        client = TestClient(app)
        assert client.get("/", follow_redirects=False).headers["location"] == "/web/helpmap/index.html"
        assert client.get("/web/helpmap/index.html").status_code == 200
        with db.get_conn() as conn:
            statuses = dict(conn.execute("SELECT status, COUNT(*) FROM grants GROUP BY status").fetchall())
            samples = conn.execute("""
                SELECT MIN(id) AS id,category,lat,lng
                FROM grants GROUP BY category
            """).fetchall()
            for item in samples:
                query = dict(lat=item["lat"], lng=item["lng"], category=item["category"], radius=1)
                report = client.get("/api/v2/resources/nearby", params=query)
                report.raise_for_status()
                assert report.json()["total"] == 0
            assert client.get("/api/v2/grants/").json() == []
            # Test one representative point per category on a DB that is destroyed on exit.
            conn.executemany("UPDATE grants SET status='published' WHERE id=?", [(item["id"],) for item in samples])
        checked = {}
        for item in samples:
            query = dict(lat=item["lat"], lng=item["lng"], category=item["category"], radius=1)
            response = client.get("/api/v2/resources/nearby", params=query)
            response.raise_for_status()
            results = response.json()["resources"]
            assert [result["id"] for result in results] == [item["id"]], response.json()
            checked[item["category"]] = "draft hidden; isolated publish visible in correct category"
        assert not before and not first["errors"] and not rerun["inserted"]
        assert statuses == {"draft": first["inserted"]}
        assert Counter(record["category"] for record in records).keys() == checked.keys()
        return {
            "dry_run": dry_run, "rows_after_dry_run": before, "import": first, "repeat_import": rerun,
            "statuses_before_preview": statuses, "actual_route_smoke": checked,
            "notice": "Publication simulation took place in a disposable test database only.",
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(json.loads(args.candidates.read_text(encoding="utf-8"))), indent=2))
