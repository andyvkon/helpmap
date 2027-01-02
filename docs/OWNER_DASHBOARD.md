# HelpMap owner dashboard (Staging candidate)

This is a private read-only owner view, separate from resource administration,
import, moderation and exact-IP operational security controls. It reuses the
existing suppressed summary, with no third-party analytics, raw visitor logs,
new cookies for public visitors, fingerprinting or precise locations.

## Owner access (not enabled merely by deploying the files)

The staged page is /owner-dashboard and uses one dedicated password. Never
substitute the existing ADMIN_TOKEN, scoped token, or the QA account password.
The operator must provision an independent password verifier via a protected
server-side environment file; do not paste credentials or hashes in GitHub,
chat, CI logs or shell history. Check the exact staging service's protected
EnvironmentFile and owner permissions before changing anything. The required
settings are:

    HELPMAP_OWNER_DASHBOARD_STAGE_ONLY=staging
    HELPMAP_OWNER_DASHBOARD_PASSWORD_HASH=pbkdf2-sha256:600000:<32 hex salt>:<64 hex digest>

Generate the verifier privately with Python's hashlib.pbkdf2_hmac("sha256",
password.encode("utf-8"), secrets.token_bytes(16), 600000). Use a randomly
generated unique password of at least 16 characters. Have the operator enter it
interactively twice (getpass); store only the resulting verifier in the protected
server-side configuration, mode 0600 or equivalent, not in repository files.

The UI stays disabled unless both settings are valid and the canonical resource
DB path is under /srv/helpmap-staging. Do not change production config or expose
Staging to the internet; existing Nginx Basic Auth remains separate. After
authorized staging restart, verify the disabled/invalid cases, successful login,
secure HttpOnly SameSite=Strict cookie, browsing/refresh, CSRF logout, expiration
and failed use of the cookie on technical admin APIs with a real owner account.
The server uses a fixed size in-memory session table (4), 30-minute idle expiry,
8-hour absolute expiry, global 8 logins/5 min admission limit. Restart and
password rotation revoke existing sessions. This is not MFA; multi-worker
deployments may require reauthentication and additional shared session design.
A future dedicated admin subdomain is not configured by this change.

## What is actually observed

- Opt-in per-tab sessions, total estimated active minutes, active tabs seen in
  the last 90 seconds (small counts suppressed); not unique people.
- Anonymous page, category, filter and action counts only where consent was
  given and the existing aggregate sources are enabled.
- Screen-size classes, broad arrival channels and manually selected search
  states, not device models or residence.
- The existing worker/API performance and optional host snapshot. Worker
  metrics are cumulative since process startup; not a per-user measurement.
- Exit counts and unique-person measurements are deliberately unavailable.
- Operational security controls are separate, use their existing restricted
  authorization and are not linked to analytics. No automatic blocking.
- If the existing aggregate/session paths are not activated or storage is
  unavailable, the owner sees a truthful status, not invented zero counts.
  Do not turn on telemetry without the established opt-in and retention gates.

No additional dependency, timer, database migration, import, or Production
change is required by this read-only dashboard.
