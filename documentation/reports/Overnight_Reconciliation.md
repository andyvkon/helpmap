# HelpMap | Overnight outcomes and release decision

**Use for controlled local review, not public production.** Andrii set priorities and release constraints; research, implementation, QA and reports were AI-assisted. Dataset figures are not counts of organizations or users served.

Early comparable baseline: validated December 14 21:45 CST private checkpoint 3ec29b5, not the live project. Latest: Session 27 data. The standalone application was independently tested in Session 26 and automated suites rerun in Session 27.

| Measure | Early checkpoint | Latest | Change |
|---|---:|---:|---:|
| Private review rows | 56,152 | 72,237 | +16,085 |
| Map candidates, before import deduplication | 50,758 | 66,795 | +16,037 |
| Draft inserts in disposable SQLite | 50,752 | 66,789 | +16,037 |
| Approximate Census county equivalents | 2,977 | 3,001 | +24 |
| Categories with points | 10 | 17 | +7 |
| Application tests passed | 46 | 52 | +6 |
| Source tests passed | 22 | 50 | +28 |
| County tests passed | 6 | 6 | 0 |
| Records this work released | 0 | 0 | 0 |

Priority states compared to the separately preserved pre-expansion four-state snapshot:

| State | Before | Latest | Change |
|---|---:|---:|---:|
| Illinois | 1,933 | 4,307 | +2,374 |
| Texas | 2,816 | 7,172 | +4,356 |
| Nevada | 177 | 665 | +488 |
| California | 5,750 | 14,569 | +8,819 |

Partition: 66,795 map candidates, 3,023 off-map referrals, 2,419 address reviews. First import rejected six duplicate candidates; repeat inserted zero. All 72,237 rows were blocked by the default gate. The 50-state and DC result is overall geography, not nationwide coverage by category. No independent organization or beneficiary count.

## Technical readiness

| Area | Before | Evidence after | Release gap |
|---|---|---|---|
| Frontend / mobile | Drawer clipping reproduced locally | 20 Chromium viewport/orientation tests on accessibility revision, earlier 20 WebKit tests. iPhone 14 bottom reachable in emulation | Real device, native keyboard and staging deployment acceptance |
| Backend | No clean standalone signoff | Loopback startup, public pages HTTP 200 and private statistics protection | Hosting, TLS, operations and load testing |
| Database and refresh | Manual review baseline | Isolated SQLite, repeat-safe import, dry-run and rollback; local workflow definitions | Live migration, recovery and scheduled external job not tested |
| Data and coverage | Earlier draft snapshot | Source-linked draft counts, scope-aware categories, approximate county equivalents | Source and record rights, current service and intake, sparse categories |
| Language | English interface | EN, ES, UK and RU map UI | No Polish/Arabic or unverified critical eligibility translation |
| Accessibility | No directly comparable full baseline | Keyboard and contrast improvements, five targeted axe checks without violations | Manual screen-reader journey and full conformance audit |
| Performance | Full 100k synthetic response: 54.06 MB, p50 10.92 s | Bounded nearby response: 233 KB, p50 95.8 ms | Different payload scope; no load, network or capacity guarantee |
| Security and privacy | Production posture not audited | Own-code defensive checks, same-origin defaults, gated draft stats | Production configuration, monitoring and credentials |
| Analytics and documentation | No independent statistics view | Separate public and authenticated totals; architecture, testing, source and operator guides | No claim of live geographic dashboard acceptance or organization matching |

Do not bulk publish. Start with a small pilot, approved sources, individually checked intake and an authorized staging environment. SNAP grocery stores are not enrollment offices or pantries; a legacy shelter point is not a count of beds. Old PDFs are historical snapshots, not the current status.

## Full category partition

| Category | Map candidates | States + D.C. with a point | Off-map referrals | Address reviews |
|---|---:|---:|---:|---:|
| affordable-housing | 24,457 | 51 | 1 | 1,938 |
| snap | 14,752 | 4 | 55 | 0 |
| childcare | 13,256 | 51 | 0 | 6 |
| medical | 11,465 | 51 | 0 | 0 |
| legal | 1,170 | 51 | 129 | 332 |
| substance-use | 939 | 1 | 0 | 0 |
| wic | 204 | 2 | 51 | 113 |
| veterans | 200 | 4 | 1 | 0 |
| jobs | 125 | 51 | 0 | 2 |
| mental-health | 84 | 18 | 1 | 0 |
| disability | 72 | 3 | 1 | 15 |
| utility | 27 | 4 | 33 | 10 |
| clothing | 14 | 11 | 1 | 1 |
| dental | 10 | 4 | 2 | 0 |
| food | 10 | 2 | 3 | 1 |
| education | 9 | 1 | 1 | 1 |
| shelter | 1 | 1 | 0 | 0 |
| benefits | 0 | 0 | 6 | 0 |
| domestic-violence | 0 | 0 | 2 | 0 |
| emergency-shelter | 0 | 0 | 1 | 0 |
| financial | 0 | 0 | 1 | 0 |
| refugee | 0 | 0 | 2 | 0 |
| rental-assistance | 0 | 0 | 1 | 0 |
| transportation | 0 | 0 | 2,731 | 0 |
