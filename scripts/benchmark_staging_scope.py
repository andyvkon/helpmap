"""Benchmark actual pending-scope HTTP entrypoints on disposable synthetic DB."""
import argparse,hashlib,json,os,random,re,statistics,sys,tempfile
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
os.environ['ADMIN_TOKEN']='synthetic-only-benchmark'
from app import db,staging_preview as preview,staging_review_import as intake
from main import app
sys.path.insert(0,str(ROOT/'tests'))
from test_staging_scope_fingerprint import original

CASES={
 'nearby':('/api/v2/resources/nearby',{'lat':42,'lng':-88,'radius':10,'limit':100,'include_pending':True}),
 'state_coverage':('/api/v2/resources/state-coverage',{'state':'IL','limit':100,'include_pending':True}),
 'statistics':('/api/v2/statistics',{'scope':'staging'}),
}
def seed(path,root,n):
 db.init_db();rng=random.Random(2152)
 with db.get_conn() as c:
  for i in range(n):
   status='published' if i%31==0 else 'draft'
   state,lat,lng=('IL',42+rng.uniform(-.10,.10),-88+rng.uniform(-.15,.15)) if i%20==0 else ('TX',30+rng.uniform(-3,3),-97+rng.uniform(-3,3))
   cate=('food','jobs','education','legal','wic')[i%5]
   row=(f'Synthetic provider {i}',cate,status,lat,lng,'Fixture registry',str(i),f'{i+1} Synthetic St','Fixture City',state,'60000' if state=='IL' else '75000','https://example.invalid/fixtures')
   g=c.execute('INSERT INTO grants(title,category,status,lat,lng,source_name,source_record_id,address,city,state,zip,source_url) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',row)
   if status=='draft' and i%50:
    c.execute('INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)',(g.lastrowid,'Fixture registry',str(i),'{"preview_review":"REVIEW_ONLY_RELEASE_PENDING"}'))
  rows=c.execute("SELECT * FROM grants WHERE status='draft' ORDER BY id LIMIT 4").fetchall()
 (root/'approved_draft_fingerprints.txt').write_text('\n'.join(original(r) for r in rows[:2])+'\n')
 (root/'withdrawn_draft_fingerprints.txt').write_text(original(rows[2])+'\n')
def run(n,repeats):
 with tempfile.TemporaryDirectory() as d:
  root=Path(d);path=root/'synthetic.sqlite'
  with patch.object(db,'DB_PATH',path),patch.object(intake,'STAGING_DB',path),patch.object(preview,'DATA',root):
   seed(path,root,n);client=TestClient(app)
   result={}
   cached_fn=preview.identity
   for variant,fn in (('before',original),('after',cached_fn)):
    result[variant]={}
    with patch.object(preview,'identity',fn):
     for name,(url,params) in CASES.items():
      samples=[];response_hashes=set()
      for _ in range(repeats+1):
       t=perf_counter_ns();r=client.get(url,params=params);samples.append((perf_counter_ns()-t)/1e6);r.raise_for_status();response_hashes.add(hashlib.sha256(r.content).hexdigest())
      assert len(response_hashes)==1
      result[variant][name]={'first_request_ms':round(samples[0],2),'warm_p50_ms':round(statistics.median(samples[1:]),2),'warm_max_ms':round(max(samples[1:]),2),'response_sha256':response_hashes.pop(),'bytes':len(r.content)}
   for name in CASES:assert result['before'][name]['response_sha256']==result['after'][name]['response_sha256']
   result['fixture_rows']=n;result['repetitions']=repeats;return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--rows',type=int,nargs='+',default=[16000,50000]);p.add_argument('--repeats',type=int,default=5);a=p.parse_args();print(json.dumps([run(n,a.repeats) for n in a.rows],indent=2))
