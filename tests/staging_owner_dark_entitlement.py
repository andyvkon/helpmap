"""One fixed-origin, read-only owner-dark browser entitlement observation.
No page data, screenshot, trace, URL/query, credential or response body output.
No retry, no production, no server/database writes, no map interactions.
"""
import argparse
from collections import Counter
import json
import os
import re
import time
from urllib.parse import urlsplit
from staging_live_smoke import BASE, basic_auth_preflight, release_probe, same_origin

TARGET=BASE+'/web/helpmap/index.html?owner-dark-preview=1&mapStyle=dark'
ASSET_HOST='unpkg.com'
TILE_HOST='tiles.stadiamaps.com'
MAX_STADIA_REQUESTS=90
LEAFLET_PREFIXES=('/leaflet@1.9.4/dist/','/leaflet.markercluster@1.5.3/dist/')


def secure_parts(url):
    try:
        u=urlsplit(url)
        if u.scheme!='https' or u.port not in (None,443) or u.username or u.password:return None
        return u
    except ValueError:return None


def allowed_request(url,method,navigation):
    if method not in ('GET','HEAD','OPTIONS'):return False
    if navigation:return method=='GET' and url==TARGET
    u=secure_parts(url)
    if not u:return False
    if same_origin(url):return True
    if u.hostname==ASSET_HOST:return not u.query and u.path.startswith(LEAFLET_PREFIXES)
    if u.hostname==TILE_HOST:
        # The supplied fixed style has no keys. Refuse all third-party query
        # strings rather than expose a token or newly supplied user parameter.
        return not u.query and u.path.startswith(('/tiles/','/data/','/styles/','/fonts/'))
    return False


def status_bucket(url):
    u=secure_parts(url)
    if not u or u.hostname!=TILE_HOST:return None
    if u.path=='/data/openmaptiles.json':return 'tilejson'
    if u.path.startswith('/data/') and u.path.lower().endswith(('.pbf','.mvt')):return 'vector_tile'
    if u.path.startswith('/tiles/'):return 'raster_tile'
    if u.path.startswith(('/styles/','/fonts/')):return 'vector_asset'
    return 'other_stadia'


def classify(statuses,view,budget_exhausted):
    def ok(bucket):return sum(n for k,n in statuses[bucket].items() if 200<=int(k)<300)>0
    denied=any(int(k) in (401,402,403,429) for b in ('tilejson','vector_tile','vector_asset') for k in statuses[b])
    if (view.get('active') and not view.get('raster') and view.get('canvas') and ok('tilejson') and ok('vector_tile')):
        return 'VECTOR_ACTIVE_REAL_TILE'
    if denied and view.get('raster') and not view.get('active') and not view.get('canvas'):
        return 'VECTOR_DENIED_RASTER_FALLBACK'
    if budget_exhausted:return 'INCONCLUSIVE_REQUEST_CAP'
    if view.get('raster') and not view.get('active') and not view.get('canvas'):
        return 'INCONCLUSIVE_RASTER_FALLBACK'
    return 'INCONCLUSIVE_RENDER_STATE'


def observe(user,password):
    from playwright.sync_api import sync_playwright
    buckets={k:Counter() for k in ('tilejson','vector_tile','vector_asset','raster_tile','other_stadia')}
    requested=0; budget_exhausted=False;page_errors=0;blocked=0;view={};http=None;csp=0
    with sync_playwright() as pw:
        browser=pw.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        try:
            context=browser.new_context(viewport={'width':390,'height':844},locale='en-US',service_workers='block',http_credentials={'username':user,'password':password,'origin':BASE})
            try:
                def route(r):
                    nonlocal requested,budget_exhausted,blocked
                    req=r.request
                    if not allowed_request(req.url,req.method,req.is_navigation_request()):
                        blocked+=1;return r.abort()
                    if status_bucket(req.url):
                        if requested>=MAX_STADIA_REQUESTS:
                            budget_exhausted=True;blocked+=1;return r.abort()
                        requested+=1
                    return r.continue_()
                def response(r):
                    bucket=status_bucket(r.url)
                    if bucket:buckets[bucket][str(r.status)]+=1
                def page_error(_):
                    nonlocal page_errors
                    page_errors+=1
                context.route('**/*',route);context.on('response',response)
                page=context.new_page();page.on('pageerror',page_error)
                page.add_init_script("window.__ownerDarkCspCount=0;document.addEventListener('securitypolicyviolation',()=>window.__ownerDarkCspCount++);")
                resp=page.goto(TARGET,wait_until='domcontentloaded',timeout=20000)
                http=resp.status if resp else None
                if http!=200 or page.url!=TARGET:raise RuntimeError('fixed navigation not available')
                end=time.monotonic()+22
                while time.monotonic()<end:
                    view=page.evaluate("""()=>({active:document.getElementById('map')?.dataset.ownerDarkPreview==='active',raster:typeof map!=='undefined'&&typeof baseTiles!=='undefined'&&map.hasLayer(baseTiles),canvas:!!document.querySelector('#map .maplibregl-canvas')})""")
                    result=classify(buckets,view,budget_exhausted)
                    if result in ('VECTOR_ACTIVE_REAL_TILE','VECTOR_DENIED_RASTER_FALLBACK'):
                        # Short bounded settle; no redraw or repeat navigation.
                        page.wait_for_timeout(350)
                        view=page.evaluate("""()=>({active:document.getElementById('map')?.dataset.ownerDarkPreview==='active',raster:typeof map!=='undefined'&&typeof baseTiles!=='undefined'&&map.hasLayer(baseTiles),canvas:!!document.querySelector('#map .maplibregl-canvas')})""")
                        break
                    page.wait_for_timeout(200)
                csp=page.evaluate('window.__ownerDarkCspCount||0')
            finally:context.close()
        finally:browser.close()
    return {'status':classify(buckets,view,budget_exhausted),'staging_http':http,'render':view,'http_status_counts':{k:dict(v) for k,v in buckets.items()},'stadia_request_count':requested,'cap_reached':budget_exhausted,'blocked_requests':blocked,'page_error_count':page_errors,'csp_violation_count':csp}


def main():
    p=argparse.ArgumentParser();p.add_argument('--expected-revision',required=True);a=p.parse_args()
    if not re.fullmatch('[a-f0-9]{40}',a.expected_revision):print('OWNER_DARK BLOCKED: invalid revision');return 2
    user=os.environ.get('STAGING_QA_USERNAME');password=os.environ.get('STAGING_QA_PASSWORD')
    if not user or not password:print('OWNER_DARK BLOCKED: auth not configured');return 2
    if basic_auth_preflight(user,password)['status']!=200:print('OWNER_DARK BLOCKED: staging auth/transport');return 3
    if release_probe(user,password)!=a.expected_revision:print('OWNER_DARK BLOCKED: revision mismatch');return 4
    try:result=observe(user,password)
    except Exception as exc:
        print('OWNER_DARK '+json.dumps({'status':'INCONCLUSIVE_BROWSER','exception_type':type(exc).__name__}));return 5
    if release_probe(user,password)!=a.expected_revision:
        print('OWNER_DARK BLOCKED: release changed');return 4
    result['revision']=a.expected_revision
    print('OWNER_DARK '+json.dumps(result,sort_keys=True,separators=(',',':')),flush=True)
    return 0 if result['status'] in ('VECTOR_ACTIVE_REAL_TILE','VECTOR_DENIED_RASTER_FALLBACK') else 5


if __name__=='__main__':raise SystemExit(main())
