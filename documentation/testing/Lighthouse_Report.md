# HelpMap controlled Lighthouse audit

Official Google Lighthouse 13.8.0. Actual browser: Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/151.0.7922.34 Safari/537.36.

Baseline revision: 0b6c59ee2f4d62d750d3dbd24cc0fddb054d45f3. Review revision: 874f8a706c2ed774bf8e7246b947c70951551932.

The audit navigated to the actual FastAPI home route in each checkout. A temporary SQLite database contained the same seven synthetic published resources. The only controlled HTML fixture edit was to route the original four pinned Leaflet and MarkerCluster CDN references to byte-identical local copies. Stadia map tiles and Zippopotam.us geocoding were blocked. No production endpoint, user data, nearby lookup or live basemap was benchmarked. The audit scores are lab observations, not production scores or device-accessibility certification.

Each navigation started a fresh Chrome process; Lighthouse's standard storage reset and simulated throttling stayed enabled. The desktop preset was used for desktop. Exact screen/CPU/network configuration and timestamps are in the untouched Lighthouse JSON. Results below keep repeats separate so run-to-run variation is visible.

| Profile | Revision | Trial | Fetch UTC | Performance | Accessibility | Best practices | LCP (s) | Total blocking (ms) | CLS |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| mobile | before | 1 | 2026-12-15T03:41:19.506Z | 69 | 94 | 100 | 3.04 | 774 | 0.000 |
| mobile | after | 1 | 2026-12-15T03:41:43.820Z | 88 | 100 | 100 | 3.07 | 73 | 0.000 |
| mobile | before | 2 | 2026-12-15T03:42:42.550Z | 89 | 94 | 100 | 2.95 | 2 | 0.000 |
| mobile | after | 2 | 2026-12-15T03:43:08.877Z | 79 | 100 | 100 | 3.87 | 71 | 0.000 |
| desktop | before | 1 | 2026-12-15T03:42:01.375Z | 100 | 94 | 100 | 0.58 | 0 | 0.000 |
| desktop | after | 1 | 2026-12-15T03:42:18.444Z | 97 | 100 | 100 | 1.02 | 0 | 0.000 |
| desktop | before | 2 | 2026-12-15T03:43:30.075Z | 99 | 94 | 100 | 0.76 | 14 | 0.000 |
| desktop | after | 2 | 2026-12-15T03:43:48.039Z | 99 | 100 | 100 | 0.76 | 0 | 0.000 |

## Interpretation

- Mobile: performance 69–89 vs. 79–88; accessibility 94 vs. 100; best practices 100 vs. 100 (baseline, then review).
- Desktop: performance 99–100 vs. 97–99; accessibility 94 vs. 100; best practices 100 vs. 100 (baseline, then review).
- The baseline contrast findings affected muted drawer labels/text and the desktop map attribution. The baseline also lacked a single main landmark. The review passed those automated checks.
- Do not infer a reliable speed improvement. The first mobile baseline got a slower-CPU warning and its blocking time differed substantially from the second baseline. Local blocked-asset audits do not measure real map startup or latency.

## Scored audit failures and warnings

- **desktop after:** No failed scored binary audits recorded. Warnings: The page may not be loading as expected because your test URL (http://127.0.0.1:8841/) was redirected to http://127.0.0.1:8841/web/helpmap/index.html. Try testing the second URL directly.
- **desktop before:** color-contrast, landmark-one-main Warnings: The page may not be loading as expected because your test URL (http://127.0.0.1:8840/) was redirected to http://127.0.0.1:8840/web/helpmap/index.html. Try testing the second URL directly.
- **mobile after:** No failed scored binary audits recorded. Warnings: The page may not be loading as expected because your test URL (http://127.0.0.1:8841/) was redirected to http://127.0.0.1:8841/web/helpmap/index.html. Try testing the second URL directly.; The tested device appears to have a slower CPU than  Lighthouse expects. This can negatively affect your performance score. Learn more about [calibrating an appropriate CPU slowdown multiplier](https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md#cpu-throttling).
- **mobile before:** color-contrast, landmark-one-main Warnings: The page may not be loading as expected because your test URL (http://127.0.0.1:8840/) was redirected to http://127.0.0.1:8840/web/helpmap/index.html. Try testing the second URL directly.; The tested device appears to have a slower CPU than  Lighthouse expects. This can negatively affect your performance score. Learn more about [calibrating an appropriate CPU slowdown multiplier](https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md#cpu-throttling).

An audit for failed network requests or console errors can include the deliberately blocked tiles. Manual checks and diagnostics, including physical Safari, assistive technology, protected routes, and real-world map loading, are out of scope. Do not treat a higher accessibility score as conformance. The scores compare full revisions, not any one change. Lab performance varied between trials and should not be reported as a production speed guarantee.

Configuration: Lighthouse 13.8.0, JSON + HTML outputs, en-US, simulated throttling, default mobile and desktop presets, normal reset, only performance/accessibility/best-practices, explicit tile/geocoder URL blocks. The run-specific effective configuration is recorded in each JSON report.
