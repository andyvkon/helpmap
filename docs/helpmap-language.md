# HelpMap map languages

The public map supports English, Spanish, Ukrainian and Russian. The native language selector updates the page immediately. The initial choice uses a supported browser language when no saved preference exists and otherwise uses English; a manual selection is persisted in the browser. If local storage is unavailable, switching still works until that tab reloads.

The translation catalog is in `web/helpmap/i18n.js`. Each row lists translations in the same order as `supported`. Use `data-i18n` only on app-authored fixed-text nodes, not nodes containing names or icons. Use `data-i18n-label`, `data-i18n-placeholder`, and `data-i18n-title` for existing assistive text, placeholders and tooltips. Dynamic messages use key-plus-parameters and are refreshed in place without asking the resource API again. Translation does not change ZIP syntax, miles-based distance inputs, filters, or URLs.

Original provider names, source names, addresses, phone numbers, eligibility text, descriptions, and source notes are displayed as received: HelpMap does not pretend they have been translated or verified. Third-party basemap labels and attributions, external directory sites, the admin screen, and the content of the separate service directory and statistics dashboard are outside this pass. The map footer links to the latter two pages with translated labels. A missing provider name can still show the original program's English “Unnamed resource” fallback.

## Verification

From the repository root, with Playwright and browser libraries installed and locally cached copies of the four pinned Leaflet and marker-cluster dependencies:

```sh
python tests/i18n_browser_check.py --engine chromium --leaflet-cache /path/to/leaflet-cache --screenshots /tmp/helpmap-language-qa
```

The test uses the actual FastAPI app with an isolated SQLite database, synthetic fixture providers, a controlled ZIP response, and no external map-tile requests. Screenshots from this test show fixture data, not production services or a physical iPhone.
