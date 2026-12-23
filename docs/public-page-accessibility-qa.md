# Expanded public-page accessibility regression

Run the existing pinned axe-core version in actual Chromium on isolated mobile
dark and desktop light layouts for the public roadmap, mission/impact, populated
public resource details, service directories, statistics, favorites, community
review, professional review, and authorized private Control Center. Eighteen
contexts exercise WCAG 2.0/2.1 A/AA and applicable 2.2 AA automated rules plus
horizontal overflow. Any detected violation or overflow blocks this CI release;
the log lists manual-review rules separately. CSP is not disabled: the pinned
fixture script is served from a local same-origin intercepted path. No external
request, real resource, user information or actual review is submitted.

Automated axe tests do not establish WCAG conformance. Physical-device touch,
screen reader, focus order, contrast in all dynamically loaded states and other
manual checks remain separate. Current pass/failure is in the exact hosted job,
not inferred from previous map-page scans.
