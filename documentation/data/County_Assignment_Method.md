# Approximate county coverage of staged HelpMap candidates

The December 15, 2026 UTC snapshot contained **59,642 staged point candidates**. Across the 50 states and Washington, DC, **58,431** could be approximately joined to **3,013 of 3,144** 2025 Census county or county-equivalent areas. This score is based on where the directory points fall, not an estimate of how many people can access services. It does not establish nationwide completeness, provider operation, or readiness for publication.

| Outcome | Staged candidate points |
| --- | ---: |
| Approximate county assignment | 58,431 |
| Left unknown: U.S. territories outside this county analysis | 887 |
| Left unknown: boundary guard, exact border or polygon overlap | 291 |
| Left unknown: publisher's state differs from boundary result | 32 |
| Left unknown: no known county polygon hit | 1 |
| Total | 59,642 |

The aggregate CSV has state-level counts. The JSON has those counts plus county-level aggregates keyed by five-digit Census GEOIDs and separate category coverage. A county counts once per metric if it has at least one assigned point; county counts across categories must not be added. No raw coordinates, addresses, or provider identifiers are exported.

## Boundaries and method

- [U.S. Census Bureau 2025 cartographic boundary files](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.2025.html), [county shapefile, 1:500,000](https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_county_500k.zip), downloaded December 15, 2026 UTC. The SHA-256 used for verification is reported with the output.
- Join longitude/latitude to a single Census polygon in the candidate's stated state. Treat vendor decimal-degree coordinates and NAD83 boundaries as near-aligned for this coarse metric; use an approximately 100 m guard in each direction from the point. Reject overlap, points outside a single polygon, and state mismatches rather than backfilling with a ZIP or nearest location.
- 2025 Census county-equivalent geography includes such areas as Connecticut planning regions and D.C. Simplified shorelines and source/geocoding error can undercount or mislocate points. Use this for stage-level geographic coverage, not precise boundaries or a routing decision.

## Reproduce offline after acquiring the Census source

```bash
python -m pip install shapely==2.2.0 pyshp==3.2.0
python -m unittest -v test_county_coverage.py
python county_coverage.py --input STAGING/map_candidates.json \
  --boundary-zip cb_2025_us_county_500k.zip --boundary-downloaded-date 2026-12-15 \
  --output-dir COUNTY_OUTPUT
```

The helper downloads the pinned Census archive if absent, verifies its SHA-256, and writes aggregate outputs only. It does not modify the staged data or make provider calls.

## Optional integration-only join

Add `--assignments COUNTY_OUTPUT_PRIVATE/county_assignments_approx.csv` to produce a nullable county data input for local/protected DB integration. It has exactly four columns: `source_name,source_record_id,category,county_geoid`. Only successful nonambiguous matches appear. Keys are exact staging values; do not trim, normalize, or coerce their type. Keep the GEOID as text (including any leading zeros). Validate the candidate snapshot SHA-256 before using the CSV; applying it to a different stage can silently mislabel unchanged keys whose coordinates or publisher state changed. Do not use it to mark listings verified, or publish the mapping. An absent matching key means the approximate GEOID remains null, not that no services exist in that county.
