# Narrow public information-page content security policy

Seven exact non-map public document shells (resource detail, roadmap, impact,
reviews, services, statistics and favorites) use same-origin external scripts and
styles only. Their HTTP response policy denies inline scripts, plugins,
cross-origin fetches, form navigation, base-URL rewriting and embedding; external
user-clicked links still work. Geolocation, camera and microphone are unavailable
on these non-map pages. Referrers and caching are explicitly suppressed.

The interactive Leaflet map, its source/attribution services, external ZIP lookup,
and opt-in geolocation are deliberately outside this new policy; no permission or
content policy is weakened. Existing admin CSP, token controls and API no-store
remain unchanged. Browser tests use a harmless synthetic inline marker and
actual response headers and require no unexpected CSP violations or external
requests, alongside existing form/roadmap/resource and other regression tests.
This is defense in depth, not a comprehensive penetration-test certification.
