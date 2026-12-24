import unittest,json
from radius_coverage import parse,collect,PRIORITY
def anchor():return {'state':'IL','label':'Fixture','zcta':'60074','lat':42,'lng':-88}
def response(total=3):
 return {'total':total,'truncated':total>1,'area_counts':{'total':total,'matched':total,'categories':{p:total if p=='jobs' else 0 for p in PRIORITY}},'resources':[{'address':'PRIVATE_ADDRESS_SENTINEL','id':123}] if total else []}
class Test(unittest.TestCase):
 def test_exact_counts(self):
  r=collect([anchor()],lambda a,t:response());self.assertEqual(r['anchors'][0]['mapped'],3);self.assertEqual(r['zero_cells'],14);self.assertEqual(r['red_cells_below_10'],15);self.assertNotIn('PRIVATE_ADDRESS_SENTINEL',json.dumps(r));self.assertNotIn('"id"',json.dumps(r))
 def test_zero(self):
  r=collect([anchor()],lambda a,t:response(0));self.assertEqual(r['zero_cells'],15);self.assertEqual(r['anchors_measured'],1)
 def test_failure_not_zero(self):
  r=collect([anchor()],lambda a,t:{});self.assertEqual(r['anchors_measured'],0);self.assertEqual(r['zero_cells'],0);self.assertEqual(len(r['failed']),1)
 def test_wrong_total(self):
  d=response();d['area_counts']['matched']=2
  with self.assertRaises(ValueError):parse(d)
 def test_limit(self):
  d=response();d['resources']=[]
  with self.assertRaises(ValueError):parse(d)
 def test_invalid_category(self):
  d=response();d['area_counts']['categories']['jobs']=True
  with self.assertRaises(ValueError):parse(d)
 def test_time_budget(self):
  r=collect([anchor()],lambda a,t:response(),seconds=0);self.assertEqual(r['failed'][0]['reason'],'time_budget')

class RealScopeFixture(unittest.TestCase):
 def test_real_nearby_scope_aggregate(self):
  import os,tempfile
  from pathlib import Path
  from fastapi import FastAPI
  from fastapi.testclient import TestClient
  os.environ.setdefault('ADMIN_TOKEN','isolated-ci-test-key')
  from app import db,staging_review_import,staging_preview
  from app.nearby_resources import router
  with tempfile.TemporaryDirectory() as temp:
   old=(db.DB_PATH,staging_review_import.STAGING_DB,staging_preview.DATA)
   try:
    p=Path(temp);db.DB_PATH=p/'test.sqlite';staging_review_import.STAGING_DB=db.DB_PATH;staging_preview.DATA=p/'guard';staging_preview.DATA.mkdir()
    for name in ('approved_draft_fingerprints.txt','withdrawn_draft_fingerprints.txt'):(staging_preview.DATA/name).write_text('')
    db.init_db()
    with db.get_conn() as c:
     for title,cat,status,lat,lon,ledger,withdrawn in [
       ('Published job','jobs','published',42,-88,False,False),
       ('Pending job','jobs','draft',42.01,-88,True,False),
       ('Pending food','food','draft',42.02,-88,True,False),
       ('Unapproved food','food','draft',42.02,-88,False,False),
       ('Withdrawn food','food','draft',42.02,-88,True,True),
       ('Sensitive domestic violence','domestic-violence','draft',42.02,-88,True,False),
       ('Beyond radius','jobs','published',44,-88,False,False)]:
      rid=c.execute('INSERT INTO grants(title,category,status,lat,lng,state,source_name,source_record_id) VALUES(?,?,?,?,?,?,?,?)',(title,cat,status,lat,lon,'IL','test',title)).lastrowid
      if ledger:c.execute('INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)',(rid,'test',title,'{"preview_review":"REVIEW_ONLY_RELEASE_PENDING"}'))
      if withdrawn:(staging_preview.DATA/'withdrawn_draft_fingerprints.txt').write_text(staging_preview.identity(c.execute('SELECT * FROM grants WHERE id=?',(rid,)).fetchone())+'\n')
     c.commit()
    app=FastAPI();app.include_router(router);client=TestClient(app)
    def fetch(a,t):
     r=client.get('/v2/resources/nearby',params={'lat':a['lat'],'lng':a['lng'],'radius':50,'limit':1,'include_pending':'true'})
     self.assertEqual(r.status_code,200);return r.json()
    out=collect([anchor()],fetch)
    self.assertEqual(out['anchors_measured'],1);counts=out['anchors'][0]['categories']
    self.assertEqual(out['anchors'][0]['mapped'],3);self.assertEqual(counts['jobs'],2);self.assertEqual(counts['food'],1);self.assertEqual(counts['domestic-violence'],0)
    self.assertNotIn('Published job',json.dumps(out))
   finally:db.DB_PATH,staging_review_import.STAGING_DB,staging_preview.DATA=old

if __name__=='__main__':unittest.main()
