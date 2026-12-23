# Offline HelpMap Staging-to-Production rehearsal
This adds an isolated dry run to the existing release_gate and same-UTC-day release_preflight. Never point it at an operational database or service mount. No network, server deployment or production authorization. It opens a separately obtained offline target-shaped SQLite backup read-only and writes only to fresh temporary copies that are discarded. It returns aggregate counts and the SHA-256 of the reviewed input manifest. The digest identifies observed bytes; it is not a signature or user authorization.

After an owner-approved internal export, keep the offline snapshot, resource review CSV, source/record approvals and preflight manifest together in a private directory. Capture source visibility from the authenticated staging export as `record_status=published`; do not manually mark Pending Review rows as Published or infer publication from map visibility. Form the gate manifest first using the existing documented release_preflight workflow. Example from repo root:

    python -m scripts.release_rehearsal --offline-copy \
      --snapshot /private/offline-destination-copy.sqlite --manifest /private/preflight.json \
      --staging /private/resource_review.csv --sources /private/source_decisions.json \
      --reviews /private/record_decisions.json

The tool re-verifies same-day approvals, row fingerprints/byte digests, explicit source state, and integrity. It makes a verified backup, applies conservative inserts to a candidate copy, exercises replay (zero inserts), and restores the backup to another copy, verifying logical checksum and before/after counts. It blocks conflicting identities and simple same-address/category possibles instead of overwriting. A failed batch rolls back the copied transaction. Output `published=0` is deliberate.

Release limits: this is a rehearsal of a subset with current destination grants columns only. No fuzzy dedup, geo/address verification beyond the existing gate, application-side route/user checks, migration of source tracking, in-place updates, production backup process, or deploy/rollback orchestration is implemented. Future promotion requires separate owner authorization, source-approved rows, real environment/snapshot parity, independently reviewed destination/write tooling, protected backup and proven restore, and observed post-release health/count checks. Never copy the whole Staging DB to Production.

Tests from repo root: `python -m unittest discover -s tests -p 'test_release*.py'`. Six new synthetic tests pass; no live database accessed.
