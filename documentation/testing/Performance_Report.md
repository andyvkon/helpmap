# HelpMap nearby-search performance benchmark

## What this measures

The comparison uses the actual HelpMap FastAPI endpoints backed by isolated SQLite fixtures. The legacy `GET /api/v2/grants/` returns every published resource; the bounded `GET /api/v2/resources/nearby` returns only resources within a requested radius. **These endpoints do different jobs.** This is a comparison for a local map view that previously fetched the whole published inventory before filtering it. It does not compare equivalent national downloads. The observed run used HelpMap snapshot `0765090` for the all-categories branch. Later category-specific filter updates are outside this measurement.

## Reproduce

From the repository root, in a Python environment with the pinned requirements installed:

```sh
python -m pip install -r requirements.txt
python scripts/benchmark_nearby.py --output documentation/testing/nearby_benchmark_results.json
```

Quick smoke check:

```sh
python scripts/benchmark_nearby.py --sizes 1000 --repetitions 3 --warmups 1 --output /tmp/helpmap-benchmark-smoke.json
```

- Fixed seed 45271; 1,000, 10,000, 50,000 and 100,000 generated records across a contiguous-U.S. coordinate envelope, with a small deliberately dense Palatine, Illinois area cluster. Exactly 10% drafts. These are synthetic fixtures, not published resources, a national load test, or actual pilot data.
- Nearby query: latitude 42.1103, longitude −88.0342, 10-mile radius, all categories, cap of 400. The endpoint enforces radius >0 and ≤100 miles and limit 1–500.
- The harness imports the app against a fresh disposable startup database, then builds a new database per size with the production schema/indexes and SQLite `ANALYZE`. No network listener, production writes, or actual provider contact.
- Three warmup requests and 20 measured sequential requests per endpoint at each size. The first endpoint is the full list, then nearby. p50 is the sample median and p95 is nearest-rank (19th of 20). Times include ASGI request handling, SQLite reads, Python filtering/sorting where used, JSON serialization and complete in-memory response-body assembly. Database creation, client-side JSON decoding, TCP, TLS, browser rendering and map tiles are excluded. Response sizes are uncompressed response body bytes.
- The harness captures each tested route's actual SELECT statement separately from timed requests, then executes SQLite `EXPLAIN QUERY PLAN`. Raw per-request observations and plans are in [nearby_benchmark_results.json](nearby_benchmark_results.json).

## Recorded results

Run timestamp: `2026-12-15T03:24:52.251826+00:00`. Python 3.12.16; SQLite 3.55.0; FastAPI 0.112.0; HTTPX 0.28.1.

| SQLite rows | Published | Full p50 / p95 (ms) | Full bytes | Nearby p50 / p95 (ms) | Nearby bytes | Nearby returned / matched | Capped? |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| 1,000 | 900 | 56.764 / 121.552 | 535,177 | 3.423 / 18.163 | 7,539 | 13 / 13 | no |
| 10,000 | 9,000 | 494.175 / 601.656 | 5,379,258 | 19.239 / 35.704 | 72,542 | 125 / 125 | no |
| 50,000 | 45,000 | 3042.478 / 4154.626 | 27,015,999 | 52.116 / 84.444 | 233,184 | 400 / 627 | yes |
| 100,000 | 90,000 | 10917.307 / 15319.831 | 54,061,678 | 95.776 / 447.608 | 233,270 | 400 / 1,255 | yes |

### SQLite plans (captured from actual route queries)

| SQLite rows | Full list | Nearby |
| ---: | --- | --- |
| 1,000 | `SEARCH grants USING INDEX idx_grants_status (status=?)` | `SEARCH grants USING INDEX idx_grants_status_lat (status=? AND lat>? AND lat<?)` |
| 10,000 | `SEARCH grants USING INDEX idx_grants_status (status=?)` | `SEARCH grants USING INDEX idx_grants_status_lat (status=? AND lat>? AND lat<?)` |
| 50,000 | `SEARCH grants USING INDEX idx_grants_status (status=?)` | `SEARCH grants USING INDEX idx_grants_status_lat (status=? AND lat>? AND lat<?)` |
| 100,000 | `SEARCH grants USING INDEX idx_grants_status (status=?)` | `SEARCH grants USING INDEX idx_grants_status_lat (status=? AND lat>? AND lat<?)` |

At 100,000 synthetic rows, the bounded response was 231.8× smaller for this map query. It returned 400 of 1,255 exact-radius matches.

## Interpretation limits

These numbers are a single shared-cloud run, not latency guarantees or concurrency capacity measurements. A larger radius or a densely clustered real inventory can increase lat-band candidate retrieval and the exact-distance/sort work. The response cap limits payload and returned records; it does **not** cap that work because the route reports the exact match count and sorts all matches before slicing. Remeasure with an anonymized representative distribution, urban 100-mile radius, category filtering, cold starts, concurrency and mobile network/browser traces before setting production targets. Global browsing needs a separate paginated or tiled experience; do not turn the full-list endpoint into the public map's load path.
