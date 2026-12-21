# Housing program cards — source-backed metadata (2026-12-20)

This is a frontend-only, read-only candidate release. No change to the SQLite schema, resource statuses, Staging DB, or Production. Do not merge or trigger Staging deployment while service-health incident remains unresolved.

## Source and validation

- Official HUD ArcGIS item: https://www.arcgis.com/sharing/rest/content/items/f4721da932a94b218bdb5a861fd7429e?f=json (owner HUD.Official.Content; source describes approximate property locations, quarterly update, 09/2026 coverage).
- Official service: https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services/MULTIFAMILY_PROPERTIES_ASSISTED/FeatureServer/0
- Official program descriptions: https://www.hud.gov/hud-partners/multifamily-programs
- USDA Section 515: https://www.rd.usda.gov/programs-services/multifamily-housing-programs/multifamily-housing-direct-loans
- On December 20, 2026, 23,771 public property records were downloaded in bounded pages with complete object-ID reconciliation. A separate narrow projection fetched the public property-on-site telephone fields with matching object and property IDs. No individual management staff names, emails, demographic statistics, or private data were included. The data source does not establish current vacancies, waitlist acceptance, actual rent, admission eligibility, or admissions status.
- All 10,202 previously pinned HUD rows matched HUD property ID, normalized title, normalized street address, state, and ZIP. All had the source's active assistance flag. 10,145 have at least one supported program indicator. 57 remain generic assistance listings. Program indicators overlap: 8,484 Section 8; 3,019 Section 202; 36 Section 811; 621 Section 515 with Section 8. All have a listed client group; 8,436 have a syntactically valid property phone in HUD's public inventory (not confirmed current). HUD client group is a property designation, not individual eligibility.
- Canyon View Apartments 800001167: Section 8 flag, Section 515/8 flag, Elderly group, 67 assisted units, property phone (530) 346-8115. No claim of available units. The city of Roseville May 2026 affordable housing list also designates it seniors only; phone conflicts across directories are possible.

## Rendering

The static shard is fetched only on opening a matching housing card. No fetch during map movement, no tracking, no external browser data requests. Program data must match exact source name and URL plus property ID, normalized address, state, and ZIP. Failed or unmatched lookups show cautious generic labels. The program may be expanded on touch or keyboard; labels have four language translations. Property phone is a source-listed contact and not displayed if an existing resource phone is present. The link opens a HUD program-description page. Generic affordable housing, shelters and rental referrals show category-specific explanations, application guidance and unknown cost/eligibility where unsupported. No guesses at fees. Data does not assign verification status.

Shards contain the compact tuple [state, zip, normalized street, program indicator bitmask, client group, source active assistance indicator, assisted inventory count or null, source property telephone digits or null]. Bitmask 1 Section 8, 2 Section 202, 4 Section 811, 8 Section 515 with Section 8. Exact source flags are mapped conservatively. These are listing facts, not confirmation of present service. For reproducibility, use scripts/sources/build_hud_program_profiles.py with the selected public source JSON, six pinned HUD gzip feeds, output shard directory, and the property-phone source JSON. Snapshot reconciliation and conservative identity check must be repeated on refresh.

Local checks: node tests/test_housing_programs.js; JS syntax, Python compilation and full source count reconciliation. Added Chromium browser regression for exact source listing and generic unknown cost; browser CI required before deployment.
