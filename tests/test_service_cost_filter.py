import os
os.environ.setdefault("ADMIN_TOKEN","synthetic-test-only")
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db
from app.nearby_resources import router
from app.service_cost import IL_SNAP_URL, MA_HEAP_URL, service_cost

def test_cost_filter_consistent():
    app=FastAPI()
    app.include_router(router)
    orig=db.DB_PATH
    try:
        with TemporaryDirectory() as tmp:
            db.DB_PATH=Path(tmp)/"fixture.db"
            db.init_db()
            rows=[
                ("Illinois DHS SNAP application office — QA A","snap","IL","Illinois Department of Human Services",IL_SNAP_URL,"a",42.00,-88.00),
                ("Illinois DHS SNAP application office — QA B","snap","IL","Illinois Department of Human Services",IL_SNAP_URL,"b",42.01,-88.00),
                ("Illinois DHS SNAP application office grocery store","snap","IL","Illinois Department of Human Services",IL_SNAP_URL,"c",42.01,-88.00),
                ("Illinois DHS SNAP application office — ID missing","snap","IL","Illinois Department of Human Services",IL_SNAP_URL,None,42.01,-88.00),
                ("HEAP application office","utility","MA","Massachusetts",MA_HEAP_URL,"d",42.1,-71.1),
                ("Care clinic","medical","IL","HRSA","https://data.hrsa.gov/","e",42.01,-88.00),
            ]
            conn=db.get_conn()
            conn.executemany("INSERT INTO grants(title,category,state,source_name,source_url,source_record_id,lat,lng,status) VALUES(?,?,?,?,?,?,?,?,'published')",rows)
            conn.commit();conn.close()
            client=TestClient(app)
            for endpoint,params,total0,free in [
                ("nearby",{"lat":42,"lng":-88,"radius":30,"limit":1},5,2),
                ("viewport",{"south":41,"north":43,"west":-89,"east":-87,"limit":1},5,2),
                ("viewport-counts",{"south":41,"north":43,"west":-89,"east":-87},5,2),
                ("state-coverage",{"state":"IL","limit":1},5,2),
            ]:
                for values,count in [([],total0),(["free"],free),(["paid"],0),(["copay"],0),(["free","paid","copay"],free)]:
                    response=client.get("/v2/resources/"+endpoint,params=[*params.items(),*(("service_cost",v) for v in values)])
                    assert response.status_code==200,response.text
                    data=response.json()
                    assert data["total"]==count,(endpoint,values,data)
                    if endpoint!="viewport" and values and "free" in values:
                        area=data.get("area_counts",data)
                        assert area["categories"]["medical"]==0
                        assert area["categories"]["snap"]==2
                    if values and "free" in values and "resources" in data:
                        assert data["resources"][0]["source_record_id"] in ("a","b")
                assert client.get("/v2/resources/"+endpoint,params={**params,"service_cost":"invalid"}).status_code==422
            nation=client.get("/v2/resources/state-coverage",params={"service_cost":"free"}).json()
            assert sorted(nation["states"],key=lambda x:x["state"])==[{"state":"IL","count":2},{"state":"MA","count":1}]
            assert nation["area_counts"]["total"]==3
            assert nation["area_counts"]["categories"]["snap"]==2
            assert nation["area_counts"]["categories"]["utility"]==1
            selected=client.get("/v2/resources/state-coverage",params={"service_cost":"free","categories":"medical"}).json()
            assert selected["states"]==[] and selected["area_counts"]["matched"]==0
            assert selected["area_counts"]["total"]==3
            for row in rows:
                expected="free" if row[5] in ("a","b","d") else "unknown"
                assert service_cost(row[1],row[0],*row[2:6])==expected
    finally: db.DB_PATH=orig

def test_cost_filter_preserves_closed_staging_visibility():
    from app import staging_preview
    from app import staging_review_import
    app=FastAPI();app.include_router(router)
    orig_db,orig_staging,orig_data=db.DB_PATH,staging_review_import.STAGING_DB,staging_preview.DATA
    try:
        with TemporaryDirectory() as tmp:
            db.DB_PATH=Path(tmp)/"test.db"
            staging_review_import.STAGING_DB=db.DB_PATH
            staging_preview.DATA=Path(tmp)/"scope";staging_preview.DATA.mkdir()
            (staging_preview.DATA/"approved_draft_fingerprints.txt").write_text("")
            withdrawn=staging_preview.DATA/"withdrawn_draft_fingerprints.txt";withdrawn.write_text("")
            db.init_db();conn=db.get_conn()
            args=("snap","IL","Illinois Department of Human Services",IL_SNAP_URL,42,-88)
            for label, rid, status in [("published","p","published"),("authorized","a","draft"),("unapproved","u","draft"),("withdrawn","w","draft")]:
                resource_id=conn.execute("INSERT INTO grants(title,source_record_id,status,category,state,source_name,source_url,lat,lng) VALUES(?,?,?,?,?,?,?,?,?)",
                    ("Illinois DHS SNAP application office — "+label,rid,status,*args)).lastrowid
                if label in ("authorized","withdrawn"):
                    conn.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",
                        (resource_id,args[2],rid,'{"preview_review":"REVIEW_ONLY_RELEASE_PENDING"}'))
                if label=="withdrawn":
                    row=conn.execute("SELECT * FROM grants WHERE id=?",(resource_id,)).fetchone()
                    withdrawn.write_text(staging_preview.identity(row)+"\n")
            conn.commit();conn.close()
            client=TestClient(app)
            for endpoint,params in [
                ("nearby",{"lat":42,"lng":-88,"radius":30}),
                ("viewport",{"south":41,"north":43,"west":-89,"east":-87}),
                ("viewport-counts",{"south":41,"north":43,"west":-89,"east":-87}),
                ("state-coverage",{"state":"IL"}),
            ]:
                for pending,expected in [(False,1),(True,2)]:
                    response=client.get("/v2/resources/"+endpoint,params={**params,"service_cost":"free","include_pending":str(pending).lower()})
                    assert response.status_code==200,response.text
                    data=response.json();assert data["total"]==expected,(endpoint,data)
                    if "resources" in data:assert {r["source_record_id"] for r in data["resources"]}==({"p","a"} if pending else {"p"})
                    assert data["service_cost"]==["free"]
            nation=client.get("/v2/resources/state-coverage",params={"service_cost":"free","include_pending":"true"}).json()
            assert nation["area_counts"]["total"]==2
            # A request outside the fixture's trusted staging DB path must fail closed.
            staging_review_import.STAGING_DB=Path(tmp)/"different.db"
            assert client.get("/v2/resources/state-coverage",params={"service_cost":"free","include_pending":"true"}).status_code==404
    finally:
        db.DB_PATH=orig_db;staging_review_import.STAGING_DB=orig_staging;staging_preview.DATA=orig_data


def test_extended_cohort_parity_and_all_filters():
    import json
    cases=json.loads(Path(__file__).with_name("service_price_cohort_cases.json").read_text())
    for c in cases:
        r=c["row"]
        assert service_cost(r.get("category",r["type"]),r.get("title",r["name"]),r["state"],r.get("source_name",r["source"]),r.get("source_url",r["sourceUrl"]),r["source_record_id"])==("free" if c["free"] else "unknown"),c["test"]
    app=FastAPI();app.include_router(router)
    orig=db.DB_PATH
    try:
        with TemporaryDirectory() as tmp:
            db.DB_PATH=Path(tmp)/"cohort-fixture.db";db.init_db();conn=db.get_conn()
            # Test all five exact cohorts, mixed with one identity-spoof negative each.
            for c in cases:
                if not c.get("api_fixture"):continue
                r=c["row"]
                conn.execute("INSERT INTO grants(title,category,state,source_name,source_url,source_record_id,lat,lng,status) VALUES(?,?,?,?,?,?,42,-88,'published')",
                             (r["name"],r["type"],r["state"],r["source"],r["sourceUrl"],r["source_record_id"]))
            conn.commit();conn.close();client=TestClient(app)
            for endpoint,params in [
                ("nearby",{"lat":42,"lng":-88,"radius":30,"limit":1}),
                ("viewport",{"south":41,"north":43,"west":-89,"east":-87,"limit":1}),
                ("viewport-counts",{"south":41,"north":43,"west":-89,"east":-87}),
            ]:
                for price,total in [("free",5),("paid",0),("copay",0)]:
                    data=client.get("/v2/resources/"+endpoint,params={**params,"service_cost":price}).json()
                    assert data["total"]==total,(endpoint,price,data)
                    if price=="free" and endpoint!="viewport":
                        area=data.get("area_counts",data)
                        assert area["categories"]["benefits"]==1
                        assert area["categories"]["jobs"]==1
                        assert area["categories"]["wic"]==2
                        assert area["categories"]["childcare"]==1
            nation=client.get("/v2/resources/state-coverage",params={"service_cost":"free"}).json()
            assert nation["area_counts"]["total"]==5 and len(nation["states"])==4
            for state,count in [("IL",1),("TX",2),("NY",1),("CA",1)]:
                assert client.get("/v2/resources/state-coverage",params={"state":state,"service_cost":"free"}).json()["total"]==count
            assert client.get("/v2/resources/state-coverage",params={"service_cost":"free","categories":"childcare"}).json()["area_counts"]["matched"]==1
    finally: db.DB_PATH=orig


def test_ca_free_clinic_exact_service_cost_filters():
    import json
    cases=json.loads(Path(__file__).with_name("service_price_cohort_cases.json").read_text())
    cases=[c for c in cases if c["test"].startswith("ca-free-clinic-")]
    app=FastAPI();app.include_router(router)
    orig=db.DB_PATH
    try:
        with TemporaryDirectory() as tmp:
            db.DB_PATH=Path(tmp)/"ca-clinic-fixture.db";db.init_db();conn=db.get_conn()
            for c in cases:
                r=c["row"]
                conn.execute("INSERT INTO grants(title,category,state,source_name,source_url,source_record_id,lat,lng,status) VALUES(?,?,?,?,?,?,37,-122,'published')",
                             (r["name"],r["type"],r["state"],r["source"],r["sourceUrl"],r["source_record_id"]))
            conn.commit();conn.close();client=TestClient(app)
            for endpoint,params in [
                ("nearby",{"lat":37,"lng":-122,"radius":30,"limit":1}),
                ("viewport",{"south":36,"north":38,"west":-123,"east":-121,"limit":1}),
                ("viewport-counts",{"south":36,"north":38,"west":-123,"east":-121}),
                ("state-coverage",{"state":"CA"}),
            ]:
                for price,expected in [("free",8),("paid",0),("copay",0),("free,paid",8)]:
                    response=client.get("/v2/resources/"+endpoint,params={**params,"service_cost":price.split(",")})
                    assert response.status_code==200,response.text
                    assert response.json()["total"]==expected,(endpoint,price,response.json())
            data=client.get("/v2/resources/state-coverage",params={"service_cost":"free"}).json()
            assert data["area_counts"]["categories"]["free-clinics"]==8
    finally:db.DB_PATH=orig


def test_cms_enrollment_exact_service_cost_filters():
    import json
    cases=json.loads(Path(__file__).with_name("service_price_cohort_cases.json").read_text())
    cases=[c for c in cases if c["test"].startswith("cms-enrollment-")]
    app=FastAPI();app.include_router(router)
    orig=db.DB_PATH
    try:
        with TemporaryDirectory() as tmp:
            db.DB_PATH=Path(tmp)/"cms-enrollment-fixture.db";db.init_db();conn=db.get_conn()
            for c in cases:
                r=c["row"]
                conn.execute("INSERT INTO grants(title,category,state,source_name,source_url,source_record_id,lat,lng,status) VALUES(?,?,?,?,?,?,42,-88,'published')",
                             (r["name"],r["type"],r["state"],r["source"],r["sourceUrl"],r["source_record_id"]))
            conn.commit();conn.close();client=TestClient(app)
            for endpoint,params in [
                ("nearby",{"lat":42,"lng":-88,"radius":30,"limit":1}),
                ("viewport",{"south":41,"north":43,"west":-89,"east":-87,"limit":1}),
                ("viewport-counts",{"south":41,"north":43,"west":-89,"east":-87}),
                ("state-coverage",{}),
            ]:
                for price,expected in [("free",9),("paid",0),("copay",0),("free,paid",9)]:
                    response=client.get("/v2/resources/"+endpoint,params={**params,"service_cost":price.split(",")})
                    assert response.status_code==200,response.text
                    data=response.json()
                    if endpoint=="state-coverage":
                        assert data["area_counts"]["total"]==expected,(endpoint,price,data)
                    else:
                        assert data["total"]==expected,(endpoint,price,data)
            for state,expected in [("TX",2),("MI",7),("NV",0)]:
                data=client.get("/v2/resources/state-coverage",params={"service_cost":"free","state":state}).json()
                assert data["total"]==expected,(state,data)
            data=client.get("/v2/resources/state-coverage",params={"service_cost":"free"}).json()
            assert data["area_counts"]["categories"]["health-insurance-enrollment"]==9
    finally:db.DB_PATH=orig


# Hosted CI uses unittest discovery; exercise the same exact regression functions.
import unittest
class ServiceCostFilterTests(unittest.TestCase):
    def test_cost_filter_consistent(self):
        test_cost_filter_consistent()
    def test_cost_filter_preserves_closed_staging_visibility(self):
        test_cost_filter_preserves_closed_staging_visibility()
    def test_extended_cohort_parity_and_all_filters(self):
        test_extended_cohort_parity_and_all_filters()
    def test_ca_free_clinic_exact_service_cost_filters(self):
        test_ca_free_clinic_exact_service_cost_filters()
    def test_cms_enrollment_exact_service_cost_filters(self):
        test_cms_enrollment_exact_service_cost_filters()
