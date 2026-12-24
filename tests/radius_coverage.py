"""Read-only Staging operator aggregate; no resource details ever written."""
import argparse,datetime,json,math,time,urllib.parse,urllib.request
from pathlib import Path
BASE='http://127.0.0.1:8001/api/v2/resources/nearby'
PRIORITY=tuple('jobs education legal tax-preparation food emergency-shelter rental-assistance utility snap wic clothing financial dental refugee domestic-violence'.split())
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('Unexpected local redirect')
def request(anchor,timeout):
    query=urllib.parse.urlencode({'lat':anchor['lat'],'lng':anchor['lng'],'radius':50,'include_pending':'true','limit':1})
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(BASE+'?'+query,timeout=timeout) as response:
        if response.status!=200: raise ValueError('Non-success response')
        return json.loads(response.read(2_000_000))
def parse(raw):
    total=raw['total'];area=raw['area_counts'];categories=area['categories']
    if type(total) is not int or total<0 or area['total']!=total or area['matched']!=total:raise ValueError('Counter mismatch')
    if len(raw['resources'])!=min(1,total) or raw['truncated']!=(total>1):raise ValueError('Unexpected marker limit')
    out={}
    for p in PRIORITY:
        n=categories[p]
        if type(n) is not int or not 0<=n<=total:raise ValueError('Invalid category count')
        out[p]=n
    return {'mapped':total,'categories':out}
def collect(anchors,fetch=request,seconds=90):
    started=time.monotonic();out=[];failed=[];begin=datetime.datetime.now(datetime.timezone.utc).isoformat()
    for anchor in anchors:
        ident={k:anchor[k] for k in ('state','label','zcta')}
        remain=seconds-(time.monotonic()-started)
        if remain<=0:
            failed.append({**ident,'reason':'time_budget'});continue
        try: counts=parse(fetch(anchor,min(5,remain)))
        except Exception:
            failed.append({**ident,'reason':'query_or_validation_failed'});continue
        out.append({**ident,**counts})
    sums=[v for r in out for v in r['categories'].values()]
    return {'scope':'Staging pending + published as allowed by existing nearby endpoint','radius_miles':50,'center_definition':'Census ZCTA representative point, not exact address/ZIP search','start_utc':begin,'end_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'anchors_requested':len(anchors),'anchors_measured':len(out),'failed':failed,'anchors':out,'per_category_cells':len(sums),'zero_cells':sum(n==0 for n in sums),'red_cells_below_10':sum(n<10 for n in sums),'target_cells_at_least_100':sum(n>=100 for n in sums),'warning':'Overlapping circles must not be summed as distinct locations. Sequential read samples are not an atomic snapshot; live imports may occur. Not availability, verified status, actual travel or beneficiary count.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--staging-loopback-only',action='store_true',required=True);p.add_argument('--pilot',action='store_true',help='Only 4 priority states and their 14 anchors, before nationwide sweep');a=p.parse_args()
    src=json.loads(Path(__file__).with_name('anchors.json').read_text());rows=src['anchors']
    if len(rows)>100 or len({r['zcta'] for r in rows})!=len(rows):raise SystemExit('Unexpected anchor count')
    for r in rows:
        if not (-90<=r['lat']<=90 and -180<=r['lng']<=180 and math.isfinite(r['lat']) and math.isfinite(r['lng'])):raise SystemExit('Invalid anchor coordinate')
    if a.pilot:rows=[r for r in rows if r['state'] in ('IL','TX','CA','NV')]
    print(json.dumps(collect(rows),separators=(',',':')))
if __name__=='__main__':main()
