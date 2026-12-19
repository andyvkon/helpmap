import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db, staging_preview as preview, staging_relocation as relocation, staging_review_import as intake


class StagingRelocationTest(unittest.TestCase):
    def test_updates_only_existing_draft_and_replays_zero(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "data.db"
            with patch.object(db, "DB_PATH", path), patch.object(preview, "DATA", root):
                db.init_db()
                with db.get_conn() as conn:
                    conn.execute("INSERT INTO grants(title,category,state,city,zip,address,lat,lng,status) "
                                 "VALUES('Office','jobs','CA','Culver City','90230','1 Old St',34,-118,'draft')")
                    old = conn.execute("SELECT * FROM grants").fetchone()
                    before = preview.identity(old)
                self.assertEqual(relocation.apply_west_la_relocation(), 0)
                target = dict(address="2 New St, Suite 1",lat=33.99,lng=-118.3,source_url="https://example.org")
                after = preview.identity(dict(old, **target))
                (root / "west_la_relocation.json").write_text(json.dumps(
                    dict(old_identity=before,new_identity=after,**target)))
                (root / "withdrawn_draft_fingerprints.txt").write_text(before+"\n")
                (root / "approved_draft_fingerprints.txt").write_text(after+"\n")
                with patch.object(intake, "STAGING_DB", path):
                    self.assertEqual(relocation.apply_west_la_relocation(), 1)
                    self.assertEqual(relocation.apply_west_la_relocation(), 0)
                    with db.get_conn() as conn:
                        r = conn.execute("SELECT * FROM grants").fetchone()
                        self.assertEqual(r["id"],old["id"])
                        self.assertEqual(r["status"],"draft")
                        self.assertEqual(preview.identity(r),after)
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants WHERE " + preview.scope(conn)).fetchone()[0],1)
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants").fetchone()[0],1)
                    self.assertEqual(len(list((root/"review-backups").glob("*.sqlite"))),1)
