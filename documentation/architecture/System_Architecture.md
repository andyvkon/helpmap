# HelpMap architecture

HelpMap is a local-first civic resource search prototype. The public application uses a static HTML/CSS/JS frontend and Leaflet, served by FastAPI. SQLite stores map resources and source provenance. A separate staging workflow handles discoverability, validation and review; the public API reads only explicitly published records.

```mermaid
flowchart LR
  Browser[Browser: filter controls, map and list] --> API[FastAPI public search]
  Browser --> Geo[ZIP-to-area lookup]
  Browser --> Tiles[Map tile provider]
  API --> Published[(SQLite: published grants)]
  Sources[Public agency and nonprofit source snapshots] --> Stage[Normalized moderation files]
  Stage --> Review[(Draft imports and review queue)]
  Admin[Authorized reviewer] --> Review
  Review -. explicit publish after verification .-> Published
  Stats[Statistics dashboard] --> API
  Stats -. authenticated aggregate only .-> Review
```

## Boundary decisions

- Browse resources without account registration. ZIP lookup and tile requests may go to third parties; the API does not require precise user coordinates. Device geolocation is opt-in and not persisted by HelpMap.
- Bound public search by center, radius and result limit. A state/block of active records does not need to be transferred to each user's browser.
- Keep raw or normalized source rows separate from final display status. A coordinate match is a location-confidence indicator, not a service confirmation.
- A confidential service address never becomes a public map marker. Service-area and hotline records may be useful off-map; aggregator data cannot discover private sites.
- Keep main/default branch, live SQLite, deployment, external update schedules and credentials outside this local review package.
