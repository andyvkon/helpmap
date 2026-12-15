"""Read state office facts without loading workbook metadata, then gate Census results."""
import argparse
from collections import Counter
import csv
from datetime import date
import math
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from scripts.sources.build_education_workforce_cohort import FIELDS
from scripts.stage_us_resources import normalize_public_phone

SOURCE = 'https://www.dor.ca.gov/Home/ContactUs'
APPLICATION = 'https://www.dor.ca.gov/Home/HowToApply'
PUBLIC_SOURCE = 'California Department of Rehabilitation'
M = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
EXCLUDED = {'150-00', '78060', '78009', '09500'}
ADDRESS = re.compile(r'^(.*?)[, ]+CA\s+(\d{5})(?:-\d{4})?$', re.I)
SUITE = re.compile(r'(?:[, ]+(?:STE\b|SUITE\b|BLD\b|BUILDING\b|UNIT\b|\d+(?:ST|ND|RD|TH) FLOOR\b|#)).*$', re.I)
NORMALIZE = dict(STREET='ST', AVENUE='AVE', BOULEVARD='BLVD', ROAD='RD', DRIVE='DR',
                 LANE='LN', COURT='CT', PARKWAY='PKWY', HIGHWAY='HWY', CIRCLE='CIR',
                 NORTH='N', WEST='W', SOUTH='S', EAST='E', THIRD='3RD', FOURTH='4TH', CALLE='CLL')

def key(s):
    return ' '.join(NORMALIZE.get(w,w) for w in re.sub('[.,]','',s.upper()).split())

def facts(workbook, cities):
    """Require a reviewed postal city; never infer a street or remove a direction."""
    with cities.open(newline='', encoding='utf-8') as f:
        choices=dict(csv.reader(f,delimiter='|'))
    with ZipFile(workbook) as z:
        sheet=z.read('xl/worksheets/sheet1.xml')
        values=[''.join(n.text or '' for n in x.iter(M+'t')) for x in ET.fromstring(z.read('xl/sharedStrings.xml'))]
    seen=set()
    for row in ET.fromstring(sheet).iter(M+'row'):
        cells={}
        for c in row:
            v=c.findtext(M+'v')
            if v is not None:
                cells[c.get('r','')[:1]]=values[int(v)] if c.get('t')=='s' else v
        code=cells.get('A','')
        if code in EXCLUDED or not re.fullmatch(r'\d{3}-\d{2}',code):
            continue
        if code in seen or code not in choices:
            raise ValueError(f'unknown or duplicate DOR office: {code}')
        seen.add(code)
        city=choices[code]
        m=ADDRESS.fullmatch(' '.join(cells['C'].split()))
        if not m:
            raise ValueError(f'unknown postal address: {code}')
        street=m[1]
        if not street.lower().endswith(' '+city.lower()):
            raise ValueError(f'city mismatch: {code}')
        street=street[:-len(city)].rstrip(' ,')
        address=SUITE.sub('',street).rstrip(' ,.')
        if not re.match(r'^\d+(?:-\d+)?\s',address):
            raise ValueError(f'unsafe street candidate: {code}')
        phone=normalize_public_phone(cells['D'])
        if not phone: raise ValueError(f'no office phone: {code}')
        name=' '.join(cells['B'].split()); service_note=street[len(address):].strip(' ,.'); 
        yield (code,name,address,city,m[2],phone,service_note)

def build(facts_rows, census, output, counties, checked):
    date.fromisoformat(checked)
    with census.open(newline='',encoding='utf-8') as f:
        matches={}
        for row in csv.reader(f):
            if not row: continue
            if row[0] in matches: raise ValueError('duplicate Census record')
            matches[row[0]]=row
    counts=Counter()
    with output.open('x',newline='',encoding='utf-8') as o, counties.open('x',newline='',encoding='utf-8') as c:
        w=csv.DictWriter(o,fieldnames=FIELDS); w.writeheader()
        cw=csv.writer(c); cw.writerow(('source_name','source_record_id','category','county_geoid'))
        for code,name,address,city,zip_code,phone,suite in facts_rows:
            row=matches.get(code,[])
            lat=lng=''
            if (len(row)>=10 and row[2:4]==['Match','Exact'] and row[8]=='06' and re.fullmatch(r'\d{3}',row[9])
                    and key(row[4])==key(f'{address}, {city}, CA, {zip_code}')):
                try:
                    x,y=map(float,row[5].split(','))
                except ValueError:
                    pass
                else:
                    if math.isfinite(x) and math.isfinite(y) and -125 < x < -114 and 32 < y < 43:
                        lat,lng=str(y),str(x)
                        cw.writerow((PUBLIC_SOURCE,code,'disability','06'+row[9]))
            summary='Call the local office to request an application or ask how to apply by phone or in person. Do not submit sensitive information to HelpMap.'
            if suite: summary+=f' Office detail: {suite}.'
            summary+= ' Approximate Census street-range location.' if lat else ' Coordinate match unresolved; no map pin.'
            counts['points' if lat else 'address_review']+=1
            w.writerow(dict(title=f'California DOR – {name}',category='disability',address=address,city=city,state='CA',zip=zip_code,
                lat=lat,lng=lng,phone=phone,source_name=PUBLIC_SOURCE,source_url=SOURCE,source_record_id=code,
                organization_name=PUBLIC_SOURCE,service_name='Vocational rehabilitation application assistance',
                application_url=APPLICATION,last_checked=checked,summary=summary,source_status='operator_directory_publication_pending',
                eligibility='The department determines eligibility. Contact the office for appointment and application instructions.'))
    return dict(counts)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('workbook','cities','batch'): p.add_argument(k,type=Path)
    p.add_argument('--census',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--counties',type=Path)
    p.add_argument('--checked')
    a=p.parse_args()
    rows=list(facts(a.workbook,a.cities))
    if a.census:
        print(build(rows,a.census,a.output,a.counties,a.checked))
    else:
        with a.batch.open('x',newline='',encoding='utf-8') as f:
            csv.writer(f).writerows((code,address,city,'CA',zip_code) for code,_,address,city,zip_code,_,_ in rows)
