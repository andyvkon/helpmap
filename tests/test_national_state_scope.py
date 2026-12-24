"""National state counts, filtered badges and price partitions share 50+DC scope."""
import sqlite3
import os
os.environ.setdefault("ADMIN_TOKEN", "synthetic-test-only")
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db
from app.nearby_resources import router
from app.service_cost import JOBCORPS_URL, HEADSTART_URL

class NationalStateScope(TestCase):
    def test_national_cost_badges_exclude_nonstate_rows(self):
        original=db.DB_PATH
        self.addCleanup(setattr,db,"DB_PATH",original)
        with TemporaryDirectory() as temp:
            db.DB_PATH=Path(temp)/"data.db"
            db.init_db()
            conn=db.get_conn()
            try:
                rows=[
                    ("Synthetic Job Corps","IL","jobs",JOBCORPS_URL,"U.S. Department of Labor / Job Corps","1"),
                    ("Synthetic Job Corps","DC","jobs",JOBCORPS_URL,"U.S. Department of Labor / Job Corps","2"),
                    ("Synthetic Job Corps","PR","jobs",JOBCORPS_URL,"U.S. Department of Labor / Job Corps","3"),
                    ("Synthetic Job Corps","GU","jobs",JOBCORPS_URL,"U.S. Department of Labor / Job Corps","4"),
                    ("Synthetic Job Corps","","jobs",JOBCORPS_URL,"U.S. Department of Labor / Job Corps","5"),
                    ("Synthetic Job Corps",None,"jobs",JOBCORPS_URL,"U.S. Department of Labor / Job Corps","6"),
                    ("Synthetic Job Corps"," il ","jobs",JOBCORPS_URL,"U.S. Department of Labor / Job Corps","7"),
                    ("Synthetic Food","IL","food","","","8"),
                    ("Synthetic Head Start","PR","childcare",HEADSTART_URL,"HHS Administration for Children and Families / Office of Head Start","9"),
                    ("Synthetic Head Start","DC","childcare",HEADSTART_URL,"HHS Administration for Children and Families / Office of Head Start","10"),
                ]
                conn.executemany("""INSERT INTO grants(title,state,category,source_url,source_name,source_record_id,lat,lng,status)
                      VALUES(?,?,?,?,?,?,41.8,-87.6,'published')""",rows)
                conn.commit()
            finally:
                conn.close()
            app=FastAPI(); app.include_router(router)
            with TestClient(app) as c:
                for selected in [[],["jobs"],["childcare"],["jobs","childcare"],["food"]]:
                    for price in ["free","copay","paid"]:
                        args=[("categories",s) for s in selected]+[("service_cost",price)]
                        responses=[]
                        for opt in (False,True):
                            res=c.get("/v2/resources/state-coverage",params=args+[("include_cost_counts",str(opt).lower())])
                            self.assertEqual(res.status_code,200)
                            j=res.json()
                            self.assertEqual(sum(s["count"] for s in j["states"]),j["area_counts"]["matched"],(selected,price,opt,j))
                            responses.append((j["states"],j["area_counts"]))
                        self.assertEqual(*responses)
                # Existing unfiltered nationwide result remains a list of US states/DC only.
                self.assertEqual(c.get("/v2/resources/state-coverage").json(),{"states":[{"state":"DC","count":2},{"state":"IL","count":3}]})

    def test_guarded_staging_scope_does_not_expand_national_states(self):
        from app import staging_preview, staging_review_import
        from unittest.mock import patch
        original=db.DB_PATH
        self.addCleanup(setattr,db,"DB_PATH",original)
        with TemporaryDirectory() as temp:
            directory=Path(temp)
            db.DB_PATH=directory/"data.db"
            db.init_db()
            conn=db.get_conn()
            try:
                records=[("IL","published"),("IL","draft"),("PR","draft"),("IL","draft"),("IL","draft")]
                for i,(state,status) in enumerate(records,1):
                    conn.execute("""INSERT INTO grants(title,state,category,source_url,source_name,
                        source_record_id,lat,lng,status,address,city,zip)
                        VALUES(?,?,'jobs',?,?,?,41.8,-87.6,?,'123 Synthetic Road','Synthetic','60601')""",
                        ("Synthetic Job Corps "+str(i),state,JOBCORPS_URL,"U.S. Department of Labor / Job Corps",str(i),status))
                fingerprints={r["id"]:staging_preview.identity(r) for r in conn.execute("SELECT * FROM grants")}
                conn.commit()
            finally:
                conn.close()
            (directory/"approved_draft_fingerprints.txt").write_text("\n".join(fingerprints[i] for i in (2,3,4))+"\n")
            (directory/"withdrawn_draft_fingerprints.txt").write_text(fingerprints[4]+"\n")
            app=FastAPI();app.include_router(router)
            with TestClient(app) as c:
                args=[("categories","jobs"),("service_cost","free")]
                self.assertEqual(c.get("/v2/resources/state-coverage",params=args+[("include_pending","true")]).status_code,404)
                with patch.object(staging_review_import,"STAGING_DB",db.DB_PATH.resolve()),patch.object(staging_preview,"DATA",directory):
                    for include_pending,expected in [(False,1),(True,2)]:
                        for counts in (False,True):
                            query=args+[("include_pending",str(include_pending).lower()),("include_cost_counts",str(counts).lower())]
                            response=c.get("/v2/resources/state-coverage",params=query)
                            self.assertEqual(response.status_code,200)
                            j=response.json()
                            self.assertEqual(j["states"],[{"state":"IL","count":expected}])
                            self.assertEqual(j["area_counts"]["matched"],expected)
                            self.assertEqual(j["area_counts"]["categories"]["jobs"],expected)
                            self.assertEqual(j.get("cost_counts",{}).get("free",expected),expected)
