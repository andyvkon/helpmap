"""Synthetic read-only favorites-map tests; no staging or production data."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db, staging_preview as preview, staging_review_import as intake
from app.nearby_resources import router

class FavoritesMapTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);root=Path(t.name)
        path=root/"fixture.sqlite"
        for obj, attr, value in ((db,"DB_PATH",path),(intake,"STAGING_DB",path),(preview,"DATA",root)):
            p=patch.object(obj,attr,value);p.start();self.addCleanup(p.stop)
        self.approved=root/"approved_draft_fingerprints.txt"
        self.withdrawn=root/"withdrawn_draft_fingerprints.txt"
        self.approved.write_text("");self.withdrawn.write_text("")
        db.init_db()
        rows=[
            ("food","published",42,-88,"IL","1 Main Rd"),
            ("jobs","published",33,-112,"AZ","2 Main Rd"),
            ("utility","draft",41,-87,"IL","3 Main Rd"),
            ("jobs","draft",32,-110,"AZ","4 Main Rd"),
            ("domestic-violence","published",44,-89,"WI","5 Private Rd"),
            ("emergency-shelter","published",41,-90,"IL","6 Private Rd"),
            ("food","published",0,0,"IL","7 Main Rd"),
            ("food","published",92,-88,"IL","8 Main Rd"),
            ("food","published",42,-88,"IL",""),
            ("clothing","draft",39,-90,"IL","10 Main Rd"),
            ("shelter","draft",39,-90,"IL","11 Private Rd"),
            ("food","draft",40,-91,"IL","12 Main Rd"),
            ("medical","draft",39,-90,"IL","13 Main Rd"),
        ]
        with db.get_conn() as c:
            for i,(cat,status,lat,lng,state,address) in enumerate(rows,1):
                c.execute("""INSERT INTO grants (id,title,category,status,lat,lng,state,address,city,zip,source_name,source_record_id,source_url)
                             VALUES (?, ?,?,?,?,?,?,?,'Fixture','60000','QA',?,'https://example.invalid')""",
                          (i,f"Fixture {i}",cat,status,lat,lng,state,address,str(i)))
                if i in (3,10,11,12,13):
                    c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,'QA',?,?,1)",
                              (i,str(i),json.dumps({"preview_review":"REVIEW_ONLY_RELEASE_PENDING","private":"held fixture"})))
            r=c.execute("select * from grants where id=4").fetchone()
            w=c.execute("select * from grants where id=10").fetchone()
            self.approved.write_text(preview.identity(r)+"\n")
            self.withdrawn.write_text(preview.identity(w)+"\n")
        app=FastAPI();app.include_router(router,prefix="/api")
        self.client=TestClient(app)
        self.path=path
    def lookup(self,ids,pending_ids=()):
        return self.client.post("/api/v2/resources/favorites-map",json={"ids":ids,"pending_ids":list(pending_ids)})
    def ids(self,response):
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.headers["cache-control"],"no-store")
        data=response.json()
        self.assertEqual(set(data),{"resources"})
        self.assertTrue(all("raw_data" not in r and "private" not in r for r in data["resources"]))
        return [r["id"] for r in data["resources"]]
    def test_public_cross_state_and_unknowns(self):
        with patch.object(intake,"STAGING_DB",self.path.with_name("absent")):
            self.assertEqual(self.ids(self.lookup(list(range(1,14))+[999999])),[1,2])
            self.assertEqual(self.ids(self.lookup([2,2,1])),[1,2])
            self.assertEqual(self.ids(self.lookup([],[])),[])
            self.assertEqual(self.lookup([1],[3]).status_code,404)
            self.assertEqual(self.lookup([1],[999999]).status_code,404)
    def test_staging_ledger_approved_withdrawn_and_scope_separation(self):
        # Even though draft 12 is guarded, a public ID is not a draft-scope ID.
        self.assertEqual(self.ids(self.lookup([1,2,3,4,12],[3,4,10,11,13,999999])),[1,2,3,4])
        self.assertEqual(self.ids(self.lookup([3,4],[])),[])
        self.assertEqual(self.ids(self.lookup([], [3,4,10,11,13])),[3,4])
        with db.get_conn() as c:
            approved=c.execute("select * from grants where id=4").fetchone()
        self.withdrawn.write_text(preview.identity(approved)+"\n")
        self.assertEqual(self.ids(self.lookup([], [3,4])),[3])
    def test_id_limit_strict_and_no_db_writes(self):
        before=self.path.read_bytes()
        with patch.object(preview,"identity",wraps=preview.identity) as spy:
            self.assertEqual(self.ids(self.lookup([1],[3])),[1,3])
            self.assertEqual(spy.call_count,1)
        for ids,pending_ids in [([1]*41,[]),([0],[]),(["1"],[]),([True],[]),([1.0],[]),([2**53],[]),(list(range(1,41)),[41])]:
            self.assertEqual(self.lookup(ids,pending_ids).status_code,422)
        self.assertEqual(self.path.read_bytes(),before)
    def test_eoir_public_office_source_gate(self):
        official="U.S. DOJ EOIR Recognized Organizations Roster"
        legacy="U.S. DOJ Executive Office for Immigration Review"
        base="https://www.justice.gov/eoir/media/1398081/dl?inline"
        fixtures=[
            (21,"Public legacy office",legacy,base+"#page=63","eoir",None),
            (22,"Public guarded office",official,base+"=","office","public_nonprofit_immigration_legal_office_pending_renewal"),
            (23,"Wrong office kind",official,base+"=","office","unverified_private_legal_office"),
            (24,"Spoofed source",official,"https://evil.invalid/eoir/media/1398081/dl?inline=","eoir",None),
            (25,"Confidential shelter",legacy,base+"#page=4","eoir",None),
            (26,"Withdrawn office",legacy,base+"#page=5","eoir",None),
            (27,"Unrelated legal office","Generic legal directory",base+"#page=9","eoir",None),
            (28,"Call 312-555-0199",official,base+"=","office","public_nonprofit_immigration_legal_office_pending_renewal"),
            (29,"Address suffix 123 Test Rd",legacy,base+"#page=11","eoir",None),
            (30,"Invalid source page",legacy,base+"#page=9x","eoir",None),
        ]
        with db.get_conn() as c:
            for i,name,source,url,prefix,kind in fixtures:
                source_id=prefix+":"+format(i,"024x")
                c.execute("INSERT INTO grants(id,title,category,status,lat,lng,state,city,address,zip,source_name,source_record_id,source_url) VALUES(?,?,'legal','draft',42,-88,'IL','Synthetic','123 Test Rd','60000',?,?,?)",(i,name,source,source_id,url))
                if kind:
                    c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(i,source,source_id,json.dumps({"preview_review":"REVIEW_ONLY_RELEASE_PENDING","location_kind":kind})))
            rows=c.execute("SELECT * FROM grants WHERE id>=21").fetchall()
        self.approved.write_text("\n".join(preview.identity(r) for r in rows)+"\n")
        self.withdrawn.write_text(preview.identity(next(r for r in rows if r["id"]==26))+"\n")
        self.assertEqual(self.ids(self.lookup([],list(range(21,31)))),[21,22])
        self.assertEqual(self.ids(self.lookup(list(range(21,31)))),[])
        with patch.object(intake,"STAGING_DB",self.path.with_name("absent")):
            self.assertEqual(self.lookup([],[21,22]).status_code,404)

    def test_guarded_disability_public_office_local_only(self):
        with db.get_conn() as c:
            for i,title,kind in [(41,"California DOR — Eureka","public_vocational_rehabilitation_office"),
                                 (42,"Private home-based office","public_vocational_rehabilitation_office"),
                                 (43,"Unconfirmed agency","private_office")]:
                c.execute("INSERT INTO grants(id,title,category,status,lat,lng,state,city,address,zip,source_name,source_record_id,source_url) VALUES(?,?,'disability','draft',40,-124,'CA','Eureka','1330 Bayshore Way','95501','California Department of Rehabilitation',?,'https://www.dor.ca.gov/Home/FindanOffice')",(i,title,str(i)))
                row=dict(c.execute("SELECT * FROM grants WHERE id=?",(i,)).fetchone())
                raw={**row,"location_kind":kind,"preview_review":"REVIEW_ONLY_RELEASE_PENDING"}
                c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(i,row["source_name"],row["source_record_id"],json.dumps(raw)))
        res=self.lookup([], [41,42,43])
        self.assertEqual(self.ids(res),[41])
        self.assertIs(res.json()["resources"][0]["favorite_public_office"],True)
        self.assertEqual(self.ids(self.lookup([41],[])),[])
        with patch.object(intake,"STAGING_DB",self.path.with_name("absent")):
            self.assertEqual(self.lookup([],[41]).status_code,404)

    def test_public_legal_favorite_exact_guard_and_protected_denial(self):
        # Exact public listing from signed import, isolated fixture IDs only.
        record=json.loads((Path(__file__).parent/"fixtures/public_legal_kokomo.json").read_text())
        data={k:v for k,v in record.items() if k not in ("location_kind","preview_review")}
        with db.get_conn() as c:
            for i,mode in enumerate(("exact","wrong_kind","changed_address","protected","withdrawn","no_proof","private_title","malformed","other_public"),51):
                row={**data,"id":i}
                if mode=="private_title":row["title"]="Confidential legal office"
                if mode!="exact":row["source_record_id"]+=f":fixture-{i}"
                fields=tuple(row)
                c.execute("INSERT INTO grants(status,"+",".join(fields)+") VALUES('draft',"+",".join("?" for _ in fields)+")",tuple(row.values()))
                raw={**row,"location_kind":record["location_kind"],"preview_review":record["preview_review"]}
                if mode=="wrong_kind":raw["location_kind"]="private_legal_office"
                if mode=="changed_address":raw["address"]="221 N UNION ST"
                if mode=="protected":raw["protected_address"]=True
                if mode=="withdrawn":self.withdrawn.write_text(preview.identity(row)+"\n")
                if mode=="no_proof":
                    self.approved.write_text(preview.identity(row)+"\n")
                    continue
                c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(i,row["source_name"],row["source_record_id"],"{}" if mode=="malformed" else json.dumps(raw)))
        before=self.path.read_bytes()
        candidates=list(range(51,60))
        got=self.lookup([],candidates)
        self.assertEqual(self.ids(got),[51])
        self.assertIs(got.json()["resources"][0]["favorite_public_office"],True)
        self.assertNotIn("legacy_eoir_favorite",got.json()["resources"][0])
        self.assertEqual(self.ids(self.lookup(candidates,[])),[])
        for i in candidates:
            direction=self.client.post("/api/v2/resources/staging-directions",json={"resource_id":i})
            self.assertEqual(direction.status_code,200 if i in (51,59) else 404)
            if i in (51,59):
                self.assertEqual(direction.json().get("favorite_public_office"),True if i==51 else None)
        with patch.object(intake,"STAGING_DB",self.path.with_name("absent")):
            self.assertEqual(self.lookup([],[51]).status_code,404)
        self.assertEqual(self.path.read_bytes(),before)

    def test_all_eight_signed_free_legal_fingerprints(self):
        records=json.loads((Path(__file__).parent/"fixtures/public_legal_favorites_eight.json").read_text())
        self.assertEqual(len(records),8)
        ids=[]
        with db.get_conn() as c:
            for i,entry in enumerate(records,61):
                record=entry["record"]
                data={k:v for k,v in record.items() if k not in ("location_kind","preview_review")}
                fields=tuple(data)
                c.execute("INSERT INTO grants(id,status,"+",".join(fields)+") VALUES(?,'draft',"+",".join("?" for _ in fields)+")",(i,*data.values()))
                row=dict(c.execute("SELECT * FROM grants WHERE id=?",(i,)).fetchone())
                self.assertEqual(preview.identity(row),entry["fingerprint"])
                raw={**row,"location_kind":record["location_kind"],"preview_review":record["preview_review"]}
                c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(i,row["source_name"],row["source_record_id"],json.dumps(raw)))
                ids.append(i)
        got=self.lookup([],ids)
        self.assertEqual(self.ids(got),ids)
        self.assertTrue(all(r["favorite_public_office"] for r in got.json()["resources"]))
        for i in ids:
            proof=self.client.post("/api/v2/resources/staging-directions",json={"resource_id":i})
            self.assertEqual(proof.status_code,200)
            self.assertIs(proof.json()["favorite_public_office"],True)
        self.assertEqual(self.ids(self.lookup(ids,[])),[])

    def test_exact_legal_favorite_still_requires_current_safe_ledger(self):
        record=json.loads((Path(__file__).parent/"fixtures/public_legal_kokomo.json").read_text())
        data={k:v for k,v in record.items() if k not in ("location_kind","preview_review")}
        with db.get_conn() as c:
            fields=tuple(data)
            c.execute("INSERT INTO grants(id,status,"+",".join(fields)+") VALUES(91,'draft',"+",".join("?" for _ in fields)+")",tuple(data.values()))
            row=dict(c.execute("SELECT * FROM grants WHERE id=91").fetchone())
            raw={**row,"location_kind":record["location_kind"],"preview_review":record["preview_review"]}
            original=json.dumps(raw)
            c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(91,?,?,?,1)",(row["source_name"],row["source_record_id"],original))
        self.assertEqual(self.ids(self.lookup([],[91])),[91])
        for reason,bad in (
            ("wrong_kind",json.dumps({**raw,"location_kind":"private_legal_office"})),
            ("protected",json.dumps({**raw,"protected_address":True})),
            ("changed_raw_address",json.dumps({**raw,"address":"221 N UNION ST"})),
            ("nonreview",json.dumps({**raw,"preview_review":"OTHER"})),
            ("malformed","{}")):
            with self.subTest(reason=reason):
                with db.get_conn() as c:c.execute("UPDATE resource_source_records SET raw_data=? WHERE resource_id=91",(bad,))
                self.assertEqual(self.ids(self.lookup([],[91])),[])
                self.assertEqual(self.client.post("/api/v2/resources/staging-directions",json={"resource_id":91}).status_code,404)
                with db.get_conn() as c:c.execute("UPDATE resource_source_records SET raw_data=? WHERE resource_id=91",(original,))
                self.assertEqual(self.ids(self.lookup([],[91])),[91])
        self.withdrawn.write_text(preview.identity(row)+"\n")
        self.assertEqual(self.ids(self.lookup([],[91])),[])
        self.assertEqual(self.client.post("/api/v2/resources/staging-directions",json={"resource_id":91}).status_code,404)

    def test_get_is_not_a_draft_endpoint(self):
        self.assertEqual(self.client.get("/api/v2/resources/favorites-map").status_code,405)

if __name__=="__main__":unittest.main()
