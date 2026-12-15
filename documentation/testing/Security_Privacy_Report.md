# HelpMap security and privacy verification
**2026-12-15 UTC • Development checkout • Baseline `0b6c59ee2f4d62d750d3dbd24cc0fddb054d45f3`**

This was a defensive source review and local regression run against an isolated SQLite database. No live site testing, outside targets, production records, real admin credentials, or deployment were involved.

| Check | Baseline | Updated main entry point |
|---|---|---|
| Browser origin rules | Wildcard, credentials, methods and headers enabled; unconfigured origin preflight returned HTTP 200 | Default same origin; a configured exact origin may read the public API, without credentials or an admin-token preflight |
| Draft access | Missing token correctly returned HTTP 401 | Still HTTP 401, including when published plus draft are requested; authorized access retained |
| Browser caching | No explicit API or admin page cache policy | API answers (including 401s) and the admin HTML use `Cache-Control: no-store` |
| Referrers and browser permissions | No explicit response policy | API/admin suppress referrer; public UI sends only origin cross-site; geolocation remains available to its own origin |
| Admin browser page | Third-party script; text input and known fallback; read request omitted pasted token | Same-origin assets with restrictive page CSP; masked input with no fallback; draft GET and publish/unpublish require the header |
| Headers | No application framing/MIME policy | Framing denied, MIME sniffing disabled; admin CSP excludes third-party script and network destinations |
| Admin verification | Environment-required secret, ordinary comparison | Environment-required secret retained; shared implementation uses constant-time comparison |

The root production-style entry point remains `uvicorn main:app`. `HELPMAP_PUBLIC_ORIGINS` is optional and accepts comma-separated exact HTTP(S) origins without paths. It does not replace authentication. Admin endpoints remain header-authenticated; do not expose a development token. Generate a unique token, set it in the hosting environment, and enforce HTTPS and administrative access limits at deployment.

## Privacy and launch boundaries
- Browser ZIP lookup uses the ZIP code already provided by the user and may call Zippopotam.us when no local match is available. Browser geolocation is requested on the location-button action. The map tile provider can infer the viewed area from tile URLs. The public map still uses third-party script/style and tile hosts; review their terms and disclose data flow before public launch.
- The app should not record visitor ZIPs/locations in analytics without a separately documented decision. The work did not inspect hosting logs or configure analytics, retention, proxy policy, TLS, or rate limits.
- Automatically collected resources remain drafts. A coordinate match is not authorization to publish a sensitive address or proof that service is currently available.
- The dormant legacy `admin_ui` router contains a separate token-cookie experiment and is not mounted by `main:app`. Do not enable it on production; do not run alternative/experimental launchers on a public host without separate review.
- This is not a comprehensive application security audit. Runtime dependency versions were left unchanged; `pip check` verified consistency, not the absence of known advisories. Do not infer deployed security from this checkout.

## Verification and CI
- Local Python suite: **17 tests passed** in the defensive-review checkout, including five focused access/cache/header checks.
- Local Chromium admin smoke: blank and invalid tokens denied, authorized review/publish/unpublish verified, and no external browser requests were made.
- GitHub Actions workflow is configured for main-branch pushes, pull requests and manual dispatch, with read-only repository permissions, pinned actions, and no scheduled production actions. After environment/dependency preparation, browser tests use local test data and pinned assets; no live website or service-availability checks run in CI.
- Hosted GitHub Actions execution has not been observed. Run it in the repository after integrating all changed test files to verify the runner environment.
