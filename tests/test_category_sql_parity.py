"""Synthetic legacy text parity; no production data or new resources."""
import os
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("ADMIN_TOKEN", "synthetic-test-only")
from app import db
from app.nearby_resources import router, category_matches, filter_categories, LABELS, LEGACY_ALIASES


def cases():
    slugs = tuple(LABELS)
    return list(dict.fromkeys([
        *slugs, *(x.upper() for x in slugs), *(" "+x+" " for x in slugs),
        *("\t"+x+"\t" for x in slugs), *("\n"+x for x in slugs),
        *("\u00a0"+x for x in slugs), *("\0"+x for x in slugs),
        *("legacy "+a.upper() for a in sum(LEGACY_ALIASES.values(), ())),
        "K", "İ", "legacy\0FOOD", "\tfree-clinics", "legacy employment\0foo", "other", "",
    ]))


def selections():
    return [(), *((x,) for x in LABELS), ("shelter","jobs"),
            ("education","financial","tax-preparation"), ("food","medical","free-clinics")]


class CategorySqlParity(TestCase):
    def test_text_predicate_matches_sqlite(self):
        with sqlite3.connect(":memory:") as conn:
            conn.execute("CREATE TABLE resources(category TEXT)")
            values=cases()+[None]
            conn.executemany("INSERT INTO resources VALUES(?)", ((v,) for v in values))
            for selected in selections():
                where, args = filter_categories("WHERE 1=1", [], selected)
                actual={r[0] for r in conn.execute("SELECT rowid FROM resources "+where,args)}
                expected={i+1 for i,v in enumerate(values) if category_matches(v,selected)}
                self.assertEqual(actual, expected, selected)

    def test_radius_state_and_viewport_counts_and_rows_agree(self):
        original=db.DB_PATH
        self.addCleanup(setattr,db,"DB_PATH",original)
        with TemporaryDirectory() as temp:
            db.DB_PATH=Path(temp)/"data.db"
            db.init_db()
            conn=db.get_conn()
            try:
                conn.executemany("""INSERT INTO grants(title,summary,status,lat,lng,category,address,city,state,zip)
                    VALUES(?,?,'published',41.8,-87.6,?,'123 Synthetic Rd','Chicago','IL','60601')""",
                    ((str(i),"synthetic",v) for i,v in enumerate(cases())))
                conn.commit()
            finally:
                conn.close()
            app=FastAPI(); app.include_router(router)
            with TestClient(app) as c:
                geo=[("south",41.7),("north",41.9),("west",-87.7),("east",-87.5)]
                for sel in selections():
                    for cost_opt in (False,True):
                        args=[("categories",v) for v in sel]+[("include_cost_counts",str(cost_opt).lower()),("limit",500)]
                        result=[]
                        for route,query in [
                            ("nearby",[("lat",41.8),("lng",-87.6),("radius",10)]),
                            ("state-coverage",[("state","IL")]),
                            ("viewport",geo),
                        ]:
                            r=c.get("/v2/resources/"+route,params=args+query)
                            self.assertEqual(r.status_code,200,(route,sel))
                            j=r.json(); area=j.get("area_counts")
                            if route=="viewport":
                                count=c.get("/v2/resources/viewport-counts",params=args+geo)
                                self.assertEqual(count.status_code,200)
                                area=count.json()
                                self.assertEqual(area.pop("cost_counts",None),j.get("cost_counts"))
                            result.append((j["total"],sorted(x["id"] for x in j["resources"]),j.get("cost_counts"),area))
                        self.assertEqual(result[0],result[1],(sel,cost_opt))
                        self.assertEqual(result[2],result[1],(sel,cost_opt))
