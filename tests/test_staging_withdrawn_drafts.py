import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db, staging_preview, staging_review_import as intake


class WithdrawnDraftTest(unittest.TestCase):
    def test_withdrawal_excludes_review_ledger_but_preserves_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "data.db"
            with patch.object(db, "DB_PATH", path), patch.object(intake, "STAGING_DB", path):
                db.init_db()
                text = ("source_record_id,category,title,state,city,address,zip,lat,lng,source_name,source_url,location_kind,preview_review\n"
                        "t1,jobs,Old office,CA,Culver City,1 Old Street,90230,34,-118,Test,https://example.org,public_intake_office,REVIEW_ONLY_RELEASE_PENDING\n"
                        "t2,jobs,Other office,CA,Culver City,2 Other Street,90230,34,-118,Test,https://example.org,public_intake_office,REVIEW_ONLY_RELEASE_PENDING\n")
                preview = intake.preview(intake.Intake(csv_text=text))
                result = intake.apply(intake.Intake(csv_text=text, preview_digest=preview["preview_digest"]))
                self.assertEqual(result["inserted"], 2)
                with db.get_conn() as conn:
                    c = conn.execute("SELECT * FROM grants WHERE source_record_id='t1'").fetchone()
                    fp = staging_preview.identity(c)
                    (root / "approved_draft_fingerprints.txt").write_text(fp + "\n")
                    (root / "withdrawn_draft_fingerprints.txt").write_text(fp + "\n")
                    with patch.object(staging_preview, "DATA", root):
                        selection = staging_preview.scope(conn)
                        self.assertEqual([r[0] for r in conn.execute("SELECT title FROM grants WHERE " + selection)], ["Other office"])
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants").fetchone()[0], 2)
