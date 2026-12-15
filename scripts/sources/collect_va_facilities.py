import argparse, concurrent.futures, csv, json, re, urllib.request, urllib.parse
from collections import Counter
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from time import sleep
INDEX="https://discover.va.gov/va-locator-facility-list/"
STATES={"TX","NV","IL","CA"}
LICENSE="https://department.va.gov/copyright-policy/"
SCHEMA=re.compile(r'<script\b[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',re.S)
def fetch(url):
    request=urllib.request.Request(url,headers={'User-Agent':'HelpMap public facility indexing research/1.0'})
    with urllib.request.urlopen(request,timeout=14) as response:
        if urllib.parse.urlsplit(response.url).hostname not in {'www.va.gov','discover.va.gov'}:
            raise ValueError('unexpected redirect')
        return response.read(4_000_000).decode('utf-8')
def extract_index(s):
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',s,re.S):
        cells=re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S)
        if len(cells)!=10: continue
        ident,title,city,state,_,_,kind,_,facility_type,website=map(lambda v:unescape(re.sub('<[^>]+>','',v)).strip(),cells)
        target=urllib.parse.urlsplit(website)
        if state not in STATES or facility_type!='va_health_facility' or 'mobile' in (kind+' '+title).lower():continue
        if (target.scheme,target.netloc)==('https','www.va.gov') and re.fullmatch(r'/[a-z0-9-]+-health-care/locations/[a-z0-9-]+/?',target.path) and not (target.query or target.fragment):
            yield ident,title,city,state,kind,website
def parse_detail(text,row,retrieved):
    ident,title,_,state,kind,website=row
    for script in SCHEMA.findall(text):
        try: x=json.loads(script)
        except ValueError: continue
        if not isinstance(x,dict) or x.get('branchCode')!=ident: continue
        a=x.get('address') or {}; g=x.get('geo') or {}
        street=a.get('streetAddress','').strip(); city=a.get('addressLocality','').strip(); zip_=a.get('postalCode','').strip()
        if a.get('addressRegion')!=state or not (street and city and re.fullmatch(r'\d{5}(?:-\d{4})?',zip_)):return None
        try: lat=float(g['latitude']); lng=float(g['longitude'])
        except (TypeError,ValueError,KeyError):return None
        if not (24<=lat<=50 and -126<=lng<=-65):return None
        if re.match(r'^P\.? *O\.? *Box',street,re.I):return None
        phone=str(x.get('telephone','')).strip()
        if not re.fullmatch(r'[\d() .+\-]{10,22}',phone):phone=''
        published=re.search(r'Last updated:[^<]*<time\s+datetime="(\d{4}-\d{2}-\d{2})"',text,re.I)
        return {'source_updated':published.group(1) if published else '', 'source_record_id':ident,'title':title,'category':'veterans','subtype':kind,'address':street,'city':city,
                'state':state,'zip':zip_,'lat':lat,'lng':lng,'phone':phone,'url':website,'source_url':website,
                'source_name':'U.S. Department of Veterans Affairs','retrieved':retrieved,'source_status':'provider_page_reviewed',
                'summary':'Public VA health care facility listing. Confirm available services, eligibility and appointments with VA.'}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('index',type=Path); ap.add_argument('output',type=Path); args=ap.parse_args()
    rows=list(dict.fromkeys(extract_index(args.index.read_text()))); retrieved=datetime.now(timezone.utc).isoformat(timespec='seconds')
    cache=args.output.parent/'va_page_cache'; cache.mkdir(exist_ok=True)
    def one(row):
        try:
            f=cache/(re.sub('[^a-zA-Z0-9_-]','',row[0])+'.html')
            if not f.exists():
                sleep(.35); f.write_text(fetch(row[-1]))
            item=parse_detail(f.read_text(),row,retrieved)
            return item, None if item else 'invalid_or_mismatched_detail'
        except (OSError,ValueError):return None,'request_failed'
    done=[]; errors=Counter(); dup=0; seen=set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for item,error in pool.map(one,rows):
            if error:errors[error]+=1;continue
            key=item['state'],item['zip'][:5],re.sub(r'\W','',item['address'].lower())
            if key in seen:dup+=1; continue
            seen.add(key);done.append(item)
    if done:
        with args.output.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=done[0]);w.writeheader();w.writerows(done)
    print(json.dumps(dict(retrieved=retrieved,index=INDEX,rights=LICENSE,index_priority_state_counts=Counter(x[3] for x in rows),
     validated=Counter(x['state'] for x in done),distinct_facilities=len(done),duplicate_addresses_removed=dup,withheld=errors),indent=2))
if __name__=='__main__': main()
