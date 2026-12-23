# R09 bounded search and staging-scope performance

The nearby API previously projected all 19 metadata fields into Python for every row in the bounding box, retained every matched row, sorted the full set, then returned at most 500 results. R09 projects only ID/coordinates/category first, counts all exact-radius results, retains only the nearest requested number in a heap, and fetches full details for selected IDs in the same SQLite read transaction. Its order is exactly distance then ID; category counts and response schema are unchanged. The map still uses genuine geographic radius and antimeridian bounds.

For closed staging, the explicit fingerprint approval/withdrawal scan now accepts exact viewport/nearby bounds or a requested state. The result predicate itself is also restricted to those bounds, so a missing outer geographic clause cannot inadvertently expose a held draft. SQL binds scan parameters and uses SQLite's literal encoder to safely form the existing expression interface. Ledger qualification, withdrawal precedence, protected category exclusion and staging path guard remain unchanged. Both approval/withdrawal files are read on every request: no stale scope cache. With both lists empty, no fingerprint scan is needed; national summaries retain the full scope. Marker/area/state requests use one read transaction.

## Actual isolated baseline and candidate measurements

These are synthetic HTTP loopback measurements against the exact 4fb9f782 map router, not AWS or real visitors. Database integrity/counts unchanged; no actual provider or protected location data. Baseline: public 16k and 100k rows at 100/200 simultaneous requests, 600/600 HTTP 200. At 100k/200, p95 32.412s. Closed staging 16k with guarded draft ledger, 0/100 and 0/200 within 45s (all read timeouts). 100k staging baseline intentionally omitted after saturation. This is a test scalability blocker, not a reported live outage.

Standalone nearby projection candidate (before the staging bounded-scope change):
- 100k public / 100 concurrent: 100/100, p95 15.935s→10.363s, throughput 5.87→9.34 requests/s, identical total response bytes.
- 16k public / 200 concurrent: 200/200, p95 9.164s→6.526s, throughput 20.95→29.37 requests/s, identical response bytes.
- Dense 100-mile direct query p50: 16k 60.138→34.111 ms; 100k 620.299→215.558 ms, exact output.
- Profile of baseline staging 16k single query: 0.503s of 0.662s in staging scope, 15,472 fingerprints, 0.415s in fingerprint function.
- Bounded scope microbenchmark with 15 explicit approval and 6 withdrawal fingerprints, including ledger rows: 16k radius-box p50 305.818→92.006 ms, state 338.428→95.071; 100k radius-box 2098.337→680.213, state 2139.773→977.411 ms; exact ordered IDs and counts. This microbenchmark was executed during other isolated test activity, not an uncontended server guarantee.

Standalone 53/53 exact-response comparisons; integrated 110/110 byte-exact HTTP responses (1,600 synthetic mixed records, ledger and explicit withdrawals, national/state/radius/viewport/counts, antimeridian, polar/empty cases); six fingerprint and two dedicated route regression tests passed locally. Full hosted CI and actual Staging deployment remain required. Even improved burst p95 is not yet a satisfactory public Beta load target. Continue measurement, indexes and capacity tuning without weakening the visibility checks.

Integrated candidate, comparable 16k pending-scope synthetic ledger-only wave (empty explicit fingerprint files): baseline 0/100 within 45s → 100/100 HTTP 200, p50 5.235s, p95 7.994s, p99 8.103s, 12.191 successful requests/s, integrity OK and count unchanged. The empty-list fast path contributes substantially; real nonempty fingerprint lists need separate measurement. The candidate does not waive any gate. Additional nonempty and C200 waves are in progress.
