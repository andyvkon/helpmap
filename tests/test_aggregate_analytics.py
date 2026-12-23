"""Anonymous aggregate analytics tests on private temporary SQLite files only."""
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import db

with TemporaryDirectory() as boot, patch.object(db,"DB_PATH",Path(boot)/"boot.db"), patch.dict(os.environ,{"ADMIN_TOKEN": os.environ.get("ADMIN_TOKEN", "anonymous-fixture"),"HELPMAP_ANALYTICS_DB":""}):
    from main import create_app
from app import aggregate_analytics as analytics

ADMIN={"X-Admin-Token":"anonymous-fixture"}
ORIGIN={"Origin":"https://staging.myhelpmap.com","Sec-Fetch-Site":"same-origin"}
BATCH="/api/v2/analytics/batch"
CONFIG="/api/v2/analytics/config"
SUMMARY="/api/v2/control-center/summary"


class AnonymousAnalyticsTests(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(TemporaryDirectory())
        self.dir=Path(tmp)/"private"
        self.dir.mkdir(mode=0o700)
        self.path=self.dir/"aggregate-events.sqlite3"
        self.enterContext(patch.object(db,"DB_PATH",Path(tmp)/"resources.db"))
        self.enterContext(patch("app.security.ADMIN_TOKEN","anonymous-fixture"))
        self.enterContext(patch.dict(os.environ,{"HELPMAP_ANALYTICS_DB":str(self.path)}))
        self.client=self.enterContext(TestClient(create_app()))

    def accept(self, counts, headers=ORIGIN):
        return self.client.post(BATCH,headers=headers,json={"counts":counts})

    def metrics(self,hours=analytics.DEFAULT_WINDOW_HOURS):
        return self.client.get(SUMMARY,headers=ADMIN,params={"window_hours":hours}).json()["anonymous_event_analytics"]

    def event(self,event="search_click",category="all",count=1):
        return {"event":event,"category":category,"count":count}

    def test_disabled_by_default_and_private_database(self):
        self.assertEqual(self.client.get(CONFIG).json(),{"enabled":True})
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.client.get(SUMMARY).status_code,401)
        with patch.dict(os.environ,{"HELPMAP_ANALYTICS_DB":""}):
            self.assertEqual(self.client.get(CONFIG).json(),{"enabled":False})
            self.assertEqual(self.accept([self.event()]).status_code,503)
            self.assertEqual(self.metrics()["status"],"disabled")
        with sqlite3.connect(db.DB_PATH) as conn:
            self.assertIsNone(conn.execute("SELECT name FROM sqlite_master WHERE name='aggregate_events_v2'").fetchone())

    def test_coarse_counts_persist_through_new_worker(self):
        r=self.accept([self.event(count=4),self.event("category_select","education",5),self.event("category_select","food",1)])
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.accept([self.event(count=3)]).status_code,200)
        m=self.metrics()
        self.assertEqual(m["event_counts"]["search_click"],7)
        self.assertEqual(m["event_counts"]["category_select"],6)
        self.assertEqual(m["category_counts"],{"education":5})
        self.assertEqual(m["small_category_buckets_suppressed"],1)
        with sqlite3.connect(self.path) as conn:
            cols=[r[1] for r in conn.execute("PRAGMA table_info(aggregate_events_v2)")]
            self.assertEqual(cols,["utc_hour","event","category","count"])
            rows=conn.execute("SELECT utc_hour,event,category,count FROM aggregate_events_v2").fetchall()
            self.assertEqual(len(rows),3)
            self.assertTrue(all(abs(r[0]-analytics.hour())<=1 for r in rows))
        second=self.enterContext(TestClient(create_app()))
        m2=second.get(SUMMARY,headers=ADMIN).json()["anonymous_event_analytics"]
        self.assertEqual(m2["event_counts"],m["event_counts"])

    def test_allowlist_rejects_extra_fields_and_sensitive_dimensions_without_echo(self):
        bad=[
            {"event":"search_click","category":"60601","count":1},
            {"event":"category_select","category":"domestic-violence","count":1},
            {"event":"search_click","category":"all","count":1,"query":"never-echo-sensitive"},
            {"event":"search_click","category":"all","count":True},
            {"event":"search_click","category":"all","count":51},
            {"event":"https://secret.invalid","category":"all","count":1},
        ]
        for row in bad:
            with self.subTest(row=row):
                r=self.accept([row])
                self.assertEqual(r.status_code,422,r.text)
                self.assertNotIn("never-echo-sensitive",r.text)
        self.assertEqual(self.accept([self.event(count=30),self.event("map_view",count=30)]).status_code,422)
        self.assertEqual(self.accept([self.event(),self.event()]).status_code,422)
        self.assertEqual(self.client.post(BATCH,headers={**ORIGIN,"Content-Type":"application/json"},content="x"*2049).status_code,413)
        self.assertEqual(sum(self.metrics()["event_counts"].values()),0)

    def test_same_origin_json_only_and_hourly_cap(self):
        self.assertEqual(self.accept([self.event()],headers={"Origin":"https://malicious.invalid"}).status_code,403)
        self.assertEqual(self.accept([self.event()],headers={**ORIGIN,"Sec-Fetch-Site":"cross-site"}).status_code,403)
        self.assertEqual(self.client.post(BATCH,headers={**ORIGIN,"Content-Type":"text/plain"},content="{}").status_code,415)
        with patch.object(analytics,"MAX_HOURLY_EVENTS",5):
            self.assertEqual(self.accept([self.event(count=4)]).status_code,200)
            self.assertEqual(self.accept([self.event(count=2)]).status_code,429)
        self.assertEqual(self.metrics()["event_counts"]["search_click"],4)

    def test_retention_excludes_and_purges_old_clock_hours(self):
        current=analytics.hour()
        with sqlite3.connect(self.path) as conn:
            conn.execute("INSERT INTO aggregate_events_v2 VALUES(?,?,?,?)",(current-analytics.RETENTION_HOURS,"map_view","all",100))
            conn.execute("INSERT INTO aggregate_events_v2 VALUES(?,?,?,?)",(analytics.cutoff(current),"map_view","all",2))
        self.assertEqual(self.metrics(analytics.RETENTION_HOURS)["event_counts"]["map_view"],2)
        with sqlite3.connect(self.path) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM aggregate_events_v2").fetchone()[0],2)
        # New worker startup maintenance purges old buckets; same routine repeats hourly.
        self.enterContext(TestClient(create_app()))
        with sqlite3.connect(self.path) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM aggregate_events_v2").fetchone()[0],1)
        self.assertEqual(self.metrics(analytics.RETENTION_HOURS)["event_counts"]["map_view"],2)

    def test_period_comparison_and_v2_legacy_consent_separation(self):
        now=analytics.hour()
        with sqlite3.connect(self.path) as conn:
            conn.executemany("INSERT INTO aggregate_events_v2 VALUES(?,?,?,?)",[
                (now,"map_view","all",8),(now-25,"map_view","all",5),
                (now,"language_select","es",5),(now,"category_select","food",2)])
            conn.execute("CREATE TABLE aggregate_events(utc_hour INTEGER,event TEXT,category TEXT,count INTEGER)")
            conn.execute("INSERT INTO aggregate_events VALUES(?,?,?,?)",(now,"map_view","all",900))
        m=self.metrics(24)
        self.assertEqual(m["event_counts"]["map_view"],8)
        self.assertEqual(m["previous_event_counts"]["map_view"],5)
        self.assertEqual(m["language_counts"],{"es":5})
        self.assertEqual(m["category_counts"],{})
        self.assertEqual(self.metrics(analytics.RETENTION_HOURS)["event_counts"]["map_view"],13)
        self.assertFalse(self.metrics(analytics.RETENTION_HOURS)["comparison_available"])
        self.assertEqual(self.client.get(SUMMARY,headers=ADMIN,params={"window_hours":0}).status_code,422)

    def test_coarse_context_allowlists_suppression_and_core_daily_comparability(self):
        rows=[self.event("viewport_view","compact",5),self.event("arrival_view","search",5),
              self.event("state_select","IL",5),self.event("state_select","TX",2),self.event("map_view","all",7)]
        self.assertEqual(self.accept(rows).status_code,200)
        m=self.metrics(24)
        self.assertEqual(m["viewport_counts"],{"compact":5})
        self.assertEqual(m["arrival_counts"],{"search":5})
        self.assertEqual(m["selected_state_counts"],{"IL":5})
        self.assertEqual(m["small_context_buckets_suppressed"],1)
        self.assertEqual(m["daily_activity_counts"][0]["events"],7)
        self.assertEqual(m["event_counts"]["state_select"],7)
        for event,bucket in (("viewport_view","390x844"),("arrival_view","example.invalid"),("state_select","60601"),("state_select","XX"),("arrival_view","https://x.test"),("viewport_view","iPhone14")):
            r=self.accept([self.event(event,bucket)])
            self.assertEqual(r.status_code,422)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM aggregate_events_v2 WHERE event='state_select'").fetchone()[0],2)

    def test_invalid_private_path_or_unrelated_database_fails_closed(self):
        self.dir.chmod(0o755)
        self.assertEqual(self.client.get(CONFIG).json(),{"enabled":False})
        self.dir.chmod(0o700)
        self.path.chmod(0o644)
        self.assertFalse(analytics.initialize_and_purge())
        self.path.chmod(0o600)
        # A symlink and a different database are not adopted or modified.
        other=self.dir/"unrelated.sqlite3"
        with sqlite3.connect(other) as conn:
            conn.execute("CREATE TABLE private_test(x)")
        other.chmod(0o600)
        linked=self.dir/"linked"
        linked.mkdir(mode=0o700)
        bad=linked/"aggregate-events.sqlite3"
        bad.symlink_to(other)
        with patch.dict(os.environ,{"HELPMAP_ANALYTICS_DB":str(bad)}):
            self.assertFalse(analytics.initialize_and_purge())
            self.assertEqual(self.client.get(CONFIG).json(),{"enabled":False})
        alternate=self.dir/"other"
        alternate.mkdir(mode=0o700)
        wrong=alternate/"aggregate-events.sqlite3"
        with sqlite3.connect(wrong) as conn:
            conn.execute("CREATE TABLE unrelated(x)")
        wrong.chmod(0o600)
        with patch.dict(os.environ,{"HELPMAP_ANALYTICS_DB":str(wrong)}):
            self.assertFalse(analytics.initialize_and_purge())
            self.assertEqual(self.client.get(CONFIG).json(),{"enabled":False})
        with sqlite3.connect(wrong) as conn:
            self.assertEqual(conn.execute("SELECT name FROM sqlite_master").fetchall(),[("unrelated",)])


if __name__=="__main__":
    unittest.main()
