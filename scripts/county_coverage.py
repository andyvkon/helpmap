#!/usr/bin/env python3
"""Aggregate approximate county coverage of HelpMap staged coordinate candidates."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from math import cos, isfinite, radians
from pathlib import Path
import re
from urllib.request import Request, urlopen
from zipfile import ZipFile

import shapefile
import shapely
from shapely.geometry import Point, box, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

BOUNDARY_URL = 'https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_county_500k.zip'
PRODUCT_URL = 'https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.2025.html'
BOUNDARY_SHA = 'aa976c00b181939755d0da757f4c7c2dc0103c3b3b4530fb2a91c2bb62fc777c'
BOUNDARY_FILENAME = 'cb_2025_us_county_500k'
STATE_FIPS = dict(s.split(':') for s in (
    '01:AL 02:AK 04:AZ 05:AR 06:CA 08:CO 09:CT 10:DE 11:DC 12:FL 13:GA 15:HI 16:ID '
    '17:IL 18:IN 19:IA 20:KS 21:KY 22:LA 23:ME 24:MD 25:MA 26:MI 27:MN 28:MS 29:MO '
    '30:MT 31:NE 32:NV 33:NH 34:NJ 35:NM 36:NY 37:NC 38:ND 39:OH 40:OK 41:OR 42:PA '
    '44:RI 45:SC 46:SD 47:TN 48:TX 49:UT 50:VT 51:VA 53:WA 54:WV 55:WI 56:WY'
).split())
TERRITORIES = {'AS', 'GU', 'MP', 'PR', 'VI', 'UM', 'FM', 'MH', 'PW'}
VALID_STATES = set(STATE_FIPS.values())
GUARD_METERS = 100.0


def polygonal(g):
    if g.geom_type in ('Polygon', 'MultiPolygon'):
        return g
    if g.geom_type == 'GeometryCollection':
        return unary_union([polygonal(x) for x in g.geoms if x.geom_type in ('Polygon', 'MultiPolygon', 'GeometryCollection')])
    return None


def load_boundaries(path):
    archive = path.read_bytes()
    digest = sha256(archive).hexdigest()
    if digest != BOUNDARY_SHA:
        raise ValueError(f'Census ZIP checksum does not match the pinned 2025 release ({digest})')
    with ZipFile(BytesIO(archive)) as z:
        parts = {ext: BytesIO(z.read(f'{BOUNDARY_FILENAME}.{ext}')) for ext in ('shp','shx','dbf')}
        prj = z.read(f'{BOUNDARY_FILENAME}.prj').decode()
    if 'GCS_North_American_1983' not in prj:
        raise ValueError('Unexpected coordinate reference system')
    reader = shapefile.Reader(**parts, encoding='utf-8')
    county = []
    repaired = 0
    for item in reader.shapeRecords():
        row = item.record.as_dict()
        state = STATE_FIPS.get(row['STATEFP'])
        if not state:
            continue
        geoid = row['GEOID']
        if not re.fullmatch(r'\d{5}', geoid) or not geoid.startswith(row['STATEFP']):
            raise ValueError('Unexpected county GEOID')
        geom = shape(item.shape.__geo_interface__)
        if not geom.is_valid:
            repaired += 1
            geom = polygonal(shapely.make_valid(geom))
        if geom is None or geom.is_empty or geom.geom_type not in ('Polygon','MultiPolygon'):
            raise ValueError(f'Missing county polygon: {geoid}')
        county.append((geoid, row['NAMELSAD'], state, geom))
    if len({g for g,*_ in county}) != len(county) or {s for _,_,s,_ in county} != VALID_STATES:
        raise ValueError('County identifiers or state coverage do not reconcile')
    return county, repaired


def join_point(tree, polygons, counties, state, lat, lng, guard_m=GUARD_METERS):
    if state in TERRITORIES:
        return None, 'territory_out_of_scope'
    if state not in VALID_STATES:
        return None, 'missing_or_unrecognized_state'
    try:
        lat, lng = float(lat), float(lng)
    except (ValueError, TypeError):
        return None, 'invalid_or_missing_point'
    if not (isfinite(lat) and isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180) or (lat, lng) == (0.0, 0.0):
        return None, 'invalid_or_missing_point'
    point = Point(lng, lat)
    options = tree.query(point, predicate='intersects')
    if len(options) == 0:
        return None, 'no_county_polygon_hit'
    if len(options) != 1:
        return None, 'border_or_overlap'
    i = int(options[0])
    geoid, _, matched_state, _ = counties[i]
    if state != matched_state:
        return None, 'source_state_disagrees_with_polygon'

    # Conservative local guard: require the whole 100 m box (in approximate
    # latitude/longitude offsets) to lie in one shape, not merely the point.
    # NAD83 and WGS84 decimal-degree coordinates are treated as near-aligned
    # for this coarse summary; this is not an address or cadastral check.
    dy = guard_m / 110_000.0
    dx = dy / max(0.001, cos(radians(min(89.999, abs(lat) + dy))))
    if lng - dx < -180 or lng + dx > 180 or abs(lat) + dy > 90:
        return None, 'border_or_overlap'
    guard = box(lng - dx, lat - dy, lng + dx, lat + dy)
    if not polygons[i].covers(guard) or len(tree.query(guard, predicate='intersects')) != 1:
        return None, 'border_or_overlap'
    return geoid, 'assigned_approximately'


ASSIGNMENT_FIELDS = ('source_name', 'source_record_id', 'category', 'county_geoid')


def register_key(mapping, row, geoid):
    key = tuple(row.get(field) for field in ASSIGNMENT_FIELDS[:3])
    if not all(isinstance(value, str) and value.strip() for value in key):
        return False
    if key not in mapping:
        mapping[key] = geoid
    elif mapping[key] != geoid:
        mapping[key] = None  # confusing duplicate key: fail closed
    return True


def write_assignments(path, key_geoids):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as data:
        writer = csv.writer(data)
        writer.writerow(ASSIGNMENT_FIELDS)
        writer.writerows((*key, geoid) for key, geoid in sorted(key_geoids.items()) if geoid is not None)


def aggregate(input_path, counties, repaired, boundary_date, key_geoids=None):
    raw = input_path.read_bytes()
    data = json.loads(raw)
    if not isinstance(data, list) or not data:
        raise ValueError('Input must be a nonempty array of staged map candidates')
    geoms = [geom for _,_,_,geom in counties]
    tree = STRtree(geoms)
    names = {g:(name,state) for g,name,state,_ in counties}
    county_counts, reasons, category_counts = Counter(), Counter(), Counter()
    state_status, category_geoids = defaultdict(Counter), defaultdict(set)
    for row in data:
        declared_state = str(row.get('state') or '').strip().upper()
        category = str(row.get('category') or 'unknown').strip().lower()
        group = declared_state if declared_state in VALID_STATES | TERRITORIES else 'unknown'
        geoid, reason = join_point(tree, geoms, counties, declared_state, row.get('lat'), row.get('lng'))
        reasons[reason] += 1
        if key_geoids is not None:
            register_key(key_geoids, row, geoid)
        state_status[group][reason] += 1
        category_counts[category] += 1
        if geoid:
            county_counts[geoid] += 1
            category_geoids[category].add(geoid)
    by_state = []
    for state in sorted(VALID_STATES | set(state_status)):
        state_geos = {g for g,_,s,_ in counties if s == state}
        present = state_geos & county_counts.keys()
        counts = state_status[state]
        total = sum(counts.values())
        by_state.append({'state':state, 'approx_counties_with_candidates':len(present), 'census_county_equivalents':len(state_geos),
                         'mapped_candidate_records':total, 'assigned_approximately':counts['assigned_approximately'],
                         'unknown_county_records':total-counts['assigned_approximately'], 'status_counts':dict(sorted(counts.items()))})
    return {'generated_at_utc':datetime.now(timezone.utc).isoformat(), 'candidate_snapshot_sha256':sha256(raw).hexdigest(),
            'metric':'approximate county coverage of staged candidates, not verified live coverage',
            'geometry_is_approximate':True, 'boundary_url':BOUNDARY_URL, 'boundary_product_url':PRODUCT_URL, 'boundary_release':2025,
            'boundary_scale':'1:500,000', 'boundary_crs':'NAD83', 'boundary_downloaded_utc_date':boundary_date,
            'boundary_sha256':BOUNDARY_SHA, 'census_county_equivalents_total':len(counties), 'geometry_repairs':repaired,
            'border_guard_meters_approx':GUARD_METERS, 'territories_joined':False, 'inferred_from_zip':False,
            'staged_point_candidates':len(data), 'approx_counties_with_candidates':len(county_counts),
            'assigned_approximately':reasons['assigned_approximately'], 'unknown_county_records':len(data)-reasons['assigned_approximately'],
            'status_counts':dict(sorted(reasons.items())), 'by_state':by_state,
            'by_category':[dict(category=c, staged_point_candidates=n, approx_counties_with_candidates=len(category_geoids[c])) for c,n in sorted(category_counts.items())],
            'covered_counties':[dict(geoid=g, state=names[g][1], county_equivalent=names[g][0], assigned_approximately=n) for g,n in sorted(county_counts.items())],
            'dependencies':{'shapely':shapely.__version__, 'pyshp':shapefile.__version__}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--boundary-zip', type=Path, default=Path(BOUNDARY_FILENAME+'.zip'))
    parser.add_argument('--boundary-downloaded-date', help='UTC ISO date for existing downloaded source')
    parser.add_argument('--output-dir', type=Path, default=Path('output'))
    parser.add_argument('--assignments', type=Path, help='Optional integration-only exact source-key to approximate GEOID CSV')
    args = parser.parse_args()
    if not args.boundary_zip.is_file():
        with urlopen(Request(BOUNDARY_URL, headers={'User-Agent':'HelpMap reproducible Census boundary aggregate'}), timeout=90) as response:
            args.boundary_zip.write_bytes(response.read())
        boundary_date = datetime.now(timezone.utc).date().isoformat()
    else:
        boundary_date = args.boundary_downloaded_date
        if not boundary_date:
            parser.error('--boundary-downloaded-date required for an existing archive')
    counties, repaired = load_boundaries(args.boundary_zip)
    key_geoids = {} if args.assignments is not None else None
    report = aggregate(args.input, counties, repaired, boundary_date, key_geoids)
    if args.assignments is not None:
        write_assignments(args.assignments, key_geoids)
        report['optional_source_key_assignments'] = sum(g is not None for g in key_geoids.values())
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir/'county_coverage.json').write_text(json.dumps(report, indent=2)+'\n',encoding='utf-8')
    with (args.output_dir/'county_coverage_by_state.csv').open('w', encoding='utf-8', newline='') as f:
        fields = ['state','approx_counties_with_candidates','census_county_equivalents','mapped_candidate_records','assigned_approximately','unknown_county_records']
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(report['by_state'])
    print(json.dumps({k:report[k] for k in ('staged_point_candidates','census_county_equivalents_total','approx_counties_with_candidates','status_counts')},indent=2))


if __name__ == '__main__':
    main()
