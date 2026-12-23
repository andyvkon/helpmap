# Explicit map overload recovery

Nearby and state searches already expose friendly retry guidance. This change
extends the same semantics to category coverage, browse/viewport points and exact
viewport counts. A category or point HTTP 429 never means there are zero resources.
Stale point data remains identified as previously loaded; exact count stays unknown
until an exact API count succeeds. Each retry is a deliberate user action on the
same current scope. Count-only retry does not fetch another viewport point list,
nor do any paths auto-resolve user location or download the legacy national list.

Buttons are hidden outside failed contexts, keyboard actionable, have descriptive
status text and restore focus before hiding. Existing four-language i18n and
right green map drawer button are preserved. No new persistence, endpoint or
schema change. No claims of live Staging acceptance; actual isolated hosted
browser test must pass before deployment.
