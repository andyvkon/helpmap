"""Synthetic transport tests only; never hits real Staging."""
import importlib.util,pathlib,unittest,threading,collections
spec=importlib.util.spec_from_file_location('audit',pathlib.Path(__file__).with_name('staging_free_card_audit.py'));a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
class Fake:
 def __init__(self,n=501,bad_page=False,changed=False,err=None):
  self.n=n;self.bad_page=bad_page;self.changed=changed;self.err=err;self.calls=[];self.summary=0;self.lock=threading.Lock()
  self.rows=[dict(id=i,status='draft' if i%2 else 'published',category='legal',title='Test public service',address='1 Test Ave',city='Test',state='IN',zip='12345',source_name='Test',source_url='https://example.org/',source_record_id='id'+str(i)) for i in range(1,n+1)]
 def read(self,p,body=None,**kw):
  from urllib.parse import parse_qs,urlsplit
  with self.lock:self.calls.append((p,body))
  q=parse_qs(urlsplit(p).query)
  if p.startswith('api/v2/resources/state-coverage?'):
   if 'state' not in q:
    self.summary+=1;n=self.n+(1 if self.changed and self.summary>1 else 0)
    return 200,{'states':[{'state':'IN','count':n}] if n else [],'cost_counts':{'all':n,'free':n,'unknown':0,'paid':0,'copay':0}}
   o=int(q['offset'][0]);r=self.rows[o:o+500]
   return 200,{'total':self.n+(1 if self.bad_page else 0),'offset':o,'resources':r}
  if 'favorites-map' in p:
   ids=body['ids']+body['pending_ids'];assert len(ids)<=40
   assert all(self.rows[i-1]['status']=='published' for i in body['ids']);assert all(self.rows[i-1]['status']=='draft' for i in body['pending_ids'])
   return 200,{'resources':[self.rows[i-1] for i in ids if i!=1]}
  if 'staging-directions' in p:
   i=body['resource_id'];assert self.rows[i-1]['status']=='draft'
   if self.err:raise a.AuditError(self.err)
   return (404,None) if i==1 else (200,{'id':i,'status':'draft'})
  raise AssertionError('unexpected path')
class T(unittest.TestCase):
 def test_501_pagination_bounds_and_public_draft(self):
  f=Fake();rows,part=a.collect(f)
  self.assertEqual(len(rows),part['free']);self.assertEqual(part['free'],501)
  self.assertEqual(sum(x['direction_status']==404 for x in rows),1)
  self.assertEqual(sum(x['map_ok'] for x in rows),500)
  self.assertEqual(sum('staging-directions' in p for p,b in f.calls),251)
  self.assertEqual(sum('favorites-map' in p for p,b in f.calls),13)
 def test_page_change(self):
  with self.assertRaisesRegex(a.AuditError,'NONATOMIC_PAGE_COUNT'):a.collect(Fake(bad_page=True))
 def test_end_change(self):
  with self.assertRaisesRegex(a.AuditError,'NONATOMIC_POPULATION_CHANGED'):a.collect(Fake(n=3,changed=True))
 def test_401_stop_no_retry(self):
  f=Fake(n=7,err='HTTP_401')
  with self.assertRaisesRegex(a.AuditError,'HTTP_401'):a.collect(f)
  self.assertLessEqual(sum('staging-directions' in p for p,b in f.calls),2)
 def test_zero(self):
  rows,part=a.collect(Fake(n=0));self.assertEqual(rows,[]);self.assertEqual(part['free'],0)
 def test_offhost_guard(self):
  # Host guard runs before any network API.
  import subprocess,sys
  q=subprocess.run([sys.executable,str(pathlib.Path(a.__file__)),'--staging-loopback-only','--expected-head','a'*40],capture_output=True,text=True)
  self.assertEqual(q.returncode,2);self.assertIn('NOT_AUTHORIZED_STAGING_CONTEXT',q.stdout)
if __name__=='__main__':unittest.main()
