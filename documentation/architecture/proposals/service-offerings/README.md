# HelpMap issue #2 — reviewed service-offering schema and offline migration rehearsal

**Status: proposal and synthetic rehearsal only. Not deployed.** Target baseline: Staging branch `dot-review`, commit `dfa9d7492f97ee800b9efc8a22a72b6004c031c2`. The separate R10 schema/migration review gate remains mandatory. This package does not authorize or execute a runtime migration, alter GitHub, or import new resources.

## Design and invariants
- `hm_organization → hm_location → hm_offering` separates organization identity, physically accessible location, and program-specific service/pricing. A new offering may share an already reviewed location only after evidence-backed identity resolution. There is no automatic fuzzy merge.
- Each existing grant retains its exact ID and a one-to-one provisional legacy link. Original visibility, categories, source identity and original verification fields are preserved; raw source records and feedback remain untouched. Initial organization/location IDs are provisional legacy proxies, not independently confirmed distinct entities.
- All migrated costs, availability, safety and verification default to unknown/pending; old published rows are not silently relabeled as verified offerings. Existing grants and existing endpoints remain authoritative and unchanged.
- The proposed public-only projection excludes unreviewed, closed, confidential, administrative-only or paid services; reviewed referrals are distinguishable from direct services. Strict free results require explicit no-charge evidence and eligibility notes; they do not infer free from an organization name or combine unknown/sliding-scale/subsidized/paid offerings. Evidence fields are structurally required; code does not establish that a reviewer actually checked source facts or republication rights.
- Marker results and counts use the same predicate and distinct reviewed location keys. A location may have multiple genuine offerings, yielding one marker and multiple offering counts. Category counts report both measures; state and radius constraints operate on locations. Legacy coordinates and source identity are checked against reviewed anchors to fail closed when critical facts change.
- This is a public-only review projection, not an implementation of Staging Pending Review. The existing guarded Staging preview fingerprints, access checks and withdrawal ledger still require explicit compatible integration in a separate reviewed change.

## Reproduce safely
Uses Python 3 standard library and SQLite. From this extracted folder:

```sh
python -m unittest -v
python scale_rehearsal.py
```

The tests independently create disposable synthetic SQLite files, including the baseline grants and source-record/feedback schemas. For an *independently authorized closed offline snapshot only*:

```sh
python rehearse.py --workspace /path/to/isolated-offline \
  --source /path/to/isolated-offline/example.snapshot.sqlite3
```

By default this dry-run leaves no output database. Optionally append `--output /path/to/isolated-offline/example.rehearsal.sqlite3` to retain a private, new offline copy, never overwriting existing files. Do not point at a service directory or live database. Use a verified closed snapshot with a known checksum; snapshot acquisition is outside this package. Source is immutable read-only; symlinks/hardlinks, sidecars and existing targets are rejected. The script copies via SQLite backup to a disposable database, creates schema and seeds in one explicit transaction, validates integrity/foreign keys and original logical-table digests, and compares original SHA-256 before/after. Retained output is atomically no-clobber and mode 0600. Rollback and replay behavior are tested.

## Evidence and limitations
See `test-results.txt` and `scale-results.json`. All 6 synthetic tests passed, including actual CLI dry-run, preserving all original rows/columns, replay, a multi-service location and mixed cost filter, scope exclusions and evidence withdrawal/mutated address, refusal of unsafe paths, and transactional rollback. Scale test processed 16,595 **synthetic** legacy rows in 0.941 seconds; 16,595 provisional links and 16,595 unknown-cost offerings, zero reviewed/public locations or offerings, source SHA unchanged, unchanged synthetic categories and visibility, integrity OK. These are not live row counts, new resources, verified locations, or a Production performance guarantee.

Before rollout: separate migration review/approval, authoritative reviewed identity and service taxonomy, source and reproduction-rights evidence, audited review/import workflow, safe handling of stale and withdrawn records, migration coordination/concurrency and restore testing, Staging scope integration, API/UI/count/cache integration, realistic data QA and explicit Staging deployment approval under the migration gate. No live deployment, credentials, actual data collection, API/UI change or DB mutation was performed.
