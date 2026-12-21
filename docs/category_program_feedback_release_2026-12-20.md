# Category navigation, program eligibility and accuracy feedback — 2026-12-20

Draft integration candidate for Staging only. No deployment, no edits to production DB/main. The previous housing-only candidate is expanded with 25 canonical categories plus All in one compact independently scrolling list (no second duplicate category picker). The order is editorial, emphasizing employment, education, tax and self-reliance; urgent shelter remains directly selectable. The optional Select several mode preserves API category unions. Housing and medical subcategory controls appear only when relevant. Counts use the existing coverage API. No price-based point filter is shipped until trusted structured cost fields and coverage counts are available.

All resource categories now have a readable program/service, cost, eligibility and application card. Only exact approved source identities receive program-specific rules; other cards explicitly say the exact program and costs are not listed. Program explanations work with mouse hover, keyboard or touch. Individual location availability or eligibility is not guaranteed. HUD Section 202 rules are shown only for a matched active Section 202 source record (62+, household income below 50% local AMI); a property with a general HUD elderly designation alone has no inferred age threshold.

Official guidance:
- HUD https://www.hud.gov/hud-partners/multifamily-programs
- HRSA https://bphc.hrsa.gov/compliance/compliance-manual/chapter9 (sliding fee; up to 100% FPG full discount or nominal fee, above 100 through 200% partial discount)
- Job Corps https://enrollmenthelp.jobcorps.gov/hc/en-us/articles/38111853723917-Am-I-eligible-for-Job-Corps
- WIC https://www.health.ny.gov/prevention/nutrition/wic/eligibility.htm
- Head Start https://headstart.gov/how-apply
- IRS https://www.irs.gov/individuals/free-tax-return-preparation-for-qualifying-taxpayers
- Social Security https://www.ssa.gov/benefits/
- EOIR https://www.justice.gov/eoir/list-pro-bono-legal-service-providers

Integrate the previously reviewed accuracy feedback feature (PR #8) including separate admin moderation queue. This integration includes an additive SQLite schema change, not a frontend-only release. Do not bypass the deploy guard: first diagnose Staging service health, confirm backup/integrity, review migration and run controlled Staging migration, then verify real site and submit synthetic end-to-end tests in a disposable test database only. Keep PR #8 as a separate audit trail, do not merge it on top of this integration candidate. Free-text reports can contain sensitive information despite warnings; moderators must keep notes private.

Tests: existing program-provenance tests expanded, full browser scripts updated for one category grid and multi-selection; feedback API tests are retained. Tests must run before controlled promotion. No new resource imports in this change.
