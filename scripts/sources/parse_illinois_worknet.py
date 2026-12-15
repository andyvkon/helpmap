#!/usr/bin/env python3
"""Illinois workNet WIOA directory supplement, focused on principal job centers."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from collections import Counter
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlparse

from parse_job_corps import FIELDS, download

DIRECTORY = "https://apps.illinoisworknet.com/Locator/Directory/IndexAsPdf?isExport=true&type=WIOA"
DETAIL = "https://apps.illinoisworknet.com/Locator/Details.aspx?id="
PAGES = 8


class DetailExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.data = None

    def handle_starttag(self, tag, attrs):
        vals = dict(attrs)
        if tag == 'input' and vals.get('id') == 'MainContent_pfDetails_siteData':
            self.data = json.loads(vals['value'])


def directory_ids(pdf_bytes):
    import fitz
    from PIL import Image
    import zxingcpp

    ids = set()
    with fitz.open(stream=pdf_bytes, filetype='pdf') as pdf:
        for page in list(pdf)[:PAGES]:
            for image in page.get_images():
                pic = Image.open(BytesIO(pdf.extract_image(image[0])['image'])).convert('RGB')
                read = zxingcpp.read_barcodes(pic)
                for code in read:
                    m = re.fullmatch(re.escape(DETAIL) + r'(\d+)', code.text)
                    if m:
                        ids.add(m[1])
    if not ids:
        raise ValueError('No official detail QR links found')
    return sorted(ids, key=int)


def normalize(raw, source_id, retrieved):
    parser = DetailExtractor()
    parser.feed(raw.decode('utf-8'))
    r = parser.data
    if not isinstance(r, dict) or str(r.get('Id')) != source_id:
        raise ValueError('Unexpected or missing state record')
    if not (r.get('IsIndividuals') and (r.get('IsComprehensiveSite') or r.get('IsSatelliteSite'))):
        return None
    phone = str(r.get('MainPhone') or '').strip()
    p = urlparse((r.get('Website') or '').strip())
    category = 'jobs'
    address = ', '.join(s for key in ('Address','Address2') if (s := (r.get(key) or '').strip()))
    title = (r.get('Name') or '').strip()
    city, postcode = (r.get('City') or '').strip(), (r.get('Zipcode') or '').strip()
    lat, lng = float(r.get('Lat')), float(r.get('Lng'))
    if not (title and address and city and r.get('State') == 'IL' and re.fullmatch(r'\d{5}(?:-\d{4})?', postcode)
            and 36.9 < lat < 42.6 and -91.6 < lng < -87.0):
        raise ValueError('Incomplete or out-of-state address/coordinates')
    description = 'Job search, training, and workforce assistance. Services and eligibility vary by center.'
    return dict(title=title, category=category, address=address, city=city, state='IL', zip=postcode, lat=lat, lng=lng,
                phone=phone, url=p.geturl() if p.scheme in ('https','http') and p.hostname else DETAIL+source_id,
                source_name='Illinois workNet Service Finder', source_url=DETAIL+source_id, source_record_id=source_id,
                source_updated='', retrieved=retrieved, description=description, contact_source_url=DETAIL+source_id if phone else '',
                correction_source_url='')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pdf', type=Path)
    p.add_argument('--snapshots', type=Path)
    p.add_argument('--retrieved')
    p.add_argument('--out', type=Path, default=Path('.'))
    a = p.parse_args()
    if a.snapshots and not a.retrieved:
        p.error('--retrieved is required with --snapshots')
    retrieved = a.retrieved or datetime.now(timezone.utc).date().isoformat()
    ids = directory_ids(a.pdf.read_bytes() if a.pdf else download(DIRECTORY))
    def fetch(i):
        try:
            raw = (a.snapshots/f'{i}.html').read_bytes() if a.snapshots else download(DETAIL+i)
            return i, normalize(raw, i, retrieved), ''
        except Exception as exc:
            return i, None, str(exc)
    with ThreadPoolExecutor(max_workers=4) as pool:
        parsed = list(pool.map(fetch, ids))
    rows = sorted((v for _,v,_ in parsed if v), key=lambda r: (r['city'],r['title']))
    seen = set()
    deduped = []
    for row in rows:
        identity = (row['address'].casefold(), row['zip'][:5])
        if identity not in seen:
            seen.add(identity)
            deduped.append(row)
    report = {'source_directory': DIRECTORY, 'directory_pages_read': PAGES, 'retrieved':retrieved, 'records_attempted':len(ids),
              'retained':len(deduped), 'distinct_cities':len({r['city'] for r in deduped}),
              'mapped_source_coordinates':len(deduped),
              'counts_by_state_and_territory':dict(Counter(x['state'] for x in deduped)),
              'records_filtered_by_service_criteria':sum(v is None and not err for _,v,err in parsed),
              'failed':{k:err for k,_,err in parsed if err},
              'caveat':'Supplementary, not the complete Illinois directory. Intake availability and services not independently confirmed.'}
    a.out.mkdir(parents=True,exist_ok=True)
    with (a.out/'jobs_illinois_worknet.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader();w.writerows(deduped)
    (a.out/'jobs_illinois_worknet_coverage.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
