#!/usr/bin/env python3
"""Closed, offline SQLite snapshot -> disposable migration rehearsal. Never deploy."""
from __future__ import annotations
import argparse, contextlib, hashlib, json, os, sqlite3, sys, tempfile
from pathlib import Path
from math import radians, sin, cos, asin, sqrt, isfinite

SCHEMA = Path(__file__).with_name("schema.sql")
COSTS = {'free_if_eligible','sliding_scale','subsidized','paid','unknown'}
CATEGORIES = set('food medical legal jobs clothing wic emergency-shelter affordable-housing rental-assistance mental-health substance-use dental refugee childcare snap utility transportation education financial tax-preparation veterans disability benefits'.split())
STATES = set('AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY'.split())
REQUIRED = set('id title category status address city state zip county_geoid lat lng source_name source_url source_record_id verification_date'.split())

class RehearsalError(RuntimeError): pass

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for x in iter(lambda:f.read(1024*1024),b''): h.update(x)
    return h.hexdigest()

def rows_digest(conn,table):
    # Hash ordered complete row payloads including historical raw_data; no raw rows in reports.
    h=hashlib.sha256()
    columns = [x[1] for x in conn.execute('PRAGMA table_info('+table+')')]
    for r in conn.execute('SELECT * FROM '+table+' ORDER BY id'):
        h.update(json.dumps(list(r),ensure_ascii=False,separators=(',',':')).encode()+b'\n')
    return {'columns':columns,'rows':conn.execute('SELECT COUNT(*) FROM '+table).fetchone()[0],'sha256':h.hexdigest()}

def closed_source(path,workspace):
    workspace=Path(workspace).resolve(strict=True)
    # Only an expressly designated offline-workspace directory. No real server paths.
    if workspace == Path('/') or str(workspace).startswith(('/srv/','/etc/','/home/ubuntu/')):
        raise RehearsalError("workspace must be isolated/offline, not a service directory")
    p=Path(path).absolute()
    if p.resolve(strict=True)!=p or not p.is_file() or not p.is_relative_to(workspace):
        raise RehearsalError("source must be a non-symlink offline snapshot inside workspace")
    if not p.name.endswith('.snapshot.sqlite3'):
        raise RehearsalError("source name must end .snapshot.sqlite3; refuse service DB names")
    if any(Path(str(p)+s).exists() for s in ('-wal','-shm','-journal')):
        raise RehearsalError("offline source must be closed, checkpointed, and free of sidecars")
    if p.stat().st_nlink!=1:
        raise RehearsalError("source must not be hard-linked")
    return p,workspace

def run_schema(conn):
    buf=''
    for line in SCHEMA.read_text().splitlines(keepends=True):
        buf+=line
        if sqlite3.complete_statement(buf):
            conn.execute(buf)
            buf=''
    if buf.strip(): raise RehearsalError("incomplete SQL proposal")

def migrate(conn,*,inject_failure=False):
    # No existing-table rewrites. All DDL+seed run in one transaction; no executescript().
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("BEGIN IMMEDIATE")
    try:
        if not REQUIRED.issubset({r[1] for r in conn.execute('PRAGMA table_info(grants)')}):
            raise RehearsalError("legacy schema mismatch; stop, do not infer missing fields")
        if conn.execute("SELECT COUNT(*) FROM grants WHERE id<=0").fetchone()[0]: raise RehearsalError("unexpected legacy ID namespace")
        if conn.execute("SELECT COUNT(*) FROM grants WHERE status NOT IN ('draft','published') OR status IS NULL").fetchone()[0]:
            raise RehearsalError("unexpected legacy visibility")
        run_schema(conn)
        conn.execute("""INSERT INTO hm_organization(organization_id,display_name)
          SELECT id,title FROM grants WHERE id NOT IN (SELECT grant_id FROM hm_legacy_grant_link) ON CONFLICT(organization_id) DO NOTHING""")
        conn.execute("""INSERT INTO hm_location(location_id,organization_id,anchor_grant_id,label,address,city,state,zip,county_geoid,lat,lng)
          SELECT id,id,id,title,address,city,state,zip,county_geoid,lat,lng FROM grants
          WHERE id NOT IN (SELECT grant_id FROM hm_legacy_grant_link) ON CONFLICT(location_id) DO NOTHING""")
        conn.execute("""INSERT INTO hm_offering(offering_id,location_id,service_category)
          SELECT id,id,category FROM grants WHERE id NOT IN (SELECT grant_id FROM hm_legacy_grant_link) ON CONFLICT(offering_id) DO NOTHING""")
        conn.execute("""INSERT INTO hm_legacy_grant_link(grant_id,organization_id,location_id,offering_id,original_visibility,original_category,
          original_source_name,original_source_url,original_source_record_id,original_verification_date)
          SELECT id,id,id,id,status,category,source_name,source_url,source_record_id,verification_date FROM grants WHERE true
          ON CONFLICT(grant_id) DO NOTHING""")
        conn.execute("""INSERT INTO hm_offering_provenance(offering_id,grant_id)
          SELECT offering_id,grant_id FROM hm_legacy_grant_link WHERE true ON CONFLICT(offering_id,grant_id) DO NOTHING""")
        # Preserve raw records in untouched resource_source_records, and check any pre-existing
        # linked object has exact relational consistency rather than ignoring collisions.
        invalid=conn.execute("""SELECT COUNT(*) FROM hm_legacy_grant_link m
          JOIN hm_offering o ON o.offering_id=m.offering_id
          JOIN hm_location l ON l.location_id=m.location_id
          WHERE o.location_id!=m.location_id OR l.organization_id!=m.organization_id""").fetchone()[0]
        expected=conn.execute("SELECT COUNT(*) FROM grants").fetchone()[0]
        linked=conn.execute("SELECT COUNT(*) FROM hm_legacy_grant_link").fetchone()[0]
        if invalid or linked!=expected: raise RehearsalError("legacy mapping mismatch")
        if inject_failure: raise RehearsalError("injected rollback fixture")
        if conn.execute("PRAGMA foreign_key_check").fetchall(): raise RehearsalError("foreign key check failed")
        conn.commit()
    except BaseException:
        conn.rollback(); raise

def public_projection(conn,*,cost=None,categories=(),state=None,radius=None):
    # Single predicate for scoped listing/count. Public-only; callers cannot widen to drafts.
    if cost is not None and cost not in COSTS-{'paid'}: raise ValueError('unsupported public cost')
    categories=tuple(categories)
    if any(x not in CATEGORIES for x in categories): raise ValueError('unsupported public category')
    where=[]; params=[]
    if cost: where.append("cost_model=?");params.append(cost)
    if categories: where.append('service_category IN ('+','.join('?' for _ in categories)+')');params.extend(categories)
    if state is not None:
        if not isinstance(state,str) or state.upper() not in STATES:raise ValueError("invalid state")
        where.append('state=?');params.append(state.upper())
    conn.row_factory=sqlite3.Row
    data=list(conn.execute("SELECT * FROM hm_reviewed_public_offerings"+(" WHERE "+" AND ".join(where) if where else "")+" ORDER BY location_id,offering_id",params))
    if radius is not None:
        lat,lng,miles=map(float,radius)
        if not all(isfinite(v) for v in (lat,lng,miles)) or not(-90<=lat<=90 and -180<=lng<=180 and 0<miles<=500): raise ValueError("invalid radius")
        def inside(r):
            dlat=radians(r['lat']-lat);dlng=radians(r['lng']-lng)
            a=sin(dlat/2)**2+cos(radians(lat))*cos(radians(r['lat']))*sin(dlng/2)**2
            return 3958.76*2*asin(sqrt(min(1,a)))<=miles
        data=[r for r in data if inside(r)]
    grouped={}
    for row in data: grouped.setdefault(row['location_id'],[]).append(dict(row))
    category_locations={}
    for r in data: category_locations.setdefault(r['service_category'],set()).add(r['location_id'])
    markers=[{'location_id':i,'label':v[0]['label'],'lat':v[0]['lat'],'lng':v[0]['lng'],'offerings':v} for i,v in grouped.items()]
    return {'unique_locations':len(markers),'offering_count':len(data),'category_unique_locations':{k:len(v) for k,v in sorted(category_locations.items())},'markers':markers}

def rehearsal(source,workspace,output=None):
    s,w=closed_source(source,workspace); origsha=sha(s)
    out=None if output is None else Path(output).absolute()
    if out is not None:
        if out.exists() or out.parent.resolve(strict=True)!=out.parent or not out.is_relative_to(w) or not out.name.endswith('.rehearsal.sqlite3'):
            raise RehearsalError("output must be non-existing .rehearsal.sqlite3 inside workspace")
    with tempfile.TemporaryDirectory(prefix='hm-offerings-',dir=w) as tmp:
        working=Path(tmp)/'candidate.sqlite3'
        with contextlib.closing(sqlite3.connect(s.as_uri()+'?mode=ro&immutable=1',uri=True)) as src:
            if src.execute("PRAGMA integrity_check").fetchone()[0]!='ok':raise RehearsalError('source integrity failed')
            with contextlib.closing(sqlite3.connect(working)) as dst: src.backup(dst)
        with contextlib.closing(sqlite3.connect(working)) as c:
            tables=['grants','resource_source_records']
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='resource_feedback'").fetchone(): tables.append('resource_feedback')
            before={t:rows_digest(c,t) for t in tables}
            migrate(c)
            after={t:rows_digest(c,t) for t in tables}
            if before!=after:raise RehearsalError('legacy content changed')
            counts={t:c.execute("SELECT COUNT(*) FROM "+t).fetchone()[0] for t in ('hm_organization','hm_location','hm_offering','hm_legacy_grant_link','hm_offering_provenance')}
            prospective=public_projection(c)
            # Rehearsal replay retains prior reviewed rows; test counts unchanged.
            migrate(c)
            if counts!={t:c.execute("SELECT COUNT(*) FROM "+t).fetchone()[0] for t in counts}:raise RehearsalError("replay count changed")
            if c.execute("PRAGMA integrity_check").fetchone()[0]!='ok':raise RehearsalError('copy integrity failed')
        if sha(s)!=origsha or any(Path(str(s)+x).exists() for x in ('-wal','-shm','-journal')):
            raise RehearsalError('source changed during rehearsal; discard output')
        if out is not None:
            os.chmod(working,0o600)
            os.link(working,out) # atomic, never overwrite an existing user file
        return {'mode':'offline-copy-rehearsal','source_sha256_before_after':origsha,'legacy_tables_preserved':before,'counts':counts,
                'reviewed_public_locations':prospective['unique_locations'],'reviewed_public_offerings':prospective['offering_count'],
                'sqlite_integrity':'ok','replay_counts_equal':True,'output_retained':out is not None,'live_changes':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace',required=True)
    p.add_argument('--source',required=True)
    p.add_argument('--output',help='optional new .rehearsal.sqlite3; omit for dry-run')
    a=p.parse_args()
    try: print(json.dumps(rehearsal(a.source,a.workspace,a.output),indent=2,sort_keys=True))
    except (RehearsalError,ValueError,sqlite3.Error,OSError) as e: print('REHEARSAL STOP:',e,file=sys.stderr);return 2
    return 0

if __name__=='__main__':raise SystemExit(main())
