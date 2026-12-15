# HelpMap public offline shell

Add these tags inside the head of web/helpmap/index.html, once:

```html
<meta name="theme-color" content="#0d1624">
<link rel="manifest" href="./manifest.webmanifest">
<link rel="apple-touch-icon" href="./icons/helpmap-192.png">
<script src="./pwa-register.js" defer></script>
```

The manifest and service worker are scoped under /web/helpmap/. The installed launch URL is the public map, not an admin or analytics page. The worker activates only on supported secure origins (HTTPS, or localhost for testing). After one successful online activation, a network failure on the exact public map URL displays a saved offline notice. The map itself is network-only; no API response, map tile, user ZIP, query-bearing URL, geolocation, external asset, admin route, or provider record is precached or runtime cached. Offline never serves stale provider details. There is no background sync, schedule or favorites storage. The offline notice is English in this first pass.

The only four precached paths are the offline HTML, manifest, and two icons. Bump CACHE_NAME for future shell asset changes. Existing unrelated caches are never removed. Online HTTP error responses are not replaced by offline fallback. Without a registered worker, or before the initial activation, browsers behave as usual.

Verify at the FastAPI entry point with isolated fixture data:

```sh
python tests/pwa_browser_check.py --leaflet-cache /path/to/pinned-leaflet-assets --screenshot /tmp/helpmap-offline.png
```

Use --with-test-head to attach the pending head tags only to the first HTML response in the browser fixture before merging the tags. The check uses Chromium emulation; it does not prove installation behavior on a physical iPhone or Android device.
