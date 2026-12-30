"""Authorized fixed-loopback Free card read-only audit. No secrets, raw logs or DB writes."""
import argparse,collections,concurrent.futures,datetime,hashlib,json,os,pathlib,pwd,re,shutil,statistics,subprocess,sys,time,urllib.error,urllib.parse,urllib.request
APP=pathlib.Path('/srv/helpmap-staging/app')
BASE='http://127.0.0.1:8001/'
STATES=set('AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split())
STATIC=('index.html','favorites.js','resource-link.js','opening-hours.js')
MAX_FREE=2000; MAX_REQUESTS=2300; MAX_BYTES=5_000_000; DEADLINE=240
class AuditError(Exception):
 def __init__(self,code):self.code=code
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
class Loopback:
 def __init__(self):
  from threading import Lock
  self.lock=Lock();self.calls=0;self.deadline=time.monotonic()+DEADLINE
  self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
 def read(self,path,body=None,raw=False,allow404=False):
  if not path.startswith(('api/v2/resources/','web/helpmap/')):raise AuditError('ROUTE_DENIED')
  if path.startswith('api/v2/resources/') and path.split('?')[0] not in {'api/v2/resources/state-coverage','api/v2/resources/staging-directions','api/v2/resources/favorites-map'}:raise AuditError('ROUTE_DENIED')
  with self.lock:
   if self.calls>=MAX_REQUESTS or time.monotonic()>=self.deadline:raise AuditError('BOUNDED_DEADLINE')
   self.calls+=1
  request=urllib.request.Request(BASE+path,data=json.dumps(body,separators=(',',':')).encode() if body is not None else None,headers={'Content-Type':'application/json','Accept':'application/json','Cache-Control':'no-store'} if body is not None else {'Cache-Control':'no-store'},method='POST' if body is not None else 'GET')
  try:
   with self.opener.open(request,timeout=min(5,max(.1,self.deadline-time.monotonic()))) as res:
    if res.status!=200:raise AuditError('HTTP_'+str(res.status))
    buf=res.read(MAX_BYTES+1)
    if len(buf)>MAX_BYTES:raise AuditError('RESPONSE_SIZE_BOUND')
    return (200,buf if raw else json.loads(buf))
  except urllib.error.HTTPError as e:
   if e.code==404 and allow404:return 404,None
   raise AuditError('HTTP_'+str(e.code)) from None
  except (urllib.error.URLError,TimeoutError,ValueError):raise AuditError('CONNECTION_OR_FORMAT') from None
def check(ok,code='RESPONSE_CONTRACT'):
 if not ok:raise AuditError(code)
def git_head(app):
 p=subprocess.run(['git','rev-parse','HEAD'],cwd=app,text=True,capture_output=True,timeout=5)
 check(p.returncode==0,'REVISION_UNAVAILABLE')
 return p.stdout.strip()
def summary(api):
 _,d=api.read('api/v2/resources/state-coverage?include_pending=true&include_cost_counts=true&service_cost=free')
 part=d['cost_counts'];check(set(part)=={'all','free','unknown','paid','copay'} and all(type(x) is int and x>=0 for x in part.values()))
 check(part['all']==sum(v for k,v in part.items() if k!='all'))
 s={r['state']:r['count'] for r in d['states']};check(len(s)==len(d['states']) and set(s)<=STATES and all(type(v) is int and v>0 for v in s.values()))
 check(sum(s.values())==part['free']<=MAX_FREE,'FREE_POPULATION_BOUND_OR_COUNT_MISMATCH')
 return s,part
def identity(r):
 return tuple(r.get(k) for k in ('id','status','category','title','address','city','state','zip','source_name','source_url','source_record_id'))
def collect(api):
 states,part=summary(api);rows={}
 for state,n in sorted(states.items()):
  for off in range(0,n,500):
   _,d=api.read(f'api/v2/resources/state-coverage?include_pending=true&include_cost_counts=true&service_cost=free&state={state}&limit=500&offset={off}')
   ar=d['resources'];check(d['total']==n and d['offset']==off and len(ar)==min(500,n-off),'NONATOMIC_PAGE_COUNT')
   for r in ar:
    i=r.get('id');check(type(i) is int and 1<=i<=2**53-1 and i not in rows and r.get('status') in {'draft','published'} and str(r.get('state','')).strip().upper()==state)
    rows[i]={'row':r,'proof':None,'direction_status':None,'map_ok':False,'map_identity_mismatch':False}
 check(len(rows)==part['free'],'DUPLICATE_OR_MISSING_IDS')
 # Request only already-visible rows. Actual favorites lookup endpoint max40.
 ids=list(rows)
 for off in range(0,len(ids),40):
  batch=ids[off:off+40];draft=[i for i in batch if rows[i]['row']['status']=='draft'];pub=[i for i in batch if i not in draft]
  _,d=api.read('api/v2/resources/favorites-map',{'ids':pub,'pending_ids':draft})
  seen=set()
  for r in d['resources']:
   i=r.get('id');check(i in batch and i not in seen);seen.add(i)
   same=identity(r)==identity(rows[i]['row']);rows[i]['map_ok']=same;rows[i]['map_identity_mismatch']=not same
 # Two read-only requests at most in-flight, each already visible draft ID.
 def directions(i):
  code,proof=api.read('api/v2/resources/staging-directions',{'resource_id':i},allow404=True)
  if code==200:check(proof.get('id')==i and proof.get('status')=='draft','BAD_DIRECTION_PROOF')
  return i,code,proof
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  # Bounded chunks avoid queuing thousands of requests, stop first failure.
  drafts=[i for i in ids if rows[i]['row']['status']=='draft']
  for off in range(0,len(drafts),2):
   for i,code,proof in pool.map(directions,drafts[off:off+2]):
    rows[i]['proof']=proof;rows[i]['direction_status']=code
 # Only post-check counts; HTTP records are not an atomic DB snapshot.
 post,post_part=summary(api);check(post==states and post_part==part,'NONATOMIC_POPULATION_CHANGED')
 return list(rows.values()),part
def timing(api):
 # Real loopback API—not browser/UI latency. Exactly three lightweight trials
 # of one existing small page. No extra directions, no network outside loopback.
 t=[]
 for _ in range(3):
  st=time.monotonic();api.read('api/v2/resources/state-coverage?include_pending=true&service_cost=free&state=IN&limit=1');t.append(round((time.monotonic()-st)*1000,1))
 return {'label':'loopback HTTP API only; not real UI browser performance','trials_ms':t,'median_ms':statistics.median(t)}
def main():
 a=argparse.ArgumentParser();a.add_argument('--staging-loopback-only',action='store_true',required=True);a.add_argument('--expected-head',required=True);q=a.parse_args()
 check(re.fullmatch('[a-f0-9]{40}',q.expected_head) is not None and os.geteuid()!=0 and pwd.getpwuid(os.geteuid()).pw_name=='helpmap-deploy' and pathlib.Path.cwd().resolve()==APP and APP.resolve()==APP,'NOT_AUTHORIZED_STAGING_CONTEXT')
 check(git_head(APP)==q.expected_head,'REVISION_CHANGED')
 node=shutil.which('node') or shutil.which('nodejs')
 api=Loopback(); start=time.monotonic(); static={}
 for f in STATIC:
  path=APP/'web/helpmap'/f;check(path.resolve()==path and path.is_file(),'STATIC_PATH_MISMATCH')
  _,served=api.read('web/helpmap/'+f,raw=True)
  check(hashlib.sha256(served).digest()==hashlib.sha256(path.read_bytes()).digest(),'SERVED_STATIC_MISMATCH')
  static[f]=hashlib.sha256(served).hexdigest()
 rows,part=collect(api);latency=timing(api);check(git_head(APP)==q.expected_head,'REVISION_CHANGED')
 # Real server routes still provide useful exhaustive evidence if Node is
 # absent. Never claim a live frontend control count without exact JS.
 if node is None:
  counts={'audited_server_rows':len(rows),'favorites_map_returned':sum(r['map_ok'] for r in rows),'favorites_map_identity_changed':sum(r['map_identity_mismatch'] for r in rows),'draft_direction_200':sum(r['direction_status']==200 for r in rows),'draft_direction_404':sum(r['direction_status']==404 for r in rows),'published_rows':sum(r['row']['status']=='published' for r in rows)}
  print(json.dumps(dict(status='PARTIAL_SERVER_ONLY_NODE_MISSING',commit=q.expected_head,price_partition=part,elapsed_ms=round((time.monotonic()-start)*1000),requests=api.calls,counts=counts,api_performance=latency,full_live_client_claim=False),separators=(',',':')))
  return
 # Never serialize addresses to disk or logs; transfer only in memory to local Node.
 packet={'rows':rows,'expected':len(rows),'static':static,'now':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 result=subprocess.run([node,str(APP/'tests/staging_free_card_audit.cjs'),str(APP)],input=json.dumps(packet,ensure_ascii=False),encoding='utf-8',capture_output=True,timeout=20,check=False)
 check(result.returncode==0,'EXACT_JS_CONTRACT_FAILED');out=json.loads(result.stdout)
 check(out['counts']['audited']==part['free'],'CONTRACT_COUNT_MISMATCH')
 digest=hashlib.sha256(json.dumps(sorted(r['row']['id'] for r in rows),separators=(',',':')).encode()).hexdigest()
 # Output exclusively metrics, sanitized reason codes, hashes of proven public identities.
 report=dict(status='COMPLETE_NONATOMIC_STABLE_COUNTS',commit=q.expected_head,price_partition=part,population_id_set_sha256=digest,elapsed_ms=round((time.monotonic()-start)*1000),requests=api.calls,static_sha256=static,api_performance=latency,**out)
 print(json.dumps(report,separators=(',',':')))
if __name__=='__main__':
 try:main()
 except AuditError as e:print(json.dumps({'status':'INCOMPLETE','reason':e.code,'full_live_claim':False},separators=(',',':')));sys.exit(2)
 except Exception:print('{"status":"INCOMPLETE","reason":"UNEXPECTED_AUDIT_ERROR","full_live_claim":false}');sys.exit(2)
