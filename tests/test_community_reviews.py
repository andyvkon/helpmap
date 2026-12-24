import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("ADMIN_TOKEN","review-fixture-only")
from fastapi.testclient import TestClient
from app import db, community_reviews as reviews
from app.security import ADMIN_TOKEN
from main import create_app

ORIGIN={"Origin":"https://staging.myhelpmap.com","Sec-Fetch-Site":"same-origin"}
ADMIN={**ORIGIN,"X-Admin-Token":ADMIN_TOKEN}

class ReviewsTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        p=patch.object(db,"DB_PATH",Path(t.name)/"test.db");p.start();self.addCleanup(p.stop)
        self.c=TestClient(create_app());self.addCleanup(self.c.close)
    def payload(self,**kw):
        return {"submission_id":str(uuid4()),"kind":"community","text":"I found the service helpful and clear.","public_consent":True,**kw}
    def post(self,p,headers=ORIGIN):return self.c.post("/api/v2/reviews",json=p,headers=headers)
    def queue(self,state="pending"):
        return self.c.get("/api/v2/admin/reviews",params={"state":state},headers=ADMIN).json()["items"]
    def approve(self,i,**kw):
        return self.c.patch(f"/api/v2/admin/reviews/{i}",json={"state":"approved",**kw},headers=ADMIN)
    def public(self):return self.c.get("/api/v2/reviews").json()["items"]
    def test_sqlite_pagination_and_moderation_id_bounds(self):
        maximum = 2**63-1
        for route in ("/api/v2/reviews", "/api/v2/admin/reviews", "/api/v2/admin/reviews/evidence-export"):
            for valid in (1, maximum):
                self.assertEqual(self.c.get(route, params={"before": valid}, headers=ADMIN).status_code, 200)
            for invalid in (0, -1, maximum+1, 10**30):
                with self.subTest(route=route, invalid=invalid):
                    self.assertEqual(self.c.get(route, params={"before": invalid}, headers=ADMIN).status_code, 422)
                    if "/admin/" in route:
                        self.assertEqual(self.c.get(route, params={"before": invalid}).status_code, 401)
        self.assertEqual(self.post(self.payload()).status_code, 201)
        rid=self.queue()[0]["id"]
        for invalid in (0, -1, maximum+1, 10**30):
            route=f"/api/v2/admin/reviews/{invalid}"
            self.assertEqual(self.c.patch(route,json={"state":"rejected"},headers=ADMIN).status_code,422)
            self.assertEqual(self.c.patch(route,json={"state":"rejected"},headers=ORIGIN).status_code,401)
        self.assertEqual(self.c.patch(f"/api/v2/admin/reviews/{maximum}",json={"state":"rejected"},headers=ADMIN).status_code,404)
        self.assertEqual([x["id"] for x in self.queue()],[rid])
        self.assertEqual(self.approve(rid).status_code,200)
        self.assertEqual(self.public()[0]["id"],rid)

    def test_review_categories_include_current_shareable_map_categories(self):
        from app.nearby_resources import SHAREABLE_CATEGORIES
        expected = {"affordable-housing", "free-clinics", "medical-financial-assistance",
                    "health-insurance-enrollment", "dental", "veterans", "benefits"}
        self.assertTrue(expected <= reviews.CATEGORIES)
        self.assertEqual(reviews.CATEGORIES, SHAREABLE_CATEGORIES | {"housing","emergency-shelter","refugee","other"})
        import re
        html=self.c.get("/web/helpmap/reviews.html").text
        options=re.search(r'<select id="category">(.*?)</select>',html,re.S).group(1)
        available=re.findall(r'<option value="([^"]*)"',options)
        self.assertEqual(len(available),len(set(available)))
        self.assertEqual(set(available)-{""},reviews.CATEGORIES)
        for i, category in enumerate(sorted(expected)):
            with self.subTest(category=category):
                response=self.post(self.payload(category=category,text=f"Synthetic platform experience for category {category} number {i}."))
                self.assertEqual(response.status_code,201)
                self.assertEqual(self.approve(self.queue()[0]["id"]).status_code,200)
        self.assertEqual({item["category"] for item in self.public()},expected)
        self.assertTrue(all(item["verification"]=={} for item in self.public()))
        for category in ("domestic-violence","mental-health","substance-use","childcare","shelter"):
            self.assertEqual(self.post(self.payload(category=category)).status_code,422)

    def test_consent_and_moderation_and_negative(self):
        self.assertEqual(self.post(self.payload(text="The page was confusing and I could not find help.",rating=1,found=False)).status_code,201)
        self.assertEqual(self.public(),[])
        self.assertEqual(self.c.get("/api/v2/admin/reviews").status_code,401)
        i=self.queue()[0]["id"];self.assertEqual(self.approve(i).status_code,200)
        self.assertEqual(self.public()[0]["rating"],1)
        self.assertEqual(self.public()[0]["verification"],{})
        self.assertNotIn("name",self.public()[0])
    def test_no_consent_stays_private(self):
        self.assertEqual(self.post(self.payload(public_consent=False)).status_code,201)
        self.assertEqual(self.approve(self.queue()[0]["id"]).status_code,409)
        self.assertEqual(self.public(),[])
    def test_cross_origin_body_and_pii(self):
        self.assertEqual(self.post(self.payload(),{"Origin":"https://other.test"}).status_code,403)
        self.assertEqual(self.post(self.payload(text="My email address is someone@example.test")).status_code,422)
        self.assertEqual(self.post(self.payload(name="A Reviewer")).status_code,422)
        self.assertEqual(self.post(self.payload(text="x"*20000)).status_code,413)
        self.assertEqual(self.post(self.payload(ssn="123456789")).status_code,422)
    def test_idempotency_and_duplicate(self):
        p=self.payload();self.assertEqual(self.post(p).status_code,201);self.assertEqual(self.post(p).status_code,201)
        self.assertEqual(self.post({**p,"text":"A different thoughtful review."}).status_code,409)
        self.assertEqual(self.post(self.payload()).status_code,409)
        self.assertEqual(len(self.queue()),1)
    def test_admin_verification_separate(self):
        self.post(self.payload(received_help=True))
        i=self.queue()[0]["id"]
        self.assertEqual(self.approve(i,verification={"outcome":True}).status_code,422)
        self.assertEqual(self.approve(i,verification={"credentials":True},evidence="Independent credential note").status_code,422)
        self.assertEqual(self.approve(i,verification={"outcome":True},evidence="Reviewed independent evidence; private reference").status_code,200)
        row=self.public()[0]
        self.assertEqual(row["verification"],{"outcome":True})
        self.assertNotIn("verification_evidence",row)
    def test_expert_named_consent_and_withdrawal(self):
        p=self.payload(kind="expert",review_date=str(date.today()),project_version="2bcf2a8",method="Local synthetic fixture testing",dimensions={"privacy":4},independence="independent",name="Fixture Reviewer",role="Engineer",profile="https://github.com/fixture",identity_consent=True)
        self.assertEqual(self.post(p).status_code,201);i=self.queue()[0]["id"]
        self.assertEqual(self.approve(i).status_code,200)
        self.assertEqual(self.public()[0]["name"],"Fixture Reviewer")
        self.assertEqual(self.public()[0]["verification"],{})
        self.assertEqual(self.c.patch(f"/api/v2/admin/reviews/{i}",json={"state":"withdrawn"},headers=ADMIN).status_code,200)
        self.assertEqual(self.public(),[])
        self.assertEqual(self.approve(i).status_code,409)
    def test_global_rate_limit(self):
        with patch.object(reviews,"GLOBAL_LIMIT",1):
            self.assertEqual(self.post(self.payload()).status_code,201)
            self.assertEqual(self.post(self.payload(text="A second independent review for the fixture.")).status_code,429)
    def test_resource_review_draft_or_removed_not_public(self):
        with db.get_conn() as conn:
            rid=conn.execute("INSERT INTO grants(title,address,category,status,lat,lng) VALUES ('Local fixture','Synthetic public address','jobs','published',42,-88)").lastrowid
        self.assertEqual(self.post(self.payload(resource_id=rid)).status_code,201)
        rid_review=self.queue()[0]["id"]
        self.assertEqual(self.approve(rid_review).status_code,200)
        self.assertEqual(self.public()[0]["resource_id"],rid)
        with db.get_conn() as conn:
            conn.execute("UPDATE grants SET status='draft' WHERE id=?",(rid,))
        self.assertEqual(self.public(),[])
        self.assertEqual(self.post(self.payload(resource_id=rid,text="A new resource review for a draft record.")).status_code,404)
    def test_unscoped_public_feed_never_links_guarded_resources_or_identity(self):
        public,guarded=[],[]
        with db.get_conn() as conn:
            for category in ("domestic-violence","emergency-shelter","shelter","refugee","jobs","food","education","legal","medical","wic"):
                rid=conn.execute("INSERT INTO grants(title,address,category,status,lat,lng) VALUES(?,?,?,'published',42,-88)",
                    ("Synthetic fixture","Synthetic location",category)).lastrowid
                (public if category in {"jobs","food"} else guarded).append(rid)
        for rid in guarded+public:
            self.assertEqual(self.post(self.payload(resource_id=rid,text=f"Synthetic fixture linked textual review {rid}.",
                identity_consent=True,name=f"Synthetic Reviewer {rid}")).status_code,201)
            self.assertEqual(self.approve(self.queue()[0]["id"]).status_code,200)
        self.assertEqual(self.post(self.payload(text="Synthetic platform review.",public_consent=True)).status_code,201)
        self.assertEqual(self.approve(self.queue()[0]["id"]).status_code,200)
        # These ordinary-category fixture records become ineligible because
        # their publication state/geography/public title or address changes.
        with db.get_conn() as conn:
            conn.execute("UPDATE grants SET status='draft' WHERE category='education'")
            conn.execute("UPDATE grants SET lat=0,lng=0 WHERE category='legal'")
            conn.execute("UPDATE grants SET address='' WHERE category='medical'")
            conn.execute("UPDATE grants SET title='' WHERE category='wic'")
        for params in ({},{"kind":"community"},{"limit":1},{"before":999999}):
            response=self.c.get("/api/v2/reviews",params=params)
            self.assertEqual(response.status_code,200)
            for row in response.json()["items"]:
                self.assertNotIn(row["resource_id"],guarded)
            for rid in guarded:
                self.assertNotIn(f"Synthetic Reviewer {rid}",response.text)
                self.assertNotIn(f"Synthetic fixture linked textual review {rid}.",response.text)
        self.assertEqual({r["resource_id"] for r in self.public()},{None,*public})
        for rid in guarded:
            self.assertEqual(self.c.get(f"/api/v2/resources/public-detail/{rid}").status_code,404)
            self.assertEqual(self.c.get("/api/v2/reviews",params={"resource_id":rid}).json(),{"items":[]})
        for rid in public:
            self.assertEqual(self.c.get(f"/api/v2/resources/public-detail/{rid}").status_code,200)
            self.assertEqual(self.c.get("/api/v2/reviews",params={"resource_id":rid}).json()["items"][0]["name"],f"Synthetic Reviewer {rid}")
        self.assertEqual(len(self.queue("approved")),len(guarded)+len(public)+1)
        # A record recategorized to a guarded service disappears from all public lists.
        with db.get_conn() as conn:conn.execute("UPDATE grants SET category='domestic-violence' WHERE id=?",(public[0],))
        self.assertNotIn(public[0],{r["resource_id"] for r in self.public()})
        self.assertEqual(len(self.queue("approved")),len(guarded)+len(public)+1)
    def test_resource_specific_public_scope_is_private_and_exact(self):
        with db.get_conn() as conn:
            ids=[]
            for title,category in (("Public A","jobs"),("Public B","food"),("Protected","domestic-violence"),("Draft later","jobs"),("Unmapped later","education")):
                ids.append(conn.execute("INSERT INTO grants(title,address,category,status,lat,lng) VALUES(?,?,?,'published',42,-88)",(title,"Synthetic public address",category)).lastrowid)
        # Publish synthetic reviews, plus a platform review and an anonymous private review.
        for idx,rid in enumerate(ids+[None]):
            self.assertEqual(self.post(self.payload(resource_id=rid,text=f"Public synthetic feedback item {idx}.")).status_code,201)
            self.assertEqual(self.approve(self.queue()[0]["id"]).status_code,200)
        self.assertEqual(self.post(self.payload(resource_id=ids[0],text="Private synthetic review should not appear.",public_consent=False)).status_code,201)
        self.assertEqual(self.post(self.payload(resource_id=ids[0],text="Pending synthetic review should not appear.")).status_code,201)
        with db.get_conn() as conn:
            conn.execute("UPDATE grants SET status='draft' WHERE id=?",(ids[3],))
            conn.execute("UPDATE grants SET lat=0,lng=0 WHERE id=?",(ids[4],))
        url="/api/v2/reviews"
        general=self.public()
        self.assertIn(None,{r["resource_id"] for r in general})
        self.assertIn(ids[1],{r["resource_id"] for r in general})
        def scoped(value,**kw):
            response=self.c.get(url,params={"resource_id":str(value),**kw})
            self.assertEqual(response.status_code,200)
            return response.json()
        row=scoped(ids[0],kind="community")["items"]
        self.assertEqual(len(row),1);self.assertEqual(row[0]["resource_id"],ids[0])
        self.assertEqual(row[0]["text"],"Public synthetic feedback item 0.")
        self.assertNotIn("name",row[0])
        self.assertEqual(scoped(ids[0],kind="community",before=row[0]["id"]),{"items":[]})
        self.assertEqual(scoped(ids[1])["items"][0]["resource_id"],ids[1])
        for value in (ids[2],ids[3],ids[4],99999999999999,0,-1,"","private@example.test","9007199254740992","99999999999999999999999999999999999"):
            self.assertEqual(scoped(value),{"items":[]})
        self.assertEqual(scoped(ids[0],kind="expert"),{"items":[]})
        self.assertEqual(self.c.get(url,params=[("resource_id",ids[0]),("resource_id",ids[1])]).json(),{"items":[]})
        self.assertEqual(self.public(),general)
    def test_verification_and_expert_invalid_shapes(self):
        self.assertEqual(self.post(self.payload(kind="expert",review_date=str(date.today()),project_version="2bcf2a8",method="Local test fixture",dimensions={"privacy":True})).status_code,422)
        self.assertEqual(self.post(self.payload(kind="expert",review_date=str(date.today()),project_version="2bcf2a8",method="Local test fixture",identity_consent=True,name="Fixture",profile="https://evil.invalid/collect")).status_code,422)
    def test_static_page(self):
        self.assertEqual(self.c.get("/reviews").status_code,200)
        self.assertIn("Independent Expert Reviews",self.c.get("/web/helpmap/reviews.html").text)


    def test_owner_evidence_export_strict_consent_independence_and_withdrawal(self):
        url="/api/v2/admin/reviews/evidence-export"
        checks={"identity":True,"credentials":True,"independence":True}
        def expert(text, **kw):
            values={"kind":"expert","review_date":str(date.today()),"project_version":"fixture",
                    "method":"Isolated synthetic QA review","independence":"independent",
                    "name":"Synthetic Reviewer","identity_consent":True,
                    "evidence_use_consent":True,**kw}
            self.assertEqual(self.post(self.payload(text=text,**values)).status_code,201)
            return self.queue()[0]["id"]
        def approval(i, flags=checks):
            self.assertEqual(self.approve(i,verification=flags,evidence="Synthetic private evidence reference; do not export.").status_code,200)
        one=expert("First eligible synthetic review.");approval(one)
        two=expert("Second eligible synthetic review.");approval(two)
        no_consent=expert("Declines evidence export in synthetic fixture.",evidence_use_consent=False);approval(no_consent)
        unver=expert("No credentials checked in synthetic fixture.");approval(unver,{"identity":True,"independence":True})
        conflict=expert("Conflict declared in synthetic fixture.",independence="not_independent");approval(conflict)
        pending=expert("Pending review in synthetic fixture.")
        private=expert("Private review in synthetic fixture.",public_consent=False,identity_consent=False,name="")
        self.assertEqual(self.c.get(url).status_code,401)
        with patch.dict(os.environ,{"HELPMAP_REVIEW_MODERATOR_TOKEN":"m"*32,"HELPMAP_CONTROL_CENTER_TOKEN":"c"*32}):
            other=TestClient(create_app());self.addCleanup(other.close)
            for token in ("m"*32,"c"*32,"wrong"):
                self.assertEqual(other.get(url,headers={"X-HelpMap-Scoped-Token":token}).status_code,401)
        self.assertEqual(self.c.get(url,headers=[("X-Admin-Token",ADMIN_TOKEN),("X-Admin-Token",ADMIN_TOKEN)]).status_code,401)
        self.assertEqual(self.c.get(url,headers=[("X-Admin-Token",ADMIN_TOKEN),("X-HelpMap-Scoped-Token",ADMIN_TOKEN)]).status_code,401)
        r=self.c.get(url,headers=ADMIN,params={"limit":1})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertEqual(r.headers["content-disposition"],'attachment; filename="helpmap-expert-evidence.json"')
        data=r.json();self.assertEqual([x["id"] for x in data["items"]],[two]);self.assertEqual(data["next_before"],two)
        self.assertEqual(data["items"][0]["verification"],checks)
        for key in ("submission_id","fingerprint","moderation_note","verification_evidence","attachment_consent","content"):
            self.assertNotIn(key,data["items"][0])
        self.assertNotIn("Synthetic private evidence reference",r.text)
        r=self.c.get(url,headers={"X-HelpMap-Scoped-Token":ADMIN_TOKEN},params={"limit":1,"before":two})
        self.assertEqual(r.status_code,200);self.assertEqual([x["id"] for x in r.json()["items"]],[one])
        self.assertIsNone(r.json()["next_before"])
        self.assertEqual(self.c.patch(f"/api/v2/admin/reviews/{two}",json={"state":"withdrawn"},headers=ADMIN).status_code,200)
        self.assertEqual([x["id"] for x in self.c.get(url,headers=ADMIN).json()["items"]],[one])
        self.assertEqual(self.c.get(url,headers=ADMIN,params={"limit":51}).status_code,422)
        self.assertIn("Private expert evidence export",self.c.get("/web/review-moderation.html").text)
