"""Exhaustive synthetic public API contract by canonical category and state.

No real resources, live API, production paths, collection or status promotion.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
os.environ.setdefault("ADMIN_TOKEN","synthetic-category-matrix-only")
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db
from app.nearby_resources import router as map_router
from app.statistics import router as statistics_router, STATES_DC
from app.resource_categories import LABELS, HOUSING_CATEGORIES

CATEGORIES=tuple(LABELS)
VISIBLE=tuple(c for c in CATEGORIES if c!="shelter")
def expected(category):return set(HOUSING_CATEGORIES) if category=="shelter" else {category}

class PublicGeographicCategoryMatrix(unittest.TestCase):
    def setUp(self):
        self.folder=self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(db,"DB_PATH",Path(self.folder)/"synthetic.sqlite"))
        db.init_db()
        with db.get_conn() as c:
            for idx,state in enumerate(sorted(STATES_DC)):
                # Deliberately synthetic geography with IL/CA far apart; the
                # rest are deterministic test coordinates and NOT real addresses.
                lat,lng=(42,-88) if state=="IL" else (34,-118) if state=="CA" else (20+idx*.5,-103+idx*.03)
                for category in CATEGORIES:
                    c.execute("INSERT INTO grants(title,address,category,status,lat,lng,state,city,zip) VALUES(?,?,?,?,?,?,?,?,?)",
                        (f"synthetic:{state}:{category}:published","Synthetic location only",category,"published",lat,lng,state,"Synthetic","00000"))
            for category in CATEGORIES:
                c.execute("INSERT INTO grants(title,category,status,lat,lng,state) VALUES(?,?,?,?,?,?)",(f"synthetic:IL:{category}:draft",category,"draft",42,-88,"IL"))
                c.execute("INSERT INTO grants(title,category,status,lat,lng,state) VALUES(?,?,?,?,?,?)",(f"synthetic:IL:{category}:unmapped",category,"published",0,0,"IL"))
        app=FastAPI();app.include_router(map_router,prefix="/api");app.include_router(statistics_router,prefix="/api")
        self.client=self.enterContext(TestClient(app))
    def get(self,path,params=None):
        r=self.client.get("/api/v2/"+path,params=params or {})
        self.assertEqual(r.status_code,200,r.text[:240])
        return r.json()
    def test_national_statistics_and_every_category_in_51_states(self):
        s=self.get("statistics")
        self.assertEqual(s["mapped_resources"],len(STATES_DC)*len(CATEGORIES))
        self.assertEqual(s["total_resources"],(len(STATES_DC)+1)*len(CATEGORIES))
        self.assertEqual(s["states_and_dc_covered"],51)
        self.assertEqual({r["label"]:r["count"] for r in s["mapped_breakdown"]["category"]},{c:51 for c in CATEGORIES})
        for category in CATEGORIES:
            want=expected(category)
            summary=self.get("resources/state-coverage",{"categories":category})
            self.assertEqual({r["state"]:r["count"] for r in summary["states"]},{code:len(want) for code in STATES_DC},category)
            for state in sorted(STATES_DC):
                result=self.get("resources/state-coverage",{"state":state,"categories":category,"limit":1})
                self.assertEqual(result["total"],len(want),(state,category))
                self.assertEqual(result["area_counts"]["total"],len(CATEGORIES))
                self.assertEqual(result["area_counts"]["matched"],len(want))
                self.assertEqual(len(result["resources"]),1)
                row=result["resources"][0]
                self.assertEqual(row["state"],state)
                self.assertIn(row["category"],want)
                self.assertEqual(row["status"],"published")
                self.assertNotIn(":draft",row["title"]);self.assertNotIn(":unmapped",row["title"])
        print(f"PASS {len(CATEGORIES)} canonical category summaries × {len(STATES_DC)} state result pages, raw mapped statistics, status/row-limit invariants.")
    def test_every_category_nearby_viewport_and_counts_in_two_far_areas(self):
        for state,lat,lng in (("IL",42,-88),("CA",34,-118)):
            for category in CATEGORIES:
                want=expected(category)
                nearby=self.get("resources/nearby",{"lat":lat,"lng":lng,"radius":25,"category":category,"limit":10})
                coords={"south":lat-.5,"north":lat+.5,"west":lng-.5,"east":lng+.5,"categories":category}
                viewport=self.get("resources/viewport",{**coords,"limit":10})
                exact=self.get("resources/viewport-counts",coords)
                for payload in (nearby,viewport):
                    self.assertEqual(payload["total"],len(want),(state,category))
                    self.assertEqual({r["category"] for r in payload["resources"]},want)
                    self.assertTrue(all(r["status"]=="published" and r["state"]==state for r in payload["resources"]))
                self.assertEqual(exact["matched"],len(want))
                self.assertEqual(exact["total"],len(CATEGORIES))
                self.assertEqual(nearby["area_counts"],exact)
        print(f"PASS {len(CATEGORIES)*2} nearby/viewport/count category-geography comparisons; CA and IL remain separate.")
    def test_independent_housing_and_multiselect_union(self):
        r=self.get("resources/state-coverage",[("state","IL"),("categories","emergency-shelter"),("categories","rental-assistance"),("categories","emergency-shelter")])
        self.assertEqual(r["total"],2)
        self.assertEqual({x["category"] for x in r["resources"]},{"emergency-shelter","rental-assistance"})
        self.assertNotIn("affordable-housing",{x["category"] for x in r["resources"]})
        self.assertEqual(r["area_counts"]["categories"]["affordable-housing"],1)

if __name__=="__main__":unittest.main()
