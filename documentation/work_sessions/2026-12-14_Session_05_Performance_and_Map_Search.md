# HelpMap work session 05: Performance and Map Search

- Session ID: HELPMAP-2026-12-14-05
- Actual local commit interval (Chicago): Dec 14 21:18:17–21:31:21 CST
- Report generated: 2026-12-14 21:45:08 CST
- Relevant local Git commits: 1047da7, 0765090, eea7d81

## Development objective
Limit map data transfer and measure the architecture locally.

## Initial problem and technical assessment
The legacy route returned every published row, which is unsuitable for each search on a large national collection.

## Implementation and code changes
Added indexed published-only radius filtering, exact distances, caps and a clear fallback. Added explicit area search, advanced multi-category filters and city/state representative points from the Census Gazetteer. The benchmark used the all-category path in an isolated database.

Technologies: Python, FastAPI, SQLite, HTML/CSS/JavaScript, Leaflet, Playwright and Git, as applicable.

Files: app/nearby_resources.py; app/db.py; scripts/benchmark_nearby.py; documentation/testing/Performance_Report.md.

## Sources and testing methodology
Public agency/nonprofit sources are listed in the data source manifest where relevant. QA used local, isolated databases or clearly identified browser fixtures, with no production writes.

## Results, before and after, and remaining limitations
At 100,000 synthetic rows, full vs bounded p50 was 10,917.307 versus 95.776 ms. Returned bytes were 54,061,678 vs 233,270 (400 of 1,255 exact matches); operations and payloads differ. No production load capacity asserted.

## Evidence and next steps
Evidence: actual machine-readable benchmark observations, query plans and an audit browser capture. Reproduce from the tested branch and review any remaining deployment or data-quality gaps in documentation/ROADMAP.md.

## AI-assisted development disclosure
Andrii Volivach supplied the project objectives, scope and priorities. The changes and tests described here were executed with AI assistance. This record does not attribute autonomous implementation to the petitioner as manual work, or show that resources were used or services delivered.
