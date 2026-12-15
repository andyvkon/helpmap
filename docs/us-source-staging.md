# HelpMap US dataset: review workflow

This is a staged source snapshot, not a verified national service directory. No raw snapshot or database needs to be committed. In particular, the app does not infer that a program is open just because its address appeared in an official list.

## What is inside

| Category | What was collected | What it does not establish |
|---|---|---|
| Food | [EPA/Hunger Free America source](https://www.epa.gov/sustainable-management-food/excess-food-opportunities-map), food-bank, pantry and meal-program points; use the exact ArcGIS URL in the CSV manifest | Current hours, open status, eligibility, or direct access at distribution hubs |
| Housing & Shelter | [HUD public housing authorities](https://hudgis-hud.opendata.arcgis.com/datasets/public-housing-authorities), [HUD counseling directory](https://www.hud.gov/housing-counseling), and one provider-page-confirmed local public shelter-registration intake point | Shelter beds, real-time capacity or emergency instructions; use [HUD's shelter locator](https://www.hud.gov/findshelter) for that |
| Medical | [HRSA service delivery sites](https://catalog.data.gov/dataset/health-center-service-delivery-and-lookalike-sites), narrowed to permanent public-facing candidates | Walk-in access, medical eligibility or cost |
| Legal | [LSC locator](https://www.lsc.gov/about-lsc/what-legal-aid/i-need-legal-help), [DOJ EOIR recognized organizations](https://www.justice.gov/eoir/recognized-organizations-and-accredited-representatives-roster-state-and-city), and [Legal Aid of West Virginia](https://legalaidwv.org/about-us/our-locations/) | Every office is general-purpose or free; DOJ locations primarily represent immigration services |
| Jobs | [Job Corps](https://www.jobcorps.gov/center-locations) and selected official [Illinois workNet](https://www.illinoisworknet.com/) centers | Job Corps is not general adult walk-in job placement; its eligibility differs from workNet |
| Clothing | [Dress for Success](https://dressforsuccess.org/network-member-list/) professional clothing referrals, small provider-page reviewed point set, and [local 211](https://211.org/about-us/your-local-211) fallback | A nationwide map of free clothing closets or universal eligibility |
| WIC | [USDA state contacts](https://www.fns.usda.gov/wic/program-contacts) and official clinic datasets for selected states | Address listings are not a nationwide clinic-point feed; older or temporary listings need review |

The Arlington Heights WIC row in the Illinois state feed was cross-checked with the [provider's WIC description](https://cookcountyhealth.org/services/womens-health/) and [clinic address](https://cookcountyhealth.org/locations/arlington-heights-health-center/). Do not add the same location a second time solely because it appears on both websites.

## Build and inspect

The adapters under `scripts/sources/` produce CSV files from named source snapshots. Read each adapter's flags and source notes before refreshing. Install project requirements; the legal adapter also uses Poppler's `pdftotext`. Run the clothing workflow in a scratch copy of its three helper scripts, since the combination step writes outputs alongside them. Source dates and retrieval timestamps are different. A nationally available directory or a state's single candidate does not imply comprehensive coverage.

From the repository root, point staging at the CSV files in the data archive's `sources/` directory:

```bash
python scripts/stage_us_resources.py path/to/sources/*.csv --output path/to/staging
python -m scripts.check_us_staging path/to/staging/map_candidates.json
```

- `resource_review.csv` is the moderation queue. Distinguish `map_candidate`, `address_review`, and `referral_only`. A Census address-range match is approximate, not a rooftop or a verified entrance.
- `coverage.json` shows exact per-category counts and missing states by review status, with territories counted separately and source file SHA-256 values.
- `map_candidates.json` is compatible with the existing draft-only importer. Original normalized source rows are retained as source snapshots. The dry-run and repeated-import tests use a disposable SQLite database.
- Coordinate, title and identity checks are automated. Hours, program availability, eligibility, fees, source reuse terms and across-source duplicates require review. Do not bulk-publish the archive.

To validate the import through the normal CLI, choose a limit greater than the number of staged records; its default is 500:

```bash
python -m app.parser_v1 --json path/to/staging/map_candidates.json --limit 100000 --dry-run
```

Publish only selected reviewed locations through the project's normal moderation workflow. Keep confidential locations and non-physical referrals off the public map. In public presentation, state the service type of each location and advise calling before visiting.
