## Before vs after

| Item | Before | After |
|:--|:--|:--|
| iPhone 14 drawer | Clipping reproduced in local WebKit and Chromium | Scroll + controls reachable in emulation |
| National data | No current national production inventory was verified | 50,752 draft rows in a disposable local database |
| Data comparison | Legacy manual/draft ingestion | Fingerprints, review queue, dated backup and repeat-safe run |
| Local map query at 100k synthetic rows | Full payload 54.06 MB, p50 10.92 s | Nearby payload 233 KB, p50 95.8 ms; capped to 400 points |
| Coverage disclosure | No statistics page | Published and protected draft aggregates; approximate county equivalents and explicitly unknown organization totals |
| Language | English interface | EN, ES, UK, RU map interface; source/provider text unchanged |
| Automated checks | Earlier project tests | Latest application 46 passed, 0 failed; latest source 22 passed, 0 failed; browser results in QA appendix |
| Accessibility | No comparable full baseline audit | 34 observed axe checks at a specified snapshot, 0 automated violations; manual contrast required |
| Public release | Not assessed | Not production ready; no deployment |

The benchmark paths return different result sets. Times do not represent internet, concurrent traffic, live availability or production guarantees.

## Honest production-readiness assessment

| Area | Current disposition |
|:--|:--|
| Frontend | Pilot candidate after real-device tests and UI regression on a staging deployment |
| Backend | Local validated candidate; hosting, TLS, abuse limits and operational monitoring remain |
| Database | SQLite prototype suitable for bounded local testing; test backups/recovery under realistic load |
| Data quality | Real and traceable snapshots but mostly unverified at the individual-provider level |
| Nationwide coverage | Nationwide aggregate coverage; portable food points and other specialties are limited; referrals are not pins |
| Mobile and accessibility | Controlled browser evidence only, no full WCAG certification |
| Security | Local hardening and tests; no production security assurance, policy review or live pen test |
| Performance | Measured on 1k–100k synthetic rows in process; concurrent traffic and real-device tracing remain |
| Documentation | Architecture, source method, QA, release gaps and actual Git evidence available |
| Production readiness | Not authorized or deployed; start with a verified pilot instead of a bulk public launch |

### Session 12 → Session 13

| Measure | Before | After |
| --- | ---: | ---: |
| Total portable reviews | 71,114 | 71,125 |
| Map candidates | 65,720 | 65,727 |
| Utility map candidates | 0 | 7 |
| Illinois map candidates | 4,285 | 4,292 |
| Draft database import | 65,714 | 65,721 |
| Address-review records | 2,381 | 2,385 |
| Public releases | 0 | 0 |

### Session 14 → Session 15

| Measure | Before | After |
| --- | ---: | ---: |
| Portable review rows | 71,125 | 71,143 |
| Map candidates | 65,727 | 65,740 |
| Nevada map candidates | 650 | 663 |
| Utility map candidates | 7 | 16 |
| Release to public | 0 | 0 |

### Session 15 → Session 16

| Metric | Before | After |
| --- | ---: | ---: |
| Portable review records | 71,143 | 71,153 |
| Point candidates | 65,740 | 65,743 |
| Texas point candidates | 7,145 | 7,148 |
| Referrals | 3,015 | 3,018 |
| Public records released | 0 | 0 |

### Session 16 → Session 17

| Metric | Before | After |
| --- | ---: | ---: |
| Portable review rows | 71,153 | 71,165 |
| Total map candidates | 65,743 | 65,751 |
| California map candidates | 13,558 | 13,566 |
| Utility map candidates | 19 | 27 |
| Public records released | 0 | 0 |

### Sessions 18–19 follow-up

| Metric | Session 17 | Session 19 |
|---|---:|---:|
| Total private review rows | 71,165 | 71,172 |
| Map candidates | 65,751 | 65,757 |
| Illinois map candidates | 4,292 | 4,298 |
| Food pantry points in Illinois | 1 | 7 |
| Total isolated draft inserts | 65,745 | 65,751 |
| Application tests passed | 48 | 52 |
| Source tests passed / skipped | 36 / 1 | 38 / 1 |
| Public release | 0 | 0 |

### Session 21 increment

| Metric | Session 20 | Session 21 |
|---|---:|---:|
| Point candidates | 65,760 | 66,699 |
| California point candidates | 13,566 | 14,505 |
| Categories with points | 14 | 15 |
| Nonresidential substance use treatment points | 0 | 939 |
| Public releases | 0 | 0 |

### Session 22 increment

| Metric | Session 21 | Session 22 |
|---|---:|---:|
| Point candidates | 66,699 | 66,710 |
| Education point candidates | 0 | 9 |
| Map categories | 15 | 16 |
| Public releases | 0 | 0 |
