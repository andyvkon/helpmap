#!/usr/bin/env python3
import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

SOURCE='https://dressforsuccess.org/network-member-list/'
PROGRAM='https://dressforsuccess.org/programs/suiting/'
STATES=dict(i.split(':') for i in """Alabama:AL Alaska:AK Arizona:AZ Arkansas:AR California:CA Colorado:CO Connecticut:CT Delaware:DE District-of-Columbia:DC Florida:FL Georgia:GA Hawaii:HI Idaho:ID Illinois:IL Indiana:IN Iowa:IA Kansas:KS Kentucky:KY Louisiana:LA Maine:ME Maryland:MD Massachusetts:MA Michigan:MI Minnesota:MN Mississippi:MS Missouri:MO Montana:MT Nebraska:NE Nevada:NV New-Hampshire:NH New-Jersey:NJ New-Mexico:NM New-York:NY North-Carolina:NC North-Dakota:ND Ohio:OH Oklahoma:OK Oregon:OR Pennsylvania:PA Rhode-Island:RI South-Carolina:SC South-Dakota:SD Tennessee:TN Texas:TX Utah:UT Vermont:VT Virginia:VA Washington:WA West-Virginia:WV Wisconsin:WI Wyoming:WY""".split())
FIELDS=('source_id','source_name','name','category','category_label','service_area','country','state','address','city','zip','lat','lon','url','source_url','program_source_url','source_retrieved_at','verification_status','location_type','service_note')
class Listing(HTMLParser):
    def __init__(self):
        super().__init__()
        self.state=self.url=None
        self.text=[]
        self.rows=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='li':
            parent=attrs.get('data-childof','')
            self.state=STATES.get(parent.removeprefix('USA_')) if parent.startswith('USA_') else None
            self.url=None
            self.text=[]
        elif tag=='a' and self.state:
            self.url=attrs.get('href')
    def handle_data(self,data):
        if self.state and self.url:
            self.text.append(data)
    def handle_endtag(self,tag):
        if tag=='li' and self.state:
            if self.url:
                self.rows.append((self.state,self.url,' '.join(''.join(self.text).split())))
            self.state=self.url=None
def extract(html, retrieved):
    listing=Listing()
    listing.feed(html)
    accepted={}
    for state,url,area in listing.rows:
        p=urlsplit(url)
        if not area or area.casefold()=='worldwide' or p.hostname in {'dressforsuccess.org','www.dressforsuccess.org'}:
            continue
        if p.scheme not in {'http','https'} or not p.hostname or p.username or p.password:
            continue
        source_id='dfs-'+state.lower()+'-'+re.sub(r'[^a-z0-9]+','-',area.casefold()).strip('-')
        key=(state,p.hostname,p.path.rstrip('/'))
        accepted[key]=dict(source_id=source_id,source_name='Dress for Success Worldwide Network Member List',name='Dress for Success — '+area,category='clothing',
            category_label='Professional interview and work clothing',service_area=area,country='US',state=state,
            address='',city='',zip='',lat='',lon='',url=url,source_url=SOURCE,program_source_url=PROGRAM,
            source_retrieved_at=retrieved,verification_status='provider_directory_candidate',location_type='web_referral_only',
            service_note='Professional styling and clothing for women preparing for employment; not a general clothing closet. Contact your local member about referral, appointments, eligibility and current programs before visiting.')
    if not accepted:
        raise ValueError('No affiliate links found; directory may have changed')
    return sorted(accepted.values(),key=lambda x:(x['state'],x['name'])),len(listing.rows)
def main():
    ap=argparse.ArgumentParser(description='Parse the official US Dress for Success directory as non-map referrals.')
    ap.add_argument('--input',type=Path)
    ap.add_argument('--retrieved-at')
    ap.add_argument('--output-dir',type=Path,default=Path('.'))
    a=ap.parse_args()
    if a.input and not a.retrieved_at:
        ap.error('--retrieved-at required with --input')
    if a.input:
        payload=a.input.read_bytes()
        now=a.retrieved_at
    else:
        with urlopen(Request(SOURCE,headers={'User-Agent':'HelpMap public data ingestion/1.0'}),timeout=40) as r:
            payload=r.read(3_000_001)
        if len(payload)>3_000_000:
            raise ValueError('Directory unexpectedly exceeded 3 MB')
        now=datetime.now(timezone.utc).isoformat(timespec='seconds')
    a.output_dir.mkdir(parents=True,exist_ok=True)
    rows,raw=extract(payload.decode('utf-8'),now)
    with (a.output_dir/'helpmap_clothing_dfs_referrals.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    coverage=Counter(row['state'] for row in rows)
    summary=dict(directory=SOURCE,program=PROGRAM,retrieved_at=now,source_sha256=hashlib.sha256(payload).hexdigest(),
        raw_directory_cards=raw,unique_referrals=len(rows),records_with_map_coordinates=0,
        states_covered=len(set(coverage)-{'DC'}),district_of_columbia_referrals=coverage.get('DC',0),
        missing_states=sorted(set(STATES.values())-set(coverage)-{'DC'}),coverage=dict(sorted(coverage.items())),
        caveat='Non-map directory referrals. Individual affiliate routes, hours, appointment rules, service availability and eligibility require confirmation. The program concerns professional attire, not general clothing assistance.')
    (a.output_dir/'helpmap_clothing_dfs_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
if __name__=='__main__':
    main()
