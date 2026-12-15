"""Stage HUD public assisted rental properties, joining the December contracts and geocodes."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime
from io import BytesIO
from pathlib import Path
import argparse,csv,json,re
from openpyxl import load_workbook
from food_wic_helpers import STATES,FIELDS,TODAY,clean,zip5,point,read_json,iso_timestamp,get

LAYER='https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services/Multifamily_Properties_Assisted/FeatureServer/0'
MAP='https://resources.hud.gov/app/MainMenu/HrlMainMenuView.html'
PROPERTIES='https://www.hud.gov/sites/dfiles/Housing/documents/MF-Properties-with-Assistance-Sec8-Contracts1.xlsx'
CONTRACTS='https://www.hud.gov/sites/dfiles/Housing/documents/MF-Assistance-Sec8-Contracts1.xlsx'
SOURCE='https://www.hud.gov/hud-partners/multifamily-assist-section8-database'
EXCLUDED=('is_hospital_ind','is_nursing_home_ind','is_board_and_care_ind','is_assisted_living_ind')
TERRITORIES={'AS','GU','MP','PR','VI'}
FIELDS=FIELDS+['geo_precision','geo_source_url','geo_layer_updated','source_status','program_types','service_scope']
SITE_FLAGS={'R':'interpolated_rooftop','4':'zip_plus_four_centroid'}

def date_value(value):
    if isinstance(value,datetime):
        return value.date()
    if isinstance(value,date):
        return value
    for pattern in ('%m/%d/%Y','%Y-%m-%d'):
        try:return datetime.strptime(clean(value),pattern).date()
        except ValueError:pass
    return None

def workbook(path,url):
    if path and path.exists():
        return load_workbook(path,read_only=True,data_only=True)
    return load_workbook(BytesIO(get(url)),read_only=True,data_only=True)

def sheet(book,required):
    rows=iter(book.active.values)
    header={clean(key).lower():i for i,key in enumerate(next(rows))}
    if not set(required)<=set(header):
        raise ValueError('HUD workbook schema changed')
    return ({f:r[header[f]] for f in required} for r in rows if any(r))

def parse_contracts(book,as_of):
    records=defaultdict(set)
    statuses=Counter()
    required='property_id tracs_status_name tracs_effective_date tracs_current_expiration_date tracs_overall_expiration_date assisted_units_count program_type_group_name'.split()
    for r in sheet(book,required):
        status=clean(r['tracs_status_name'])
        statuses[status]+=1
        effective=date_value(r['tracs_effective_date'])
        expiration=date_value(r['tracs_current_expiration_date']) or date_value(r['tracs_overall_expiration_date'])
        if (status.casefold()=='active' and effective and expiration and effective<=as_of<=expiration
                and int(r['assisted_units_count'] or 0)>0 and clean(r['property_id'])):
            records[clean(r['property_id'])].add(clean(r['program_type_group_name']))
    return records,statuses

def geocodes():
    query=LAYER+'/query'
    meta=read_json(LAYER,f='json')
    high_quality="LVL2KX IN ('R','4')"
    expected=read_json(query,f='json',where=high_quality,returnCountOnly='true')['count']
    format_fields='OBJECTID,PROPERTY_ID,ADDRESS_LINE1_TEXT,STD_ADDR,STD_CITY,STD_ST,STD_ZIP5,LVL2KX'
    limit=min(1800,int(meta.get('maxRecordCount',1800)))
    def page(offset):
        return read_json(query,where=high_quality,outFields=format_fields,orderByFields='OBJECTID ASC',
                         returnGeometry='true',outSR='4326',resultOffset=offset,resultRecordCount=limit,f='json')['features']
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=[r for pg in pool.map(page,range(0,expected,limit)) for r in pg]
    if len(rows)!=expected or len({r['attributes']['OBJECTID'] for r in rows})!=expected:
        raise ValueError('Incomplete HUD location download')
    codes=defaultdict(list)
    for r in rows:
        a,g=r['attributes'],r.get('geometry') or {}
        a=dict(a,coords=point(g.get('y'),g.get('x')))
        codes[clean(a['PROPERTY_ID'])].append(a)
    update=meta.get('editingInfo',{}).get('dataLastEditDate')
    return codes,expected,iso_timestamp(update/1000 if update else None)

def normalized_address(value):
    norm=re.sub(r'[^a-z0-9\s]', ' ', clean(value).lower())
    aliases={'street':'st','avenue':'ave','road':'rd','boulevard':'blvd','lane':'ln','drive':'dr',
             'court':'ct','place':'pl','circle':'cir','highway':'hwy','parkway':'pkwy','terrace':'ter',
             'north':'n','south':'s','east':'e','west':'w','apartment':'apt','suite':'ste','building':'bldg',
             'northeast':'ne','northwest':'nw','southeast':'se','southwest':'sw','trail':'trl'}
    return ' '.join(aliases.get(part,part) for part in norm.split())

def choose_geocode(location, candidates):
    street,state,postal=location
    candidates=[r for r in candidates if r['LVL2KX'] in SITE_FLAGS and
                state==clean(r['STD_ST']).upper() and postal==zip5(r['STD_ZIP5']) and
                normalized_address(street) in {normalized_address(r['STD_ADDR']),
                                                normalized_address(r['ADDRESS_LINE1_TEXT'])} and r['coords'][0]]
    candidates.sort(key=lambda r:(r['LVL2KX']!='R', r['OBJECTID']))
    if not candidates:return None
    # Only prefer higher geocode precision when coordinates do not disagree substantially.
    y,x=map(float,candidates[0]['coords'])
    if any(abs(y-float(r['coords'][0]))>.005 or abs(x-float(r['coords'][1]))>.005 for r in candidates):
        return None
    return candidates[0]

def stage(properties,contracts,codes,as_of,geo_updated):
    fields='property_id property_name_text property_phone_number address_line1_text address_line2_text city_name_text state_code zip_code property_total_unit_count property_category_name'.split()+list(EXCLUDED)
    records,seen=set(),set()
    results=[]
    flags=Counter()
    for r in sheet(properties,fields):
        flags['properties_read']+=1
        pid,title=clean(r['property_id']),clean(r['property_name_text'])
        if pid in seen:
            flags['duplicate_workbook_property_id']+=1
            continue
        seen.add(pid)
        if pid not in contracts:
            flags['no_qualifying_source_active_contract']+=1
            continue
        if any(clean(r[f]).upper()=='Y' for f in EXCLUDED) or re.search(
            r'\b(?:safe\s*house|domestic violence|group home|skilled nursing|assisted living|board and care|hospital)\b',title,re.I):
            flags['excluded_care_or_sensitive_property']+=1
            continue
        address1,address2=clean(r['address_line1_text']),clean(r['address_line2_text'])
        city,state,postal=clean(r['city_name_text']),clean(r['state_code']).upper(),zip5(r['zip_code'])
        if not (title and address1 and city and state in set(STATES)|TERRITORIES and postal
                and isinstance(r['property_total_unit_count'],(int,float)) and r['property_total_unit_count']>0):
            flags['incomplete_or_nonresidential_record']+=1
            continue
        if re.search(r'\b(?:P\.?\s*O\.?|post\s+office)\s+box\b', address1,re.I):
            flags['mailing_box_not_physical']+=1
            continue
        key=(normalized_address(title),normalized_address(address1),state,postal)
        if key in records:
            flags['duplicate_normalized_named_address']+=1
            continue
        records.add(key)
        selected=choose_geocode((address1,state,postal),codes.get(pid,[]))
        lat,lng=selected['coords'] if selected and selected['LVL2KX']=='R' else ('','')
        if selected and selected['LVL2KX']=='4':
            flags['zip_plus_four_coordinate_withheld_from_map']+=1
        phone=clean(r['property_phone_number'])
        digits=re.sub(r'\D','',phone).removeprefix('1') if len(re.sub(r'\D','',phone))==11 else re.sub(r'\D','',phone)
        phone=f'{digits[:3]}-{digits[3:6]}-{digits[6:]}' if len(digits)==10 and len(set(digits))>1 and digits[0] not in '01' else ''
        if not selected:flags['retained_address_without_conforming_geocode']+=1
        results.append(dict(title=title,category='affordable-housing',address=', '.join(x for x in (address1,address2) if x),
              city=city,state=state,zip=postal,lat=lat,lng=lng,phone=phone,url=MAP,
              source_name='U.S. Housing and Urban Development',source_url=SOURCE,source_record_id=pid,
              source_updated=as_of.isoformat(), retrieved=TODAY,detail_type='hud_assisted_rental',
              record_status='review_required',service_scope='physical_candidate',program_types='; '.join(sorted(contracts[pid]-{''})),
              source_status='HUD project-based assistance contract listed active as of source snapshot; availability unknown',
              geo_precision=SITE_FLAGS[selected['LVL2KX']] if selected else '',
              geo_source_url=LAYER if selected else '',geo_layer_updated=geo_updated if selected else ''))
    return sorted(results,key=lambda r:(r['state'],r['city'],r['title'],r['source_record_id'])),flags

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--raw',type=Path)
    cli.add_argument('--output',type=Path,default=Path('staging'))
    cli.add_argument('--date',type=date.fromisoformat,default=date(2026,12,1))
    args=cli.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        p=pool.submit(workbook,args.raw/'dec-property.xlsx' if args.raw else None,PROPERTIES)
        c=pool.submit(workbook,args.raw/'dec-contracts.xlsx' if args.raw else None,CONTRACTS)
        g=pool.submit(geocodes)
        properties,contracts=p.result(),c.result()
        if {properties.properties.modified.date(),contracts.properties.modified.date()}!={args.date}:
            raise ValueError('HUD workbook metadata date differs from requested snapshot date')
        active,statuses=parse_contracts(contracts,args.date)
        codes,raw_geo,geo_updated=g.result()
        rows,flags=stage(properties,active,codes,args.date,geo_updated)
        properties.close(); contracts.close()
    output=args.output/'hud_assisted_rental.csv'
    tmp=output.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,FIELDS);writer.writeheader();writer.writerows(rows)
    tmp.replace(output)
    stats={'retained':len(rows),'points':sum(bool(r['lat']) for r in rows),'phones':sum(bool(r['phone']) for r in rows),
           'point_precision':dict(Counter(r['geo_precision'] or 'unmapped' for r in rows)),'flags':dict(flags),
           'state_counts':dict(sorted(Counter(r['state'] for r in rows).items())),
           'state_point_counts':dict(sorted(Counter(r['state'] for r in rows if r['lat']).items())),
           'raw_high_quality_geocodes':raw_geo,'contract_source_status_counts':dict(statuses),
           'properties_with_selected_contracts':len(active),'workbooks_snapshot':args.date.isoformat(),
           'geo_layer_last_data_edit':geo_updated, 'retrieved':TODAY}
    (args.output/'coverage_hud.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(json.dumps({k:v for k,v in stats.items() if k not in ('state_counts','state_point_counts')},indent=2))
if __name__=='__main__':main()
