"""Staging intake hours contract: isolated synthetic DB, no live requests."""
import csv
import io
import json
import os
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("ADMIN_TOKEN", "synthetic-hours-test")
from app import db, security
from app import staging_review_import as importer


def csv_text(*rows, fields=None):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields or (*importer.FIELDS, *importer.HOURS_FIELDS))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def row(i=1, **overrides):
    data = {f: "" for f in importer.FIELDS}
    data.update(source_record_id=f"fixture-{i}", category="food",
                title=f"Synthetic intake {i}", state="IL", city="Fixtureville",
                address=f"{i} Fixture Road", zip="60000", lat="42", lng="-88",
                source_name="Public fixture", source_url="https://example.invalid/hours",
                location_kind="public_office", preview_review=importer.PENDING,
                last_checked="2026-01-01")
    return dict(data, **overrides)


def with_hours(i=1, **overrides):
    return row(i, **dict(dict(working_hours="First Monday, 9–11 AM; call ahead",
                              working_hours_review=importer.PUBLIC_HOURS,
                              working_hours_source_url="https://example.invalid/hours"), **overrides))


class ReviewImportHoursTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "fixture.db"
        for target in ("app.db.DB_PATH", "app.staging_review_import.STAGING_DB"):
            p = patch(target, self.path)
            p.start()
            self.addCleanup(p.stop)
        db.init_db()
        self.app = FastAPI()
        self.app.include_router(importer.router)
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        self.headers = {"x-admin-token": security.ADMIN_TOKEN}

    def post(self, action, text, digest="", headers=None):
        return self.client.post("/v2/staging/review-import/"+action,
                                json={"csv_text":text, "preview_digest":digest},
                                headers=self.headers if headers is None else headers)

    def preview(self, text):
        r = self.post("preview", text)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def apply(self, text, digest):
        r = self.post("apply", text, digest)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_preview_apply_provenance_and_backup_replay(self):
        text = csv_text(with_hours(), row(2))
        with sqlite3.connect(self.path) as c:
            c.execute("INSERT INTO grants(title,category,status,working_hours) VALUES('Existing','food','published','old confirmed hours')")
        stats = self.preview(text)
        self.assertEqual(stats["new_draft"],2)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM grants").fetchone()[0],1)
        result = self.apply(text,stats["preview_digest"])
        self.assertEqual(result["inserted"],2)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute("SELECT status,working_hours,weekly_service_hours,verification_date FROM grants ORDER BY id").fetchall(),
                             [("published","old confirmed hours",None,None),("draft","First Monday, 9–11 AM; call ahead",None,None),("draft",None,None,None)])
            raw=json.loads(c.execute("SELECT raw_data FROM resource_source_records WHERE source_record_id='fixture-1'").fetchone()[0])
            self.assertEqual(raw["working_hours_source_url"],raw["source_url"])
            self.assertEqual(raw["working_hours_review"],importer.PUBLIC_HOURS)
            self.assertEqual(raw["last_checked"],"2026-01-01")
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone(),("ok",))
        with sqlite3.connect(self.path.parent/"review-backups"/result["backup"]) as backup:
            self.assertEqual(backup.execute("SELECT count(*) FROM grants").fetchone()[0],1)
            self.assertEqual(backup.execute("PRAGMA integrity_check").fetchone(),("ok",))
        replay=self.preview(text)
        self.assertEqual(replay["duplicate"],2)
        self.assertEqual(self.apply(text,replay["preview_digest"])["inserted"],0)
        altered=csv_text(with_hours(working_hours="Different hours"))
        replay=self.preview(altered)
        self.assertEqual(replay["duplicate"],1)
        self.assertEqual(self.apply(altered,replay["preview_digest"])["inserted"],0)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute("SELECT working_hours FROM grants WHERE source_record_id='fixture-1'").fetchone()[0],"First Monday, 9–11 AM; call ahead")

    def test_legacy_and_unapproved_extra_fields(self):
        legacy=csv_text(row(),fields=importer.FIELDS)
        legacy_parsed=importer.parse_csv(legacy)[0][1]
        self.assertEqual(set(legacy_parsed),set(importer.FIELDS))
        raw=csv_text(row(working_hours="Not independently reviewed"))
        self.assertEqual(importer.parse_csv(raw)[0][1],legacy_parsed)
        result=self.preview(raw)
        self.assertEqual(result["new_draft"],1)
        self.apply(raw,result["preview_digest"])
        with sqlite3.connect(self.path) as c:
            self.assertIsNone(c.execute("SELECT working_hours FROM grants").fetchone()[0])
            self.assertNotIn("working_hours",json.loads(c.execute("SELECT raw_data FROM resource_source_records").fetchone()[0]))

    def test_review_and_protected_gates(self):
        cases=[
          (dict(working_hours_review="UNREVIEWED"),"hours review not approved"),
          (dict(working_hours=""),"invalid source-reported hours"),
          (dict(working_hours="x"*1001),"invalid source-reported hours"),
          (dict(working_hours="9 AM\x00"),"invalid source-reported hours"),
          (dict(working_hours_source_url="https://example.invalid/other"),"hours source does not match row source"),
          (dict(last_checked="not-a-date"),"hours source check date invalid"),
          (dict(last_checked="2999-01-01"),"hours source check date invalid"),
          (dict(location_kind="private_address"),"hours not allowed for protected or nonpublic location"),
          (dict(location_kind="public_confidential_office"),"hours not allowed for protected or nonpublic location"),
          (dict(category="emergency-shelter",location_kind="public_shelter_intake"),"hours not allowed for protected or nonpublic location"),
          (dict(category="domestic-violence"),"unsupported or protected category"),
          (dict(preview_review="HOLD"),"hold or unapproved review status"),
        ]
        text=csv_text(*(with_hours(i+1,**kw) for i,(kw,_) in enumerate(cases)))
        stats=self.preview(text)
        self.assertEqual(stats["held"],len(cases))
        self.assertEqual([out[2] for out in stats["outcomes"]],[reason for _,reason in cases])
        self.assertEqual(self.apply(text,stats["preview_digest"])["inserted"],0)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM grants").fetchone()[0],0)
            self.assertEqual(c.execute("SELECT count(*) FROM resource_source_records").fetchone()[0],0)

    def test_exact_preview_digest_and_authorization(self):
        text=csv_text(with_hours())
        self.assertEqual(self.post("preview",text,headers={}).status_code,401)
        stats=self.preview(text)
        self.assertEqual(self.post("apply",csv_text(with_hours(working_hours="Other")),stats["preview_digest"]).status_code,409)
        self.assertEqual(self.post("apply",text,"").status_code,422)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM grants").fetchone()[0],0)
        with patch("app.staging_review_import.STAGING_DB",self.path.parent/"other.db"):
            self.assertEqual(self.post("preview",text).status_code,404)

    def test_seattle_legacy_exact_replay(self):
        data=row(city="Seattle",state="WA",zip="98101",source_name=importer.SEATTLE_SOURCE,source_url=importer.SEATTLE_URL)
        original=csv_text(data,fields=importer.FIELDS)
        preview=self.preview(original)
        self.assertEqual(preview["new_draft"],1)
        self.apply(original,preview["preview_digest"])
        again=self.preview(original)
        self.assertEqual(again["outcomes"],[[2,"duplicate","exact Seattle source replay"]])
        new=csv_text(dict(data,working_hours="9–10",working_hours_review=importer.PUBLIC_HOURS,
                          working_hours_source_url=importer.SEATTLE_URL))
        self.assertEqual(self.preview(new)["outcomes"],[[2,"held","Seattle source payload changed or provenance missing"]])

if __name__ == "__main__":
    unittest.main()
