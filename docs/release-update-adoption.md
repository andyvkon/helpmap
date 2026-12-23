# Public HelpMap release adoption

The map HTML and same-origin UI JS/CSS are fetched network-first with the HTTP
cache bypassed by the existing service worker. API, query-bearing navigation,
user records, and geolocation are never stored in Cache Storage.

The authorized Staging deployment publishes a small, same-origin
`web/helpmap/release-version.json` **only after the verified deployment**
with the exact shape `{"version":"<40-character Git commit SHA>"}`, by atomically
replacing the previous generated file. It is not tracked in Git and contains
no credentials, host configuration, repository path, or identifiers.

On opening or refreshing the map, the registration script reads the marker once
using `cache: no-store` and requests the corresponding service-worker script URL
(`service-worker.js?v=<version>`). The worker's tiny offline shell cache uses the
same version. Activation deletes only older `helpmap-public-offline-` caches;
unrelated caches and all favorite, language, analytics-consent, and session
preferences remain unchanged.

An existing page may reload **at most once per version per tab**, only while
adopting that version during its initial visible, untouched startup (eight
seconds maximum). First installation, an already-current worker, an active
form or search, a hidden tab, a missing/invalid marker, or unavailable session
storage never triggers forced navigation. A later controller activation is
safe without interrupting current work; the next ordinary page navigation is
network-first. If the marker is absent or offline, retain any existing
versioned worker and the existing offline fallback. No repeated polling,
credential changes, database migrations, or backend restart are necessary.

Production remains unchanged. If separately authorized in the future, the
Production deployment must publish the same opaque marker atomically after
its own successful release verification; never copy the Staging marker to
Production. Existing no-marker deployments retain current behavior without a
forced reload.

Regression: the isolated browser fixture uses a deliberately stale HTTP-cache
asset, version markers A/B/C, and a controlled marker-response pause. It checks
initial activation without reload, exactly one startup reload on B, no loop on
ordinary B refresh, active form preservation on C, marker-missing fallback,
and exact preservation of local/session preferences and unrelated caches.
The worker/registration unit tests cover hidden tabs, blocked session storage,
background controller changes, first install and same-version safeguards.
