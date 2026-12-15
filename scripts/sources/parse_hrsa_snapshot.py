#!/usr/bin/env python3
"""Normalize the official HRSA nationwide service-site CSV for HelpMap review."""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

SOURCE_URL = 'https://data.hrsa.gov/DataDownload/DD_Files/Health_Center_Service_Delivery_and_LookAlike_Sites.csv'
CATALOG_URL = 'https://catalog.data.gov/dataset/health-center-service-delivery-and-lookalike-sites'
SOURCE_NAME = 'HRSA Bureau of Primary Health Care – Health Center Service Delivery and Look-Alike Sites'
STATES = set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split())
TERRITORIES = set('AS GU MP PR VI'.split())
VALID_AREAS = STATES | TERRITORIES | {'DC'}
ALLOWED_SETTINGS = {'Freestanding', 'Co-located with Hospital', 'Co-located with another organization'}
FIELDS = ('source_id', 'name', 'category', 'address', 'city', 'state', 'zip', 'lat', 'lon', 'phone',
          'url', 'source_name', 'source_url', 'source_catalog_url', 'source_updated',
          'source_retrieved_at', 'source_status', 'source_program', 'source_location_type',
          'source_setting', 'operator_name', 'verification_status', 'service_note')
REQUIRED_INPUT = ('BPHC Assigned Number', 'Site Name', 'Site Address', 'Site City', 'Site State Abbreviation',
                  'Site Postal Code', 'Site Telephone Number', 'Site Web Address',
                  'Geocoding Artifact Address Primary X Coordinate', 'Geocoding Artifact Address Primary Y Coordinate',
                  'Health Center Type', 'Site Status Description', 'Health Center Type Description',
                  'Health Center Location Type Description', 'Health Center Service Delivery Site Location Setting Description',
                  'Health Center Operating Calendar', 'Data Warehouse Record Create Date', 'Health Center Name')
PO_BOX = re.compile(r'\bP\.?\s*O\.?\s*Box\b', re.I)
SITE_NOTE = ('Call ahead to confirm this location accepts the public, what services it provides, '
             'hours, appointments, eligibility and any cost. This is not an emergency department listing.')
def clean(value):
    return ' '.join((value or '').split())

def update_date(value):
    try:
        return datetime.strptime(value, '%m/%d/%Y').date().isoformat()
    except ValueError:
        return ''

def website(value):
    if not value or re.search(r'\s', value):
        return ''
    target = value if re.match(r'https?://', value, re.I) else 'https://' + value
    try:
        parts = urlsplit(target)
        host = parts.hostname or ''
        if not re.fullmatch(r'(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,63}', host) or parts.username or parts.password:
            return ''
    except ValueError:
        return ''
    return target

def phone(value):
    digits = re.sub(r'[^0-9]', '', value)
    if len(digits) == 11 and digits.startswith('1'):
        digits = digits[1:]
    if len(digits) == 10 and digits[0] not in '01' and digits[3] not in '01' and len(set(digits)) > 1:
        return '+1' + digits
    return ''

def coordinates(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(lat) or not math.isfinite(lon) or not (-90 <= lat <= 90 and -180 <= lon <= 180) or not lat or not lon:
        return None
    return lat, lon

def format_row(row, retrieved_at):
    source_id, name, address, city, state, postal, tel, url, x, y, program, active, site_type, location_type, setting, calendar, updated, operator = (
        clean(row[field]) for field in REQUIRED_INPUT)
    if active != 'Active' or site_type != 'Service Site':
        return 'not_active_service_site', None
    if location_type != 'Permanent' or calendar == 'Seasonal':
        return 'nonpermanent_or_seasonal', None
    if setting not in ALLOWED_SETTINGS:
        return 'restricted_or_unknown_setting', None
    if state not in VALID_AREAS:
        return 'not_us_state_district_or_territory', None
    if not re.fullmatch(r'[0-9]{5}(?:-[0-9]{4})?', postal):
        return 'invalid_zip', None
    if not source_id or not name or not address or not city or PO_BOX.search(address):
        return 'missing_or_mailing_address', None
    position = coordinates(y, x)
    if position is None:
        return 'invalid_coordinates', None
    stamp = update_date(updated)
    if not stamp:
        return 'invalid_source_date', None
    tel, url = phone(tel), website(url)
    if not (tel or url):
        return 'no_usable_contact', None
    lat, lon = position
    return '', dict(source_id=source_id,name=name,category='medical',address=address,city=city,state=state,zip=postal[:5],
                    lat=lat,lon=lon,phone=tel,url=url,source_name=SOURCE_NAME,source_url=SOURCE_URL,
                    source_catalog_url=CATALOG_URL,source_updated=stamp,source_retrieved_at=retrieved_at,
                    source_status=active,source_program=program,source_location_type=location_type,source_setting=setting,
                    operator_name=operator,verification_status='official_registry_candidate',service_note=SITE_NOTE)

def normalize(raw, output, retrieved_at):
    rejected = Counter()
    source_dates = Counter()
    input_rows = 0
    accepted = []
    with raw.open(encoding='utf-8-sig', newline='') as f:
        records = csv.DictReader(f)
        missing = set(REQUIRED_INPUT) - set(records.fieldnames or ())
        if missing:
            raise ValueError(f'Unexpected HRSA CSV schema: missing {sorted(missing)}')
        for row in records:
            input_rows += 1
            source_dates[update_date(clean(row['Data Warehouse Record Create Date'])) or 'unknown'] += 1
            reason, item = format_row(row, retrieved_at)
            if reason:
                rejected[reason] += 1
            else:
                accepted.append(item)
    ranked = sorted(accepted,key=lambda i: (-bool(i['phone'])-bool(i['url']),i['source_id'], i['name'],i['address']))
    seen_id, seen_identity = set(), set()
    unique = []
    for item in ranked:
        key = tuple(re.sub(r'[^\w]', '', item[k].casefold()) for k in ('name','address','state','zip'))
        if item['source_id'] in seen_id or key in seen_identity:
            rejected['duplicate_id_or_same_name_and_address'] += 1
            continue
        seen_id.add(item['source_id'])
        seen_identity.add(key)
        unique.append(item)
    sites = sorted(unique, key=lambda i: (i['state'],i['zip'],i['name'],i['source_id']))
    with output.open('w',encoding='utf-8',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sites)
    counts = Counter(s['state'] for s in sites)
    return dict(source_name=SOURCE_NAME,source_url=SOURCE_URL,source_catalog_url=CATALOG_URL,
                source_retrieved_at=retrieved_at,source_warehouse_dates=dict(sorted(source_dates.items())),
                input_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),input_rows=input_rows,
                accepted_rows=len(sites),rejected_rows=input_rows-len(sites),rejection_reasons=dict(rejected),
                accepted_by_state=dict(sorted(counts.items())),states_with_candidates=len(STATES & counts.keys()),
                missing_states=sorted(STATES-counts.keys()),district_of_columbia_count=counts['DC'],
                territories_with_candidates=sorted(TERRITORIES & counts.keys()),
                accepted_with_phone=sum(bool(s['phone']) for s in sites),
                accepted_with_registry_site_url=sum(bool(s['url']) for s in sites),
                verification_notice='Official registry candidate records; not individual provider confirmation. '
                'Registry URLs are syntactically checked only; restricted, school and unknown settings are excluded.')

def run():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input',type=Path,help='Use a previously downloaded HRSA CSV instead of refreshing it.')
    ap.add_argument('--output-dir',type=Path,default=Path('.'))
    ap.add_argument('--retrieved-at',help='ISO 8601 retrieval timestamp to record for a saved input snapshot.')
    a = ap.parse_args()
    a.output_dir.mkdir(parents=True,exist_ok=True)
    got_time = a.retrieved_at or datetime.now(timezone.utc).isoformat(timespec='seconds')
    raw = a.input
    headers = {}
    if raw is None:
        raw = a.output_dir / 'hrsa_source_snapshot.csv'
        with urlopen(Request(SOURCE_URL,headers={'User-Agent':'HelpMap civic data ingestion/1.0'}),timeout=90) as response:
            headers = {k: response.headers.get(k) for k in ('Date','Last-Modified','ETag')}
            got_time = datetime.now(timezone.utc).isoformat(timespec='seconds')
            content = response.read(30_000_001)
            if len(content) > 30_000_000:
                raise ValueError('HRSA snapshot unexpectedly exceeded 30 MB')
            raw.write_bytes(content)
    elif not a.retrieved_at:
        ap.error('--retrieved-at is required with --input, to distinguish retrieval from normalization time')
    result = normalize(raw,a.output_dir/'helpmap_medical_hrsa_candidates.csv',got_time)
    if headers:
        result['http_headers'] = headers
    (a.output_dir/'helpmap_medical_hrsa_summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(f"HRSA: {result['accepted_rows']:,} candidates from {result['input_rows']:,} rows; "
          f"{result['states_with_candidates']} states; DC: {result['district_of_columbia_count']}; "
          f"territories: {', '.join(result['territories_with_candidates'])}")
    print('Excluded:',json.dumps(result['rejection_reasons'],sort_keys=True))
if __name__ == '__main__':
    run()
