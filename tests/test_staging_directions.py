"""Staging-only directions proof: exact public location identity, no live data."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db, staging_preview as preview, staging_review_import as intake
from app.nearby_resources import router,DIRECTION_FIELDS

class StagingDirectionsTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        root=Path(temp.name);self.path=root/"fixture.sqlite"
        for obj,attr,value in ((db,"DB_PATH",self.path),(intake,"STAGING_DB",self.path),(preview,"DATA",root)):
            p=patch.object(obj,attr,value);p.start();self.addCleanup(p.stop)
        self.approved=root/"approved_draft_fingerprints.txt";self.approved.write_text("")
        self.withdrawn=root/"withdrawn_draft_fingerprints.txt";self.withdrawn.write_text("")
        db.init_db()
        self.base={"title":"Public fixture office","status":"draft","category":"legal",
                   "address":"10 Fixture Rd","city":"Elgin","state":"IL","zip":"60123",
                   "lat":42.0,"lng":-88.0,
                   "source_name":"U.S. DOJ EOIR Recognized Organizations Roster",
                   "source_url":"https://www.justice.gov/eoir/media/1398081/dl?inline="}
        self.seed(1)
        self.seed(2,category="jobs",kind="public_workforce_center")
        self.seed(3,category="legal",kind="private_unverified_office")
        self.seed(4,category="emergency-shelter",kind="public_intake_office")
        self.seed(5,title="Confidential legal office")
        self.seed(6,kind=None)
        self.seed(7,status="published")
        self.seed(8,kind=None,title="Legacy public office")
        self.seed(9,category="food",kind="public_food_distribution",private=True)
        self.seed(10,category="food",kind="public_food_distribution")
        self.seed(11,address="PO Box 5")
        self.seed(12,source_name="Different source",kind=None)
        self.seed(13,category="childcare",kind="public_intake_office")
        self.seed(14,category="jobs",kind="public_made_up_location")
        self.seed(15,category="legal",title="Call 312-555-0100")
        self.seed(16,kind="public_legal_office",source_name="U.S. DOJ Executive Office for Immigration Review",source_url="https://www.justice.gov/eoir/media/1398081/dl?inline#page=61")
        self.seed(17,kind="public_legal_office",source_url="https://evil.invalid/eoir")
        self.seed(18,kind="public_legal_office",source_name="Unrelated provider")
        jc=dict(category="jobs",kind="public_youth_workforce_training_campus",
                source_name="U.S. Department of Labor / Job Corps",source_url="https://www.jobcorps.gov/api/location-search?query_type=get_all",
                title="IndyPendence Job Corps Center",address="135 N Pennsylvania St, 20th floor",
                city="Indianapolis",state="IN",zip="46204",lat=39.769456,lng=-86.156118)
        self.seed(19,**jc)
        self.seed(20,**{**jc,"title":"Other residential campus"})
        hs=dict(category="childcare",kind="public_school_head_start_service_location",title="Head Start — Synthetic Elementary",source_name="HHS Office of Head Start — Service Location Dataset",source_url="https://headstart.gov/about-us/article/head-start-service-location-datasets")
        self.seed(21,**hs)
        self.seed(22,**{**hs,"title":"Home-based Head Start fixture"})
        self.seed(23,**{**hs,"source_name":"Unrelated provider"})
        self.seed(24,**{**hs,"kind":"public_directory_contact"})
        self.seed(25,**{**hs,"private":True})
        self.seed(26,category="education",kind="public_education_site")
        self.seed(27,category="dental",kind="public_dental_clinic")
        self.seed(28,category="transportation",kind="public_intake_office")
        self.seed(29,category="food",kind="public_intake_office")
        self.seed(30,category="benefits",kind="public_social_security_field_office")
        pads=dict(category="emergency-shelter",kind="public_shelter_intake",title="PADS of Elgin Overnight Shelter",
                  address="1730 Berkley St",city="Elgin",state="IL",zip="60123",lat=42.02270468458,lng=-88.319536028448,
                  source_name="PADS of Elgin",source_url="https://padsofelgin.org/pads-of-elgin-services/",source_record_id="s52-il-pads-elgin")
        self.seed(31,**pads)
        self.seed(32,**{**pads,"title":"Other shelter","source_record_id":"pads-spoof-title"})
        self.seed(33,**{**pads,"source_url":"https://example.invalid","source_record_id":"pads-spoof-url"})
        self.seed(34,**{**pads,"private":True,"source_record_id":"pads-spoof-private"})
        with db.get_conn() as c:
            r=dict(c.execute("SELECT * FROM grants WHERE id=19").fetchone())
            c.execute("UPDATE grants SET source_record_id='335' WHERE id=19")
            r["source_record_id"]="335"
            raw={**r,"location_kind":jc["kind"],"preview_review":intake.PENDING}
            c.execute("UPDATE resource_source_records SET source_record_id='335',raw_data=? WHERE resource_id=19",(json.dumps(raw),))
        with db.get_conn() as c:
            legacy=c.execute("SELECT * FROM grants WHERE id IN (8,12)").fetchall()
            self.approved.write_text("\n".join(preview.identity(r) for r in legacy)+"\n")
            held=c.execute("SELECT * FROM grants WHERE id=10").fetchone()
            self.withdrawn.write_text(preview.identity(held)+"\n")
        app=FastAPI();app.include_router(router,prefix="/api")
        self.client=TestClient(app)

    def seed(self,rid,kind="public_nonprofit_immigration_legal_office",private=False,**overrides):
        row={**self.base,"source_record_id":"eoir:"+format(rid,"024x"),**overrides,"id":rid}
        with db.get_conn() as c:
            fields=tuple(row)
            c.execute("INSERT INTO grants("+",".join(fields)+") VALUES("+",".join("?" for _ in fields)+")",tuple(row.values()))
            if kind is not None:
                raw={**row,"location_kind":kind,"preview_review":intake.PENDING,"private_note":"NOT_RETURNED"}
                if private:raw["protected_address"]=True
                c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",
                          (rid,row["source_name"],row["source_record_id"],json.dumps(raw)))

    def lookup(self,rid):return self.client.post("/api/v2/resources/staging-directions",json={"resource_id":rid})

    def test_exact_public_identity_no_private_payload_or_writes(self):
        before=self.path.read_bytes()
        for rid in (1,2,8,16,19,21,26,27,28,29,30,31):
            response=self.lookup(rid)
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(set(response.json()),set(DIRECTION_FIELDS))
            self.assertEqual(response.json()["id"],rid)
            self.assertEqual(response.headers["cache-control"],"no-store")
            self.assertEqual(response.headers["referrer-policy"],"no-referrer")
            self.assertNotIn("NOT_RETURNED",response.text)
        self.assertEqual(self.path.read_bytes(),before)

    def test_nonpublic_changed_withdrawn_and_legacy_spoof(self):
        for rid in (3,4,5,6,7,9,10,11,12,13,14,15,17,18,20,22,23,24,25,32,33,34,999999):
            self.assertEqual(self.lookup(rid).status_code,404,rid)
        with db.get_conn() as c:
            c.execute("UPDATE grants SET address='11 Changed Rd' WHERE id=1")
        self.assertEqual(self.lookup(1).status_code,404)
        with db.get_conn() as c:
            old=c.execute("SELECT * FROM grants WHERE id=8").fetchone()
        self.withdrawn.write_text(preview.identity(old)+"\n")
        self.assertEqual(self.lookup(8).status_code,404)

    def test_pinned_nd_liheap_legacy_and_return(self):
        from app import staging_approved_feeds as feeds
        from app.nearby_resources import _pinned_direction_fingerprints
        pinned=patch.object(feeds,"DATA",Path(__file__).resolve().parents[1]/"data"/"staging-open")
        pinned.start();self.addCleanup(pinned.stop)
        _pinned_direction_fingerprints.cache_clear();self.addCleanup(_pinned_direction_fingerprints.cache_clear)
        feed=next(f for f in feeds.FEEDS if f.file=="master_20261220_nd_liheap.csv")
        records=[r for _,r in intake.parse_csv(feeds.read_feed(feed))]
        self.assertEqual(len(records),10)
        for rid,r in enumerate(records,100):
            fields=("title","category","address","city","state","zip","lat","lng","source_name","source_url","source_record_id")
            with db.get_conn() as c:
                c.execute("INSERT INTO grants(id,status,"+",".join(fields)+") VALUES(?,'draft',"+",".join("?" for _ in fields)+")",(rid,*(r[k] for k in fields)))
                row=c.execute("SELECT * FROM grants WHERE id=?",(rid,)).fetchone()
                self.approved.write_text(self.approved.read_text()+preview.identity(row)+"\n")
            self.assertEqual(self.lookup(rid).status_code,200,r["title"])
            returned=self.client.post("/api/v2/resources/staging-direction-return",json={"resource_id":rid})
            self.assertEqual(returned.status_code,200,returned.text)
            self.assertEqual(returned.json()["id"],rid)
            self.assertNotIn("raw_data",returned.json())
            self.assertEqual(returned.headers["cache-control"],"no-store")
        # Approved legacy fingerprint alone cannot authorize a changed identity.
        with db.get_conn() as c:
            c.execute("UPDATE grants SET address='999 Other Rd' WHERE id=100")
            changed=c.execute("SELECT * FROM grants WHERE id=100").fetchone()
            self.approved.write_text(self.approved.read_text()+preview.identity(changed)+"\n")
        self.assertEqual(self.lookup(100).status_code,404)
        with db.get_conn() as c:
            row=c.execute("SELECT * FROM grants WHERE id=101").fetchone()
            self.withdrawn.write_text(preview.identity(row)+"\n")
        self.assertEqual(self.client.post("/api/v2/resources/staging-direction-return",json={"resource_id":101}).status_code,404)
        self.assertEqual(self.client.get("/api/v2/resources/staging-direction-return").status_code,405)
        with patch.object(intake,"STAGING_DB",self.path.with_name("absent")):
            self.assertEqual(self.client.post("/api/v2/resources/staging-direction-return",json={"resource_id":102}).status_code,404)

    def test_guarded_favorites_and_school_feed(self):
        from app import staging_approved_feeds as feeds
        from app.nearby_resources import _pinned_direction_fingerprints
        pinned=patch.object(feeds,"DATA",Path(__file__).resolve().parents[1]/"data"/"staging-open")
        pinned.start();self.addCleanup(pinned.stop)
        _pinned_direction_fingerprints.cache_clear();self.addCleanup(_pinned_direction_fingerprints.cache_clear)
        feed=next(f for f in feeds.FEEDS if f.category=="childcare")
        records=[r for _,r in intake.parse_csv(feeds.read_feed(feed))]
        self.assertEqual(len(records),1258)
        exact=next(r for r in records if "Lorenzo R Smith Elementary" in r["title"])
        with db.get_conn() as c:
            fields=("title","category","address","city","state","zip","lat","lng","source_name","source_url","source_record_id")
            c.execute("INSERT INTO grants(id,status,"+",".join(fields)+") VALUES(1000,'draft',"+",".join("?" for _ in fields)+")",tuple(exact[k] for k in fields))
            row=c.execute("SELECT * FROM grants WHERE id=1000").fetchone()
            self.approved.write_text(self.approved.read_text()+preview.identity(row)+"\n")
        self.assertEqual(self.lookup(1000).status_code,200)
        self.assertEqual(self.client.post("/api/v2/resources/staging-direction-return",json={"resource_id":1000}).status_code,200)
        res=self.client.post("/api/v2/resources/favorites-map",json={"ids":[],"pending_ids":[21,22,23,24,25,27,28,30,1000]})
        self.assertEqual(res.status_code,200,res.text)
        self.assertEqual({r["id"] for r in res.json()["resources"]},{21,27,28,30,1000})
        self.assertTrue(all(r["favorite_public_office"] for r in res.json()["resources"]))
        self.assertEqual(self.client.get("/api/v2/resources/public-detail/1000").status_code,404)

    def test_all_canonical_categories_use_explicit_direction_policy(self):
        from app.nearby_resources import DIRECTION_LOCATION_KINDS
        from app.resource_categories import LABELS
        for idx,category in enumerate(LABELS,200):
            if category=="childcare":
                self.assertEqual(self.lookup(21).status_code,200)
                self.assertEqual(self.lookup(24).status_code,404)
                continue
            kinds=DIRECTION_LOCATION_KINDS.get(category)
            kind=sorted(kinds)[0] if kinds else "public_intake_office"
            self.seed(idx,category=category,kind=kind)
            self.assertEqual(self.lookup(idx).status_code,200 if kinds and category!="emergency-shelter" else 404,category)
            self.seed(idx+100,category=category,kind=kind,private=True)
            self.assertEqual(self.lookup(idx+100).status_code,404,category)

    def test_public_shelter_intake_favorite_and_return(self):
        res=self.client.post("/api/v2/resources/favorites-map",json={"ids":[],"pending_ids":[31,32,33,34]})
        self.assertEqual(res.status_code,200,res.text)
        self.assertEqual([r["id"] for r in res.json()["resources"]],[31])
        self.assertTrue(res.json()["resources"][0]["favorite_public_office"])
        self.assertEqual(self.client.post("/api/v2/resources/staging-direction-return",json={"resource_id":31}).status_code,200)
        self.assertEqual(self.client.get("/api/v2/resources/public-detail/31").status_code,404)
        with db.get_conn() as c:
            item=c.execute("SELECT raw_data FROM resource_source_records WHERE resource_id=31").fetchone()
            raw=json.loads(item["raw_data"]);raw["protected_address"]=True
            c.execute("UPDATE resource_source_records SET raw_data=? WHERE resource_id=31",(json.dumps(raw),))
        self.assertEqual(self.lookup(31).status_code,404)

    def test_exact_historical_public_intake_directions_and_protected_denial(self):
        from app.historical_public_intake_directions import HISTORICAL_PUBLIC_INTAKE_DIRECTIONS
        records=json.loads((Path(__file__).parent/"fixtures"/"historical_public_intake_directions.json").read_text())
        self.assertEqual(len(records),164)
        self.assertEqual({(r["location_kind"],preview.identity(r)) for r in records},
                         HISTORICAL_PUBLIC_INTAKE_DIRECTIONS)
        little=None
        supported=0
        for rid, record in enumerate(records,2000):
            fields={k:v for k,v in record.items() if k not in ("location_kind","preview_review")}
            self.seed(rid,kind=record["location_kind"],**fields)
            r=self.lookup(rid)
            # Retain the existing fail-closed '@' title protection. This
            # reviewed public-office brand is not safe to enable by general
            # rule; an exact separate review is needed for its exception.
            if record["source_record_id"]=="mn-deed-abe-hubharding":
                self.assertEqual(record["title"],"Hub@Harding")
                self.assertEqual(r.status_code,404)
                self.assertEqual(self.client.post("/api/v2/resources/staging-direction-return",json={"resource_id":rid}).status_code,404)
                self.assertEqual(self.client.get(f"/api/v2/resources/public-detail/{rid}").status_code,404)
                continue
            self.assertEqual(r.status_code,200,record["title"])
            supported+=1
            self.assertEqual(set(r.json()),set(DIRECTION_FIELDS))
            returned=self.client.post("/api/v2/resources/staging-direction-return",json={"resource_id":rid})
            self.assertEqual(returned.status_code,200,record["title"])
            self.assertEqual(returned.json()["title"],record["title"])
            self.assertEqual(self.client.get(f"/api/v2/resources/public-detail/{rid}").status_code,404)
            if record["source_record_id"]=="mn-deed-careerforce-little-falls":
                little=rid
                self.assertEqual(r.json()["address"],"609 13th Avenue NE")
        self.assertEqual(supported,163)
        self.assertIsNotNone(little)
        actual=next(r for r in records if r["source_record_id"]=="mn-deed-careerforce-little-falls")
        values={k:v for k,v in actual.items() if k not in ("location_kind","preview_review")}
        kind=actual["location_kind"]
        def mutate(address,source_url,raw_kind,protected=False):
            with db.get_conn() as c:
                c.execute("UPDATE grants SET address=?,source_url=? WHERE id=?",(address,source_url,little))
                raw={**actual,"address":address,"source_url":source_url,"location_kind":raw_kind}
                if protected:raw["protected_address"]=True
                c.execute("UPDATE resource_source_records SET raw_data=? WHERE resource_id=?",(json.dumps(raw),little))
        for address,url,raw_kind,protected in (
            ("999 Changed Ave",values["source_url"],kind,False),
            (values["address"],values["source_url"],kind,True),
            (values["address"],values["source_url"],"public_unknown_kind",False),
            (values["address"],"https://example.invalid/office",kind,False),
        ):
            mutate(address,url,raw_kind,protected)
            self.assertEqual(self.lookup(little).status_code,404)
        mutate(values["address"],values["source_url"],kind)
        self.assertEqual(self.lookup(little).status_code,200)
        self.withdrawn.write_text(preview.identity(actual)+"\n")
        self.assertEqual(self.lookup(little).status_code,404)
        self.assertEqual(self.client.post("/api/v2/resources/staging-direction-return",json={"resource_id":little}).status_code,404)
        self.withdrawn.write_text("")
        with patch.object(intake,"STAGING_DB",self.path.with_name("absent")):
            self.assertEqual(self.lookup(little).status_code,404)

    def test_production_no_draft_lookup_strict_id_and_no_get(self):
        with patch.object(intake,"STAGING_DB",self.path.with_name("absent")):
            self.assertEqual(self.lookup(1).status_code,404)
        for rid in (0,-1,True,"1",1.5,2**53):
            self.assertEqual(self.lookup(rid).status_code,422)
        self.assertEqual(self.client.get("/api/v2/resources/staging-directions").status_code,405)
        self.assertEqual(self.client.get("/api/v2/resources/public-detail/1").status_code,404)

if __name__=="__main__":unittest.main()
