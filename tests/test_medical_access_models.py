"""Synthetic public taxonomy and scope tests, no imported/live records."""
import os
os.environ.setdefault("ADMIN_TOKEN","synthetic-test-only")
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db
from app.nearby_resources import router
from app.resource_categories import LABELS

MODELS=("medical","free-clinics","medical-financial-assistance","health-insurance-enrollment")

def test_medical_access_models_no_duplicates():
    app=FastAPI();app.include_router(router)
    old=db.DB_PATH
    try:
        with TemporaryDirectory() as tmp:
            db.DB_PATH=Path(tmp)/"fixture.db";db.init_db()
            with db.get_conn() as c:
                for i,cat in enumerate((*MODELS,"dental","mental-health","substance-use"),1):
                    c.execute("INSERT INTO grants(id,title,category,status,lat,lng,state,city,address,zip) VALUES(?,?,?,'published',42,-88,'IL','Synthetic','1 Fixture Rd','60000')",(i,cat+" synthetic",cat))
                c.execute("INSERT INTO grants(id,title,category,status,lat,lng,state) VALUES(8,'private sentinel','free-clinics','draft',42,-88,'IL')")
            client=TestClient(app)
            for cat in MODELS:
                assert cat in LABELS
            for endpoint,params in [("nearby",{"lat":42,"lng":-88,"radius":10}),
                ("viewport",{"south":41,"north":43,"west":-89,"east":-87}),
                ("viewport-counts",{"south":41,"north":43,"west":-89,"east":-87}),
                ("state-coverage",{"state":"IL"})]:
                response=client.get("/v2/resources/"+endpoint,params=[*params.items(),*(("categories",x) for x in MODELS),("categories","medical")])
                assert response.status_code==200,response.text
                data=response.json()
                total=data["matched"] if endpoint=="viewport-counts" else data["total"]
                assert total==4,(endpoint,data)
                if "resources" in data:assert {r["id"] for r in data["resources"]}=={1,2,3,4}
                if endpoint in ("nearby","state-coverage"):
                    assert data["area_counts"]["total"]==7
                    assert all(data["area_counts"]["categories"][x]==1 for x in MODELS)
                    assert data["area_counts"]["categories"]["dental"]==1
            for i,cat in enumerate(MODELS,1):
                data=client.get("/v2/resources/nearby",params={"lat":42,"lng":-88,"radius":10,"category":cat}).json()
                assert data["total"]==1 and data["resources"][0]["id"]==i
                assert client.get(f"/v2/resources/public-detail/{i}").status_code==200
            fav=client.post("/v2/resources/favorites-map",json={"ids":[1,2,3,4,8],"pending_ids":[]})
            assert {row["id"] for row in fav.json()["resources"]}=={1,2,3,4}
            nation=client.get("/v2/resources/state-coverage",params=[("categories",x) for x in MODELS]).json()
            assert nation["states"]==[{"state":"IL","count":4}]
            free=client.get("/v2/resources/nearby",params={"lat":42,"lng":-88,"radius":10,"category":"free-clinics","service_cost":"free"}).json()
            assert free["total"]==0, "Category label must not assert free access"
    finally: db.DB_PATH=old

def test_medical_intake_requires_explicit_public_location():
    from app import staging_review_import as intake
    expected={"free-clinics":"public_free_clinic",
              "medical-financial-assistance":"public_medical_financial_assistance_office",
              "health-insurance-enrollment":"public_health_insurance_enrollment_office"}
    for cat,kind in expected.items():
        row={f:"" for f in intake.FIELDS}
        row.update(category=cat,location_kind=kind,preview_review=intake.PENDING,state="IL",zip="60000",
                   title="Synthetic office",address="1 Fixture Rd",city="Synthetic",source_name="Synthetic",
                   source_record_id="fixture",source_url="https://example.invalid/source",lat="42",lng="-88")
        assert intake.validate(dict(row)) is None
        for other in ("","private_address","public_shelter_intake","remote_only","generic"):
            assert intake.validate(dict(row,location_kind=other))=="public medical access location not established"
        assert intake.validate(dict(row,preview_review="HOLD"))=="hold or unapproved review status"
        assert intake.validate(dict(row,category="domestic-violence"))=="unsupported or protected category"


# Hosted CI uses unittest discovery; exercise the same exact regression functions.
import unittest
class MedicalAccessModelsTests(unittest.TestCase):
    def test_medical_access_models_no_duplicates(self):
        test_medical_access_models_no_duplicates()
    def test_medical_intake_requires_explicit_public_location(self):
        test_medical_intake_requires_explicit_public_location()
