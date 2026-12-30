import json,pathlib,tempfile,unittest,time,sqlite3,os
from unittest.mock import patch
from fastapi import FastAPI,Response
from fastapi.testclient import TestClient
from app import db, staging_preview, staging_review_import, owner_card_audit as audit
from app.nearby_resources import router as nearby
from app.security import AdminCredentialHeaderGuard
class AuditTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  root=pathlib.Path(self.tmp.name);self.path=root/'data.db'
  for module,key,value in ((db,"DB_PATH",self.path),(staging_review_import,"STAGING_DB",self.path),(staging_preview,"DATA",root),(audit,"revision",lambda:"a"*40),(audit,"MIN_INTERVAL_SECONDS",0),(audit,"LAST_STARTED",float("-inf"))):
   p=patch.object(module,key,value);p.start();self.addCleanup(p.stop)
  self.approved=root/'approved_draft_fingerprints.txt';self.withdrawn=root/'withdrawn_draft_fingerprints.txt'
  self.approved.write_text('');self.withdrawn.write_text('');db.init_db()
  app=FastAPI();app.state.scoped_credentials={"control_center":b"c"*32};app.add_middleware(AdminCredentialHeaderGuard)
  app.include_router(nearby,prefix="/api");app.include_router(audit.router,prefix="/api")
  self.client=TestClient(app);self.header={"X-HelpMap-Scoped-Token":os.environ["ADMIN_TOKEN"],"Origin":audit.OWNER_ORIGIN,"Sec-Fetch-Site":"same-origin"}
 def seed(self,i,**kw):
  row={"id":i,"status":"draft","category":"jobs","title":"QA public office","lat":40.2,"lng":-88.2,"state":"IL","city":"Fixture","zip":"60000","address":"10 QA Fixture Rd","source_name":"QA Registry","source_url":"https://agency.gov/services","source_record_id":f"qa-{i}","working_hours":None,**kw}
  kind=row.pop("location_kind","public_office");protected=row.pop("protected",False);no_ledger=row.pop("no_ledger",False)
  with db.get_conn() as c:
   fields=tuple(row);c.execute("INSERT INTO grants("+",".join(fields)+") VALUES("+",".join("?" for _ in fields)+")",tuple(row.values()))
   if row["status"]=="draft" and not no_ledger:
    raw={**row,"location_kind":kind,"preview_review":"REVIEW_ONLY_RELEASE_PENDING"}
    if protected:raw["protected_address"]=True
    c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(i,row["source_name"],row["source_record_id"],json.dumps(raw)))
  return row
 def test_owner_auth_scope_and_no_raw_data(self):
  self.seed(1,working_hours="QA_SECRET_HOURS")
  self.seed(2,title="Confidential QA_SECRET_SHELTER")
  self.seed(3,status="published",category="food")
  self.seed(4,location_kind="private_office")
  self.seed(5,no_ledger=True) # not map-visible
  self.seed(6,lat=0,lng=0)
  for header in ({},{"X-HelpMap-Scoped-Token":"c"*32},{"X-HelpMap-Scoped-Token":"wrong"}):
   self.assertEqual(self.client.post("/api/v2/control-center/card-audit",headers=header).status_code,401)
  for h in ({**self.header,"Origin":"https://evil.invalid"},{**self.header,"Sec-Fetch-Site":"cross-site"},{k:v for k,v in self.header.items() if k!="Origin"}):
   self.assertEqual(self.client.post("/api/v2/control-center/card-audit",headers=h).status_code,403)
  before=self.path.read_bytes()
  result=self.client.post("/api/v2/control-center/card-audit",headers=self.header)
  self.assertEqual(result.status_code,200,result.text);self.assertEqual(result.headers["cache-control"],"no-store")
  js=result.json();self.assertEqual(js["mapped"],4);self.assertEqual(js["quick_check"],"ok")
  self.assertEqual(len(js["rows"]),4);self.assertEqual(js["rows"][0][0],1)
  self.assertEqual(js["rows"][0][4:10],[audit.A,audit.A,audit.A,audit.A,audit.A,audit.U])
  self.assertIsNone(js["rows"][1][0]);self.assertEqual(js["rows"][1][2],"WITHHELD")
  self.assertEqual(js["rows"][1][4:10],[audit.P]*6)
  self.assertIsNone(js["rows"][3][0]);self.assertEqual(js["rows"][3][6],audit.P)
  for s in ("QA_SECRET","QA Fixture Rd","https://agency.gov","qa-1","QA Registry","60000","-88.2"):
   self.assertNotIn(s,result.text)
  self.assertEqual(self.path.read_bytes(),before)
  with patch.object(staging_review_import,"STAGING_DB",self.path.with_name("absent")):
   self.assertEqual(self.client.post("/api/v2/control-center/card-audit",headers=self.header).status_code,404)
 def test_ledger_and_snapshot_guard(self):
  self.seed(1)
  with patch.object(audit,"MAX_ROWS",0):
   self.assertEqual(self.client.post("/api/v2/control-center/card-audit",headers=self.header).status_code,503)
  with patch.object(audit,"MAX_LEDGER_BYTES",1):
   r=self.client.post("/api/v2/control-center/card-audit",headers=self.header).json()["rows"][0]
   self.assertIsNone(r[0]);self.assertEqual(r[4:9],[audit.U]*5)
  self.assertTrue(audit.MUTEX.acquire(blocking=False))
  try:self.assertEqual(self.client.post("/api/v2/control-center/card-audit",headers=self.header).status_code,429)
  finally:audit.MUTEX.release()
 def test_explicit_ledger_flags_override_all_audit_columns_only(self):
  # The existing broad jobs Favorite backend still allows a saved ID. The
  # owner table must not turn that into a public safety claim or expose ID.
  for i,flag in enumerate(("confidential","is_confidential","protected_address","is_protected","address_hidden","hide_address"),1):
   self.seed(i)
   with db.get_conn() as c:
    raw=json.loads(c.execute("SELECT raw_data FROM resource_source_records WHERE resource_id=?",(i,)).fetchone()[0]);raw[flag]=True
    c.execute("UPDATE resource_source_records SET raw_data=? WHERE resource_id=?",(json.dumps(raw),i))
  before=self.path.read_bytes()
  res=self.client.post("/api/v2/control-center/card-audit",headers=self.header)
  self.assertEqual(res.status_code,200,res.text);data=res.json()
  self.assertEqual(data["explicitly_protected_ledger_rows"],6)
  self.assertEqual(data["mapped"],6)
  self.assertEqual(data["backend_crosscheck"]["backend_favorites_map_allowed"],6)
  self.assertEqual(data["backend_crosscheck"]["backend_directions_200"],0)
  self.assertEqual(data["backend_crosscheck"]["backend_directions_404"],6)
  for row in data["rows"]:
   self.assertIsNone(row[0]);self.assertEqual(row[2],"WITHHELD");self.assertEqual(row[4:10],[audit.P]*6)
  # Existing policy and counts are still evaluated separately; no behavior
  # changes to user-facing Favorite/directions APIs.
  fav=self.client.post("/api/v2/resources/favorites-map",json={"ids":[],"pending_ids":list(range(1,7))})
  self.assertEqual({r["id"] for r in fav.json()["resources"]},set(range(1,7)))
  for i in range(1,7):
   self.assertEqual(self.client.post("/api/v2/resources/staging-directions",json={"resource_id":i}).status_code,404)
  self.assertEqual(self.path.read_bytes(),before)
 def test_rate_limit(self):
  self.seed(1)
  with patch.object(audit,"MIN_INTERVAL_SECONDS",30):
   self.assertEqual(self.client.post("/api/v2/control-center/card-audit",headers=self.header).status_code,200)
   denied=self.client.post("/api/v2/control-center/card-audit",headers=self.header)
   self.assertEqual(denied.status_code,429);self.assertGreaterEqual(int(denied.headers["retry-after"]),1)
 def test_legal_exact_fixture_and_backend_equivalence(self):
  p=pathlib.Path(__file__).parent/"fixtures/public_legal_favorites_eight.json"
  rs=json.loads(p.read_text())
  for i,item in enumerate(rs,1):
   row=item["record"];self.seed(i,**{k:v for k,v in row.items() if k!="preview_review"})
  self.seed(9,category="legal") # nonallowlisted public directions, no favorite.
  r=self.client.post("/api/v2/control-center/card-audit",headers=self.header).json()
  self.assertEqual(r["mapped"],9)
  actual=self.client.post("/api/v2/resources/favorites-map",json={"ids":[],"pending_ids":list(range(1,10))}).json()
  self.assertEqual({x["id"] for x in actual["resources"]},set(range(1,9)))
  self.assertEqual([x[4] for x in r["rows"]],[audit.A]*8+[audit.F])
  for i in range(1,10):
   self.assertEqual(self.client.post("/api/v2/resources/staging-directions",json={"resource_id":i}).status_code,200)
   self.assertEqual(r["rows"][i-1][6:9],[audit.A]*3)

 def test_optional_legal_source_family_summary_and_reconciliation(self):
  self.seed(1,category="legal",source_name="U.S. DOJ EOIR Recognized Organizations Roster",source_url="https://www.justice.gov/eoir/media/1398081/dl?inline=")
  self.seed(2,category="legal",source_name="Legal Services Corporation",source_url="https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json",title="603 Legal Aid",state="NH",source_record_id="lsc:NH-1")
  self.seed(3,category="legal",source_name="Legal Aid of West Virginia",source_url="https://legalaidwv.org/about-us/our-locations/")
  self.seed(4,category="legal",source_name="Legal Services Corporation",source_url="https://example.invalid")
  self.seed(5,category="legal",status="published",source_name="QA_SECRET_COMMERCIAL")
  self.seed(6,category="jobs")
  before=self.path.read_bytes()
  data=audit.scan(include_legal_summary=True)
  self.assertEqual(len(data["legal_summary"]),32)
  counts={(x["family"],x["status"],x["cost"]):x["count"] for x in data["legal_summary"]}
  self.assertEqual(sum(counts.values()),5)
  self.assertEqual(counts[("EOIR_RECOGNIZED_NONPROFIT_ROSTER","draft","unknown")],1)
  self.assertEqual(counts[("LSC_PUBLIC_LEGAL_AID_DIRECTORY","draft","free")],1)
  self.assertEqual(counts[("REGIONAL_LEGAL_AID","draft","unknown")],1)
  self.assertEqual(counts[("OTHER_OR_UNKNOWN","draft","unknown")],1)
  self.assertEqual(counts[("OTHER_OR_UNKNOWN","published","unknown")],1)
  self.assertNotIn("QA_SECRET",json.dumps(data["legal_summary"]))
  self.assertNotIn("legal_summary",audit.scan())
  self.assertEqual(self.path.read_bytes(),before)
if __name__=="__main__":unittest.main()
