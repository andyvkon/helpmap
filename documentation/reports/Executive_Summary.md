# HelpMap overnight engineering handoff

Snapshot: 2026-12-14 21:45:08 CST. Base 0b6c59e; tested branch dot/helpmap-2026-12-15. Current recorded head: 138cbcd.
Status: local prototype / pilot candidate. No production deployment, no hosted CI run, and no verified remote branch push.

## Executive summary

- Portable review data: 56,152 records across 23 categories including referrals; 50,758 point candidates and 50,752 isolated drafts after deduplication. Overall point coverage spans 50 states and DC and about 2,977 Census county equivalents. This is not comprehensive in each category.
- Internal research counted 65,331 rows, including 59,643 point candidates. Row-level exports for eight held sources are omitted. Neither stage establishes a public redistribution license or verified current services.
- Mobile: restored drawer scrolling and reachable controls on iPhone 14 emulation; ten target sizes plus four landscapes tested. Device hardware, screen-reader compatibility and manual contrast remain gaps.
- Data guardrails: actual source links, review statuses, protected-location withholding, idempotent import, a queue-only refresh, backups, and a default-deny prepublication report that makes no writes. Location, record presence and valid links do not verify service availability.
- Product: published-only bounded map search, protected intake statistics, public program directories, multilingual core UI, Census place search, an explicit area query, a limited Job Corps favorites pilot, and a static-only offline fallback. No draft dataset was released.
- Evidence: dated source and UI checks, technical architecture, individual AI-assisted work-session Markdown/PDF, English roadmap, local Git bundle and patches.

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

## Launch locally

1. Restore the Git bundle into the existing HelpMap clone or apply its commits on a separate branch. The bundle is based on 0b6c59e.
2. Create a fresh virtual environment and install requirements.txt. Use a strong environment-supplied ADMIN_TOKEN; never paste it into the repository or report.
3. Run uvicorn main:app --host 127.0.0.1 --port 8000. Open /, /statistics, or /services.
4. Use the draft-only import guidance in docs/us-source-staging.md and scripts/check_us_staging.py. Keep the full beta dataset off the public map.
5. Use documentation/testing, documentation/data and the evidence archive to verify and reproduce the session claims.

The project objectives and product decisions were supplied by Andrii Volivach. The code and QA in this overnight record were implemented with AI assistance. Resource coverage is not a claim of active users, service utilization or verified immigration benefit.

## Updated checkpoint: Session 13, December 14, 2026, Chicago

The earlier checkpoint figures above are superseded by 71,125 portable review rows: 65,727 draft map candidates in 14 categories, 3,013 referrals and 2,385 address-review rows. Disposable import recorded 65,721 drafts after six duplicates; repeat inserted none. Aggregate geography: 50 states and D.C., 3,000 approximate county equivalents. IL 4,292; TX 7,145; NV 650; CA 13,558. No public release or deployment. Latest tests: 48 application passes and 29 source passes, one skip. Earlier responsive suite: 40 browser-emulated scenarios passed, no physical-device test.

### Updated after Nevada intake (Session 15)

71,143 portable reviews include 65,740 map candidates, 3,015 referrals, and 2,388 held address reviews. Nevada 663 map candidates; other priority counts unchanged. 14 map categories and 3,000 approximate county equivalents. Default public release remains blocked. The targeted contrast and fresh Chromium 20-viewport suite are documented in Session 14.

### Updated after Texas utility intake (Session 16)

Current portable review set: 71,153 total, 65,743 point candidates, 3,018 referrals, 2,392 address reviews. TX 7,148 candidates; IL 4,292, NV 663, CA 13,558. Coverage aggregate remains 50 states + D.C., 14 point categories and 3,000 approximate county equivalents. Program pauses, unresolved addresses, and phone-only routing were screened before recommending any map contact. No publication.

### Session 17 snapshot

71,165 private review rows: 65,751 point candidates, 3,022 referrals and 2,392 address-review items. California 13,566; Texas 7,148; Illinois 4,292; Nevada 663. Coverage aggregate 50 states + D.C. and 14 point categories. No publication. California's eight new cards preserve the difference between application drop-off, telephone referral and scheduled availability; this increment covers utility assistance only.

### Most recent checkpoint: Cook County food intake (Session 19)

Private review total: 71,172 (65,757 point candidates, 3,022 referrals, 2,393 address reviews). Illinois 4,298; Texas 7,148; Nevada 663; California 13,566. Six new points are public-operator grocery distribution leads, not SNAP stores; one unmatched location remains off-map. Coverage is 50 states and D.C. in aggregate, not in every category. No production release. Latest QA: 52 application tests passed, 38 source tests passed and one skipped.

### Session 20 checkpoint: first reviewed Texas pantry cohort

The private export includes 71,176 review rows: 65,760 map candidates, 3,023 referrals, and 2,393 address reviews. Priority states: IL 4,298; TX 7,151; NV 663; CA 13,566. Ten food pantry locations in two states; 14 map categories overall. 52 app tests and 40 source tests passed, one conditional skip. No release. The 2,287 California DHCS source rows under research are not added to these totals.

### Session 21 checkpoint: California DHCS nonresidential program locations

The private export now has 72,115 records: 66,699 point candidates in 15 categories, 3,023 referral records, and 2,393 address reviews. State counts: IL 4,298; TX 7,151; NV 663; CA 14,505. Added 939 distinct street locations in 57 California counties under a separate substance-use category. Certification and county checks do not establish current intake, eligibility, cost or public release. No records published.

### Session 22 checkpoint: actual learner and job-seeker intake

72,129 private review records: 66,710 map candidates, 3,023 referrals and 2,396 address reviews. Illinois 4,307; Texas 7,153; Nevada 663; California 14,505. The first nine education map points and two workforce points raised coverage to 16 categories with points. No release. Texas ETPL rows remain aggregate research only.

### Session 23 checkpoint: Texas WIC intake

72,150 private review records: 66,723 map candidates, 3,023 referrals and 2,404 address reviews. Verified exact street matches for 13 Texas WIC intake sites; eight exceptions have no map pin. Priority point counts: IL 4,307; TX 7,166; NV 663; CA 14,505. One test-database import created 66,717 drafts; no public records were released.

### Session 24 checkpoint: disability employment intake

72,152 private records include 66,725 map candidates, 3,023 referrals and 2,404 address reviews. Added 2 Nevada district offices (Nevada now 665) and raised overall private map-category representation to 17. Existing priority state counts: IL 4,307; TX 7,166; CA 14,505. No public release.

### Session 25 checkpoint: California disability employment services

72,228 private rows, with 66,789 map candidates, 3,023 referrals and 2,416 address-review records. California now 14,569 map candidates. New disability pins: 64 across 36 California counties; 66 across the two pilot states. No records published.

### Session 27 checkpoint: Texas vocational rehabilitation intake

72,237 private rows: 66,795 map candidates, 3,023 referrals and 2,419 address reviews. Texas now 7,172 point candidates. Disability vocational rehabilitation: 72 sites across three states, six of them in this Texas increment. No public release.
