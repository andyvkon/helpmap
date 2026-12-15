# Weekly data refresh: operator runbook

Status: manual preview/staging is implemented. No job is scheduled, no production service is registered, and nothing publishes records automatically. This refresh does not alter the live `grants` table or mark a provider closed. It does not add an admin interface; use the stored review event to drive the existing moderation process.

## 1. Prepare one adapter for each full source feed

Copy `refresh.example.json` to a local config outside Git and replace its placeholder. Use an exported UTF-8 CSV relative to the config file, or replace `"csv": "..."` with a trusted local command and simple output filename. Example command configuration (adjust path to the parser in your checkout):

```json
{
  "id": "hud-housing",
  "command": ["{python}", "../../scripts/parse_hud_housing.py", "--outdir", "{outdir}"],
  "output": "hud_housing_assistance.csv",
  "min_records": 4000,
  "max_drop_fraction": 0.10,
  "retries": 2,
  "timeout_seconds": 180
}
```

An adapter command uses its config directory as working directory and runs without a shell. `{python}` resolves to this runner's Python executable and `{outdir}` to a private temporary stage for that feed. Commands run even in preview; **use reviewed, read-only adapters**, do not configure any command that writes to a live site, and do not put secrets in arguments. Adapter logs and snapshots stay private; do not upload them to a public workflow. If using a parser with several feeds, ensure it emits a full, usable CSV or exits nonzero. A weekly preview cadence in JSON is documentation, not a scheduler, and no automatic workflow runs against the network on PRs.

Required CSV fields: `title` or `name`, `category`, `source_name`, `source_record_id`, `source_url`, latitude/longitude in `lat` plus `lng` or `lon`. Optional contact, address, eligibility, cost, and other evidence fields remain in the staging payload. Identity is (adapter ID, source, stable provider record ID). Do not build the provider ID from a location or name that can change. Source IDs and stable source names must persist between runs. Do not use an incrementally scoped snapshot (e.g. only a particular state) in place of the nationwide feed.

## 2. Preview, check and queue

From repository root:

```bash
python scripts/refresh_resources.py --config /path/to/helpmap-refresh.json --db data/data.db
# After reviewing counts and changes, use the same pinned, local CSV snapshots on an authorized DB:
python scripts/refresh_resources.py --config /path/to/helpmap-refresh-pinned.json --db data/data.db --apply
```

Default preview reads SQLite without writing it or populating review tables (or compares to empty state if the DB is absent). It produces a private UTC run folder under `data/refresh-stage`: the exact normalized input, its SHA-256 in `report.json`, per-adapter logs if applicable, and per-record before/after `changes.jsonl`. New/changed/missing/reappeared counts compare to the last successfully queued snapshot. A count alone is not an instruction to publish, and ingestion/check timestamps alone do not trigger a change. Each input row needs valid finite coordinates and a source URL. Duplicate IDs, malformed rows, unexpectedly low total output, missing an entire prior source, substantial row drop, substantial source-ID churn, timeouts or exhausted retries stop the run before database writes. No earlier successful feed is committed if another fails. The runner refuses to treat an empty snapshot as authoritative. Inspect failed run reports and adapter logs rather than loosening source thresholds blindly. Note that applying a command-based configuration would fetch again; pin and compare the checksums of reviewed snapshots before applying.

Apply obtains a SQLite writer reservation, rechecks the plan, and creates a checked SQLite online backup (database only, file mode `0600`, parent `0700`) under `data/backups/helpmap-before-refresh-<UTC>.db`. It then writes only the snapshot and pending review tables in one transaction, rolling them back on failure. Missing means “absent from this feed,” not “closed.” A reviewer must investigate disappeared providers and approve any publication change through the existing process. Do not use a source label or HTTP status to infer a provider's real-world status. Save the run UTC ID, baseline data commit SHA, tested change/merge SHA, preview report, and operator decision in the development chronology; use `git rev-parse HEAD` from each relevant checkout. These values do not substitute for source timestamps or actual provider verification.

## 3. Recovery

Failed transactions roll back without a restore. Retain the pre-write backup and the failed report, check disk/permissions and source completeness, and retry manually after correction. If you must restore a past committed state, first stop every process using the live database, preserve the current DB and its SQLite WAL/SHM separately, run `PRAGMA quick_check` on the backup, and restore into a new protected file before an atomic replacement. Do not mix old `-wal`/`-shm` sidecars with the restored file. A full restore rolls back **all** app writes after the backup, so for a queue-only correction prefer a DBA review of only the refresh tables. Recheck live grants, pending reviews and application health before allowing writers again.

Before enabling any weekly automation, confirm the actual hosting/setup, least-privilege access, allowed sources, duplicate/partial-feed thresholds, retention, and who owns review of every report. Retain backups and logs per the application's access and retention policy. Tests:

```bash
python -m unittest discover -s tests -p 'test_refresh_resources.py' -v
```
