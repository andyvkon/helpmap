# Run and verify the review build

The working branch is `dot/helpmap-2026-12-15`. The bundle contains real local commits and expects base commit `0b6c59e`, the original repository snapshot. No remote branch write was confirmed; main was not changed. The attached patches provide another recovery path.

## Restore a separate Git branch

From a clone of andyvkon/helpmap, obtain current remote main but do not check local work into main:

```bash
git fetch origin
git bundle verify /path/HelpMap_2026-12-15.bundle
git fetch /path/HelpMap_2026-12-15.bundle refs/heads/dot/helpmap-2026-12-15:refs/heads/dot/helpmap-2026-12-15
git switch dot/helpmap-2026-12-15
```

If the bundle is the only thing you have, first create an empty local checkout and fetch the exact prerequisite. It does not clone by itself:

```bash
mkdir helpmap-review && cd helpmap-review
git init
git fetch https://github.com/andyvkon/helpmap.git 0b6c59ee2f4d62d750d3dbd24cc0fddb054d45f3
git bundle verify /path/HelpMap_2026-12-15.bundle
git fetch /path/HelpMap_2026-12-15.bundle refs/heads/dot/helpmap-2026-12-15:refs/heads/dot/helpmap-2026-12-15
git switch dot/helpmap-2026-12-15
```

This reads from GitHub only. To review the code without access to the original repository, extract `source_code/HelpMap_source.tar.gz` to an empty folder and run the app from there. It is a source snapshot without Git history, not an installer.

An existing branch is not overwritten by force. Review the commits before a later optional push under your authorized GitHub account.

## Start a local copy

Use Python 3.12. In Bash:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export ADMIN_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

In Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ADMIN_TOKEN = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

- Visit `http://127.0.0.1:8000/` for the map, `/services` for official directory links, `/statistics` for coverage.
- A fresh database intentionally displays no public results. Use the test-only database smoke command below; do not publish the overnight research set just to fill the map.
- Statistics public view is for published rows. A valid token unlocks aggregate draft totals in the same browser session. Keep the token private. Restarting with a new environment token changes the key.
- Localhost on a laptop is not accessible as localhost on an iPhone. Use the documented browser emulation for reproducibility and arrange a separately authorized secure test deployment for physical hardware.

## Verify the private review dataset without publishing

```bash
python -m unittest discover -s tests -v
python -m pip install -r requirements-source-tools.txt
python -m unittest discover -s scripts/sources -v
python -m scripts.check_us_staging /path/to/staging/map_candidates.json
```

The last command uses a new temporary SQLite database and destroys it after validation. For a deliberate draft import into a separate local review checkout, first back up `data/data.db` using SQLite backup or with the server stopped, then follow `docs/us-source-staging.md`. Do not attach the working database to a public deployment. County assignments are approximate, nullable Census polygon matches, not ZIP guesses or official service areas. Re-importing an older already-staged record does not silently overwrite its existing review data.

## Before a production deployment

Confirm licensing and attribution per source; verify selected programs with providers; set approved authentication, TLS, network rules, observability and disaster recovery; perform physical device and accessibility acceptance testing. No scheduled external refresh or production deployment was enabled for this handoff.

For the latest figures use ../reports/Overnight_Reconciliation.md. Older incremental reports and PDFs are preserved as historical evidence. The standalone archive was independently extracted and launched with fresh requirements on Python 3.12 in Session 26.
