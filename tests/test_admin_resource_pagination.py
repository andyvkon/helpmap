"""Isolated synthetic admin pagination and original routes compatibility."""
import os,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('ADMIN_TOKEN','synthetic-admin-pagination-only')
from app import db
from app.security import ADMIN_TOKEN
from main import create_app
from fastapi.testclient import TestClient
URL='/api/v2/admin/resources'
HEAD={'X-Admin-Token':ADMIN_TOKEN}
MAX=2**63-1

class AdminResources(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.p=patch.object(db,'DB_PATH',Path(self.tmp.name)/'synthetic.db');self.p.start();self.addCleanup(self.p.stop)
  self.c=TestClient(create_app());self.addCleanup(self.c.close)
 def seed(self,n):
  with db.get_conn() as con:
   con.executemany('INSERT INTO grants(title,summary,status,category,address) VALUES (?,?,?,?,?)', ((f'fixture {i}', 'find me' if i%3==0 else 'other','published' if i%5==0 else 'draft','legal','synthetic street') for i in range(n)))
 def get(self,**q):
  r=self.c.get(URL,params=q,headers=HEAD);self.assertEqual(r.status_code,200);self.assertEqual(r.headers['cache-control'],'no-store');return r
 def test_auth_bounds(self):
  for q in ({},{'status':'published'},{'before':'x'},{'limit':201}):
   for h in ({},{'X-Admin-Token':'wrong'},{'X-HelpMap-Scoped-Token':ADMIN_TOKEN}):
    self.assertEqual(self.c.get(URL,params=q,headers=h).status_code,401)
  for q in ({'before':'0'},{'before':'-1'},{'before':'1.0'},{'before':MAX+1},{'before':10**40},{'limit':0},{'limit':201},{'limit':'x'},{'status':'draft,published'},{'status':'x'},{'q':'x'*201}):
   self.assertEqual(self.c.get(URL,params=q,headers=HEAD).status_code,422,q)
  self.assertEqual(self.c.get(URL,headers=[('X-Admin-Token',ADMIN_TOKEN),('X-Admin-Token',ADMIN_TOKEN)]).status_code,401)
  self.assertEqual(self.get(before=MAX).json()['items'],[])
  with patch.dict(os.environ,{'HELPMAP_PUBLIC_ORIGINS':'https://example.test'}):
   with TestClient(create_app()) as c:
    response=c.get(URL,headers={**HEAD,'Origin':'https://example.test'})
    self.assertEqual(response.status_code,200)
    self.assertNotIn('access-control-allow-origin',response.headers)
    self.assertEqual(response.headers['cache-control'],'no-store')
 def test_traversal_parity_scale(self):
  self.seed(16576)
  for state,q in [('draft',''),('published',''),('draft','find me')]:
   legacy=self.c.get('/api/v2/grants/',params={'include_status':state,'q':q},headers=HEAD).json()
   seen=[]; cursor=None; started=time.perf_counter(); sizes=[]
   while True:
    p={'status':state,'limit':200,'q':q}
    if cursor:p['before']=cursor
    r=self.get(**p);sizes.append(len(r.content));data=r.json()
    self.assertEqual(data['total'],len(legacy));self.assertLessEqual(len(data['items']),200)
    seen.extend(data['items']);cursor=data['next_before']
    if cursor is None:break
   self.assertEqual([int(r['id']) for r in seen],[r['id'] for r in legacy])
   self.assertEqual(len(set(r['id'] for r in seen)),len(seen))
   self.assertEqual(seen,[{k:(str(r[k]) if k=='id' else r[k]) for k in ('id','title','category','address','city','state','zip')} for r in legacy])
   print(f'16,576 fixture {state}/{q or "all"}: {len(seen)} rows {len(sizes)} pages max {max(sizes)} bytes traversal {time.perf_counter()-started:.3f}s')
  self.assertEqual(len(self.c.get('/api/v2/grants/').json()),3316)
  self.assertEqual(self.c.get('/api/v2/grants/?include_status=draft').status_code,401)
 def test_moderation_cursor_reset(self):
  self.seed(20); first=self.get(limit=3).json();cursor=first['next_before']
  for item in first['items']:
   self.assertEqual(self.c.patch(f"/api/v2/grants/{item['id']}/publish",headers=HEAD).status_code,200)
  second=self.get(limit=3,before=cursor).json()
  self.assertTrue(all(int(row['id'])<int(cursor) for row in second['items']))
  refreshed=self.get(limit=3).json()
  self.assertEqual(second['items'],refreshed['items'])
  self.assertEqual(refreshed['total'],first['total']-3)
  item=first['items'][0]['id']
  self.c.patch(f'/api/v2/grants/{item}/unpublish',headers=HEAD)
  self.assertEqual(self.get(limit=3).json()['items'][0]['id'],item)
 def test_large_id_and_100k_first_page(self):
  self.seed(100000)
  for state in ('draft','published'):
   t=time.perf_counter();r=self.get(status=state);print(f'100k {state} first-page: {len(r.content)} bytes {time.perf_counter()-t:.4f}s; total {r.json()["total"]}')
   self.assertEqual(r.json()['total'],80000 if state=='draft' else 20000)
  with db.get_conn() as con:
   con.execute("INSERT INTO grants(id,title,status,category) VALUES (?, 'large id', 'draft', 'legal')",(MAX,))
  r=self.get(limit=1).json();self.assertEqual(r['items'][0]['id'],str(MAX));self.assertEqual(r['next_before'],str(MAX));self.assertLess(int(self.get(before=r['next_before'],limit=1).json()['items'][0]['id']),MAX)
  self.assertEqual(self.c.patch(f'/api/v2/grants/{MAX}/publish',headers=HEAD).status_code,200)
if __name__=='__main__':unittest.main(verbosity=2)
