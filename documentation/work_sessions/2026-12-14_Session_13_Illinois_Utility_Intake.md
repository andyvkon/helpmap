# Session 13 — Illinois Utility Intake

- Date: December 14, 2026 CST (December 15 UTC).
- Objective: improve local utility assistance discovery with application contacts, without using outdated nationwide addresses.
- Baseline: 65,720 map candidates nationwide. The federal LIHEAP map layer reviewed earlier was last edited March 30, 2023 and was not ingested. Cook County CEDA headquarters is not an application site.
- Implementation: manually cross-checked 11 public LIHEAP intake leads against the county’s current program and 2026 outreach announcement, or the Palatine Township program and contact pages. Newer program phone numbers take precedence; the inactive or ambiguously mapped agency entries were omitted. No walk-in, funding or eligibility guarantee is asserted.
- Files: source facts and the Census reply in `documentation/data/inputs/`; a reproducible, private-only adapter and tests under `scripts/sources/`; staging allow-list and roadmap updated.
- Before / after: added seven approximate street-range points (one in Cook County and six in DuPage County), four address-review rows and zero public records. All seven landed in the expected Census county polygons. Non-exact directional matches for Wheaton, Naperville and West Chicago and a tie for Addison remain off the map. Raw match output is preserved.
- Tests: exact match, ZIP agreement, bad coordinate and tie cases plus full staging and disposable draft import. Actual run logs and source evidence accompany the review kit. The release gate remains default-deny.
- Next: reconcile the four held coordinates with official municipal GIS and confirm appointments, live availability and publication rights. Keep physical location and service area separate.
- AI-assisted development disclosure: Andrii Volivach supplied the product objective and Illinois priority; the source analysis, code, testing and report were implemented with AI assistance.

## Measured end-of-session results

Illinois map candidates moved from 4,285 to 4,292, utility map candidates from zero to seven. The overall review set has 71,125 rows: 65,727 map candidates across 14 categories, 3,013 referral records and 2,385 address-review records. Disposable import created 65,721 draft rows after six duplicate rejections. Repeat inserted zero. The default publication gate blocked all 71,125 rows. App: 48 passed. Sources: 29 passed, one skipped. No live changes.

Evidence: `01_actual_staging_and_county_assignments.png` is a screenshot of actual QA results, not the public map. The matching Git history entry identifies the commit.
