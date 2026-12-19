# Staging deployment smoke checklist

Use this checklist for code-only pushes to `dot-review`. Do not run it against production or merge this branch into `main` as part of a smoke check.

1. Record the intended commit SHA. Open the HelpMap QA run for that exact SHA; an earlier green run is not evidence of this deployment.
2. Require success for Offline Python tests, Offline Chromium QA, and Staging code deployment.
3. In the deploy job, confirm the reported deployed SHA, backup and integrity-check results for both staging SQLite databases, and the home, OpenAPI, and statistics checks.
4. For a user-facing change, separately open the authenticated staging site and check the intended behavior. Loopback HTTP checks do not establish external HTTPS, browser behavior, or map-count accuracy.
5. Record code deployment and data publication separately. Never import data, change schema or dependencies, or test live rollback as part of this checklist.

If the deploy is skipped, failed or missing, report that state with the run link and do not treat the commit as deployed. Do not paste credentials, environment values, or private log details into the report.
