"""Isolated statistics visibility, fresh counts and single read-snapshot regressions."""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

from app import db, security, staging_preview, staging_review_import as intake, statistics
from main import app


class StatisticsSnapshotTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "fixture.sqlite"
        for obj, attr, value in (
            (db, "DB_PATH", self.path),
            (intake, "STAGING_DB", self.path),
            (staging_preview, "DATA", self.root),
            (security, "ADMIN_TOKEN", "isolated-ci-test-key"),
        ):
            p = patch.object(obj, attr, value)
            p.start()
            self.addCleanup(p.stop)
        self.approved = self.root / "approved_draft_fingerprints.txt"
        self.withdrawn = self.root / "withdrawn_draft_fingerprints.txt"
        self.approved.write_text("")
        self.withdrawn.write_text("")
        db.init_db()
        self.client = TestClient(app)

    def response(self, scope, client=None):
        return (client or self.client).get(
            "/api/v2/statistics", params={"scope": scope},
            headers={"X-Admin-Token": "isolated-ci-test-key"} if scope == "review" else {},
        )

    def add(self, item, title, category, status, state="IL", city="Fixture City",
            source="Synthetic Source", lat=42, lng=-88, county=None, ledger=None):
        with db.get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO grants(source_record_id,title,category,status,state,city,source_name,
                   lat,lng,county_geoid,address,source_url,imported_at,verification_date)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (item,title,category,status,state,city,source,lat,lng,county,
                 "Synthetic location","https://example.invalid",
                 "2026-12-22T00:00:00Z","2026-12-21" if status=="published" else ""),
            )
            if ledger is not None:
                conn.execute(
                    """INSERT INTO resource_source_records(resource_id,source_name,source_record_id,
                       raw_data,needs_review) VALUES(?,?,?,?,1)""",
                    (cur.lastrowid,source,item, ledger),
                )
            row = conn.execute("SELECT * FROM grants WHERE id=?", (cur.lastrowid,)).fetchone()
            return staging_preview.identity(row)

    def seed_mixed(self):
        valid = json.dumps({"preview_review": "REVIEW_ONLY_RELEASE_PENDING"})
        self.add("p1", " Pantry ", "food", "published", state=" il ", city=" City ",
                 source=" Source A ", county="17031")
        self.add("p2", "pantry", " FOOD ", "published", city="city", source="Source A",
                 lat=None,lng=None,county="")
        self.add("p3", " Job ", "jobs", "published", state="", city="", source="",lat=0,lng=0)
        self.pending = self.add("d1","Pending legal","legal","draft", source="Pending source",ledger=valid)
        self.withdraw = self.add("d2","Withdrawn resource","wic","draft",source="Withdrawn source",ledger=valid)
        self.explicit = self.add("d3","Explicit draft","education","draft",source="Explicit source")
        protected = self.add("d4","Protected fixture","domestic-violence","draft",
                             source="Protected source",ledger=valid)
        self.add("d5","Hidden malformed","food","draft",source="Hidden source",ledger="{bad")
        self.approved.write_text(self.explicit+"\n"+protected+"\n")
        self.withdrawn.write_text(self.withdraw+"\n")

    def test_empty_all_scopes_and_unauthorized_review(self):
        for scope in ("public","review","staging"):
            r=self.response(scope); self.assertEqual(r.status_code,200)
            v=r.json(); self.assertEqual(v["total_resources"],0)
            self.assertEqual(v["mapped_resources"],0)
            self.assertIsNone(v["field_completeness_percent"])
            self.assertEqual(v["breakdown"],{"state":[],"category":[],"source":[]})
            self.assertEqual(v["mapped_breakdown"],v["breakdown"])
        self.assertEqual(self.client.get("/api/v2/statistics?scope=review").status_code,401)

    def test_exact_grouping_visibility_and_no_raw_fields(self):
        self.seed_mixed()
        public=self.response("public").json()
        self.assertEqual(public["total_resources"],3)
        self.assertEqual(public["mapped_resources"],1)
        self.assertEqual(public["distinct_resource_titles_proxy"],2)
        self.assertEqual(public["counties_covered"],2) # Preserve existing distinct empty-county semantics.
        self.assertEqual(public["cities_covered"],1)
        self.assertEqual(public["breakdown"],{
            "state":[{"label":"IL","count":2}],
            "category":[{"label":"food","count":2},{"label":"jobs","count":1}],
            "source":[{"label":"Source A","count":2}],
        })
        self.assertEqual(public["mapped_breakdown"]["category"],[
            {"label":"food","count":1},{"label":"jobs","count":0}])
        stage=self.response("staging"); self.assertEqual(stage.status_code,200)
        v=stage.json(); self.assertEqual(v["total_resources"],5)
        self.assertEqual(v["mapped_resources"],3)
        self.assertEqual(v["published_resources"],3)
        self.assertEqual(v["pending_resources"],2)
        self.assertEqual(v["breakdown"]["category"],[
            {"label":"food","count":2},{"label":"education","count":1},
            {"label":"jobs","count":1},{"label":"legal","count":1}])
        for private in ("Synthetic location","Pending legal","Withdrawn source","Protected source","Hidden source"):
            self.assertNotIn(private,stage.text)
        review=self.response("review").json()
        self.assertEqual(review["total_resources"],8)
        self.assertEqual(review["records_requiring_review"],5)
        self.assertEqual(self.response("staging").content,stage.content)

    def test_fresh_import_withdrawal_and_approval_changes(self):
        self.seed_mixed()
        self.assertEqual(self.response("staging").json()["total_resources"],5)
        self.withdrawn.write_text(self.withdraw+"\n"+self.pending+"\n")
        self.assertEqual(self.response("staging").json()["total_resources"],4)
        self.approved.write_text("")
        self.assertEqual(self.response("staging").json()["total_resources"],3)
        # Exercise the existing real preview/apply functions against the
        # disposable fixture, including its backup and provenance transaction.
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=intake.FIELDS)
        writer.writeheader()
        writer.writerow(dict(source_record_id="d6", title="Fresh pending", category="jobs",
            state="IL", city="Fixture City", zip="60000", address="999 Synthetic Street",
            lat=42, lng=-88, source_name="Synthetic new registry",
            source_url="https://example.invalid/fixture", location_kind="public_intake_office",
            preview_review=intake.PENDING))
        payload=buf.getvalue()
        planned=intake.preview(intake.Intake(csv_text=payload))
        result=intake.apply(intake.Intake(csv_text=payload,preview_digest=planned["preview_digest"]))
        self.assertEqual(result["inserted"],1)
        self.assertEqual(self.response("staging").json()["total_resources"],4)
        self.assertEqual(self.response("public").json()["total_resources"],3)

    def test_older_sqlite_hint_fallback_preserves_response(self):
        self.seed_mixed()
        expected = self.response("staging").content
        # Same SQL syntax fallback on engines without the 3.35 materialization hint.
        # This verifies the fallback path against the current engine, not an old binary.
        with patch.object(statistics.sqlite3, "sqlite_version_info", (3, 34, 0)):
            self.assertEqual(self.response("staging").content, expected)

    def test_concurrent_import_consistent_read_snapshot_then_fresh(self):
        self.seed_mixed()
        with db.get_conn() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
        original=statistics.staging_scope
        def scope_then_import(conn):
            clause=original(conn)  # Establish the request's read snapshot.
            self.add("later","Later pending","jobs","draft",source="Synthetic later",
                     ledger=json.dumps({"preview_review":"REVIEW_ONLY_RELEASE_PENDING"}))
            return clause
        with patch.object(statistics,"staging_scope",scope_then_import):
            first=self.response("staging")
        self.assertEqual(first.status_code,200)
        self.assertEqual(first.json()["total_resources"],5)
        self.assertEqual(sum(x["count"] for x in first.json()["breakdown"]["category"]),5)
        second=self.response("staging").json()
        self.assertEqual(second["total_resources"],6)
        self.assertEqual(sum(x["count"] for x in second["breakdown"]["category"]),6)


if __name__ == "__main__":
    unittest.main()
