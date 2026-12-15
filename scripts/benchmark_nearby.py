#!/usr/bin/env python3
"""Offline, disposable SQLite benchmark of actual HelpMap read endpoints."""
import argparse
import asyncio
import importlib
import json
import math
import os
import secrets
import platform
import random
import sqlite3
import statistics
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns

import fastapi
import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["ADMIN_TOKEN"] = secrets.token_hex(24)  # in-process benchmark only
from app import db, nearby_resources, routes  # noqa: E402

BASELINE_PATH = '/api/v2/grants/'
NEARBY_PATH = '/api/v2/resources/nearby'
CENTER = {'lat': 42.1103, 'lng': -88.0342, 'radius': 10, 'category': 'all', 'limit': 400}
SEED = 45271
CATEGORIES = ('food', 'medical', 'jobs', 'legal', 'shelter', 'clothing', 'wic')


def seed_db(size: int):
    rng = random.Random(SEED)
    db.init_db()
    published = 0

    def rows():
        nonlocal published
        for i in range(size):
            status = 'draft' if i % 10 == 0 else 'published'
            published += status == 'published'
            if i % 80 == 1:
                # Deterministic tight cluster in the 10-mile query around Palatine, IL.
                lat = CENTER['lat'] + rng.uniform(-0.065, 0.065)
                lng = CENTER['lng'] + rng.uniform(-0.085, 0.085)
                city, state, zipcode = 'Synthetic local sample', 'IL', '60067'
            else:
                # Broad contiguous-US coordinate envelope. NOT a population or real-provider model.
                lat, lng = rng.uniform(25, 49), rng.uniform(-124, -68)
                city, state, zipcode = 'Synthetic national sample', None, None
            yield (
                f'Synthetic resource {i:06d}',
                'Generated benchmark-only resource. No real contact, availability, or service is represented.',
                status, lat, lng, CATEGORIES[i % len(CATEGORIES)], 'By appointment', 12.0,
                f'https://example.test/resource/{i}', f'{100+i%90} Benchmark Ave',
                'Synthetic benchmark', 'https://example.test/source', str(i), None, city, state, zipcode,
                None, None,
            )

    conn = db.get_conn()
    try:
        conn.executemany(
            '''INSERT INTO grants (title, summary, status, lat, lng, category, working_hours,
                   weekly_service_hours, url, address, source_name, source_url, source_record_id,
                   phone, city, state, zip, verification_date, imported_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            rows(),
        )
        conn.execute('ANALYZE')
        conn.commit()
    finally:
        conn.close()
    return published


def nearest_rank(samples, fraction):
    return sorted(samples)[math.ceil(fraction * len(samples)) - 1]


async def run_case(app, path, params, repetitions, warmups):
    samples = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://benchmark.local') as client:
        for i in range(repetitions + warmups):
            t0 = perf_counter_ns()
            response = await client.get(path, params=params)
            total_ms = (perf_counter_ns() - t0) / 1_000_000
            response.raise_for_status()
            if i >= warmups:
                samples.append(total_ms)
        # Decode/validation is deliberately after timing, to isolate server path and body assembly.
        value = response.json()
    if isinstance(value, list):
        meta = {'returned': len(value), 'matches': len(value), 'truncated': False}
        assert all(row['status'] == 'published' for row in value)
    else:
        result = value['resources']
        meta = {'returned': len(result), 'matches': value['total'], 'truncated': value['truncated']}
        assert len(result) == min(value['total'], params['limit'])
        assert value['truncated'] == (value['total'] > params['limit'])
        assert [r['distance_miles'] for r in result] == sorted(r['distance_miles'] for r in result)
    return meta | {'response_bytes': len(response.content), 'p50_ms': round(statistics.median(samples), 3),
                   'p95_ms': round(nearest_rank(samples, .95), 3), 'samples_ms': [round(n, 3) for n in samples]}


async def explain(app, path, params, module):
    captured = []
    original = module.get_conn

    def traced_conn():
        conn = original()
        conn.set_trace_callback(captured.append)
        return conn

    module.get_conn = traced_conn
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://benchmark.local') as client:
            response = await client.get(path, params=params)
            response.raise_for_status()
    finally:
        module.get_conn = original
    statements = [statement for statement in captured if statement.lstrip().upper().startswith('SELECT') and 'FROM grants' in statement]
    assert len(statements) == 1, captured
    with sqlite3.connect(db.DB_PATH) as conn:
        return [row[3] for row in conn.execute('EXPLAIN QUERY PLAN ' + statements[0])]


async def benchmark(sizes, repetitions, warmups):
    report = {'utc': datetime.now(timezone.utc).isoformat(), 'python': platform.python_version(), 'sqlite': sqlite3.sqlite_version,
              'fastapi': fastapi.__version__, 'httpx': httpx.__version__, 'platform': platform.platform(),
              'repetitions_per_endpoint': repetitions, 'warmups_per_endpoint': warmups, 'seed': SEED,
              'baseline_endpoint': BASELINE_PATH, 'nearby_endpoint': NEARBY_PATH, 'nearby_params':CENTER, 'cases':[]}
    original_path = db.DB_PATH
    try:
        with tempfile.TemporaryDirectory(prefix='helpmap-benchmark-') as work:
            db.DB_PATH = Path(work) / 'startup.db'
            app = importlib.import_module('main').app
            for size in sizes:
                db.DB_PATH = Path(work) / f'fixture-{size}.db'
                published = seed_db(size)
                baseline = await run_case(app, BASELINE_PATH, None, repetitions, warmups)
                nearby = await run_case(app, NEARBY_PATH, CENTER, repetitions, warmups)
                assert baseline['returned'] == published
                baseline['sqlite_plan'] = await explain(app, BASELINE_PATH, None, routes)
                nearby['sqlite_plan'] = await explain(app, NEARBY_PATH, CENTER, nearby_resources)
                row = {'database_rows':size, 'published_rows':published, 'draft_rows':size-published,
                       'database_bytes':db.DB_PATH.stat().st_size, 'baseline':baseline, 'nearby':nearby}
                report['cases'].append(row)
                print(f'{size:,}: full={baseline["returned"]:,} rows / {baseline["p50_ms"]:.3f} ms p50; '
                      f'nearby={nearby["returned"]:,}/{nearby["matches"]:,} rows / {nearby["p50_ms"]:.3f} ms p50', flush=True)
    finally:
        db.DB_PATH = original_path
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', nargs='+', type=int, default=[1_000, 10_000, 50_000, 100_000])
    parser.add_argument('--repetitions', type=int, default=20)
    parser.add_argument('--warmups', type=int, default=3)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if min(args.sizes) <= 0 or args.repetitions <= 0 or args.warmups < 0:
        parser.error('sizes and repetitions must be positive; warmups may be zero')
    result = asyncio.run(benchmark(args.sizes, args.repetitions, args.warmups))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    else:
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
