"""Idempotent additive expression index for normalized state queries."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import db

class StateIndexTest(unittest.TestCase):
    def test_legacy_db_rows_preserved_and_normalized_index_equivalent(self):
        with tempfile.TemporaryDirectory() as t, patch.object(db,"DB_PATH",Path(t)/"synthetic.sqlite"):
            db.init_db()
            with db.get_conn() as c:
                c.execute("DROP INDEX IF EXISTS idx_grants_status_state_lat")
                c.executemany("INSERT INTO grants(title,category,status,lat,lng,state) VALUES(?,?,?,?,?,?)",[
                    ("Fixture one","food","published",42,-88," il "),
                    ("Fixture two","jobs","published",42,-88,"IL"),
                    ("Fixture three","jobs","draft",42,-88,"iL"),
                    ("Fixture four","food","published",39,-88,"TX"),
                    ("Fixture five","food","published",None,-88,None)])
                before=[tuple(r) for r in c.execute("SELECT * FROM grants ORDER BY id")]
            db.init_db()
            # The separate migration review gate prevents automatic DDL.
            # Test the proposal only against this synthetic disposable DB.
            migration=Path(__file__).resolve().parents[1]/"docs"/"state-query-index-review.sql"
            with db.get_conn() as c:
                self.assertNotIn("idx_grants_status_state_lat",{r["name"] for r in c.execute("PRAGMA index_list(grants)")})
                c.executescript(migration.read_text())
                c.executescript(migration.read_text())
            db.init_db()
            with db.get_conn() as c:
                self.assertIn("idx_grants_status_state_lat",{r["name"] for r in c.execute("PRAGMA index_list(grants)")})
                after=[tuple(r) for r in c.execute("SELECT * FROM grants ORDER BY id")]
                self.assertEqual(before,after)
                for status,state in [("published","IL"),("draft","IL"),("published","TX"),("published","NV")]:
                    q="SELECT id FROM grants INDEXED BY {} WHERE status=? AND upper(trim(state))=? AND lat BETWEEN -90 AND 90 ORDER BY id"
                    a=c.execute(q.format("idx_grants_status_lat"),(status,state)).fetchall()
                    b=c.execute(q.format("idx_grants_status_state_lat"),(status,state)).fetchall()
                    self.assertEqual(a,b)
                self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0],"ok")
