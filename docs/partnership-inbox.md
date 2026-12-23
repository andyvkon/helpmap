# Private partnership inquiry MVP

The optional public form at `/partner` collects a professional name, organization,
business email, short proposal and explicit consent only. No documents, phone numbers,
immigration or case details, purpose beyond partnership consideration, external email,
notifications, marketing or published reviews. Browser input is memory-only; language
preference is the existing shared HelpMap setting. The owner-only inbox is
`/web/partnership-inbox.html`; the page shell contains no proposals or credentials.
Actual reads and review-status changes require the existing full owner token,
not control-center or review-moderator limited credentials. The token stays in memory.

The API uses strict same-origin JSON, capped streaming body, UUIDv4 idempotency,
duplicate fingerprint, contact and global rate limits, honeypot, and conservative
sensitive/contact/markup text filtering. These filters are **not** a complete PII or
bot detector; the owner must still review incoming proposals privately.
The separate SQLite file contains identifiable inquiries, and must never be committed,
included in public resource exports, distributed with NIW materials, placed in
the web root, or copied to Production from Staging. No request IP, user-agent, links,
resource data or review data is stored in this inbox. Infrastructure access logs remain
separate; do not configure body logging. All API responses use existing no-store policy,
and both shells use strict same-origin CSP.

## Staging activation gate (separate from code release)

There is **no migration of data.db or preview.db**. Missing/unconfigured/insecure
storage fails closed (HTTP 503), and no HTTP request creates a database file.
Only activate after the owner has reviewed privacy/retention and enabled a separate
retention task. Use the existing Staging service identity and root-managed environment;
never paste token values into chat or logs.

After the **exact** Staging commit has deployed and passed the complete QA,
the owner may run the included script once from the server console:

```shell
cd /srv/helpmap-staging/app
sudo bash scripts/activate_partnership_staging.sh <EXACT_40_HEX_DEPLOYED_COMMIT_SHA>
```

The script verifies the Staging service user, working directory, Git HEAD and
service state. It refuses to overwrite an existing private directory or
installation. It provisions only
`/srv/helpmap-staging/partnership-private` (0700, helpmap-staging)
and `inbox.sqlite` (0600), checks integrity and makes a dedicated **empty**
pre-activation SQLite backup (0600) that refuses to copy any database that
has ever held an inquiry. No admin token is required. The existing deployment
already creates separate resource DB backups; do not place those in this directory.

The script installs and starts a Staging-specific daily systemd retention timer,
verifies successful purge, writes a new root-owned Staging-only environment
drop-in (no existing secret file changes), reloads and restarts **only**
`helpmap-staging.service` after the owner runs it. It verifies the existing
Staging statistics route, the new non-data availability route from the live
service (HTTP 200; no submission), unauthorized inbox access (HTTP 401),
directory permissions and integrity. If verification fails, the script moves
its drop-in to the private directory, restores the preceding service environment
and attempts to restart **only Staging**, leaving retention enabled and the
private data intact. It does not touch Production or Git refs.

For explicit rollback after a successful activation (owner only):

```shell
sudo mv /etc/systemd/system/helpmap-staging.service.d/90-partnership-private.conf /srv/helpmap-staging/partnership-private/disabled-partnership-activation.conf
sudo systemctl daemon-reload
sudo systemctl restart helpmap-staging.service
sudo systemctl is-active helpmap-staging.service
sudo systemctl is-active helpmap-staging-partnership-purge.timer
```

Do not disable retention while private records remain. The daily timer calls
the credential-free, standard-library-only `python3 -B -m app.partnership_store purge`,
with no external network access; expired data is also purged before inbox/API
operations. Never make a routine backup of the identifiable inbox unless a
separate approved backup-retention mechanism guarantees each inquiry expires
from every copy by the same 90-day deadline. The supplied activation backup
is intentionally empty. Establish an owner privacy-request and retention
review process before any Production use. If retention fails, disable intake
until fixed. No claim of physical secure erasure from SSD/media or infrastructure logs.

## Rehearsal and rollback

1. Run unit and browser fixtures (synthetic only).
2. Initialize the dedicated file in a temporary 0700 directory, simulate proposals,
   verify integrity and backup/restore into a temporary copy.
3. Confirm owner-only read/status, no published review creation, no query/body in logs,
   unrelated DB hashes unchanged, file mode 0600. Confirm time-based purge.
4. Activate only on authorized Staging after environment is configured and tested.
5. Roll back by disabling the feature's environment and redeploying the prior tested
   code. Preserve the private DB in its restricted directory; never delete inquiries
   manually without the owner's approved privacy process. Retention task continues
   independently until the data expiry obligation is met.

Tests: `python -m unittest discover -s tests -p test_partnerships.py`,
`node --check web/helpmap/partnership.js` and `node --check web/partnership-inbox.js`.
Hosted full shell and browser checks are additionally required before activation. The activation script itself is owner-operated only after release; local verification is limited to shell syntax and isolated SQLite/API tests.
