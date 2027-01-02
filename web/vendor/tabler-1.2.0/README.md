# Local Tabler UI subset for HelpMap admin

- Upstream: @tabler/core **1.2.0** (MIT), https://docs.tabler.io/ui and https://github.com/tabler/tabler/tree/v1.2.0.
- Verified npm tarball: https://registry.npmjs.org/@tabler/core/-/core-1.2.0.tgz
- npm SHA-512 (SRI): `sha512-Zrisg/pMi3c/X8AFbmwY6GNlWS/XPlW/jzt6grMar8ICOT7jO0weU9f/KCVgA49I1jMg2ev0uGxcpI5DP3CNdQ==`.
- Upstream compiled CSS (`package/dist/css/tabler.min.css`), SHA-256 `0ceb08e09d2e033081c468bea37295cc5b9947600e889aeadb6bbf8b0c9bd452`, 524,375 bytes.
- Vendored component CSS, SHA-256 `88f71d076d40177a90a77446f66b79ec7c472b3046e98617734e087c742a4e28`, 66,147 bytes / 11,631 gzip bytes (local zlib measurement, not an assertion about production compression).
- Exact package MIT LICENSE included (SHA-256 `ef5d45031adce79eeaf17f04a966871137589f9b60d18e4520ade84b291dcd05`). Tabler's pinned Bootstrap 5.3.5 dependency MIT license is also included from https://github.com/twbs/bootstrap/blob/v5.3.5/LICENSE.

The subset retains Tabler variables and selected official compiled card, button, form, list-group, badge, alert and container component rules. Data-image URL references are changed to `none` to respect HelpMap’s existing strict admin CSP; native select arrows are specified in the small app layout layer. No imports, fonts, JavaScript runtime, CDN, remote asset URL, tracker, package installation, dependency upgrade, service or database schema change. Only `/web/admin.html` loads these assets. Public pages remain unchanged.

To reproduce from the pinned official archive (offline after obtaining the archive):

```sh
python3 scripts/vendor_tabler_admin.py core-1.2.0.tgz web/vendor/tabler-1.2.0
sha256sum web/vendor/tabler-1.2.0/helpmap-admin-subset.css
```

The generator rejects a mismatched archive or compiled stylesheet. Its output must match the checksum above. Do not change version, license, component set or source URL without reviewing the resulting diff and updating this provenance.

Existing X-Admin-Token request headers, pagination/search and moderation remain unchanged. Existing staging-only CSV preview/apply still requires its preview digest, skips held or duplicate rows and writes only drafts; separately signed automation/import channel remains unchanged. Existing admin route and CSP are not weakened. This UI does not grant access or change publication status by itself.
