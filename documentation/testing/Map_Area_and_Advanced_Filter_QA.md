# HelpMap: Search this area and advanced filter QA

Test context: 2026-12-15 UTC (December 14 evening in Illinois), isolated FastAPI entry point and a disposable SQLite fixture database. Data in the screenshots is synthetic test data, not public provider evidence. CDN Leaflet 1.9.4 and MarkerCluster 1.5.3 assets were served from a local test cache; external map tiles were disabled during QA.

- Search this area reads the map center only on explicit click and sends it rounded to 0.01°. Panning, changing filters or radius after an area search, and the geolocation control do not automatically send an area query. No map location is written to client storage.
- The case used map center approximately 40.23424, –75.6789. The actual local request sent `lat=40.23&lng=-75.68&radius=10&limit=400&categories=mental-health&categories=dental`.
- The exact union returned two matching published fixtures. The unselected medical fixture and draft dental fixture were excluded. No forced map recenter after an area search.
- All 23 canonical categories are available through a keyboard-opened native disclosure, with checkboxes and apply/focus restoration. The original seven individual quick filters and All stayed available. Existing five-digit ZIP search, selected radius and quick-category refresh continued working.
- Nearby API regression tests also covered repeated categories, invalid list parameters, list cap, legacy aliases, exact canonical types, distance sorting and dateline wrap.
- This is browser device-profile emulation, not a test on a physical iPhone.

Passed: Chromium desktop and iPhone 14 profile; WebKit desktop and iPhone 14 profile; four focused nearby API tests; existing Chromium four-language localization smoke. Screenshots capture the open disclosure and actual returned results for each engine and profile.
