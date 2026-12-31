"""Offline exact map-theme entry fragment, real Leaflet/MapLibre assets and synthetic tiles.
No external requests, no live staging, no authentication, no claim of actual tile access.
"""
import argparse,hashlib,json,mimetypes,struct,zlib
from tempfile import TemporaryDirectory
from urllib.request import build_opener, ProxyHandler
from mobile_layout_check import start_local_app
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser();p.add_argument('--engine',choices=['chromium','webkit'],default='chromium');p.add_argument('--leaflet-cache',type=Path,required=True);p.add_argument('--chromium-executable');a=p.parse_args()
ROOT=Path(__file__).resolve().parents[1]; WEB=ROOT/'web/helpmap'; assets=WEB/'owner-dark-preview'
for name,sha in [('leaflet.js','db49d009c841f5ca34a888c96511ae936fd9f5533e90d8b2c4d57596f4e5641a'),('leaflet.css','a7837102824184820dfa198d1ebcd109ff6d0ff9a2672a074b9a1b4d147d04c6')]:
 assert hashlib.sha256((a.leaflet_cache/name).read_bytes()).hexdigest()==sha
style=(assets/'style.json').read_bytes();assert hashlib.sha256(style).hexdigest()=='ea47c012fa16394be79e962354cbe144ea701ed23caf02adc284ee6bd04b8dc1';layers=json.loads(style)['layers'];assert len(layers)==53
source=(WEB/'index.html').read_text();fragment=source.split('    const BASEMAP_DARK =',1)[1].split('    // Keep clustering available',1)[0];fragment='    const BASEMAP_DARK ='+fragment
html='''<!doctype html><html data-hm-theme="dark"><head><meta name="theme-color"><link rel="stylesheet" href="/leaflet.css"><style>#map{height:400px;width:650px}</style></head><body><div id="map"></div><button id="themeToggle"><span id="themeToggleText"></span></button><select id="mapBasemap"><option>dark</option><option>light</option></select><script src="/leaflet.js"></script><script>const STAGING_PREVIEW=location.hostname==='staging.myhelpmap.com';const t=x=>x;const map=L.map('map').setView([41.9,-87.6],5);let searchFootprint=null;''' + fragment + '''</script></body></html>'''
def png_chunk(kind,data):
 return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
png=b'\x89PNG\r\n\x1a\n'+png_chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,6,0,0,0))+png_chunk(b'IDAT',zlib.compress(b'\x00\x00\x00\x00\x00'))+png_chunk(b'IEND',b'')
# Exercise real FastAPI static mount against isolated loopback DB first. No proxy.
with TemporaryDirectory() as temp:
 server,thread,base=start_local_app(Path(temp)/'isolated.sqlite')
 try:
  opener=build_opener(ProxyHandler({}))
  for f in [WEB/'owner-dark-preview.js',assets/'style.json',assets/'maplibre-gl-csp.js',assets/'maplibre-gl-csp-worker.js',assets/'maplibre-gl.css',assets/'leaflet-maplibre-gl.js']:
   endpoint=base+'/web/helpmap/'+str(f.relative_to(WEB))
   with opener.open(endpoint,timeout=10) as response:
    assert response.status==200 and response.read()==f.read_bytes(),f
    assert response.headers.get('X-Content-Type-Options')=='nosniff'
    expected={'.js':('application/javascript','text/javascript'),'.json':('application/json',),'.css':('text/css',)}[f.suffix]
    assert response.headers.get_content_type() in expected,(f,response.headers.get_content_type())
  with opener.open(base+'/web/helpmap/index.html',timeout=10) as response:
   assert response.status==200 and response.read()==(WEB/'index.html').read_bytes()
   csp=response.headers.get('Content-Security-Policy')
  print('PASS exact FastAPI loopback map and six optional assets',flush=True)
 finally:
  server.should_exit=True;thread.join(timeout=10)

with sync_playwright() as pw:
 opts={'headless':True}
 if a.engine=='chromium':
  opts['args']=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']
  if a.chromium_executable:opts['executable_path']=a.chromium_executable
 browser=getattr(pw,a.engine).launch(**opts)
 for scenario in ['default','production','opt-in','style-error','race']:
  ctx=browser.new_context(service_workers='block',viewport={'width':700,'height':750});requests=[]; errors=[]
  origin='https://myhelpmap.com' if scenario=='production' else 'https://staging.myhelpmap.com'
  def route(r):
   u=urlparse(r.request.url);path=u.path;requests.append((u.netloc,path))
   if u.netloc=='tiles.stadiamaps.com':
    if path.endswith('/openmaptiles.json'):return r.fulfill(json={'tilejson':'2.2.0','tiles':['https://tiles.stadiamaps.com/test/{z}/{x}/{y}.pbf'],'minzoom':0,'maxzoom':14,'vector_layers':[{'id':i,'fields':{}} for i in sorted({x['source-layer'] for x in layers if 'source-layer' in x})]},headers={'Access-Control-Allow-Origin':'*'})
    if path.endswith('.pbf'):return r.fulfill(status=200,body=b'',content_type='application/x-protobuf',headers={'Access-Control-Allow-Origin':'*'})
    if path.endswith('.json'):return r.fulfill(json={},headers={'Access-Control-Allow-Origin':'*'})
    if path.endswith('.png'):return r.fulfill(body=png,content_type='image/png',headers={'Access-Control-Allow-Origin':'*'})
    return r.abort()
   if u.netloc!=urlparse(origin).netloc:return r.abort()
   if path=='/web/helpmap/index.html':return r.fulfill(body=html,content_type='text/html',headers={'Content-Security-Policy':csp} if csp else {})
   if path in ('/leaflet.js','/leaflet.css'):return r.fulfill(path=a.leaflet_cache/path[1:])
   if path=='/web/helpmap/owner-dark-preview.js':return r.fulfill(path=WEB/'owner-dark-preview.js',content_type='application/javascript')
   if path.startswith('/web/helpmap/owner-dark-preview/'):
    if scenario=='style-error' and path.endswith('/style.json'):return r.fulfill(status=403,body='fixture forbidden')
    f=assets/path.rsplit('/',1)[-1]
    if f.is_file():return r.fulfill(path=f,content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
   return r.fulfill(status=404,body='fixture absent')
  ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
  query='' if scenario=='default' else '?owner-dark-preview=1&mapStyle=dark';page.goto(origin+'/web/helpmap/index.html'+query,wait_until='domcontentloaded')
  page.wait_for_function("typeof baseTiles!=='undefined'")
  if scenario=='production':
   assert not any('owner-dark-preview' in p for _,p in requests if p!='/web/helpmap/index.html');assert page.evaluate('map.hasLayer(baseTiles)')
  elif scenario=='race':
   page.locator('#themeToggle').click();page.wait_for_timeout(2000);assert page.evaluate('map.hasLayer(baseTiles)&&baseTiles._url.includes("alidade_bright")');assert page.locator('#map').get_attribute('data-owner-dark-preview') is None
  elif scenario=='style-error':
   page.wait_for_timeout(5000);assert page.evaluate('map.hasLayer(baseTiles)');assert page.locator('#map').get_attribute('data-owner-dark-preview') is None
  else:
   page.wait_for_function("document.getElementById('map').dataset.ownerDarkPreview==='active'",timeout=25000)
   assert not page.evaluate('map.hasLayer(baseTiles)');assert any(p.endswith('/style.json') for _,p in requests);assert any(p.endswith('/maplibre-gl-csp-worker.js') for _,p in requests);assert 'Stadia Maps' in page.locator('.leaflet-control-attribution').inner_text();assert 'OpenStreetMap' in page.locator('.leaflet-control-attribution').inner_text()
   assert page.locator('.maplibregl-canvas').count()==1;page.locator('#themeToggle').click();page.wait_for_function('map.hasLayer(baseTiles)&&baseTiles._url.includes("alidade_bright")');assert page.locator('.maplibregl-canvas').count()==0
   page.locator('#themeToggle').click();assert page.evaluate('map.hasLayer(baseTiles)&&baseTiles._url.includes("alidade_smooth_dark")');assert 'mapStyle' not in page.url
   page.wait_for_function("document.getElementById('map').dataset.ownerDarkPreview==='active'",timeout=25000)
  assert not errors, (scenario,errors)
  print('PASS',a.engine,scenario,flush=True);ctx.close()
 browser.close()
