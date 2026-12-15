#!/usr/bin/env python3
"""Stage public HelpMap benefits referrals and Head Start location candidates."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
import argparse, csv, json, re
from food_wic_helpers import STATES, FIELDS, TODAY, clean, zip5, point, stable_id, get, read_json, iso_timestamp

SNAP = 'https://www.fna.usda.gov/snap/state-directory'
HEAD = 'https://services2.arcgis.com/ZQ4jTQn6k7VPXEwO/arcgis/rest/services/ACF_Head_Start_Locations/FeatureServer/0'
HEAD_ITEM = 'https://www.arcgis.com/home/item.html?id=ce6b4b99b7644c54b52b70f15c8f9d11'
HEAD_PUBLIC = 'https://headstart.gov/center-locator'
BENEFITS = 'https://www.usa.gov/benefits'
LIHEAP = 'https://liheapch.acf.gov'
CARE = 'https://www.childcare.gov/state-resources'
STATE_BY_NAME = {name.casefold(): code for code,name in STATES.items()}
MAPPING = {'New York City': 'NY', 'Guam': 'GU', 'Virgin Islands': 'VI', 'Puerto Rico': 'PR',
           'American Samoa': 'AS', 'Northern Mariana Islands': 'MP', 'U.S. Virgin Islands': 'VI',
           'Commonwealth of the Northern Mariana Islands': 'MP'}
SCOPES = set(STATES).union(MAPPING.values())
HEADER = FIELDS + 'source_status service_scope program_types age_group'.split()

class Links(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.current = None
        self.values = []
        self.feed(data)
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.current = (dict(attrs).get('href',''), [])
    def handle_data(self, s):
        if self.current:
            self.current[1].append(s)
    def handle_endtag(self, tag):
        if tag == 'a' and self.current:
            self.values.append((self.current[0], clean(' '.join(self.current[1]))))
            self.current = None

def referral(title, category, state, destination, name, source, key, scope='state_or_territory', **extra):
    return dict(title=title, category=category, state=state, url=destination, source_name=name,
                source_url=source, source_record_id=key, service_scope=scope, detail_type='directory',
                record_status='referral_only', **extra)

def snap():
    rows = {}
    for href, name in Links(get(SNAP).decode()).values:
        state = STATE_BY_NAME.get(name.casefold()) or MAPPING.get(name)
        if href.startswith('/snap-directory-entry/') and state:
            scope = 'local_region' if name == 'New York City' else 'state_or_territory'
            rows[href] = referral(f'{name} SNAP application and office information','snap',state,
                                  urljoin(SNAP,href),'USDA Food and Nutrition Administration', SNAP,
                                  href.rsplit('/',1)[-1],scope)
    if set(STATES) - {r['state'] for r in rows.values()}:
        raise ValueError('USDA SNAP state directory did not contain all 50 states and DC')
    return list(rows.values()), {}

def childcare(entries_source=CARE):
    rows = {}
    for href,name in Links(get(entries_source).decode()).values:
        target = urljoin(entries_source, href)
        match = re.fullmatch(r'/state-resources/([a-z][a-z-]+)/?',urlsplit(target).path)
        state = STATE_BY_NAME.get(name.casefold()) or MAPPING.get(name)
        if not state and match:
            state = {re.sub('[^a-z]+','-',n.casefold()).strip('-'): s for n,s in STATE_BY_NAME.items()}.get(match[1])
        if match and state and urlsplit(target).hostname in ('childcare.gov','www.childcare.gov','childcare.acf.gov','www.childcare.acf.gov','childcare.acf.hhs.gov'):
            title = STATES.get(state, name)
            rows[state] = referral(f'{title} child care finder and financial assistance', 'childcare', state,
                                    target,'HHS Administration for Children and Families / ChildCare.gov',
                                    entries_source, state)
    if set(STATES) - set(rows):
        raise ValueError(f'Official child care state index lacked {sorted(set(STATES)-set(rows))}')
    return list(rows.values()), {}

def liheap(entries_source='https://www.liheap.org/directory'):
    # The official federal contact page rejected automated access. This index is
    # a secondary discovery seed only. Keep independently live official URLs.
    html=get(entries_source).decode()
    chunks=re.split(r'<h3[^>]+class="directory_state-heading">([^<]+)</h3>',html)
    candidates={}
    for state_name, chunk in zip(chunks[1::2],chunks[2::2]):
        state_name=clean(state_name)
        state=STATE_BY_NAME.get(state_name.casefold()) or MAPPING.get(state_name)
        if not state: continue
        for dest,label in Links(chunk.split('directory_no-info-text',1)[0]).values:
            host=urlsplit(dest).hostname or ''
            if label.casefold().endswith('energy assistance website') and host.endswith('.gov'):
                candidates[state]=(dest,entries_source)
    candidates['IL']=('https://dceo.illinois.gov/assistanceforindividuals/energyassistance.html',
                      'https://dceo.illinois.gov/assistanceforindividuals/energyassistance.html')
    def confirm(item):
        state,(dest,discovery)=item
        try:
            with urlopen(Request(dest,headers={'User-Agent':'HelpMap public directory audit/1.0'}),timeout=12) as r:
                resolved=r.url
                if not (urlsplit(resolved).hostname or '').endswith('.gov'):
                    return state,None,'redirected outside government domain'
                sample=r.read(500_000).decode('utf-8',errors='replace')
                if not re.search(r'\bLIHEAP\b|low.income (?:home )?energy assistance',sample,re.I):
                    return state,None,'unable to confirm LIHEAP content in automated check'
        except OSError as e:
            return state,None,str(e)
        name=STATES.get(state,state)
        record=referral(f'{name} energy assistance and LIHEAP contacts','utility',state,resolved,
                         f'{name} official government LIHEAP program',resolved,state,
                         source_status='official destination reachable')
        if state=='IL':
            record['phone']='1-833-711-0374'
        return state,record,None
    with ThreadPoolExecutor(max_workers=12) as pool:
        checked=list(pool.map(confirm,candidates.items()))
    return [r for _,r,_ in checked if r], {
        'source_discovery_index':entries_source,
        'withheld_unverified_links':{state:error for state,_,error in checked if error},
        'state_codes_lacking_confirmed_links':sorted(set(STATES)-{state for state,r,_ in checked if r}),
        'national_fallback':'https://www.usa.gov/help-with-energy-bills'}

def transit():
    base='https://data.transportation.gov/resource/jm7a-9hsy.json'
    info='https://data.transportation.gov/Public-Transit/2025-NTD-Annual-Data-Reporter-Agency-Information/jm7a-9hsy'
    meta=read_json('https://data.transportation.gov/api/views/jm7a-9hsy.json')
    updated=iso_timestamp(meta.get('rowsUpdatedAt'))
    expected=int(read_json(base,**{'$select':'count(*)'})[0]['count'])
    allrows=[]
    for offset in range(0,expected,1000):
        allrows.extend(read_json(base,**{'$limit':1000,'$offset':offset,'$order':':id','$select':'*,:id AS socrata_row_id'}))
    if len(allrows)!=expected or len({r['socrata_row_id'] for r in allrows})!=expected:
        raise ValueError('FTA NTD pagination or ID check failed')
    records=[]
    skipped=Counter()
    seen_agencies=set()
    for r in allrows:
        state,name=clean(r.get('state')).upper(),clean(r.get('agency_name'))
        if state not in SCOPES or not name:
            skipped['missing_name_or_unrecognized_state']+=1
            continue
        address_url=clean(r.get('url'))
        if address_url.startswith('www.'):
            address_url='https://'+address_url
        dest=urlsplit(address_url)
        if not (dest.scheme in ('https','http') and dest.hostname and '.' in dest.hostname
                and not dest.username and not dest.password):
            skipped['no_usable_reported_website']+=1
            continue
        # NTD addresses are administrative, sometimes PO boxes. They must not
        # be used as transit stops or service-area geographic markers.
        ntd_id=clean(r.get('ntd_id'))
        if not ntd_id:
            skipped['missing_ntd_agency_id']+=1
            continue
        # WSTC 2026 update and Port of Seattle confirm Dungeness Line changed
        # operators; the NTD Greyhound/Texas row points at the Washington route.
        if ntd_id=='60208' and dest.hostname in ('dungeness-line.com','www.dungeness-line.com'):
            skipped['known_stale_mismatched_operator_link']+=1
            continue
        key=(ntd_id,state,address_url.rstrip('/').casefold())
        if key in seen_agencies:
            skipped['duplicate_agency_and_website']+=1
            continue
        seen_agencies.add(key)
        row=referral(name,'transportation',state,address_url,
                     'US Department of Transportation / Federal Transit Administration',
                     info,ntd_id+'-'+r['socrata_row_id'],'agency_directory',
                     source_status='2025 NTD reporter; website supplied by source')
        row['city']=clean(r.get('city'))
        row['source_updated']=updated
        records.append(row)
    return records, {'upstream_total':expected,'normalization':dict(skipped),
                     'notes':'Agency contacts, not transit stops, routes, fare discounts, or service-area boundaries.'}

def federal_referrals():
    sources = [
        ('USAGov benefits finder', 'benefits', 'https://www.usa.gov/benefit-finder', 'USAGov'),
        ('TANF cash assistance: find your state program','benefits','https://www.usa.gov/welfare-benefits','USAGov'),
        ('State social service agencies','benefits','https://www.usa.gov/state-social-services','USAGov'),
        ('Federal grants and loans: find eligible programs','grants','https://www.usa.gov/government-grants-and-loans','USAGov'),
        ('Grants.gov: search federal funding opportunities','grants','https://www.grants.gov/search-grants','Grants.gov'),
        ('Energy bill assistance and LIHEAP','utility','https://www.usa.gov/help-with-energy-bills','USAGov'),
    ]
    def confirm(src):
        title,cat,url,publisher = src
        try:
            if not get(url):
                return None,'empty page'
        except OSError as e:
            return None,str(e)
        return referral(title,cat,'',url,publisher,url,stable_id(title),'national'),None
    with ThreadPoolExecutor(max_workers=6) as pool:
        output = list(pool.map(confirm,sources))
    skipped={s[2]:e for s,(_,e) in zip(sources,output) if e}
    return [r for r,_ in output if r], {'unreachable_at_retrieval': skipped}

def head_start():
    meta = read_json(HEAD,f='json')
    edit = meta.get('editingInfo',{}).get('dataLastEditDate')
    updated = iso_timestamp(edit/1000 if edit else None)
    query = HEAD+'/query'
    where = "status = 'Open'"
    expected = read_json(query,where=where,returnCountOnly='true',f='json')['count']
    total = read_json(query,where='1=1',returnCountOnly='true',f='json')['count']
    selected = ('OBJECTID','program_type','service_location_name','address_line_one','address_line_two',
                'city','state','zip','latitude','longitude','status','registration_phone_number','service_location_phone_number')
    code_labels = {}
    for field in meta.get('fields',[]):
        if field['name']=='program_type':
            code_labels = {x['code']:x['name'] for x in (field.get('domain') or {}).get('codedValues',[])}
    limit = min(meta.get('maxRecordCount',2000),1800)
    def page(offset):
        return read_json(query,where=where,outFields=','.join(selected),outSR=4326,returnGeometry='true',
                         orderByFields='OBJECTID ASC',resultOffset=offset,resultRecordCount=limit,f='json')['features']
    with ThreadPoolExecutor(max_workers=4) as pool:
        points = [r for group in pool.map(page,range(0,expected,limit)) for r in group]
    if len(points)!=expected or len({r['attributes']['OBJECTID'] for r in points})!=expected:
        raise ValueError('Head Start pagination mismatch, refusing partial staged output')
    by_site = {}
    flags = Counter()
    for rec in points:
        a,g = rec['attributes'],rec.get('geometry') or {}
        title = clean(a['service_location_name'])
        city,state,postal = clean(a['city']), clean(a['state']).upper(), zip5(a['zip'])
        details = [clean(a['address_line_one']),clean(a['address_line_two'])]
        address = ', '.join(x for x in details if x and x.casefold() not in {'null','n/a','none'})
        if not (title and address and city and postal and state in SCOPES):
            flags['incomplete_or_unrecognized_address']+=1
            continue
        if re.search(r'\b(?:P\.?\s*O\.?|post\s+office)\s+box\b', address,re.I):
            flags['mailing_box_not_physical']+=1
            continue
        lat,lng = point(g.get('y', a['latitude']), g.get('x', a['longitude']))
        # Reject null island, incomplete data and coordinates outside broad US-and-territory ranges.
        if lat and not (-16<float(lat)<73 and (-180<float(lng)<-63 or 142<float(lng)<147)):
            lat,lng = '', ''
        service_phone = clean(a['service_location_phone_number']) or clean(a['registration_phone_number'])
        program = clean(code_labels.get(a['program_type']) or a['program_type'])
        key = stable_id(title,address,city,state,postal)
        prev = by_site.get(key)
        if prev:
            flags['same_name_and_address_co_location']+=1
            prev['program_types'].add(program)
            # A collision with substantially different coordinates is not silently accepted.
            if lat and prev['lat'] and (abs(float(lat)-float(prev['lat']))>.005 or abs(float(lng)-float(prev['lng']))>.005):
                prev['lat'],prev['lng']='',''
                prev['_geo_conflict']=True
                flags['co_location_coordinate_conflict']+=1
            if not prev.get('_geo_conflict') and not prev['lat'] and lat:
                prev['lat'],prev['lng']=lat,lng
            if not prev['phone'] and service_phone:
                prev['phone']=service_phone
            continue
        by_site[key]=dict(title=title,address=address,city=city,state=state,zip=postal,lat=lat,lng=lng,
                          phone=service_phone,url=HEAD_PUBLIC,category='childcare',source_url=HEAD_ITEM,
                          source_name='HHS Administration for Children and Families / Office of Head Start',
                          source_record_id=str(a['OBJECTID']),source_updated=updated,source_status='Open',
                          program_types={program},age_group='infants, toddlers, or preschool (program-specific)',
                          record_status='review_required',detail_type='head_start',service_scope='physical_candidate')
    for r in by_site.values():
        r.pop('_geo_conflict',None)
        r['program_types']='; '.join(sorted(r['program_types']-{''}))
    flags['retained_without_coordinates']=sum(not r['lat'] for r in by_site.values())
    return list(by_site.values()), {'upstream_total':total,'upstream_open':expected,'normalization':dict(flags),
                                   'program_type_mapping':code_labels}

def stage(output,name,collect):
    records, diag = collect()
    records.sort(key=lambda r:(r['category'],r['state'],r.get('city',''),r['title'],r['source_record_id']))
    seen=set()
    with (output/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,HEADER)
        writer.writeheader()
        for r in records:
            if r['source_record_id'] in seen:
                raise ValueError(f'Duplicate source ID in {name}: {r["source_record_id"]}')
            seen.add(r['source_record_id'])
            if r['record_status']=='referral_only' and any(r.get(k) for k in ('lat','lng','address')):
                raise ValueError('Referral must never carry a physical pin')
            writer.writerow(dict(r,retrieved=TODAY))
    return {'count':len(records),'points':sum(bool(r.get('lat')) for r in records),
            'states':dict(sorted(Counter(r['state'] for r in records if r['state']).items())),
            'record_status':dict(Counter(r['record_status'] for r in records)),**diag}

SOURCES={'snap_fna_referrals':snap,'childcare_gov_referrals':childcare,'liheap_referrals':liheap,
         'federal_benefit_referrals':federal_referrals,'head_start_acf':head_start,'fta_ntd_referrals':transit}

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',type=Path,default=Path('staging'))
    cli.add_argument('--only',choices=SOURCES,action='append')
    args=cli.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    report=args.output/'coverage_expanded_social.json'
    summary=json.loads(report.read_text()) if args.only and report.exists() else {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs={n:pool.submit(stage,args.output,n,SOURCES[n]) for n in (args.only or [n for n in SOURCES if n!='childcare_gov_referrals'])}
        for n,f in jobs.items():
            try: summary[n]=f.result()
            except Exception as e: summary[n]={'error':str(e)}
    report.write_text(json.dumps(summary,indent=2)+'\n')
    for k,v in summary.items(): print(k,{n:v[n] for n in v if n!='states'})
    raise SystemExit(any('error' in v for v in summary.values()))
