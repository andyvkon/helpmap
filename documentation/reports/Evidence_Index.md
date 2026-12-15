# Evidence index for the HelpMap handoff

For the latest comparison, category inventory and limits, start with Overnight_Reconciliation.md (also supplied as a PDF). The Word addendum is designed to sit beside the existing HelpMap chronology, not to overwrite it.

| What to inspect | Where to find it |
|---|---|
| Source and repeatable local startup | source_code/HelpMap_source.tar.gz and documentation/runbook/Local_Review.md |
| Commit history for the overnight branch | documentation/reports/Git_History.tsv, source_code/HelpMap_2026-12-15.bundle and source_code/patches |
| Dated engineering narrative | documentation/work_sessions |
| Raw screenshots and browser output | evidence (session and device in each filename), and test_logs |
| Category and jurisdiction counts, data collection and methods | staging/coverage.json, staging/resource_review.csv, and documentation/data |
| Cases deliberately withheld | staging/prepublication_default_denial.json and portability_manifest.json |
| Repeat import and deduplication | staging/database_smoke.json |
| Application, source and spatial test outputs | test_logs |
| Lab accessibility, mobile and performance limits | documentation/testing |
| Design, data schema and API | documentation/architecture |
| Scope and priorities for the next phase | documentation/ROADMAP.md |
| Archive integrity | SHA256SUMS.txt (all package files except the hash list itself) |

The screenshots show selected local interactions, some with test fixtures; they are not production captures or measurements of service use. No private location should be published just because it appears in an internal review artifact. The documentation records the parts of the work performed with AI assistance.
