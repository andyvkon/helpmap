# Session 12: Official alternatives when the map has no result
## Date and objective
December 14, 2026, Chicago. Keep verified next steps on the map when there are no approved nearby pins or the search API is temporarily unavailable.
## Baseline and change
The three selected categories previously yielded only the national 211 link. The combined empty search now yields HUD Find Shelter, USAGov energy assistance, the Department of Justice survivor resources directory, and 211. Official links remain referrals, not map points. Duplicate destinations remain collapsed. External links open separately and do not transmit a Referrer from these search controls. All labels support English, Spanish, Ukrainian and Russian.
## Source and inclusion decisions
- [HUD Find Shelter](https://www.hud.gov/findshelter): public national referral. No implied bed availability.
- [USAGov energy assistance](https://www.usa.gov/help-with-energy-bills): official application and program guidance, not a claim of eligibility.
- [DOJ survivor resources](https://www.justice.gov/ovw/resources-victims-and-survivors): national and state support contacts. No private addresses added.
- The [local HHS LIHEAP map](https://hhs-acf.maps.arcgis.com/apps/dashboards/683ba3b0c2064498a4a60fc04644a1ea) lists 3,614 records. Backing data edit March 30, 2023. Exact item permissions could not be inspected: public layer queries work, item metadata returns 403. No rows were imported. Illinois DCEO explicitly identifies the familiar CEDA Chicago headquarters as not taking applications; do not convert a directory office address into a walk-in point.
## Verification
Chromium iPhone 14 emulation at the actual local FastAPI entry point backed by a disposable QA database: verified zero results across three selected filters, correct four distinct links, localized copy in all four languages, and an intercepted 503 response with the same fallbacks. The browser never followed the external referrals in test; content was independently read on the official pages. Mocked ZIP resolution and absent live map tiles are noted. All 48 backend tests passed. No production deployment, external contact, or data publication.
## Evidence
Screenshots: 01_before.png, 02_after.png, 03_backend_unavailable.png. Browser logs: browser_baseline.log and browser_after.log. Backend result: backend_after.log. User requested a national directory and evidence; the code, testing, and documentation were AI-assisted.
