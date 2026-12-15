#!/usr/bin/env python3
"""Normalize the U.S. DOL Job Corps center directory into HelpMap review candidates."""
import argparse
import csv
import hashlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
import html
import json
import math
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen

API = 'https://www.jobcorps.gov/api/location-search?query_type=get_all'
DIRECTORY = 'https://www.jobcorps.gov/explore/center-locations'
REGIONS = 'https://www.dol.gov/agencies/eta/jobcorps/contact/region-'
ELIGIBILITY = 'https://www.jobcorps.gov/i-am-a/student'
STATES = set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split())
STATES_AND_TERRITORIES = STATES | {'DC', 'PR', 'VI', 'GU', 'AS', 'MP'}
FIELDS = 'title category address city state zip lat lng phone url source_name source_url source_record_id source_updated retrieved description contact_source_url correction_source_url'.split()
DESCRIPTION = 'No-cost career training and education for eligible applicants, generally low-income youth ages 16–24. Apply or ask the program about eligibility and current availability.'


def download(url):
    with urlopen(Request(url, headers={'User-Agent': 'HelpMap public directory research/1.0'}), timeout=30) as response:
        return response.read()


def plain(raw):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', raw))).strip()


def name_key(name):
    return re.sub(r'[^a-z0-9]', '', name.lower())


def regional_contacts(snapshots):
    lookup = defaultdict(list)
    for region, raw in snapshots.items():
        text = raw.decode('utf-8', errors='replace')
        text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>', text, re.I | re.S):
            cells = re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.I | re.S)
            if not cells:
                continue
            cell = cells[0]
            title = re.search(r'<strong\b[^>]*>(.*?)</strong>', cell, re.I | re.S)
            if not title:
                continue
            record = plain(cell[title.end():])
            zip_state = re.search(r'\b([A-Z]{2})\s+(\d{5})(?:-\d{4})?\b', record)
            if not zip_state:
                continue
            tail = re.split(r'\bFax\b', record[zip_state.end():], maxsplit=1, flags=re.I)[0]
            phone = re.search(r'\b\d{3}[-. ]\d{3}[-. ]\d{4}\b', tail)
            lookup[name_key(plain(title[1]))].append((zip_state[1], zip_state[2], phone[0] if phone else '', REGIONS + str(region)))
    return lookup


def normalize(raw, regions, retrieved):
    obj = json.loads(raw)
    if obj.get('status') != 'success':
        raise ValueError('Upstream search did not return success')
    entries = obj['data']['map_data']
    if not isinstance(entries, list) or not entries:
        raise ValueError('Upstream returned no location records')
    contacts = regional_contacts(regions)
    by_id, rejected, corrections = {}, [], []
    for item in entries:
        source_id, title = str(item['nid']), item['title'].strip()
        address, city = item['address_one'].strip(), item['city'].strip()
        state, postal = item['state'].strip().upper(), item['zip'].strip()
        lat, lng = item['position']['lat'], item['position']['lng']
        site = urlparse(item['info_url'])
        if not (title and address and city and state in STATES_AND_TERRITORIES and
                re.fullmatch(r'[0-9]{5}(?:-[0-9]{4})?', postal) and
                all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in (lat, lng)) and
                10 < lat < 75 and (-180 <= lng <= -55 or 120 <= lng <= 180) and
                site.scheme == 'https' and (site.hostname or '').endswith('.jobcorps.gov')):
            rejected.append({'id': source_id, 'title': title, 'reason': 'invalid location, missing required field, or unexpected website host'})
            continue
        phone = contact_url = correction_url = ''
        exact = [c for c in contacts[name_key(title)] if c[1] == postal[:5]]
        if len(exact) == 1:
            region_state, _, phone, contact_url = exact[0]
            # Individually reviewed 2026-12-15, official DOL regional directory confirms WY.
            if source_id == '322' and state == 'IA' and postal == '82501' and region_state == 'WY':
                corrections.append({'id': source_id, 'field': 'state', 'before': state, 'after': region_state, 'source': contact_url})
                state, correction_url = region_state, contact_url
            elif region_state != state:
                rejected.append({'id': source_id, 'title': title, 'reason': 'conflicting official state fields require manual review'})
                continue
        elif source_id == '322' and state == 'IA' and postal == '82501':
            rejected.append({'id': source_id, 'title': title, 'reason': 'documented state error; matching reviewed region contact source unavailable'})
            continue
        result = dict(title=title, category='jobs', address=address, city=city, state=state, zip=postal,
                      lat=lat, lng=lng, phone=phone, url=site.geturl(), source_name='U.S. Department of Labor / Job Corps',
                      source_url=API, source_record_id=source_id, source_updated='', retrieved=retrieved,
                      description=DESCRIPTION, contact_source_url=contact_url if phone else '', correction_source_url=correction_url)
        if source_id in by_id:
            if result != by_id[source_id]:
                raise ValueError(f'Conflicting duplicate upstream ID: {source_id}')
            continue
        by_id[source_id] = result
    rows = sorted(by_id.values(), key=lambda r: (r['state'], r['city'], r['title']))
    counts = Counter(r['state'] for r in rows)
    report = {'source_directory': DIRECTORY, 'source_url': API, 'eligibility_url': ELIGIBILITY,
              'retrieved': retrieved, 'upstream_sha256': hashlib.sha256(raw).hexdigest(),
              'upstream_records': len(entries), 'retained': len(rows), 'phones_regional_source': sum(bool(r['phone']) for r in rows),
              'mapped_source_coordinates': len(rows), 'states_covered': len(STATES & set(counts)),
              'missing_states': sorted(STATES - set(counts)), 'counts_by_state_and_territory': dict(sorted(counts.items())),
              'rejected': rejected, 'corrections': corrections,
              'caveat': 'Official directory snapshot, not independently confirmed hours, enrollment availability, or completeness. No missing coordinates imputed.'}
    return rows, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshots', type=Path, help='Offline folder containing job-all.json and region-{1..6}.html')
    parser.add_argument('--retrieved', help='ISO date (required when replaying a historical snapshot)')
    parser.add_argument('--out', type=Path, default=Path('.'))
    opts = parser.parse_args()
    snapshots = opts.snapshots
    opts.out.mkdir(parents=True, exist_ok=True)
    if snapshots and not opts.retrieved:
        parser.error('--retrieved is required with --snapshots')
    retrieved = opts.retrieved or datetime.now(timezone.utc).date().isoformat()
    raw = (snapshots / 'job-all.json').read_bytes() if snapshots else download(API)
    regions = {index: (snapshots / f'region-{index}.html').read_bytes() if snapshots else download(REGIONS + str(index))
               for index in range(1, 7)}
    rows, report = normalize(raw, regions, retrieved)
    with (opts.out / 'jobs_job_corps.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    (opts.out / 'jobs_job_corps_coverage.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
