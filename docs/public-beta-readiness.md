# HelpMap public Beta readiness
This is an engineering checkpoint, not a claim of completed public release. A feature is complete only after hosted checks and the applicable live Staging acceptance tests. Production and the primary development branch remain outside this release scope.

## Candidate scope
- Three independent housing categories: Homeless Shelters, Affordable Housing/subsidies, Rental Assistance. Historic ambiguous housing rows remain unclassified rather than being assigned to shelter automatically.
- Compact portrait drawer: collapsed (approximately 10%), search (70%) and expanded (up to 90%); dedicated grip accepts vertical swipe, keyboard controls and button fallback. Scroll content remains independently usable; landscape side drawer and desktop behavior remain distinct.
- Regional search and counts: bounded queries, separate national summaries, 120-second category/state-summary cache invalidated when coverage changes, existing viewport and marker caches, responsive layouts and explicit reset.
- Separate Community Reviews and Independent Professional Reviews entry points; moderated public submissions, opt-in identification and evidence consent, separate resource feedback, restricted moderation and honest empty states. Secure document upload and externally signed assessment export are future work; do not upload private documents through text forms.
- Public mission/impact and actual development chronology, life-situation shortcuts, compact transparency footer; no invented outcomes or budget savings.
- Private Control Center foundation: fixed API outcome/latency counters, optional consent-based aggregate events in separate private storage, reviewed outcomes, resource statistics; no visitor identification or raw event history.
- Host-monitor and notification tools remain optional and require Staging-specific configuration; no shared-host firewall/global proxy changes or automatic egress alerts.
- Revalidation of HTML/JS/CSS/manifest on the server, public PWA update checks and isolated offline caches; no deletion of saved preferences or unrelated browser storage.
- Authorized read-only Staging browser smoke job after deployment. Restricted environment credentials are not logged or placed in source files. Offline browser tests remain the deploy gate; live test failure blocks acceptance and further releases.
- Safe selective promotion preflight and restore validation are preparation only; no Production apply.

## Outstanding before full Beta acceptance
Full traffic/behavior analytics with appropriate consent, aggregated coarse geography and time windows, bot exclusion and aggregate exports; proven host/security monitoring, safe proxy/WAF configuration, retention, scoped credentials/MFA; secure professional-review evidence attachments/exports; public API rate limits and docs; all life situations, funding and cost categories; measured real Staging load/latency and controlled security testing, physical device/screen-reader checks. Never infer user identity or public impact from aggregate metrics. New resource collection remains a separate later stage; no automatic publication of Pending Review records.
